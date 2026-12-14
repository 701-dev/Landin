with Ada.Strings.Fixed;

with Landin.Commands.Catalogue;
with Landin.Diagnostics;
with Landin.Diagnostics.Catalogue;
with Landin.Diagnostics.Text;
with Landin.Manifests;
with Landin.Package_Locks;
with Landin.Package_Names;
with Landin.Paths;
with Landin.Source;
with Landin.Source.Sets;
with Landin.Targets;
with Landin.Targets.Selection;

package body Landin.Commands.Building is

   package US renames Ada.Strings.Unbounded;
   package DC renames Landin.Diagnostics.Catalogue;
   package C renames Landin.Commands.Catalogue;
   package M renames Landin.Manifests;

   use type Landin.Platform.List_Status;
   use type Landin.Platform.Write_Status;
   use type Landin.Targets.C_ABI_Kind;

   LF : constant Character := ASCII.LF;

   --  How deep and how wide a package's directories are searched for its
   --  modules.
   Most_Depth : constant := 32;
   Most_Directories : constant := 10_000;

   function Starts_With (Text, Prefix : String) return Boolean;
   function Starts_With (Text, Prefix : String) return Boolean
     is (Text'Length >= Prefix'Length
         and then Text (Text'First .. Text'First + Prefix'Length - 1)
           = Prefix);

   function After (Text, Prefix : String) return String;
   function After (Text, Prefix : String) return String
     is (Text (Text'First + Prefix'Length .. Text'Last));

   --  Directory and Child joined, `.` meaning the working directory.
   --  Why a directory could not be listed, as a refusal says it.
   function Unlisted (Status : Landin.Platform.List_Status) return String;
   function Unlisted (Status : Landin.Platform.List_Status) return String
   is (case Status is
          when Landin.Platform.List_Ok => "listed",
          when Landin.Platform.Directory_Not_Found => "it is not there",
          when Landin.Platform.Not_A_Directory => "it is not a directory",
          when Landin.Platform.Directory_Not_Readable =>
             "its contents cannot be read");

   function Under (Directory, Child : String) return String;
   function Under (Directory, Child : String) return String
     is (if Child = "." then Directory
         elsif Directory = "." then Child
         else Landin.Paths.Joined_Path (Directory, Child));

   procedure Find_Modules
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Tests     : Boolean;
      Modules   : out Landin.Platform.Path_List;
      Complete  : out Boolean;
      Problem   : out US.Unbounded_String)
   is
      Visited : Natural := 0;

      procedure Stop
        (Why    : String;
         Remedy : String := "move what lies beyond into a package of its"
                            & " own, which this one needs");
      procedure Stop
        (Why    : String;
         Remedy : String := "move what lies beyond into a package of its"
                            & " own, which this one needs") is
      begin
         if Complete then
            Complete := False;
            Problem := US.To_Unbounded_String
              ("the package in " & Directory & " " & Why & ", and a build"
               & " reads no part of a package it cannot read whole; "
               & Remedy);
         end if;
      end Stop;

      procedure Visit (Below : String; Depth : Natural);
      procedure Visit (Below : String; Depth : Natural) is
         Path : constant String := Under (Directory, Below);
         Entries : Landin.Platform.Path_List;
         Status : Landin.Platform.List_Status;
         Holds : Boolean := False;
      begin
         if not Complete then
            return;
         end if;
         Visited := Visited + 1;
         if Visited > Most_Directories then
            Stop ("holds more than" & Most_Directories'Image
                  & " directories");
            return;
         end if;
         Host.List_Directory (Path, Entries, Status);
         if Status /= Landin.Platform.List_Ok then
            --  A directory the walk cannot list may hold a module, so
            --  the package is not read whole.
            Stop ("has a directory it cannot list, " & Path & " ("
                  & Unlisted (Status) & ")",
                  "let the build list it, or move it out of the package");
            return;
         end if;
         --  Another package's directory is none of this one's modules.
         if Below /= "." and then Entries.Contains (Landin.Paths.Manifest_Name)
         then
            return;
         end if;
         for Name of Entries loop
            if Landin.Paths.Is_Source_Name (Name)
              and then Landin.Paths.Is_Test_Source_Name (Name) = Tests
              and then not Host.Is_Directory (Under (Path, Name))
            then
               Holds := True;
            end if;
         end loop;
         if Holds then
            Modules.Append (Below);
         end if;
         for Name of Entries loop
            if Landin.Package_Names.Is_Import_Path (Name)
              and then Ada.Strings.Fixed.Index (Name, "/") = 0
              and then Host.Is_Directory (Under (Path, Name))
            then
               if Depth >= Most_Depth then
                  Stop ("has a module directory more than"
                        & Most_Depth'Image & " levels deep, "
                        & Under (Path, Name));
                  return;
               end if;
               Visit ((if Below = "." then Name
                       else Below & "/" & Name), Depth + 1);
            end if;
         end loop;
      end Visit;
   begin
      Modules := Landin.Platform.No_Arguments;
      Complete := True;
      Problem := US.Null_Unbounded_String;
      Visit (".", 0);
   end Find_Modules;

   procedure Package_Inputs
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Inputs    : in out Landin.Platform.Path_List;
      Complete  : out Boolean;
      Problem   : out US.Unbounded_String)
   is
      Modules : Landin.Platform.Path_List;
      Tested : Landin.Platform.Path_List;
      Entries : Landin.Platform.Path_List;
      Status : Landin.Platform.List_Status;
   begin
      Inputs.Append (Under (Directory, Landin.Paths.Manifest_Name));
      Find_Modules (Host, Directory, False, Modules, Complete, Problem);
      if not Complete then
         return;
      end if;
      Find_Modules (Host, Directory, True, Tested, Complete, Problem);
      if not Complete then
         return;
      end if;
      for Module of Tested loop
         if not Modules.Contains (Module) then
            Modules.Append (Module);
         end if;
      end loop;
      for Module of Modules loop
         Host.List_Directory (Under (Directory, Module), Entries, Status);
         if Status /= Landin.Platform.List_Ok then
            Complete := False;
            Problem := US.To_Unbounded_String
              ("the package in " & Directory & " has a directory it cannot"
               & " list, " & Under (Directory, Module) & " ("
               & Unlisted (Status) & "), and a build reads no part of a"
               & " package it cannot read whole; let the build list it, or"
               & " move it out of the package");
            return;
         end if;
         for Name of Entries loop
            if Landin.Paths.Is_Source_Name (Name) then
               Inputs.Append (Under (Under (Directory, Module), Name));
            end if;
         end loop;
      end loop;
   end Package_Inputs;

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

      --  A compilation's outcome into Result; Succeeded says whether
      --  that one compilation succeeded, whatever came before it.
      Succeeded : Boolean := False;
      procedure Take (Compiled : Landin.Driver.Outcome);
      procedure Take (Compiled : Landin.Driver.Outcome) is
      begin
         Succeeded := Compiled.Status = Landin.Driver.Status_Success;
         US.Append (Result.Report, Compiled.Report);
         --  `-v`'s tool traces, each compilation's in turn.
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
   begin
      if Natural (Operands.Length) > 1 then
         Refuse ("build takes one project directory, which holds its"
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
            Refuse (US.To_String (Problem), DC.Unknown_Option);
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
         Named_Target : US.Unbounded_String;
         Rules : constant Landin.Driver.Package_Rules := M.Rules (Project);
         Roots : Landin.Platform.Path_List;
         Inputs : Landin.Platform.Path_List := Protected_Inputs;
         Complete : Boolean;

         --  L0703 at the root package's name, for a package whose
         --  modules a build cannot read whole.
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
      begin
         if not Profile_Found then
            Refuse ("no profile " & Profile & " in "
              & US.To_String (Root.Path) & ", which declares "
              & M.Profile_Names (Project), DC.Unknown_Option);
            Misused := True;
            goto Report;
         end if;
         --  D6370: a program starts in its own package.
         if not Root.Is_Library then
            declare
               Valid : Boolean;
            begin
               M.Check_Programs (Host, Project, Found, Valid);
               if not Valid then
                  Any_Failed := True;
                  goto Report;
               end if;
            end;
         end if;
         --  D6373: no output replaces a file the project reads: every
         --  package's manifest and sources join the response files
         --  the request was read from.
         for Each of Project.Packages loop
            Package_Inputs
              (Host, US.To_String (Each.Directory), Inputs, Complete,
               Problem);
            if not Complete then
               Refuse_At_Root (US.To_String (Problem));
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
         for Text of Options loop
            if Starts_With (Text, "--target=") then
               Named_Target := US.To_Unbounded_String
                 (After (Text, "--target="));
            end if;
         end loop;

         if Root.Is_Library then
            --  D6373: a library's modules are each checked.
            declare
               Modules : Landin.Platform.Path_List;
            begin
               Find_Modules (Host, Directory, False, Modules, Complete,
                             Problem);
               if not Complete then
                  Refuse_At_Root (US.To_String (Problem));
                  goto Report;
               elsif Modules.Is_Empty then
                  Refuse (US.To_String (Root.Name) & " has no module to"
                    & " check: no directory of " & Directory & " holds a"
                    & " .ldn source", DC.Unknown_Option);
                  Misused := True;
                  goto Report;
               end if;
               for Module of Modules loop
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
                           --  A check emits nothing, so what shapes an
                           --  emitted program is left out.
                           if C.Known_Option (Stem)
                             and then C.Accepts
                               (C.Check, C.Named_Option (Stem))
                           then
                              Request.Append (Text);
                           end if;
                        end;
                     end loop;
                     Request.Append (Under (Directory, Module));
                     Take (Landin.Driver.Execute
                       (Request, Host, Tools, Meter, Built_For,
                        Warnings => Policy,
                        Protected_Inputs => Inputs,
                        Protected_Identities => Protected_Identities,
                        Packages => Rules));
                     if Succeeded then
                        US.Append (Result.Output, "checked "
                          & US.To_String (Root.Name)
                          & (if Module = "." then "" else "/" & Module)
                          & LF);
                     end if;
                  end;
               end loop;
            end;
         else
            declare
               Facts : constant Landin.Targets.Target_Facts :=
                 (if US.Length (Named_Target) > 0
                    and then Landin.Targets.Selection.Is_Described
                      (US.To_String (Named_Target))
                  then Landin.Targets.Selection.Described
                    (US.To_String (Named_Target))
                  elsif Landin.Targets.Selection.Has_Host_Default (Built_For)
                  then Landin.Targets.Selection.Host_Default (Built_For)
                  else Landin.Targets.Synthetic_32);
               Windows : constant Boolean :=
                 Landin.Targets.C_ABI_Of (Facts)
                   in Landin.Targets.Win64_LLP64
                    | Landin.Targets.Windows_AAPCS64_LLP64;
               Landin_Directory : constant String :=
                 Under (Directory, ".landin");
               Build_Directory : constant String :=
                 Under (Directory, M.Build_Directory);
               Output_Directory : constant String :=
                 Landin.Paths.Joined_Path
                   (Build_Directory, US.To_String (Chosen.Name));
               Made : Landin.Platform.Write_Status :=
                 Landin.Platform.Write_Ok;
               Made_Directories : Landin.Platform.Path_List;
            begin
               Made_Directories.Append (Landin_Directory);
               Made_Directories.Append (Build_Directory);
               Made_Directories.Append (Output_Directory);
               for Path of Made_Directories loop
                  if Made = Landin.Platform.Write_Ok then
                     Host.Make_Directory (Path, Made);
                     if Made /= Landin.Platform.Write_Ok then
                        Refuse ("cannot make the build directory " & Path
                          & ": a file is there, or the directory cannot be"
                          & " written", DC.Unwritable_Output);
                        Any_Failed := True;
                        goto Report;
                     end if;
                  end if;
               end loop;
               for Each of Root.Programs loop
                  declare
                     Request : Landin.Platform.Path_List := Roots;
                     Output : constant String :=
                       Landin.Paths.Joined_Path
                         (Output_Directory, US.To_String (Each.Name))
                       & (if Windows then ".exe" else "");
                  begin
                     for Text of Options loop
                        Request.Append (Text);
                     end loop;
                     Request.Append ("--emit=exe");
                     Request.Append ("-o=" & Output);
                     Request.Append
                       (Under (Directory, US.To_String (Each.Module)));
                     Take (Landin.Driver.Execute
                       (Request, Host, Tools, Meter, Built_For,
                        Warnings => Policy,
                        Protected_Inputs => Inputs,
                        Protected_Identities => Protected_Identities,
                        Packages => Rules));
                     if Succeeded then
                        US.Append (Result.Output, "built "
                          & US.To_String (Each.Name) & ": " & Output & LF);
                     end if;
                  end;
               end loop;
            end;
         end if;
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

end Landin.Commands.Building;
