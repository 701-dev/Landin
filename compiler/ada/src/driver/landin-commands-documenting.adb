with Ada.Containers.Indefinite_Ordered_Maps;
with Ada.Containers.Indefinite_Vectors;
with Ada.Containers.Vectors;
with Ada.Strings.Fixed;

with Landin.Commands.Building;
with Landin.Commands.Catalogue;
with Landin.Commands.Fetching;
with Landin.Diagnostics;
with Landin.Diagnostics.Catalogue;
with Landin.Diagnostics.Text;
with Landin.Manifests;
with Landin.Modules;
with Landin.Package_Locks;
with Landin.Paths;
with Landin.Resolution;
with Landin.Source;
with Landin.Source.Names;
with Landin.Source.Sets;
with Landin.Stages;
with Landin.Stages.Naming;
with Landin.Syntax;
with Landin.Syntax.Forest;
with Landin.Tokens;
with Landin.Tokens.Spacing;

package body Landin.Commands.Documenting is

   package US renames Ada.Strings.Unbounded;
   package DC renames Landin.Diagnostics.Catalogue;
   package C renames Landin.Commands.Catalogue;
   package M renames Landin.Manifests;
   package Res renames Landin.Resolution;
   package Syn renames Landin.Syntax;

   use type Landin.Modules.Module_Id;
   use type Landin.Platform.File_Identity;
   use type Landin.Platform.Link_Status;
   use type Landin.Platform.List_Status;
   use type Landin.Platform.Move_Status;
   use type Landin.Platform.Remove_Status;
   use type Landin.Platform.Write_Status;
   use type Landin.Source.Byte_Offset;
   use type Res.Declaration_Id;
   use type Res.Declaration_Sort;
   use type Syn.Node_Kind;
   use type US.Unbounded_String;

   LF : constant Character := ASCII.LF;

   function "+" (Text : String) return US.Unbounded_String
     renames US.To_Unbounded_String;
   function "-" (Text : US.Unbounded_String) return String
     renames US.To_String;

   function Starts_With (Text, Prefix : String) return Boolean
     is (Text'Length >= Prefix'Length
         and then Text (Text'First .. Text'First + Prefix'Length - 1)
           = Prefix);

   function Under (Directory, Child : String) return String
     is (if Child = "." then Directory
         elsif Directory = "." then Child
         else Landin.Paths.Joined_Path (Directory, Child));

   --  Text with what HTML gives a meaning written as entities.
   function Escaped (Text : String) return String;
   function Escaped (Text : String) return String is
      Result : US.Unbounded_String;
   begin
      for Each of Text loop
         case Each is
            when '&' => US.Append (Result, "&amp;");
            when '<' => US.Append (Result, "&lt;");
            when '>' => US.Append (Result, "&gt;");
            when '"' => US.Append (Result, "&quot;");
            when others => US.Append (Result, Each);
         end case;
      end loop;
      return -Result;
   end Escaped;

   function Is_Word_Character (Each : Character) return Boolean
     is (Each in 'a' .. 'z' | 'A' .. 'Z' | '0' .. '9' | '_');

   function Is_Word (Text : String) return Boolean
     is (Text'Length > 0
         and then Text (Text'First) not in '0' .. '9'
         and then (for all Each of Text => Is_Word_Character (Each)));

   --  How many `/`-separated segments Path has.
   function Segments (Path : String) return Natural
     is (if Path = "" then 0
         else Ada.Strings.Fixed.Count (Path, "/") + 1);

   --  The way up from the page of Path to the documentation's root.
   function Up (Path : String) return String
     is (Ada.Strings.Fixed."*" (Segments (Path), "../"));

   --  A rendered one-paragraph summary without its paragraph's tags.
   function Strip_Paragraph (Text : String) return String
     is (if Text'Length >= 8 and then Starts_With (Text, "<p>")
           and then Text (Text'Last - 4 .. Text'Last) = "</p>" & LF
         then Text (Text'First + 3 .. Text'Last - 5) else Text);

   --  The link from the page of From to the page of To, which is its
   --  path's `index.html`, and to Anchor on it when Anchor is not "".
   function Link (From, To, Anchor : String) return String
     is (if From = To and then Anchor /= "" then "#" & Anchor
         else Up (From) & (if To = "" then "" else To & "/") & "index.html"
           & (if Anchor = "" then "" else "#" & Anchor));

   ------------------------------------------------------------------
   --  D6402: a doc comment's text as HTML
   ------------------------------------------------------------------

   function Rendered
     (Doc        : String;
      Resolve    : not null access function (Name : String) return Reference;
      On_Broken  : not null access procedure
        (Line : Positive; First, Last : Positive; Problem : String);
      References : Boolean := True;
      On_Linked  : access procedure
        (Line : Positive; First, Last : Positive; Found : Reference) :=
        null)
      return String
   is
      Result : US.Unbounded_String;
      --  The block being written: none, a paragraph, a list or a fence.
      type Block is (Nothing, Paragraph, List, Fence);
      Open : Block := Nothing;
      Line_Number : Natural := 0;

      --  One line's text, its code spans and references written: Line,
      --  a slice of the doc line whose first byte is at Base.
      function Inline (Line : String; Base : Positive) return String;
      function Inline (Line : String; Base : Positive) return String is
         Out_Text : US.Unbounded_String;
         Index : Natural := Line'First;
         --  The column of the doc line's byte at Position, from 1.
         function Column (Position : Positive) return Positive
           is (Position - Base + 1);
      begin
         while Index <= Line'Last loop
            if Line (Index) = '['
              and then Index + 1 <= Line'Last
              and then Line (Index + 1) = '`'
            then
               declare
                  Close : constant Natural :=
                    Ada.Strings.Fixed.Index
                      (Line (Index + 2 .. Line'Last), "`]");
               begin
                  if Close > Index + 2
                    and then Ada.Strings.Fixed.Index
                      (Line (Index + 2 .. Close - 1), "`") = 0
                  then
                     declare
                        Name : constant String :=
                          Line (Index + 2 .. Close - 1);
                        Found : constant Reference :=
                          (if References then Resolve (Name)
                           else (State => Shown, others => <>));
                     begin
                        case Found.State is
                           when Linked =>
                              if On_Linked /= null then
                                 On_Linked (Line_Number, Column (Index),
                                            Column (Close + 1), Found);
                              end if;
                              US.Append (Out_Text, "<a href="""
                                & Escaped (-Found.Target) & """><code>"
                                & Escaped (Name) & "</code></a>");
                           when Shown =>
                              US.Append (Out_Text,
                                "<code>" & Escaped (Name) & "</code>");
                           when Broken =>
                              On_Broken (Line_Number, Column (Index),
                                         Column (Close + 1),
                                         -Found.Problem);
                              US.Append (Out_Text,
                                "<code>" & Escaped (Name) & "</code>");
                        end case;
                        Index := Close + 2;
                     end;
                  else
                     US.Append (Out_Text, "[");
                     Index := Index + 1;
                  end if;
               end;
            elsif Line (Index) = '`' then
               declare
                  Close : constant Natural :=
                    (if Index < Line'Last
                     then Ada.Strings.Fixed.Index
                       (Line (Index + 1 .. Line'Last), "`")
                     else 0);
               begin
                  if Close > Index + 1 then
                     US.Append (Out_Text, "<code>"
                       & Escaped (Line (Index + 1 .. Close - 1)) & "</code>");
                     Index := Close + 1;
                  else
                     US.Append (Out_Text, "`");
                     Index := Index + 1;
                  end if;
               end;
            else
               US.Append (Out_Text, Escaped (Line (Index .. Index)));
               Index := Index + 1;
            end if;
         end loop;
         return -Out_Text;
      end Inline;

      procedure Close_Block;
      procedure Close_Block is
      begin
         case Open is
            when Nothing => null;
            when Paragraph => US.Append (Result, "</p>" & LF);
            when List => US.Append (Result, "</li>" & LF & "</ul>" & LF);
            when Fence => US.Append (Result, "</code></pre>" & LF);
         end case;
         Open := Nothing;
      end Close_Block;

      Start : Positive := Doc'First;
   begin
      while Start <= Doc'Last + 1 loop
         declare
            Stop : constant Natural :=
              (if Start > Doc'Last then 0
               else Ada.Strings.Fixed.Index (Doc (Start .. Doc'Last),
                                             String'(1 => LF)));
            Line : constant String :=
              (if Start > Doc'Last then ""
               elsif Stop = 0 then Doc (Start .. Doc'Last)
               else Doc (Start .. Stop - 1));
            Trimmed : constant String :=
              Ada.Strings.Fixed.Trim (Line, Ada.Strings.Both);
            Item_Start : constant Boolean :=
              Trimmed'Length >= 2
              and then Trimmed (Trimmed'First) in '-' | '*'
              and then Trimmed (Trimmed'First + 1) = ' ';
         begin
            exit when Start > Doc'Last;
            Line_Number := Line_Number + 1;
            if Starts_With (Trimmed, "```") then
               if Open = Fence then
                  Close_Block;
               else
                  Close_Block;
                  US.Append (Result, "<pre><code>");
                  Open := Fence;
               end if;
            elsif Open = Fence then
               US.Append (Result, Escaped (Line) & LF);
            elsif Trimmed = "" then
               Close_Block;
            elsif Item_Start then
               declare
                  Lead : constant Natural :=
                    Ada.Strings.Fixed.Index (Line, Trimmed (Trimmed'First ..
                                                   Trimmed'First + 1));
                  Rest : constant String := Line (Lead + 2 .. Line'Last);
               begin
                  if Open = List then
                     US.Append (Result, "</li>" & LF);
                  else
                     Close_Block;
                     US.Append (Result, "<ul>" & LF);
                     Open := List;
                  end if;
                  US.Append (Result, "<li>" & Inline (Rest, Line'First));
               end;
            elsif Open in Paragraph | List then
               US.Append (Result, LF & Inline (Line, Line'First));
            else
               US.Append (Result, "<p>" & Inline (Line, Line'First));
               Open := Paragraph;
            end if;
            Start := (if Stop = 0 then Doc'Last + 2 else Stop + 1);
         end;
      end loop;
      Close_Block;
      return -Result;
   end Rendered;

   ------------------------------------------------------------------
   --  What the pages show
   ------------------------------------------------------------------

   type Item is record
      Name        : US.Unbounded_String;
      Kind        : US.Unbounded_String;
      File        : US.Unbounded_String;
      Line        : Positive := 1;
      Declaration : US.Unbounded_String;
      Doc         : US.Unbounded_String;
      Summary     : US.Unbounded_String;
   end record;

   package Item_Vectors is new Ada.Containers.Vectors (Positive, Item);

   type Module_Page is record
      --  The package's index in the project, and the module's import
      --  path: the package's name for its own directory.
      Owner : Positive := 1;
      Path  : US.Unbounded_String;
      Items : Item_Vectors.Vector;
   end record;

   package Module_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, Module_Page);

   type Page is record
      Path : US.Unbounded_String;
      Text : US.Unbounded_String;
   end record;

   package Page_Vectors is new Ada.Containers.Vectors (Positive, Page);

   --  D6403: a link to a declaration's section, kept until every page is
   --  collected: where the reference is, for the report, and the page and
   --  section it needs.
   type Section_Link is record
      File    : US.Unbounded_String;
      First   : Landin.Source.Byte_Offset := 0;
      Last    : Landin.Source.Byte_Offset := 0;
      Name    : US.Unbounded_String;
      Holder  : US.Unbounded_String;
      Page    : US.Unbounded_String;
      Section : US.Unbounded_String;
   end record;

   package Link_Vectors is new Ada.Containers.Vectors (Positive, Section_Link);

   package Text_Maps is new Ada.Containers.Indefinite_Ordered_Maps
     (String, String);

   package Source_Maps is new Ada.Containers.Indefinite_Ordered_Maps
     (String, Landin.Source.Source_Id, "<", Landin.Source."=");

   --  The kind a page names a declaration's sort by.
   function Kind_Of (Sort : Res.Declaration_Sort) return String
     is (case Sort is
            when Res.Module_Function => "routine",
            when Res.Module_Type => "type",
            when Res.Module_Concept => "concept",
            when Res.Module_Atom => "atom",
            when others => "binding");

   --  Where the text after a leading `public` and the blanks after it
   --  begins in Line, or 0 when Line does not begin with the word.
   function Without_Public (Line : String) return Natural;
   function Without_Public (Line : String) return Natural is
      Word : constant String := "public";
      At_Text : Positive;
   begin
      if Line'Length <= Word'Length
        or else Line (Line'First .. Line'First + Word'Length - 1) /= Word
        or else Line (Line'First + Word'Length) not in ' ' | ASCII.HT
      then
         return 0;
      end if;
      At_Text := Line'First + Word'Length;
      while At_Text <= Line'Last and then Line (At_Text) in ' ' | ASCII.HT
      loop
         At_Text := At_Text + 1;
      end loop;
      return At_Text;
   end Without_Public;

   --  D6402: the declaration as its source writes it, from Extent: the
   --  caller cuts a routine's extent at the `=` that opens its body, so
   --  the header is what remains; a binding shows its first line, and
   --  any other declaration is whole, the `public` it begins with left
   --  out and its first line's indentation taken from every line.
   function Written
     (Text   : String;
      Extent : Landin.Source.Span;
      Sort   : Res.Declaration_Sort) return String;
   function Written
     (Text   : String;
      Extent : Landin.Source.Span;
      Sort   : Res.Declaration_Sort) return String
   is
      First : Positive := Text'First + Natural (Extent.First);
      Last  : constant Natural := Text'First + Natural (Extent.Last) - 1;
      Indent : Natural := 0;
      Result : US.Unbounded_String;
      Line_Start : Positive;
   begin
      --  The line's indentation before the declaration.
      while First > Text'First and then Text (First - 1) in ' ' | ASCII.HT
      loop
         First := First - 1;
         Indent := Indent + 1;
      end loop;
      Line_Start := First;
      loop
         declare
            Stop : Natural := Line_Start;
            Lead : Positive := Line_Start;
         begin
            while Stop <= Last and then Text (Stop) not in ASCII.LF | ASCII.CR
            loop
               Stop := Stop + 1;
            end loop;
            Stop := Stop - 1;
            --  The indentation the first line had, taken from each.
            while Lead <= Stop and then Lead - Line_Start < Indent
              and then Text (Lead) in ' ' | ASCII.HT
            loop
               Lead := Lead + 1;
            end loop;
            declare
               Line : constant String := Text (Lead .. Stop);
               Kept : constant String :=
                 (if Line_Start = First and then Without_Public (Line) /= 0
                  then Line (Without_Public (Line) .. Line'Last) else Line);
            begin
               if US.Length (Result) > 0 then
                  US.Append (Result, LF);
               end if;
               US.Append (Result, Ada.Strings.Fixed.Trim
                 (Kept, Ada.Strings.Right));
            end;
            exit when Sort = Res.Module_Binding or else Stop + 1 > Last;
            Line_Start := Stop + 2;
            if Line_Start - 1 <= Last and then Text (Line_Start - 1) = ASCII.CR
              and then Line_Start <= Last and then Text (Line_Start) = ASCII.LF
            then
               Line_Start := Line_Start + 1;
            end if;
            exit when Line_Start > Last;
         end;
      end loop;
      return -Result;
   end Written;

   Style : constant String :=
     ":root{color-scheme:light dark;"
     & "--bg:#faf8f3;--ink:#2b2f3a;--soft:#5b6170;--rule:#e2ded4;"
     & "--accent:#b2452c;--code:#f3f1ea}" & LF
     & "@media (prefers-color-scheme:dark){:root{"
     & "--bg:#1d2027;--ink:#e8eaee;--soft:#a9afbb;--rule:#363a44;"
     & "--accent:#e39a72;--code:#171a20}}" & LF
     & "body{margin:0;background:var(--bg);color:var(--ink);"
     & "font:16px/1.55 system-ui,-apple-system,""Segoe UI"",sans-serif}" & LF
     & "header{border-bottom:1px solid var(--rule);padding:.6rem 1.2rem;"
     & "font-size:.9rem}" & LF
     & "main{max-width:52rem;margin:0 auto;padding:1rem 1.2rem 3rem}" & LF
     & "a{color:var(--accent);text-underline-offset:.18em}" & LF
     & "h1{font-size:1.6rem;margin:.8rem 0 .4rem}" & LF
     & "h2{font-size:1.15rem;margin:0}" & LF
     & "code,pre{font:.9em/1.45 ui-monospace,""SFMono-Regular"",Menlo,"
     & "Consolas,monospace}" & LF
     & "pre{background:var(--code);border:1px solid var(--rule);"
     & "padding:.6rem .8rem;overflow-x:auto}" & LF
     & ".facts{color:var(--soft)}" & LF
     & ".kind{color:var(--soft);font-weight:normal;font-size:.85rem;"
     & "margin-left:.5rem}" & LF
     & "section{border-top:1px solid var(--rule);padding:1rem 0}" & LF
     & ".where{color:var(--soft);font-size:.85rem}" & LF
     & "ul.index{padding-left:1.2rem}" & LF;

   --  A whole page: Title, the path of the page for its links, the trail
   --  of links above it, and Content.
   function Whole_Page (Title, Path, Trail, Content : String) return String
     is ("<!DOCTYPE html>" & LF
         & "<html lang=""en"">" & LF
         & "<head>" & LF
         & "<meta charset=""utf-8"">" & LF
         & "<meta name=""viewport"" content=""width=device-width,"
         & " initial-scale=1"">" & LF
         & "<title>" & Escaped (Title) & "</title>" & LF
         & "<link rel=""stylesheet"" href=""" & Up (Path) & "style.css"">"
         & LF & "</head>" & LF
         & "<body>" & LF
         & "<header>" & Trail & "</header>" & LF
         & "<main>" & LF & Content & "</main>" & LF
         & "</body>" & LF & "</html>" & LF);

   ------------------------------------------------------------------
   --  The command
   ------------------------------------------------------------------

   function Execute
     (Operands  : Landin.Platform.Path_List;
      Forwarded : Landin.Platform.Path_List;
      Profile   : String;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Meter     : Landin.Platform.Resource_Meter'Class;
      Built_For : String;
      Policy    : Landin.Diagnostics.Warning_Policy.Policy;
      Protected_Inputs : Landin.Platform.Path_List :=
        Landin.Platform.No_Arguments;
      Protected_Identities : Landin.Platform.Identity_List :=
        Landin.Platform.Identity_Vectors.Empty_Vector)
      return Landin.Driver.Outcome
   is
      Result : Landin.Driver.Outcome;
      Sources : Landin.Source.Sets.Source_Set;
      Found : Landin.Diagnostics.Diagnostic_List;
      Misused : Boolean := False;
      Any_Failed : Boolean := False;
      Nowhere : Landin.Source.Position;

      function Named_Index (Path : String) return Positive;
      function Named_Index (Path : String) return Positive is
      begin
         for Index in 1 .. Natural (Result.Named.Length) loop
            if Result.Named (Index) = Path then
               return Index;
            end if;
         end loop;
         Result.Named.Append (Path);
         return Natural (Result.Named.Length);
      end Named_Index;

      --  Item, whose source is From's, with its position, into Result.
      procedure Keep
        (Item     : Landin.Diagnostics.Diagnostic;
         From     : String;
         Position : Landin.Source.Position);
      procedure Keep
        (Item     : Landin.Diagnostics.Diagnostic;
         From     : String;
         Position : Landin.Source.Position)
      is
         use type Landin.Source.Source_Id;
         Old : constant Landin.Source.Source_Id :=
           Landin.Diagnostics.Source_Of (Landin.Diagnostics.Primary (Item));
      begin
         if From = "" or else Old = Landin.Source.No_Source then
            Result.Found.Append (Item);
         else
            declare
               Now : constant Landin.Source.Source_Id :=
                 Landin.Source.Source_Id (Named_Index (From));
            begin
               Result.Found.Append
                 (if Now = Old then Item
                  else Landin.Diagnostics.Retargeted (Item, Now));
            end;
         end if;
         Result.Positions.Append (Position);
      end Keep;

      procedure Refuse (Message : String; Code : DC.Code_Name);
      procedure Refuse (Message : String; Code : DC.Code_Name) is
      begin
         Found.Append
           (Landin.Diagnostics.Make
              (Code => DC.Code (Code),
               Level => Landin.Diagnostics.Error,
               Source => Landin.Source.No_Source,
               Where => Landin.Source.Empty_Span, Message => Message));
      end Refuse;

      --  A check's outcome into Result, as `refine build` takes one.
      procedure Take (Compiled : Landin.Driver.Outcome);
      procedure Take (Compiled : Landin.Driver.Outcome) is
      begin
         US.Append (Result.Report, Compiled.Report);
         US.Append (Result.Trace, Compiled.Trace);
         Result.Trace_Physical_Paths.Append (Compiled.Trace_Physical_Paths);
         Result.Trace_Logical_Paths.Append (Compiled.Trace_Logical_Paths);
         for Index in 1 .. Landin.Diagnostics.Count (Compiled.Found) loop
            declare
               Item : constant Landin.Diagnostics.Diagnostic :=
                 Landin.Diagnostics.Get (Compiled.Found, Index);
               Id : constant Natural := Natural
                 (Landin.Diagnostics.Source_Of
                    (Landin.Diagnostics.Primary (Item)));
            begin
               Keep (Item,
                     (if Id in 1 .. Natural (Compiled.Named.Length)
                      then Compiled.Named (Id) else ""),
                     (if Index <= Natural (Compiled.Positions.Length)
                      then Compiled.Positions (Index) else Nowhere));
            end;
         end loop;
         if Compiled.Status /= Landin.Driver.Status_Success then
            Any_Failed := True;
            if Compiled.Status = Landin.Driver.Status_Misuse then
               Misused := True;
            end if;
         end if;
      end Take;

      Directory : constant String :=
        (if Operands.Is_Empty then "."
         else (declare
                 Named : constant String := Operands.First_Element;
               begin
                 (if Named'Length > 1 and then Named (Named'Last) = '/'
                  then Named (Named'First .. Named'Last - 1) else Named)));
      Project : M.Project;
      Status : M.Load_Status;
      Problem : US.Unbounded_String;
      Modules : Module_Vectors.Vector;
      Section_Links : Link_Vectors.Vector;
      Link_Texts : Text_Maps.Map;
      --  Every module's import path, which a doc reference may link to.
      Documented : Landin.Platform.Path_List;
      Pages : Page_Vectors.Vector;
   begin
      if Natural (Operands.Length) > 1 then
         Refuse ("doc takes one project directory, which holds its"
           & " landin.package, or none for the working directory",
           DC.Unknown_Option);
         Misused := True;
         goto Report;
      end if;
      --  D6395: remote packages from the lock, never the network.
      Landin.Package_Locks.Load
        (Host, Directory, Built_For, Sources, Found, Project, Status,
         Problem);
      case Status is
         when M.Missing =>
            Refuse (-Problem, DC.Unknown_Option);
            Misused := True;
            goto Report;
         when M.Refused =>
            Any_Failed := True;
            goto Report;
         when M.Read => null;
      end case;

      declare
         Profile_Found : Boolean;
         Chosen : constant M.Profile :=
           M.Profile_Of (Project, Profile, Profile_Found);
         Root : constant M.Manifest := Project.Packages.First_Element;
         Options : constant Landin.Platform.Path_List :=
           M.Options (Project, Chosen, Forwarded);
         Roots : Landin.Platform.Path_List;
         Inputs : Landin.Platform.Path_List := Protected_Inputs;
         Complete : Boolean;
         Package_Modules : array (1 .. Natural (Project.Packages.Length))
           of Landin.Platform.Path_List;


         procedure Refuse_At_Root (Message : String);
         procedure Refuse_At_Root (Message : String) is
         begin
            Found.Append
              (Landin.Diagnostics.Make
                 (Code => DC.Code (DC.Package_Unresolved),
                  Level => Landin.Diagnostics.Error,
                  Source => Root.Source,
                  Where => Root.Name_Span, Message => Message));
            Any_Failed := True;
         end Refuse_At_Root;

         --  The module page being checked, and whether it is the first
         --  module of its package, whose checks share the package's rules.
         Current : Module_Page;

         --  D6401, D6403: the checked compilation of Current's module.
         procedure Collect (Context : in out Landin.Stages.Compilation);
         procedure Collect (Context : in out Landin.Stages.Compilation) is
            Meanings : constant not null access Res.Table :=
              Landin.Stages.Meanings (Context);
            Spellings : constant not null access Landin.Source.Names.Table :=
              Landin.Stages.Identities (Context);
            Table : constant not null access Landin.Modules.Table :=
              Landin.Stages.Modules (Context);
            Here : constant String := -Current.Path;
            Owner : constant M.Manifest :=
              Project.Packages.Element (Current.Owner);
            package Id_Vectors is new Ada.Containers.Vectors
              (Positive, Res.Declaration_Id);
            Ids : Id_Vectors.Vector;

            procedure Add (Id : Res.Declaration_Id);
            procedure Add (Id : Res.Declaration_Id) is
            begin
               if Res.Sort_Of (Meanings.all, Id)
                 in Res.Module_Function | Res.Module_Type
                  | Res.Module_Concept | Res.Module_Atom | Res.Module_Binding
               then
                  Ids.Append (Id);
               end if;
            end Add;

            function Name_Of (Id : Res.Declaration_Id) return String
              is (Landin.Source.Names.Spelling
                    (Spellings.all, Res.Name_Of (Meanings.all, Id)));

            function File_Of (Id : Res.Declaration_Id) return String
              is (Landin.Source.Name
                    (Landin.Stages.Source
                       (Context, Res.Source_Of (Meanings.all, Id))
                       .Element.all));

            function Extent_Of (Id : Res.Declaration_Id)
              return Landin.Source.Span
              is (Syn.Where
                    (Landin.Syntax.Forest.Tree_Of
                       (Landin.Stages.Trees (Context).all,
                        Res.Source_Of (Meanings.all, Id)).all,
                     Res.Node_Of (Meanings.all, Id)));

            --  D6402: the part of a declaration a page shows.  A routine
            --  with a body ends before the `=` that opens it: the pieces
            --  of space and comment the stream kept around that token are
            --  passed over, so a comment or blanks after `=`, or a line
            --  break before it, never let the body in.
            function Shown_Extent
              (Id : Res.Declaration_Id; Text : String)
              return Landin.Source.Span;
            function Shown_Extent
              (Id : Res.Declaration_Id; Text : String)
              return Landin.Source.Span
            is
               Source : constant Landin.Source.Source_Id :=
                 Res.Source_Of (Meanings.all, Id);
               Tree : constant not null access constant Syn.Tree :=
                 Landin.Syntax.Forest.Tree_Of
                   (Landin.Stages.Trees (Context).all, Source);
               Node : constant Syn.Node_Id := Res.Node_Of (Meanings.all, Id);
               Whole : constant Landin.Source.Span :=
                 Syn.Where (Tree.all, Node);
               Cut : Landin.Source.Byte_Offset;

               --  Moves Cut back over the pieces of space that end there.
               procedure Back_Over_Space;
               procedure Back_Over_Space is
                  Pieces : constant Landin.Tokens.Space_Range :=
                    Landin.Tokens.Spacing.Within
                      (Landin.Stages.Spacing (Context).all, Source,
                       (First => Whole.First, Last => Cut));
               begin
                  for Index in reverse Pieces.First .. Pieces.Last loop
                     declare
                        Piece : constant Landin.Source.Span :=
                          Landin.Tokens.Where
                            (Landin.Tokens.Spacing.Nth_Space
                               (Landin.Stages.Spacing (Context).all, Source,
                                Index));
                     begin
                        exit when Piece.Last /= Cut;
                        Cut := Piece.First;
                     end;
                  end loop;
               end Back_Over_Space;
            begin
               if Syn.Kind (Tree.all, Node) /= Syn.Function_Declaration
                 or else Syn.Is_External (Tree.all, Node)
               then
                  return Whole;
               end if;
               Cut := Syn.Where (Tree.all, Syn.Body_Of (Tree.all, Node)).First;
               if Cut <= Whole.First or else Cut > Whole.Last then
                  return Whole;
               end if;
               Back_Over_Space;
               if Cut > Whole.First
                 and then Text (Text'First + Natural (Cut) - 1) = '='
               then
                  Cut := Cut - 1;
                  Back_Over_Space;
               end if;
               return (First => Whole.First, Last => Cut);
            end Shown_Extent;

            function Before (Left, Right : Res.Declaration_Id) return Boolean
              is (File_Of (Left) < File_Of (Right)
                  or else (File_Of (Left) = File_Of (Right)
                           and then Extent_Of (Left).First
                             < Extent_Of (Right).First));

            package Sorting is new Id_Vectors.Generic_Sorting (Before);

            --  The import path of the module Module, the one checked for
            --  the entry module.
            function Path_Of (Module : Landin.Modules.Module_Id)
              return String
              is (if Module = Landin.Modules.Entry_Module then Here
                  else Landin.Modules.Logical_Path (Table.all, Module));

            --  The page a module's path is shown on, as a reference to
            --  the module itself.
            function Module_Reference (Path : String) return Reference
              is (if Documented.Contains (Path)
                  then (State => Linked, Target => +Link (Here, Path, ""),
                        others => <>)
                  else (State => Shown, others => <>));

            Home : Landin.Source.Source_Id := Landin.Source.No_Source;


            function Resolve (Name : String) return Reference;
            function Resolve (Name : String) return Reference is
               Dot : constant Natural := Ada.Strings.Fixed.Index (Name, ".");
               Form_Problem : constant String :=
                 "is not in a doc reference's form, which names a"
                 & " declaration, as [`name`] or [`module.name`], or a"
                 & " module, as [`owner/name/module`]";

               function Broken_With (Problem : String) return Reference
                 is (State => Broken, Problem => +Problem, others => <>);

               --  A declaration D found for Name.
               function Declared (D : Res.Declaration_Id) return Reference;
               function Declared (D : Res.Declaration_Id) return Reference is
                  Path : constant String :=
                    (if Res.Module_Path_Of (Meanings.all, D) = "" then Here
                     else Res.Module_Path_Of (Meanings.all, D));
               begin
                  if Res.Sort_Of (Meanings.all, D)
                    not in Res.Module_Function | Res.Module_Type
                         | Res.Module_Concept | Res.Module_Atom
                         | Res.Module_Binding
                  then
                     return (State => Shown, others => <>);
                  elsif not Documented.Contains (Path) then
                     return (State => Shown, others => <>);
                  elsif not Res.Is_Public (Meanings.all, D) then
                     return Broken_With
                       ("names " & Name_Of (D) & ", which is not public, so"
                        & " no page shows it; make it public, refer to a"
                        & " public declaration, or write `" & Name
                        & "` without the brackets");
                  end if;
                  return (State => Linked,
                          Target => +Link (Here, Path, "item-" & Name_Of (D)),
                          Page => +Path, Section => +Name_Of (D),
                          others => <>);
               end Declared;
            begin
               if Ada.Strings.Fixed.Index (Name, "/") > 0 then
                  declare
                     Module : constant Landin.Modules.Module_Id :=
                       Landin.Modules.Find_Logical (Table.all, Name);
                  begin
                     if Name = Here or else Documented.Contains (Name)
                       or else Module /= Landin.Modules.No_Module
                     then
                        return Module_Reference (Name);
                     end if;
                     return Broken_With
                       ("names no module: " & Name & " is none of the"
                        & " modules these pages show, and " & Here
                        & " reaches none of that path");
                  end;
               elsif Dot = 0 then
                  if not Is_Word (Name) then
                     return Broken_With (Form_Problem);
                  end if;
                  declare
                     Id : constant Landin.Source.Names.Name_Id :=
                       Landin.Source.Names.Intern (Spellings.all, Name);
                     D : constant Res.Declaration_Id :=
                       Res.Visible
                         (Meanings.all,
                          Res.File_Scope_Of (Meanings.all, Home), Id);
                  begin
                     if D /= Res.No_Declaration then
                        return Declared (D);
                     elsif Res.Has_Import (Meanings.all, Home, Id) then
                        return Module_Reference
                          (Path_Of (Res.Imported_Module_Of
                             (Meanings.all, Home, Id)));
                     end if;
                     return Broken_With
                       ("names nothing: " & Here & " declares no " & Name
                        & ", and its file imports nothing as " & Name);
                  end;
               else
                  declare
                     Qualifier : constant String :=
                       Name (Name'First .. Dot - 1);
                     Leaf : constant String := Name (Dot + 1 .. Name'Last);
                  begin
                     if not Is_Word (Qualifier) or else not Is_Word (Leaf)
                     then
                        return Broken_With (Form_Problem);
                     end if;
                     declare
                        Q : constant Landin.Source.Names.Name_Id :=
                          Landin.Source.Names.Intern
                            (Spellings.all, Qualifier);
                        L : constant Landin.Source.Names.Name_Id :=
                          Landin.Source.Names.Intern (Spellings.all, Leaf);
                     begin
                        if not Res.Has_Import (Meanings.all, Home, Q) then
                           return Broken_With
                             ("names nothing: the file imports no module as "
                              & Qualifier);
                        end if;
                        declare
                           Module : constant Landin.Modules.Module_Id :=
                             Res.Imported_Module_Of (Meanings.all, Home, Q);
                           D : constant Res.Declaration_Id :=
                             (if Module = Landin.Modules.No_Module
                              then Res.No_Declaration
                              else Res.Visible_Public_In_Module
                                (Meanings.all, Module, L));
                        begin
                           if D = Res.No_Declaration then
                              return Broken_With
                                ("names nothing: " & Qualifier & " is "
                                 & (if Module = Landin.Modules.No_Module
                                    then "no module"
                                    else Path_Of (Module))
                                 & ", which has no public " & Leaf);
                           end if;
                           return Declared (D);
                        end;
                     end;
                  end;
               end if;
            end Resolve;

            Starts_Of_Current : access constant
              Landin.Stages.Naming.Offset_List := null;
            Current_Name : US.Unbounded_String;

            procedure Report_Broken
              (Line : Positive; First, Last : Positive; Problem : String);
            procedure Report_Broken
              (Line : Positive; First, Last : Positive; Problem : String)
            is
               Start : constant Landin.Source.Byte_Offset :=
                 Starts_Of_Current (Line);
               Text : constant String := Landin.Source.Text
                 (Landin.Stages.Source (Context, Home).Element.all);
               --  The name between the brackets and backticks.
               function Reference_Text (First, Last : Positive) return String
                 is (Text (Text'First + Natural (Start) + First + 1
                           .. Text'First + Natural (Start) + Last - 3));
               Report : Landin.Diagnostics.Diagnostic :=
                 Landin.Diagnostics.Make
                   (Code => DC.Code (DC.Doc_Reference_Broken),
                    Level => Landin.Diagnostics.Error,
                    Source => Home,
                    Where =>
                      (Start + Landin.Source.Byte_Offset (First - 1),
                       Start + Landin.Source.Byte_Offset (Last)),
                    Message => "the doc reference [`"
                      & Reference_Text (First, Last) & "`] in "
                      & (-Current_Name) & "'s doc comment " & Problem);
            begin
               Landin.Diagnostics.Add_Note
                 (Report, "a doc reference [`NAME`] names what NAME"
                  & " names in the declaration's file; `NAME` without"
                  & " the brackets is shown as code and not checked");
               Landin.Stages.Report (Context, Report);
            end Report_Broken;

            procedure Note_Linked
              (Line : Positive; First, Last : Positive; Found : Reference);
            procedure Note_Linked
              (Line : Positive; First, Last : Positive; Found : Reference)
            is
               Start : constant Landin.Source.Byte_Offset :=
                 Starts_Of_Current (Line);
               Snapshot : constant Landin.Source.Snapshot_Reference :=
                 Landin.Stages.Source (Context, Home);
               Text : constant String :=
                 Landin.Source.Text (Snapshot.Element.all);
               File : constant String :=
                 Landin.Source.Name (Snapshot.Element.all);
            begin
               if US.Length (Found.Section) = 0 then
                  return;
               end if;
               if not Link_Texts.Contains (File) then
                  Link_Texts.Insert (File, Text);
               end if;
               Section_Links.Append
                 (Section_Link'(File => +File,
                   First => Start + Landin.Source.Byte_Offset (First - 1),
                   Last => Start + Landin.Source.Byte_Offset (Last),
                   Name => +Text (Text'First + Natural (Start) + First + 1
                                  .. Text'First + Natural (Start) + Last - 3),
                   Holder => Current_Name,
                   Page => Found.Page,
                   Section => Found.Section));
            end Note_Linked;

            function No_Reference (Name : String) return Reference;
            function No_Reference (Name : String) return Reference is
               pragma Unreferenced (Name);
            begin
               return (State => Shown, others => <>);
            end No_Reference;
            procedure Ignore
              (Line : Positive; First, Last : Positive; Problem : String);
            procedure Ignore
              (Line : Positive; First, Last : Positive; Problem : String)
            is
               pragma Unreferenced (Line, First, Last, Problem);
            begin
               null;
            end Ignore;
         begin
            if not Res.Is_Prepared (Meanings.all) then
               return;
            end if;
            Res.Each_Public_In_Module
              (Meanings.all, Landin.Modules.Entry_Module, Add'Access);
            Sorting.Sort (Ids);
            for Id of Ids loop
               declare
                  Source : constant Landin.Source.Source_Id :=
                    Res.Source_Of (Meanings.all, Id);
                  Snapshot : constant Landin.Source.Snapshot_Reference :=
                    Landin.Stages.Source (Context, Source);
                  Text : constant String :=
                    Landin.Source.Text (Snapshot.Element.all);
                  Extent : constant Landin.Source.Span := Extent_Of (Id);
                  Begins : constant Boolean :=
                    Landin.Stages.Naming.Begins_Line (Text, Extent.First);
                  Doc : constant String :=
                    (if Begins
                     then Landin.Stages.Naming.Doc_Comment
                       (Text, Extent.First,
                        Landin.Stages.Spacing (Context).all, Source)
                     else "");
                  Starts : aliased constant Landin.Stages.Naming.Offset_List
                    := (if Begins
                        then Landin.Stages.Naming.Doc_Line_Starts
                          (Text, Extent.First,
                           Landin.Stages.Spacing (Context).all, Source)
                        else []);
                  File : constant String := File_Of (Id);
                  Prefix : constant String :=
                    -Owner.Directory & "/";
                  Name : constant String := Name_Of (Id);
                  Entry_Item : Item;
               begin
                  Home := Source;
                  Starts_Of_Current := Starts'Unchecked_Access;
                  Current_Name := +Name;
                  Entry_Item.Name := +Name;
                  Entry_Item.Kind := +Kind_Of (Res.Sort_Of (Meanings.all, Id));
                  Entry_Item.File :=
                    +(if Starts_With (File, Prefix)
                      then File (File'First + Prefix'Length .. File'Last)
                      elsif -Owner.Directory = "."
                        and then Starts_With (File, "./")
                      then File (File'First + 2 .. File'Last)
                      else File);
                  Entry_Item.Line := Positive
                    (Landin.Source.Position_Of
                       (Snapshot.Element.all, Extent.First).Line);
                  Entry_Item.Declaration := +Written
                    (Text, Shown_Extent (Id, Text),
                     Res.Sort_Of (Meanings.all, Id));
                  Entry_Item.Doc := +Rendered
                    (Doc, Resolve'Access, Report_Broken'Access,
                     On_Linked => Note_Linked'Access);
                  Entry_Item.Summary := +Rendered
                    (Landin.Stages.Naming.First_Paragraph (Doc),
                     No_Reference'Access, Ignore'Access,
                     References => False);
                  Current.Items.Append (Entry_Item);
                  Starts_Of_Current := null;
               end;
            end loop;
         end Collect;

         --  Every page, once every module was checked.
         procedure Make_Pages;
         procedure Make_Pages is
            Project_Name : constant String := -Root.Name;
            Index_Text : US.Unbounded_String;

            function Trail (Path : String) return String;
            function Trail (Path : String) return String is
              ("<a href=""" & Up (Path) & "index.html"">"
               & Escaped (Project_Name) & "</a>"
               & (if Path = "" then ""
                  else " / " & Escaped (Path)));

            function Item_List (From : String; Items : Item_Vectors.Vector)
              return String;
            function Item_List (From : String; Items : Item_Vectors.Vector)
              return String
            is
               Text : US.Unbounded_String;
            begin
               if Items.Is_Empty then
                  return "<p>This module declares nothing public.</p>" & LF;
               end if;
               US.Append (Text, "<ul class=""index"">" & LF);
               for Each of Items loop
                  US.Append (Text, "<li><a href="""
                    & Link (From, From, "item-" & (-Each.Name))
                    & """><code>" & Escaped (-Each.Name) & "</code></a>"
                    & (if US.Length (Each.Summary) > 0
                       then " &#8212; " & Strip_Paragraph (-Each.Summary)
                       else "")
                    & "</li>" & LF);
               end loop;
               US.Append (Text, "</ul>" & LF);
               for Each of Items loop
                  US.Append (Text, "<section id=""item-" & (-Each.Name)
                    & """>" & LF
                    & "<h2><code>" & Escaped (-Each.Name) & "</code>"
                    & "<span class=""kind"">" & (-Each.Kind) & "</span></h2>"
                    & LF
                    & "<pre><code>" & Escaped (-Each.Declaration)
                    & "</code></pre>" & LF
                    & (-Each.Doc)
                    & "<p class=""where"">" & Escaped (-Each.File) & ":"
                    & Ada.Strings.Fixed.Trim
                        (Each.Line'Image, Ada.Strings.Left)
                    & "</p>" & LF
                    & "</section>" & LF);
               end loop;
               return -Text;
            end Item_List;
         begin
            US.Append (Index_Text, "<h1>" & Escaped (Project_Name) & "</h1>"
              & LF & "<p class=""facts"">The documentation of "
              & Escaped (Project_Name) & " and the packages it needs.</p>"
              & LF & "<ul class=""index"">" & LF);
            for Index in 1 .. Natural (Project.Packages.Length) loop
               declare
                  Each : constant M.Manifest := Project.Packages (Index);
                  Name : constant String := -Each.Name;
                  Text : US.Unbounded_String;
                  Root_Items : Item_Vectors.Vector;
                  Needed : Landin.Platform.Path_List;
               begin
                  US.Append (Index_Text, "<li><a href="""
                    & Link ("", Name, "") & """><code>" & Escaped (Name)
                    & "</code></a> <span class=""kind"">"
                    & (if Each.Is_Library then "library" else "program")
                    & (if Index = 1 then ", this project"
                       elsif US.Length (Each.Fetched_From) > 0
                       then ", fetched from " & Escaped (-Each.Fetched_From)
                       else "")
                    & "</span></li>" & LF);
                  US.Append (Text, "<h1><code>" & Escaped (Name)
                    & "</code></h1>" & LF
                    & "<p class=""facts"">A "
                    & (if Each.Is_Library then "library" else "program")
                    & " package"
                    & (if US.Length (Each.Licence) > 0
                       then ", licence " & Escaped (-Each.Licence) else "")
                    & (if US.Length (Each.Fetched_From) > 0
                       then ", fetched from " & Escaped (-Each.Fetched_From)
                       else "")
                    & ".</p>" & LF);
                  for Pair of Project.Needs loop
                     if Starts_With (Pair, Name & " ") then
                        declare
                           Other : constant String :=
                             Pair (Pair'First + Name'Length + 1 .. Pair'Last);
                        begin
                           if not Needed.Contains (Other) then
                              Needed.Append (Other);
                           end if;
                        end;
                     end if;
                  end loop;
                  if not Needed.Is_Empty then
                     US.Append (Text, "<p>Needs ");
                     for Position in 1 .. Natural (Needed.Length) loop
                        US.Append (Text,
                          (if Position = 1 then ""
                           elsif Position = Natural (Needed.Length)
                           then " and " else ", ")
                          & "<a href=""" & Link (Name, Needed (Position), "")
                          & """><code>" & Escaped (Needed (Position))
                          & "</code></a>");
                     end loop;
                     US.Append (Text, ".</p>" & LF);
                  end if;
                  US.Append (Text, "<h2>Modules</h2>" & LF);
                  if Package_Modules (Index).Is_Empty then
                     US.Append (Text, "<p>This package has no module.</p>"
                       & LF);
                  else
                     US.Append (Text, "<ul class=""index"">" & LF);
                  end if;
                  for Page_Of of Modules loop
                     if Page_Of.Owner = Index then
                        if -Page_Of.Path = Name then
                           Root_Items := Page_Of.Items;
                           US.Append (Text, "<li><a href=""#declarations"">"
                             & "<code>" & Escaped (Name)
                             & "</code></a>, below</li>" & LF);
                        else
                           US.Append (Text, "<li><a href="""
                             & Link (Name, -Page_Of.Path, "") & """><code>"
                             & Escaped (-Page_Of.Path) & "</code></a></li>"
                             & LF);
                           Pages.Append
                             (Page'(Path => Page_Of.Path,
                               Text => +Whole_Page
                                 (-Page_Of.Path, -Page_Of.Path,
                                  Trail (-Page_Of.Path),
                                  "<h1><code>" & Escaped (-Page_Of.Path)
                                  & "</code></h1>" & LF
                                  & "<p class=""facts"">A module of <a href="""
                                  & Link (-Page_Of.Path, Name, "")
                                  & """><code>" & Escaped (Name)
                                  & "</code></a>.</p>" & LF
                                  & Item_List
                                      (-Page_Of.Path, Page_Of.Items))));
                        end if;
                     end if;
                  end loop;
                  if not Package_Modules (Index).Is_Empty then
                     US.Append (Text, "</ul>" & LF);
                  end if;
                  for Page_Of of Modules loop
                     if Page_Of.Owner = Index and then -Page_Of.Path = Name
                     then
                        US.Append (Text, "<h2 id=""declarations"">"
                          & "Declarations</h2>" & LF
                          & Item_List (Name, Root_Items));
                     end if;
                  end loop;
                  Pages.Append
                    (Page'(Path => +Name,
                      Text => +Whole_Page (Name, Name, Trail (Name), -Text)));
               end;
            end loop;
            US.Append (Index_Text, "</ul>" & LF);
            Pages.Append
              (Page'(Path => +"",
                Text => +Whole_Page (Project_Name, "", Trail (""),
                                     -Index_Text)));
         end Make_Pages;

      begin
         if not Profile_Found then
            Refuse ("no profile " & Profile & " in "
              & (-Root.Path) & ", which declares "
              & M.Profile_Names (Project), DC.Unknown_Option);
            Misused := True;
            goto Report;
         end if;
         for Each of Project.Packages loop
            Landin.Commands.Building.Package_Inputs
              (Host, -Each.Directory, Inputs, Complete, Problem);
            if not Complete then
               Refuse_At_Root (-Problem);
               goto Report;
            end if;
         end loop;
         Inputs.Append (M.Joined (Directory, Landin.Package_Locks.Lock_Name));
         for Text of Forwarded loop
            if Starts_With (Text, "--root=") then
               Roots.Append (Text);
            end if;
         end loop;
         for Text of M.Roots (Project) loop
            Roots.Append (Text);
         end loop;

         --  Every package's modules first, so a reference may link to a
         --  module checked after the one that names it.
         for Index in 1 .. Natural (Project.Packages.Length) loop
            declare
               Each : constant M.Manifest := Project.Packages (Index);
            begin
               Landin.Commands.Building.Find_Modules
                 (Host, -Each.Directory, False, Package_Modules (Index),
                  Complete, Problem);
               if not Complete then
                  Refuse_At_Root (-Problem);
                  goto Report;
               end if;
               for Module of Package_Modules (Index) loop
                  Documented.Append
                    ((if Module = "." then -Each.Name
                      else -Each.Name & "/" & Module));
               end loop;
            end;
         end loop;

         for Index in 1 .. Natural (Project.Packages.Length) loop
            declare
               Each : constant M.Manifest := Project.Packages (Index);
               Rules : Landin.Driver.Package_Rules := M.Rules (Project);
            begin
               --  D6371: the module checked is the package's own.
               Rules.Entry_Package := Each.Name;
               for Module of Package_Modules (Index) loop
                  declare
                     Request : Landin.Platform.Path_List := Roots;
                  begin
                     for Text of Options loop
                        declare
                           Equal : constant Natural :=
                             Ada.Strings.Fixed.Index (Text, "=");
                           Stem : constant String :=
                             (if Equal = 0 then Text
                              else Text (Text'First .. Equal - 1));
                        begin
                           --  D6401: what a check accepts; a needed
                           --  package keeps its own build options.
                           if C.Known_Option (Stem)
                             and then C.Accepts
                               (C.Check, C.Named_Option (Stem))
                             and then (Index = 1
                                       or else Stem /= "--option")
                           then
                              Request.Append (Text);
                           end if;
                        end;
                     end loop;
                     Request.Append (Under (-Each.Directory, Module));
                     Current :=
                       (Owner => Index,
                        Path => +(if Module = "." then -Each.Name
                                  else -Each.Name & "/" & Module),
                        Items => Item_Vectors.Empty_Vector);
                     Take (Landin.Driver.Execute
                       (Request, Host, Tools, Meter, Built_For,
                        Warnings => Policy,
                        Protected_Inputs => Inputs,
                        Protected_Identities => Protected_Identities,
                        Packages => Rules,
                        Visit => Collect'Access));
                     Modules.Append (Current);
                  end;
               end loop;
            end;
         end loop;

         --  D6403: every link to a section finds it on the page it names,
         --  as the module's own package's check gave the page.
         declare
            Added : Source_Maps.Map;
         begin
            for Each of Section_Links loop
               if not (for some Collected of Modules =>
                         Collected.Path = Each.Page
                         and then (for some Shown of Collected.Items =>
                                     Shown.Name = Each.Section))
               then
                  declare
                     File : constant String := -Each.File;
                     Id : Landin.Source.Source_Id;
                     Report : Landin.Diagnostics.Diagnostic;
                  begin
                     if not Added.Contains (File) then
                        Id := Sources.Add (File, Link_Texts (File));
                        Added.Insert (File, Id);
                     else
                        Id := Added (File);
                     end if;
                     Report := Landin.Diagnostics.Make
                       (Code => DC.Code (DC.Doc_Reference_Broken),
                        Level => Landin.Diagnostics.Error,
                        Source => Id,
                        Where => (Each.First, Each.Last),
                        Message => "the doc reference [`" & (-Each.Name)
                          & "`] in " & (-Each.Holder) & "'s doc comment"
                          & " names " & (-Each.Section) & " in "
                          & (-Each.Page) & ", which " & (-Each.Page)
                          & "'s page does not show: that page shows the"
                          & " module its own package's check reads, with"
                          & " that package's options and roots, and it"
                          & " declares no public " & (-Each.Section)
                          & "; refer to a declaration that page shows, or"
                          & " write `" & (-Each.Name)
                          & "` without the brackets");
                     Landin.Diagnostics.Add_Note
                       (Report, "a doc reference [`NAME`] names what NAME"
                        & " names in the declaration's file; `NAME`"
                        & " without the brackets is shown as code and not"
                        & " checked");
                     Found.Append (Report);
                     Any_Failed := True;
                  end;
               end if;
            end loop;
         end;
         if Any_Failed then
            goto Report;
         end if;

         Make_Pages;

         --  D6401: the pages are made in a directory of their own and
         --  given the documentation's name only once all are written.
         declare
            Landin_Directory : constant String := Under (Directory, ".landin");
            Target : constant String := Under (Directory, Doc_Directory);
            Next : constant String := Target & "-next";
            Old : constant String := Target & "-old";
            Made : Landin.Platform.Write_Status;
            Removed : Landin.Platform.Remove_Status;
            Moved : Landin.Platform.Move_Status;
            Reason : US.Unbounded_String;
            Count : Natural := 0;

            procedure Cannot (What : String);
            procedure Cannot (What : String) is
            begin
               Refuse ("cannot write the documentation: " & What,
                       DC.Unwritable_Output);
               Any_Failed := True;
            end Cannot;

            --  A consumed response input under the directory Tree, or ""
            --  for none: refine doc removes and replaces its own trees
            --  whole, and never a file the command line was read from.
            --  Unlisted names a directory under Tree that could not be
            --  listed, so that no answer is proven and the caller refuses.
            procedure Input_Under
              (Tree : String; Input : out US.Unbounded_String;
               Unlisted : out US.Unbounded_String);
            procedure Input_Under
              (Tree : String; Input : out US.Unbounded_String;
               Unlisted : out US.Unbounded_String)
            is
               --  Walks Directory once, each directory in it once, for a
               --  file that is a consumed response file by its identity,
               --  however the command line named it: through a link, or
               --  relative to another directory.  Stops at the first one
               --  found or the first directory that cannot be listed.
               procedure Walk (Directory : String);
               procedure Walk (Directory : String) is
                  Entries : Landin.Platform.Path_List;
                  Listed : Landin.Platform.List_Status;
               begin
                  Host.List_Every_Entry (Directory, Entries, Listed);
                  if Listed /= Landin.Platform.List_Ok then
                     Unlisted := +Directory;
                     return;
                  end if;
                  for Name of Entries loop
                     declare
                        Path : constant String :=
                          Landin.Paths.Joined_Path (Directory, Name);
                        Link : Landin.Platform.Link_Status;
                        Target : US.Unbounded_String;
                     begin
                        --  An entry whose kind cannot be told, as in a
                        --  directory that may be listed but not searched,
                        --  fails closed as an unlisted directory does.
                        Host.Inspect_Link (Path, Link, Target);
                        if Link = Landin.Platform.Uninspectable then
                           Unlisted := +Path;
                        elsif Link = Landin.Platform.A_Link then
                           null;
                        elsif Host.Is_Directory (Path) then
                           Walk (Path);
                        elsif not Protected_Identities.Is_Empty then
                           declare
                              Identity : constant
                                Landin.Platform.File_Identity :=
                                  Host.Identity_Of (Path);
                           begin
                              if Identity.Valid
                                and then (for some Consumed of
                                            Protected_Identities =>
                                            Consumed.Valid
                                            and then Consumed = Identity)
                              then
                                 Input := +Path;
                              end if;
                           end;
                        end if;
                     end;
                     exit when US.Length (Input) > 0
                       or else US.Length (Unlisted) > 0;
                  end loop;
               end Walk;
            begin
               Input := US.Null_Unbounded_String;
               Unlisted := US.Null_Unbounded_String;
               if not Host.Exists (Tree) then
                  return;
               end if;
               --  D6401: every directory is listed even with no response
               --  file to look for, since one that cannot be listed
               --  cannot be removed either, and that is found out before
               --  anything is moved.
               if not Host.Is_Link (Tree) then
                  Walk (Tree);
                  if US.Length (Input) > 0 or else US.Length (Unlisted) > 0
                  then
                     return;
                  end if;
               end if;
               for Named of Protected_Inputs loop
                  declare
                     Last : Natural := Named'Last;
                  begin
                     loop
                        Last := Ada.Strings.Fixed.Index
                          (Named (Named'First .. Last), "/",
                           Ada.Strings.Backward);
                        exit when Last <= Named'First;
                        Last := Last - 1;
                        if Host.Paths_Overlap
                          (Named (Named'First .. Last), Tree)
                        then
                           Input := +Named;
                           return;
                        end if;
                     end loop;
                  end;
               end loop;
            end Input_Under;

            --  The host's reason a removal failed, or words that say it
            --  gave none.
            function Removal_Reason return String
              is (if Host.Removal_Failure_Reason = ""
                  then "the host gave no reason"
                  else Host.Removal_Failure_Reason);

            --  Under the hold: the pages written into Next and given
            --  Target's name.
            procedure Publish;
            procedure Publish is
               Had_Earlier : Boolean;
               Back : Landin.Platform.Move_Status;
               Back_Reason : US.Unbounded_String;
            begin
               for Path of Landin.Platform.Path_List'[Target, Next, Old] loop
                  if Host.Is_Link (Path)
                    or else (Host.Exists (Path) and then not Host.Is_Directory
                                                         (Path))
                  then
                     Cannot (Path & " is a link or a file, and refine doc"
                       & " writes only a directory of its own there; move it"
                       & " away");
                     return;
                  end if;
               end loop;
               for Path of Landin.Platform.Path_List'[Target, Next, Old] loop
                  declare
                     Input, Unlisted : US.Unbounded_String;
                  begin
                     Input_Under (Path, Input, Unlisted);
                     if US.Length (Input) > 0 then
                        Cannot (Path & " holds " & (-Input)
                          & ", a response file this command was read from,"
                          & " and refine doc replaces that directory whole;"
                          & " keep the response file outside .landin");
                        return;
                     elsif US.Length (Unlisted) > 0 then
                        Cannot ("cannot list or inspect " & (-Unlisted)
                          & ", and"
                          & " refine doc replaces " & Path & " whole, which"
                          & " it could neither remove nor search for a"
                          & " response file this command was read from;"
                          & " make " & (-Unlisted) & " readable or remove"
                          & " it");
                        return;
                     end if;
                  end;
               end loop;
               --  D6401: the earlier pages an interrupted swap left aside
               --  are put back before anything is removed.
               if Host.Exists (Old) and then not Host.Exists (Target) then
                  Host.Rename (Old, Target, Moved, Reason);
                  if Moved /= Landin.Platform.Moved then
                     Cannot ("the earlier pages are in " & Old & ", where an"
                       & " interrupted refine doc left them, and cannot be"
                       & " put back at " & Target & ": " & (-Reason)
                       & "; rename " & Old & " to " & Target);
                     return;
                  end if;
               end if;
               --  What an interrupted run left is refine doc's own.
               for Path of Landin.Platform.Path_List'[Next, Old] loop
                  Host.Remove_Tree (Path, Removed);
                  if Removed = Landin.Platform.Not_Removable then
                     Cannot ("cannot remove " & Path & ", which an earlier"
                       & " refine doc left: " & Removal_Reason);
                     return;
                  end if;
               end loop;
               Host.Make_New_Directory (Next, Made);
               if Made /= Landin.Platform.Write_Ok then
                  Cannot ("cannot make " & Next);
                  return;
               end if;
               Host.Write_File (Landin.Paths.Joined_Path (Next, "style.css"),
                                Style, Made);
               if Made /= Landin.Platform.Write_Ok then
                  Cannot ("cannot write " & Next & "/style.css");
                  return;
               end if;
               for Each of Pages loop
                  declare
                     Path : constant String := -Each.Path;
                     Into : US.Unbounded_String := +Next;
                     Start : Positive := Path'First;
                  begin
                     --  Each directory of the page's path, in turn.
                     while Start <= Path'Last loop
                        declare
                           Slash : constant Natural :=
                             Ada.Strings.Fixed.Index
                               (Path (Start .. Path'Last), "/");
                           Stop : constant Natural :=
                             (if Slash = 0 then Path'Last else Slash - 1);
                        begin
                           Into := +Landin.Paths.Joined_Path
                             (-Into, Path (Start .. Stop));
                           Host.Make_Directory (-Into, Made);
                           if Made /= Landin.Platform.Write_Ok then
                              Cannot ("cannot make " & (-Into));
                              return;
                           end if;
                           Start := Stop + 2;
                        end;
                     end loop;
                     Host.Write_File
                       (Landin.Paths.Joined_Path (-Into, "index.html"),
                        -Each.Text, Made);
                     if Made /= Landin.Platform.Write_Ok then
                        Cannot ("cannot write " & (-Into) & "/index.html");
                        return;
                     end if;
                     Count := Count + 1;
                  end;
               end loop;
               Had_Earlier := Host.Exists (Target);
               if Had_Earlier then
                  Host.Rename (Target, Old, Moved, Reason);
                  if Moved /= Landin.Platform.Moved then
                     Cannot ("cannot move the earlier " & Target & " aside: "
                       & (-Reason));
                     return;
                  end if;
               end if;
               Host.Rename (Next, Target, Moved, Reason);
               if Moved /= Landin.Platform.Moved then
                  if not Had_Earlier then
                     Cannot ("cannot rename " & Next & " to " & Target
                       & ": " & (-Reason));
                     return;
                  end if;
                  --  The earlier pages back where they were.
                  Host.Rename (Old, Target, Back, Back_Reason);
                  if Back = Landin.Platform.Moved then
                     Cannot ("cannot rename " & Next & " to " & Target
                       & ": " & (-Reason) & "; the earlier pages are back"
                       & " at " & Target);
                  else
                     Cannot ("cannot rename " & Next & " to " & Target
                       & ": " & (-Reason) & "; nor put the earlier pages"
                       & " back: " & (-Back_Reason) & "; they are kept in "
                       & Old & ", and the next refine doc puts them back"
                       & " first");
                  end if;
                  return;
               end if;
               Host.Remove_Tree (Old, Removed);
               if Removed = Landin.Platform.Not_Removable then
                  Cannot ("the pages are written, but the earlier ones in "
                    & Old & " cannot be removed: "
                    & Removal_Reason);
                  return;
               end if;
               US.Append (Result.Output, "documented "
                 & Ada.Strings.Fixed.Trim
                     (Natural'Image (Natural (Project.Packages.Length)),
                      Ada.Strings.Left)
                 & (if Natural (Project.Packages.Length) = 1 then " package"
                    else " packages")
                 & " and"
                 & Natural'Image (Natural (Modules.Length))
                 & (if Natural (Modules.Length) = 1 then " module"
                    else " modules")
                 & " in" & Natural'Image (Count) & " pages: "
                 & Landin.Paths.Joined_Path (Target, "index.html") & LF);
            end Publish;

            Hold : Integer := -1;
         begin
            --  D6401: nothing is removed or written through a link.
            if Host.Is_Link (Landin_Directory) then
               Cannot (Landin_Directory & " is a link, and refine doc"
                 & " removes and renames only in a directory of the"
                 & " project's own; make it a directory");
               goto Report;
            end if;
            Host.Make_Directory (Landin_Directory, Made);
            if Made /= Landin.Platform.Write_Ok then
               Cannot ("cannot make " & Landin_Directory & ": a file is"
                 & " there, or the directory cannot be written");
               goto Report;
            end if;
            --  D6397: one at a time, a fetch, an add or a doc, holds
            --  the project's .landin/ while it writes there.
            Host.Lock_Output
              (Landin.Paths.Joined_Path
                 (Landin_Directory,
                  Landin.Commands.Fetching.Hold_Name), Hold);
            if Hold < 0 then
               Cannot ("cannot hold " & Landin_Directory
                 & " against a refine fetch, add or doc");
               goto Report;
            end if;
            Publish;
            Host.Unlock_Output (Hold);
         end;
      end;

      <<Report>>
      if Landin.Diagnostics.Count (Found) > 0 then
         US.Append (Result.Report,
           Landin.Diagnostics.Text.Render (Found, Sources));
         for Index in 1 .. Landin.Diagnostics.Count (Found) loop
            declare
               use type Landin.Source.Source_Id;
               Item : constant Landin.Diagnostics.Diagnostic :=
                 Landin.Diagnostics.Get (Found, Index);
               Label : constant Landin.Diagnostics.Label :=
                 Landin.Diagnostics.Primary (Item);
               Id : constant Landin.Source.Source_Id :=
                 Landin.Diagnostics.Source_Of (Label);
               Position : Landin.Source.Position;
            begin
               if Id /= Landin.Source.No_Source and then Sources.Contains (Id)
               then
                  if Landin.Source.Is_Valid
                    (Sources.Get (Id), Landin.Diagnostics.Span_Of (Label))
                  then
                     Position := Landin.Source.Position_Of
                       (Sources.Get (Id),
                        Landin.Diagnostics.Span_Of (Label).First);
                  end if;
                  Keep (Item, Landin.Source.Name (Sources.Get (Id)),
                        Position);
               else
                  Keep (Item, "", Position);
               end if;
            end;
         end loop;
      end if;
      Result.Status :=
        (if Misused then Landin.Driver.Status_Misuse
         elsif Any_Failed then Landin.Driver.Status_Reported
         else Landin.Driver.Status_Success);
      return Result;
   end Execute;

end Landin.Commands.Documenting;
