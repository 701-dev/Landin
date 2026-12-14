with Ada.Characters.Handling;
with Ada.Containers.Indefinite_Hashed_Sets;
with Ada.Strings.Fixed;
with Ada.Strings.Hash;

with GNAT.SHA256;

with Landin.Package_Versions;

package body Landin.Package_Locks is

   package DC renames Landin.Diagnostics.Catalogue;
   package M renames Landin.Manifests;
   package PV renames Landin.Package_Versions;

   use type Landin.Manifests.Load_Status;
   use type Landin.Platform.List_Status;
   use type Landin.Platform.Read_Status;
   use type US.Unbounded_String;

   LF : constant Character := ASCII.LF;

   function Starts_With (Text, Prefix : String) return Boolean
     is (Text'Length >= Prefix'Length
         and then Text (Text'First .. Text'First + Prefix'Length - 1)
           = Prefix);

   function Digest (Text : String) return String
     is (GNAT.SHA256.Digest (Text));

   function Is_Sum (Text : String) return Boolean
     is (Text'Length = 71 and then Starts_With (Text, "sha256:")
         and then (for all Letter of Text (Text'First + 7 .. Text'Last) =>
                     Letter in '0' .. '9' | 'a' .. 'f'));

   ------------------------------------------------------------------
   --  The lock's form
   ------------------------------------------------------------------

   procedure Parse
     (Text    : String;
      Path    : String;
      Sources : in out Landin.Source.Sets.Source_Set;
      Found   : in out Landin.Diagnostics.Diagnostic_List;
      Entries : out Entry_Vectors.Vector;
      Valid   : out Boolean)
   is
      Id : constant Landin.Source.Source_Id := Sources.Add (Path, Text);
      type Word is record
         First, Last : Positive;
      end record;
      Words : array (1 .. 6) of Word;
      Count : Natural;
      Seen_Header : Boolean := False;
      Position : Natural := Text'First;

      function Offset (Index : Natural) return Landin.Source.Byte_Offset
        is (Landin.Source.Byte_Offset (Index - Text'First));

      function Spelled (Which : Positive) return String
        is (Text (Words (Which).First .. Words (Which).Last));

      procedure Refuse_Span
        (First, Last : Landin.Source.Byte_Offset; Message : String);
      procedure Refuse_Span
        (First, Last : Landin.Source.Byte_Offset; Message : String) is
      begin
         Landin.Diagnostics.Append
           (Found,
            Landin.Diagnostics.Make
              (Code    => DC.Code (DC.Lock_Invalid),
               Level   => Landin.Diagnostics.Error,
               Source  => Id,
               Where   => (First => First, Last => Last),
               Message => Message));
         Valid := False;
      end Refuse_Span;

      procedure Refuse (Which : Positive; Message : String);
      procedure Refuse (Which : Positive; Message : String) is
      begin
         Refuse_Span (Offset (Words (Which).First),
                      Offset (Words (Which).Last + 1), Message);
      end Refuse;

      Line_First, Line_Last : Natural;
   begin
      Valid := True;
      Entries := Entry_Vectors.Empty_Vector;
      if Text'Length > Most_Lock_Bytes then
         Refuse_Span (0, 0, "a landin.lock is at most"
           & Natural'Image (Most_Lock_Bytes) & " bytes");
         return;
      end if;
      while Position <= Text'Last loop
         Line_First := Position;
         Line_Last := Position - 1;
         while Line_Last < Text'Last and then Text (Line_Last + 1) /= LF loop
            Line_Last := Line_Last + 1;
         end loop;
         Position := Line_Last + 2;
         if Line_Last >= Line_First and then Text (Line_Last) = ASCII.CR then
            Line_Last := Line_Last - 1;
         end if;
         Count := 0;
         declare
            Index : Natural := Line_First;
         begin
            while Index <= Line_Last loop
               if Text (Index) in ' ' | ASCII.HT then
                  Index := Index + 1;
               else
                  declare
                     First : constant Positive := Index;
                  begin
                     while Index <= Line_Last
                       and then Text (Index) not in ' ' | ASCII.HT
                     loop
                        if Text (Index) not in ' ' .. '~' then
                           Refuse_Span (Offset (Index), Offset (Index + 1),
                             "a landin.lock is ASCII text with no control"
                             & " character; refine fetch writes it whole");
                           goto Next_Line;
                        end if;
                        Index := Index + 1;
                     end loop;
                     exit when Starts_With (Text (First .. Index - 1), "--");
                     if Count = Words'Last then
                        Refuse (Count, "a landin.lock line has at most five"
                          & " words");
                        goto Next_Line;
                     end if;
                     Count := Count + 1;
                     Words (Count) := (First, Index - 1);
                  end;
               end if;
            end loop;
         end;
         if Count = 0 then
            goto Next_Line;
         end if;
         if not Seen_Header then
            Seen_Header := True;
            if Spelled (1) /= "lock" then
               Refuse (1, "a landin.lock begins with its form's version:"
                 & " lock 1");
            elsif Count /= 2 or else Spelled (2) /= "1" then
               Refuse ((if Count >= 2 then 2 else 1), "this refine reads"
                 & " the lock of form 1, lock 1; a lock of another form is"
                 & " another refine's, and refine fetch writes this one's");
            end if;
            goto Next_Line;
         end if;
         if Spelled (1) /= "fetched" then
            Refuse (1, Spelled (1) & " is not a word of a landin.lock,"
              & " whose lines after lock 1 are fetched LOCATION VERSION"
              & " COMMIT SHA256");
         elsif Count /= 5 then
            Refuse ((if Count > 5 then 6 else Count), "fetched takes a"
              & " remote package, its version, its commit and its tree's"
              & " SHA-256: fetched HOST/OWNER/NAME v1.2.3 COMMIT"
              & " sha256:HEX");
         elsif not PV.Is_Location (Spelled (2)) then
            Refuse (2, Spelled (2) & " is no remote package: "
              & PV.Location_Problem (Spelled (2)));
         elsif not PV.Is_Version (Spelled (3)) then
            Refuse (3, Spelled (3) & " is no version: "
              & PV.Version_Problem (Spelled (3)));
         elsif not PV.Is_Commit (Spelled (4)) then
            Refuse (4, Spelled (4) & " is no commit: 40 or 64 lower-case"
              & " hexadecimal digits");
         elsif PV.Is_Commit (Spelled (3)) and then Spelled (3) /= Spelled (4)
         then
            Refuse (4, "a package needed at a commit is locked at that"
              & " commit, " & Spelled (3));
         elsif not Is_Sum (Spelled (5)) then
            Refuse (5, Spelled (5) & " is no tree sum: sha256: and 64"
              & " lower-case hexadecimal digits");
         elsif Index_Of (Entries, Spelled (2)) /= 0 then
            Refuse (2, Spelled (2) & " is locked twice; a program holds"
              & " one version of each package [1470]");
         elsif Natural (Entries.Length) >= M.Most_Packages then
            Refuse (1, "a landin.lock holds at most"
              & Natural'Image (M.Most_Packages) & " packages");
         else
            Entries.Append
              (Lock_Entry'
                 (Location => US.To_Unbounded_String (Spelled (2)),
                  Version => US.To_Unbounded_String (Spelled (3)),
                  Commit => US.To_Unbounded_String (Spelled (4)),
                  Sum => US.To_Unbounded_String (Spelled (5)),
                  Span => (First => Offset (Words (2).First),
                           Last => Offset (Words (2).Last + 1))));
         end if;
         <<Next_Line>>
      end loop;
      if not Seen_Header then
         Refuse_Span (0, 0, "the landin.lock is empty; refine fetch writes"
           & " it, beginning lock 1");
      end if;
   end Parse;

   function Index_Of
     (Entries : Entry_Vectors.Vector; Location : String) return Natural is
   begin
      for Index in 1 .. Natural (Entries.Length) loop
         if Entries (Index).Location = Location then
            return Index;
         end if;
      end loop;
      return 0;
   end Index_Of;

   function Render (Entries : Entry_Vectors.Vector) return String is
      Order : Landin.Platform.Path_List;
      Text : US.Unbounded_String := US.To_Unbounded_String
        ("-- Written by refine fetch from the landin.package files: what each"
         & LF & "-- remote package was locked at, and its tree's SHA-256."
         & LF & "-- Edit the landin.package files and run refine fetch, not"
         & " this." & LF & "lock 1" & LF);
      package Sorting is new Landin.Platform.Path_Vectors.Generic_Sorting;
   begin
      for Each of Entries loop
         Order.Append (US.To_String (Each.Location));
      end loop;
      Sorting.Sort (Order);
      for Location of Order loop
         declare
            Each : constant Lock_Entry :=
              Entries (Index_Of (Entries, Location));
         begin
            US.Append (Text, "fetched " & Location & " "
              & US.To_String (Each.Version) & " "
              & US.To_String (Each.Commit) & " "
              & US.To_String (Each.Sum) & LF);
         end;
      end loop;
      return US.To_String (Text);
   end Render;

   ------------------------------------------------------------------
   --  Trees
   ------------------------------------------------------------------

   function Path_Problem (Path : String) return String is
      First : Positive := Path'First;
   begin
      if Path'Length = 0 or else Path'Length > Most_Path then
         return "a path in a fetched package is 1 to"
           & Natural'Image (Most_Path) & " bytes";
      end if;
      for Position in Path'First .. Path'Last + 1 loop
         if Position > Path'Last or else Path (Position) = '/' then
            declare
               Name : constant String := Path (First .. Position - 1);
            begin
               if Name'Length = 0 then
                  return "a path in a fetched package has no empty name";
               elsif Name in "." | ".." then
                  return "a path in a fetched package has no . or .. name";
               elsif Name'Length > 255 then
                  return "a name in a fetched package is at most 255 bytes";
               elsif Name (Name'Last) in ' ' | '.' then
                  return "a name in a fetched package ends with neither a"
                    & " space nor a ., which Windows takes away";
               elsif Ada.Characters.Handling.To_Lower (Name) = ".git" then
                  return "a fetched package holds no .git";
               elsif PV.Is_Windows_Device (Name) then
                  return "a name in a fetched package is no Windows"
                    & " device's, as " & Name & " is";
               end if;
            end;
            First := Position + 1;
         elsif Path (Position) not in ' ' .. '~'
           or else Path (Position) in '\' | ':' | '*' | '?' | '"' | '<'
             | '>' | '|'
         then
            return "a name in a fetched package is printable ASCII without"
              & " \ : * ? "" < > or |, which every host's files can hold";
         end if;
      end loop;
      return "";
   end Path_Problem;

   package Name_Sets is new Ada.Containers.Indefinite_Hashed_Sets
     (String, Ada.Strings.Hash, "=");

   procedure Tree_Sum
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Sum       : out US.Unbounded_String;
      Problem   : out US.Unbounded_String)
   is
      Lines : Landin.Platform.Path_List;
      Folded : Name_Sets.Set;
      Files : Natural := 0;
      Bytes : Long_Long_Integer := 0;

      procedure Stop (Why : String);
      procedure Stop (Why : String) is
      begin
         if Problem = US.Null_Unbounded_String then
            Problem := US.To_Unbounded_String (Why);
         end if;
      end Stop;

      procedure Visit (Below : String; Depth : Natural);
      procedure Visit (Below : String; Depth : Natural) is
         Path : constant String :=
           (if Below = "" then Directory else M.Joined (Directory, Below));
         Entries : Landin.Platform.Path_List;
         Status : Landin.Platform.List_Status;
      begin
         if Problem /= US.Null_Unbounded_String then
            return;
         elsif Depth > Most_Tree_Depth then
            Stop ("it is more than" & Natural'Image (Most_Tree_Depth)
              & " directories deep at " & Below);
            return;
         end if;
         --  Every entry, so that a link leading nowhere, a FIFO or a
         --  socket is refused rather than passed over.
         Host.List_Every_Entry (Path, Entries, Status);
         if Status /= Landin.Platform.List_Ok then
            Stop ((if Below = "" then "it" else Below) & " cannot be listed");
            return;
         end if;
         for Name of Entries loop
            declare
               Relative : constant String :=
                 (if Below = "" then Name else Below & "/" & Name);
               Full : constant String := M.Joined (Directory, Relative);
            begin
               exit when Problem /= US.Null_Unbounded_String;
               if Path_Problem (Relative) /= "" then
                  Stop (Relative & ": " & Path_Problem (Relative));
               elsif Host.Is_Link (Full) then
                  Stop (Relative & " is a link; a fetched package holds"
                    & " files and directories alone, so nothing in it"
                    & " reads outside it");
               elsif Folded.Contains
                 (Ada.Characters.Handling.To_Lower (Relative))
               then
                  Stop (Relative & " and another path differ only in case,"
                    & " which one file on some hosts");
               else
                  Folded.Insert (Ada.Characters.Handling.To_Lower (Relative));
                  if Host.Is_Directory (Full) then
                     Visit (Relative, Depth + 1);
                  elsif not Host.Is_Regular_File (Full) then
                     Stop (Relative & " is neither a file nor a directory;"
                       & " a fetched package holds files and directories"
                       & " alone");
                  else
                     declare
                        Content : US.Unbounded_String;
                        Read : Landin.Platform.Read_Status;
                        Context : GNAT.SHA256.Context :=
                          GNAT.SHA256.Initial_Context;
                        Chunk : constant := 65_536;
                        First : Positive := 1;
                     begin
                        Files := Files + 1;
                        if Files > Most_Tree_Files then
                           Stop ("it holds more than"
                             & Natural'Image (Most_Tree_Files) & " files");
                           return;
                        end if;
                        Host.Read_File (Full, Content, Read);
                        if Read /= Landin.Platform.Read_Ok then
                           Stop (Relative & " cannot be read");
                           return;
                        end if;
                        Bytes := Bytes
                          + Long_Long_Integer (US.Length (Content));
                        if Bytes > Most_Tree_Bytes then
                           Stop ("it holds more than"
                             & Natural'Image (Most_Tree_Bytes / 1024 / 1024)
                             & " MiB");
                           return;
                        end if;
                        while First <= US.Length (Content) loop
                           GNAT.SHA256.Update
                             (Context, US.Slice
                                (Content, First,
                                 Natural'Min (US.Length (Content),
                                              First + Chunk - 1)));
                           First := First + Chunk;
                        end loop;
                        Lines.Append (GNAT.SHA256.Digest (Context) & "  "
                          & Relative);
                     end;
                  end if;
               end if;
            end;
         end loop;
      end Visit;
   begin
      Sum := US.Null_Unbounded_String;
      Problem := US.Null_Unbounded_String;
      Visit ("", 0);
      if Problem /= US.Null_Unbounded_String then
         return;
      end if;
      declare
         Paths : Landin.Platform.Path_List;
         package Path_Sorting is
           new Landin.Platform.Path_Vectors.Generic_Sorting;
         Context : GNAT.SHA256.Context := GNAT.SHA256.Initial_Context;
      begin
         --  Each line's path after its 64 digits and two spaces, so the
         --  lines sort by path, as their bytes are ordered.
         for Line of Lines loop
            Paths.Append (Line (Line'First + 66 .. Line'Last) & ASCII.NUL
              & Line (Line'First .. Line'First + 63));
         end loop;
         Path_Sorting.Sort (Paths);
         for Item of Paths loop
            declare
               Nul : constant Natural := Ada.Strings.Fixed.Index
                 (Item, [1 => ASCII.NUL]);
            begin
               GNAT.SHA256.Update
                 (Context, Item (Nul + 1 .. Item'Last) & "  "
                    & Item (Item'First .. Nul - 1) & LF);
            end;
         end loop;
         Sum := US.To_Unbounded_String
           ("sha256:" & GNAT.SHA256.Digest (Context));
      end;
   end Tree_Sum;

   ------------------------------------------------------------------
   --  Where things are kept
   ------------------------------------------------------------------

   function Contains (Text, Part : String) return Boolean
     is (Ada.Strings.Fixed.Index (Text, Part) /= 0);

   function Cache_Directory
     (Host : Landin.Platform.Filesystem'Class; Built_For : String)
      return String
   is
      Named : constant String := Host.Environment_Value (Cache_Variable);
      Home : constant String := Host.Environment_Value ("HOME");
   begin
      if Named /= "" then
         return Named;
      elsif Contains (Built_For, "mingw")
        or else Contains (Built_For, "windows")
      then
         declare
            Local : constant String := Host.Environment_Value ("LOCALAPPDATA");
         begin
            return (if Local = "" then ""
                    else M.Joined (Local, "landin/cache"));
         end;
      elsif Contains (Built_For, "darwin")
        or else Contains (Built_For, "apple")
      then
         return (if Home = "" then ""
                 else M.Joined (Home, "Library/Caches/landin"));
      end if;
      declare
         XDG : constant String := Host.Environment_Value ("XDG_CACHE_HOME");
      begin
         --  The XDG directories are absolute, or not set at all.
         if XDG /= "" and then XDG (XDG'First) = '/' then
            return M.Joined (XDG, "landin");
         end if;
         return (if Home = "" then "" else M.Joined (Home, ".cache/landin"));
      end;
   end Cache_Directory;

   function Repository_Directory (Cache, Location : String) return String
     is (M.Joined (Cache, "git/" & Location & ".git"));

   function Tree_Directory (Cache, Location, Commit : String) return String
     is (M.Joined (Cache, "trees/" & Location & "/" & Commit));

   function Vendor_Directory (Project, Location : String) return String
     is (M.Joined (Project, Vendor_Name & "/" & Location));

   ------------------------------------------------------------------
   --  A project read from its lock
   ------------------------------------------------------------------

   function Is_Vendored
     (Host : Landin.Platform.Filesystem'Class; Project : String)
      return Boolean
   is
      Marker : constant String :=
        M.Joined (Project, Vendor_Name & "/" & Marker_Name);
   begin
      return Host.Exists (Marker) or else Host.Is_Link (Marker);
   end Is_Vendored;

   function Vendor_Problem
     (Host : Landin.Platform.Filesystem'Class;
      Project, Lock_Text : String) return String
   is
      Vendor : constant String := M.Joined (Project, Vendor_Name);
      Marker : constant String := M.Joined (Vendor, Marker_Name);
      Content : US.Unbounded_String;
      Read : Landin.Platform.Read_Status;
   begin
      if Host.Is_Link (Vendor) then
         return Vendor & " is a link; vendor/ is a directory of the"
           & " project's own, which refine fetch --vendor writes";
      elsif not Host.Is_Regular_File (Marker) then
         return Marker & " is not a file; refine fetch --vendor writes it";
      end if;
      Host.Read_File (Marker, Content, Read);
      if Read /= Landin.Platform.Read_Ok then
         return Marker & " cannot be read";
      elsif US.Length (Content) <= Marker_Heading'Length
        or else US.Slice (Content, 1, Marker_Heading'Length + 1)
          /= Marker_Heading & Character'Val (10)
      then
         return Marker & " does not open with the line refine fetch --vendor"
           & " writes, so it is not one refine wrote";
      elsif Lock_Text /= ""
        and then US.To_String (Content) /= Marker_Text (Lock_Text)
      then
         return Vendor & " was written for another " & Lock_Name & ": "
           & Marker & " holds the lock vendor/ was written from, and it is"
           & " not this one";
      end if;
      return "";
   end Vendor_Problem;

   procedure Open
     (Source    : in out Locked_Source;
      Directory : String;
      Built_For : String;
      Sources   : in out Landin.Source.Sets.Source_Set;
      Found     : in out Landin.Diagnostics.Diagnostic_List;
      Valid     : out Boolean)
   is
      Path : constant String := M.Joined (Directory, Lock_Name);
      Content : US.Unbounded_String;
      Read : Landin.Platform.Read_Status;
   begin
      Valid := True;
      Source.Project := US.To_Unbounded_String (Directory);
      Source.Cache := US.To_Unbounded_String
        (Cache_Directory (Source.Host.all, Built_For));
      Source.Vendored := Is_Vendored (Source.Host.all, Directory);
      Source.Has_Lock := False;
      if Source.Host.Exists (Path) and then not Source.Host.Is_Directory (Path)
      then
         Source.Host.Read_File (Path, Content, Read);
         if Read = Landin.Platform.Read_Ok then
            Parse (US.To_String (Content), Path, Sources, Found,
                   Source.Entries, Valid);
            Source.Lock_Source := Landin.Source.Source_Id (Sources.Count);
            Source.Has_Lock := Valid;
         end if;
      end if;
      if Source.Vendored then
         --  Only what vendor/ is: each tree is verified against the lock
         --  when it is reached, whatever lock the marker records.
         Source.Vendor_Fault := US.To_Unbounded_String
           (Vendor_Problem (Source.Host.all, Directory, ""));
      end if;
   end Open;

   overriding procedure Find
     (Source    : in out Locked_Source;
      Location  : String;
      Version   : String;
      Directory : out US.Unbounded_String;
      Problem   : out US.Unbounded_String;
      Code      : out Landin.Diagnostics.Catalogue.Code_Name)
   is
      Host : Landin.Platform.Filesystem'Class renames Source.Host.all;
      Project : constant String := US.To_String (Source.Project);
      Index : constant Natural := Index_Of (Source.Entries, Location);
      Remedy : constant String :=
        (if Source.Vendored then "refine fetch --vendor" else "refine fetch");
   begin
      Directory := US.Null_Unbounded_String;
      Problem := US.Null_Unbounded_String;
      Code := DC.Fetched_Unverified;
      if not Source.Has_Lock then
         Problem := US.To_Unbounded_String
           ("the project has no " & Lock_Name & " that says which tree"
            & " serves it; " & Remedy & " writes one, and fetches what it"
            & " names");
         return;
      elsif Source.Vendored and then Source.Vendor_Fault /= "" then
         Problem := US.To_Unbounded_String
           (US.To_String (Source.Vendor_Fault) & "; " & Remedy
            & " writes it again");
         return;
      elsif Index = 0 then
         Problem := US.To_Unbounded_String
           (M.Joined (Project, Lock_Name) & " holds no " & Location & "; "
            & Remedy & " adds it");
         return;
      end if;
      declare
         Locked : constant Lock_Entry := Source.Entries (Index);
         Held : constant String := US.To_String (Locked.Version);
         Tree : constant String :=
           (if Source.Vendored then Vendor_Directory (Project, Location)
            elsif Source.Cache = "" then ""
            else Tree_Directory
              (US.To_String (Source.Cache), Location,
               US.To_String (Locked.Commit)));
         Sum : US.Unbounded_String;
         Why : US.Unbounded_String;
      begin
         if not PV.Satisfies (Held, Version) then
            Problem := US.To_Unbounded_String
              (M.Joined (Project, Lock_Name) & " holds " & Location & " at "
               & Held & ", which " & (if PV.Compatible (Held, Version)
                 then "is lower than " else "cannot stand for ")
               & Version & "; " & Remedy & " chooses again");
            return;
         elsif Tree = "" then
            Problem := US.To_Unbounded_String
              ("this host names no cache directory: neither "
               & Cache_Variable & " nor the host's own is set; set "
               & Cache_Variable & ", or keep the trees in the project with"
               & " refine fetch --vendor");
            return;
         end if;
         if not Source.Verified.Contains (Location) then
            --  D6397: no part of vendor/ on the way is a link, so the tree
            --  read is the one in the project.
            if Source.Vendored then
               declare
                  Below : constant String := Vendor_Name & "/" & Location;
               begin
                  for Position in Below'Range loop
                     if Position = Below'Last
                       or else Below (Position + 1) = '/'
                     then
                        if Host.Is_Link
                          (M.Joined (Project, Below (Below'First .. Position)))
                        then
                           Problem := US.To_Unbounded_String
                             (M.Joined (Project,
                                Below (Below'First .. Position))
                              & " is a link; vendor/ holds the trees refine"
                              & " fetch --vendor wrote, and nothing it leads"
                              & " to elsewhere");
                           return;
                        end if;
                     end if;
                  end loop;
               end;
            end if;
            if not Host.Is_Directory (Tree) then
               Problem := US.To_Unbounded_String
                 ("its tree, locked at " & Held & ", is not in " & Tree & "; "
                  & Remedy & " puts it there");
               return;
            end if;
            Tree_Sum (Host, Tree, Sum, Why);
            if Why /= US.Null_Unbounded_String then
               Problem := US.To_Unbounded_String
                 ("the tree in " & Tree & " cannot be verified: "
                  & US.To_String (Why) & "; " & Remedy & " fetches it again");
               return;
            elsif Sum /= Locked.Sum then
               Problem := US.To_Unbounded_String
                 ("the tree in " & Tree & " is not the one "
                  & Lock_Name & " holds: its SHA-256 is "
                  & US.To_String (Sum) & ", and the lock's "
                  & US.To_String (Locked.Sum) & "; something changed it"
                  & " after it was fetched, and " & Remedy
                  & " fetches it again");
               return;
            end if;
            Source.Verified.Append (Location);
         end if;
         if not Source.Reached.Contains (Location) then
            Source.Reached.Append (Location);
         end if;
         Directory := US.To_Unbounded_String (Tree);
      end;
   end Find;

   procedure Load
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Built_For : String;
      Sources   : in out Landin.Source.Sets.Source_Set;
      Found     : in out Landin.Diagnostics.Diagnostic_List;
      Result    : out Landin.Manifests.Project;
      Status    : out Landin.Manifests.Load_Status;
      Problem   : out US.Unbounded_String)
   is
      Source : Locked_Source (Host'Unchecked_Access);
      Valid : Boolean;
   begin
      Source.Open (Directory, Built_For, Sources, Found, Valid);
      M.Load (Host, Directory, Source, Sources, Found, Result, Status,
              Problem);
      if not Valid and then Status = M.Read then
         Status := M.Refused;
      end if;
   end Load;

end Landin.Package_Locks;
