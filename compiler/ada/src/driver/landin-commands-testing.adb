with Ada.Containers.Vectors;
with Ada.Strings.Fixed;
with Ada.Strings.Unbounded;
with Landin.Commands.Building;
with Landin.Diagnostics;
with Landin.Diagnostics.Catalogue;
with Landin.Diagnostics.Lexical;
with Landin.Diagnostics.Text;
with Landin.Library;
with Landin.Manifests;
with Landin.Package_Locks;
with Landin.Package_Names;
with Landin.Paths;
with Landin.Platform.Overlays;
with Landin.Source;
with Landin.Source.Names;
with Landin.Source.Sets;
with Landin.Source_Maps;
with Landin.Syntax;
with Landin.Syntax.Parser;
with Landin.Targets;
with Landin.Targets.Selection;
with Landin.Tokens;
with Landin.Tokens.Lexer;

package body Landin.Commands.Testing is

   package US renames Ada.Strings.Unbounded;
   package Syn renames Landin.Syntax;
   package DC renames Landin.Diagnostics.Catalogue;
   use type US.Unbounded_String;
   use type Syn.Node_Id;
   use type Syn.Node_Kind;
   use type Syn.Parameter_Convention;
   use type Landin.Platform.List_Status;
   use type Landin.Platform.Read_Status;
   use type Landin.Platform.Write_Status;
   use type Landin.Platform.Remove_Status;
   use type Landin.Platform.Termination;
   use type Landin.Targets.Target_Facts;

   LF : constant Character := ASCII.LF;

   --  One test as its file declares it.
   type Found_Test is record
      Name     : US.Unbounded_String;
      Fallible : Boolean := False;
   end record;

   package Test_Vectors is new Ada.Containers.Vectors
     (Index_Type => Positive, Element_Type => Found_Test);

   package Sorting is new Landin.Platform.Path_Vectors.Generic_Sorting;

   function Starts_With (Text, Prefix : String) return Boolean;
   function Starts_With (Text, Prefix : String) return Boolean is
     (Text'Length >= Prefix'Length
      and then Text (Text'First .. Text'First + Prefix'Length - 1) = Prefix);

   function After (Text, Prefix : String) return String;
   function After (Text, Prefix : String) return String is
     (Text (Text'First + Prefix'Length .. Text'Last));

   function Image (Value : Natural) return String;
   function Image (Value : Natural) return String is
     (Ada.Strings.Fixed.Trim (Natural'Image (Value), Ada.Strings.Left));

   --  The directory part of a path, "." for a bare name.
   function Parent_Of (Path : String) return String;
   function Parent_Of (Path : String) return String is
      Slash : constant Natural :=
        Ada.Strings.Fixed.Index (Path, "/", Ada.Strings.Backward);
   begin
      if Slash = 0 then
         return ".";
      elsif Slash = Path'First then
         return "/";
      end if;
      return Path (Path'First .. Slash - 1);
   end Parent_Of;

   function Last_Name (Path : String) return String;
   function Last_Name (Path : String) return String is
      Slash : constant Natural :=
        Ada.Strings.Fixed.Index (Path, "/", Ada.Strings.Backward);
   begin
      return (if Slash = 0 then Path else Path (Slash + 1 .. Path'Last));
   end Last_Name;

   --  Path without the separators it ends with, and without a leading
   --  `./` that names nothing.
   function Trimmed (Path : String) return String;
   function Trimmed (Path : String) return String is
      Last : Natural := Path'Last;
      First : Positive := Path'First;
   begin
      while Last > Path'First and then Path (Last) = '/' loop
         Last := Last - 1;
      end loop;
      while Last - First >= 2 and then Path (First .. First + 1) = "./" loop
         First := First + 2;
      end loop;
      return Path (First .. Last);
   end Trimmed;

   --  Whether every segment of Logical is an import segment [1420]: a
   --  lower-case letter, then letters, digits and `_`.
   function Is_Import_Path (Logical : String) return Boolean;
   function Is_Import_Path (Logical : String) return Boolean is
      At_Start : Boolean := True;
   begin
      if Logical = "" then
         return False;
      end if;
      for Letter of Logical loop
         if Letter = '/' then
            if At_Start then
               return False;
            end if;
            At_Start := True;
         elsif At_Start then
            if Letter not in 'a' .. 'z' then
               return False;
            end if;
            At_Start := False;
         elsif Letter not in 'a' .. 'z' | '0' .. '9' | '_' then
            return False;
         end if;
      end loop;
      return not At_Start;
   end Is_Import_Path;

   --  What each operand names: the directory the loader reads, the import
   --  path the module has there, and the root that path is under when no
   --  root of the request holds it.
   type Module_Under_Test is record
      Directory : US.Unbounded_String;
      Logical   : US.Unbounded_String;
      Root      : US.Unbounded_String;
      Problem   : US.Unbounded_String;
      --  The walk of a package's modules could not finish: Problem says
      --  why, and the operand is refused with L0703 (D6373).
      Walk_Failed : Boolean := False;
   end record;

   function Resolve
     (Operand : String;
      Roots   : Landin.Platform.Path_List;
      Library : String;
      Host    : Landin.Platform.Filesystem'Class) return Module_Under_Test;

   function Resolve
     (Operand : String;
      Roots   : Landin.Platform.Path_List;
      Library : String;
      Host    : Landin.Platform.Filesystem'Class) return Module_Under_Test
   is
      Result : Module_Under_Test;
      --  A relative operand read as a needs path is (D6372): `lib/../lib`
      --  is `lib`, on every host.
      Named : constant String :=
        (if Trimmed (Operand)'Length > 0
           and then Trimmed (Operand) (Trimmed (Operand)'First) = '/'
         then Trimmed (Operand)
         else Landin.Manifests.Joined (".", Trimmed (Operand)));
      --  Written from `.`, `./core/test`, the operand is a directory here
      --  and never the library's module of that path (D6374).
      Local : constant Boolean :=
        Operand'Length > 2
        and then Operand (Operand'First .. Operand'First + 1) = "./";
      --  A source names its module's directory.
      Directory : constant String :=
        (if Landin.Paths.Is_Source_Name (Named)
           and then not Host.Is_Directory (Named)
         then Parent_Of (Named) else Named);
      --  Directory's path below Base, "" for Base itself, or "/" when
      --  it is not below it.
      function Below_Of (Dir, Base : String) return String;
      function Below_Of (Dir, Base : String) return String is
        (if Dir = Base then ""
         elsif Starts_With (Dir, Base & "/")
         then After (Dir, Base & "/")
         elsif Base = "." and then Starts_With (Dir, "./")
         then After (Dir, "./")
         elsif Base = "." and then Dir'Length > 0
           and then Dir (Dir'First) /= '/'
           and then not Starts_With (Dir, "..")
         then Dir
         else "/");

      --  D6374: the package Dir is a module of, however it is spelt,
      --  when one is: Owned is then true and Result names the module, or
      --  says why the packages could not be read.
      procedure Owner (Dir : String; Owned : out Boolean);
      procedure Owner (Dir : String; Owned : out Boolean) is
      begin
         Owned := False;
         --  Under a root the request names, the module has the path it
         --  has there, so its own imports resolve as they do in its
         --  program.  A package's root is asked first, by spelling and
         --  then by identity, so a plain root over the same directory,
         --  `--root=.`, never takes a package's module out of its needs
         --  (D6374).
         for Root of Roots loop
            declare
               Name : constant String :=
                 Landin.Package_Names.Root_Package (Root);
               Below : constant String := Below_Of
                 (Dir, Trimmed (Landin.Package_Names.Root_Directory (Root)));
            begin
               if Name = "" then
                  null;
               elsif Below = "" then
                  --  D6370: a mapped root's directory is its package.
                  Result.Directory := US.To_Unbounded_String (Dir);
                  Result.Logical := US.To_Unbounded_String (Name);
                  Owned := True;
                  return;
               elsif Name /= "" and then Below /= "/"
                 and then Is_Import_Path (Below)
               then
                  Result.Directory := US.To_Unbounded_String (Dir);
                  Result.Logical := US.To_Unbounded_String
                    (Name & "/" & Below);
                  Owned := True;
                  return;
               end if;
            end;
         end loop;
         --  D6374: a directory of a package however it is spelt, an
         --  absolute path or one through `..`, is that package's: the
         --  directory and each above it, read as a needs path is, are
         --  compared with each mapped root's by the host's identity, so a
         --  test of it is held to the package's needs.  The lexical form
         --  is used only when the host agrees it is Dir: through a link,
         --  `jump/..` is not where `jump` was, and the module identity
         --  walk below decides instead.
         declare
            Whole : constant String :=
              Landin.Manifests.Joined
                ((if Dir'Length > 0 and then Dir (Dir'First)
                       = '/'
                  then "/" else "."),
                 Dir);
         begin
            for Root of Roots loop
               declare
                  Name : constant String :=
                    Landin.Package_Names.Root_Package (Root);
                  Base : constant String :=
                    Trimmed (Landin.Package_Names.Root_Directory (Root));
                  Candidate : US.Unbounded_String :=
                    US.To_Unbounded_String (Whole);
                  Below : US.Unbounded_String;
               begin
                  for Step in 1 .. 64 loop
                     exit when Name = "" or else Base = ""
                       or else (Whole /= Dir
                                and then not Host.Same_File (Whole, Dir));
                     if Host.Is_Directory (US.To_String (Candidate))
                       and then Host.Same_File (US.To_String (Candidate), Base)
                     then
                        if US.Length (Below) = 0
                          or else Is_Import_Path (US.To_String (Below))
                        then
                           Result.Directory := US.To_Unbounded_String
                             (Dir);
                           Result.Logical := US.To_Unbounded_String
                             (Name & (if US.Length (Below) = 0 then ""
                                      else "/" & US.To_String (Below)));
                           Owned := True;
                           return;
                        end if;
                        exit;
                     end if;
                     exit when US.To_String (Candidate) in "/" | ".";
                     Below := US.To_Unbounded_String
                       (Last_Name (US.To_String (Candidate))
                        & (if US.Length (Below) = 0 then ""
                           else "/" & US.To_String (Below)));
                     Candidate := US.To_Unbounded_String
                       (Parent_Of (US.To_String (Candidate)));
                  end loop;
               end;
            end loop;
         end;
         --  A link straight to a module's directory never passes through
         --  its package's: each package's module directories are compared
         --  with it by the host's identity (D6374).
         if Host.Is_Directory (Dir) then
            for Root of Roots loop
               declare
                  Name : constant String :=
                    Landin.Package_Names.Root_Package (Root);
                  Base : constant String :=
                    Trimmed (Landin.Package_Names.Root_Directory (Root));
                  Modules, Plain : Landin.Platform.Path_List;
                  Complete : Boolean;
                  Why : US.Unbounded_String;
               begin
                  if Name /= "" and then Base /= "" then
                     Landin.Commands.Building.Find_Modules
                       (Host, Base, True, Modules, Complete, Why);
                     if Complete then
                        Landin.Commands.Building.Find_Modules
                          (Host, Base, False, Plain, Complete, Why);
                     end if;
                     --  A part of a package may lack the very module, so
                     --  a walk that stopped decides nothing (D6373).
                     if not Complete then
                        Result.Problem := Why;
                        Result.Walk_Failed := True;
                        Owned := True;
                        return;
                     end if;
                     Modules.Append (Plain);
                     for Module of Modules loop
                        if Host.Same_File
                          ((if Module = "." then Base
                            elsif Base = "." then Module
                            else Landin.Paths.Joined_Path (Base, Module)),
                           Dir)
                        then
                           Result.Directory := US.To_Unbounded_String
                             (Dir);
                           Result.Logical := US.To_Unbounded_String
                             (Name & (if Module = "." then ""
                                      else "/" & Module));
                           Owned := True;
                           return;
                        end if;
                     end loop;
                  end if;
               end;
            end loop;
         end if;
      end Owner;
   begin
      --  A library module by its import path: the library's namespaces
      --  come from the library alone [1480], so `core/vec` is the
      --  library's whatever this directory holds.
      if not Local and then Landin.Library.Is_Library_Import (Directory)
        and then Is_Import_Path (Directory)
      then
         if Library = "" then
            Result.Problem := US.To_Unbounded_String
              ("test of " & Directory & " needs the library, and none was"
               & " found beside refine; name it with --library=DIR");
         elsif not Host.Is_Directory
           (Landin.Paths.Joined_Path (Library, Directory))
         then
            Result.Problem := US.To_Unbounded_String
              ("the library at " & Library & " has no module "
               & Directory);
         elsif Directory /= Named
           and then not Host.Exists (Landin.Paths.Joined_Path (Library, Named))
         then
            Result.Problem := US.To_Unbounded_String
              ("no file " & Operand & ": the library's module " & Directory
               & " holds no such file");
         else
            Result.Directory := US.To_Unbounded_String
              (Landin.Paths.Joined_Path (Library, Directory));
            Result.Logical := US.To_Unbounded_String (Directory);
         end if;
         return Result;
      end if;
      --  A source it names has to be there, or it names no module.
      if Directory /= Named and then not Host.Exists (Named) then
         Result.Problem := US.To_Unbounded_String
           ("no file " & Operand & ": name a module's directory, one of its"
            & " files, or a library module such as core/vec");
         return Result;
      end if;
      if not Host.Is_Directory (Directory) then
         --  An import path under a root the request names is the module
         --  that path names there, as an import of it would find it.
         if Is_Import_Path (Directory) then
            for Root of Roots loop
               declare
                  Base : constant String := Trimmed
                    (Landin.Package_Names.Root_Directory (Root));
                  Under : constant String :=
                    (if not Landin.Package_Names.Serves (Root, Directory)
                     then ""
                     elsif not Landin.Package_Names.Is_Mapped_Root (Root)
                     then Landin.Paths.Joined_Path (Base, Directory)
                     elsif Landin.Package_Names.Below_Package
                       (Root, Directory) = "" then Base
                     else Landin.Paths.Joined_Path
                       (Base, Landin.Package_Names.Below_Package
                          (Root, Directory)));
                  Owned : Boolean := False;
               begin
                  if Under /= "" and then Host.Is_Directory (Under) then
                     --  A plain root's directory may be a package's
                     --  module, which keeps its package's needs.
                     if not Landin.Package_Names.Is_Mapped_Root (Root) then
                        Owner (Under, Owned);
                        if Owned then
                           return Result;
                        end if;
                     end if;
                     Result.Directory := US.To_Unbounded_String (Under);
                     Result.Logical := US.To_Unbounded_String (Directory);
                     return Result;
                  end if;
               end;
            end loop;
         end if;
         Result.Problem := US.To_Unbounded_String
           ("no module at " & Operand & ": name a module's directory, one"
            & " of its files, an import path under a --root, or a library"
            & " module such as core/vec");
         return Result;
      end if;
      declare
         Owned : Boolean;
      begin
         Owner (Directory, Owned);
         if Owned then
            return Result;
         end if;
      end;
      --  A plain root's module is the path it has there.
      for Root of Roots loop
         declare
            Below : constant String := Below_Of
              (Directory, Trimmed
                 (Landin.Package_Names.Root_Directory (Root)));
         begin
            if Landin.Package_Names.Root_Package (Root) = ""
              and then Below /= "/" and then Below /= ""
              and then Is_Import_Path (Below)
            then
               Result.Directory := US.To_Unbounded_String (Directory);
               Result.Logical := US.To_Unbounded_String (Below);
               return Result;
            end if;
         end;
      end loop;
      --  Otherwise its directory's parent is the root, and its own name
      --  its path.  `.` and `..` have no name of their own, so they are
      --  named from the working directory.
      declare
         Spelled : constant String :=
           (if Last_Name (Directory) in "." | ".."
            then Landin.Paths.Joined_Path (Host.Working_Directory, Directory)
            else Directory);
         Whole : constant String :=
           (if Last_Name (Spelled) = ".." then Parent_Of
              (Parent_Of (Parent_Of (Spelled)))
            elsif Last_Name (Spelled) = "." then Parent_Of (Spelled)
            else Spelled);
         Name : constant String := Last_Name (Whole);
      begin
         if not Is_Import_Path (Name) then
            Result.Problem := US.To_Unbounded_String
              ("the module directory " & Operand & " is named " & Name
               & ", which no import can name; a module's directory is"
               & " named as an import segment is, a lower-case letter"
               & " followed by letters, digits and _ [1420]");
            return Result;
         end if;
         Result.Directory := US.To_Unbounded_String (Whole);
         Result.Logical := US.To_Unbounded_String (Name);
         Result.Root := US.To_Unbounded_String (Parent_Of (Whole));
      end;
      return Result;
   end Resolve;

   --  D6363: the tests of Directory's test files, in the order of their
   --  file names and then of their declarations.  A test file that does
   --  not scan or parse leaves Clean false, and the compilation reports
   --  it; a `test_` routine that is not a test's shape is L0701 in Found.
   procedure Discover
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Tests     : out Test_Vectors.Vector;
      Files     : out Natural;
      Found     : in out Landin.Diagnostics.Diagnostic_List;
      Sources   : in out Landin.Source.Sets.Source_Set;
      Clean     : out Boolean;
      Syntax    : in out Landin.Diagnostics.Diagnostic_List);

   procedure Discover
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Tests     : out Test_Vectors.Vector;
      Files     : out Natural;
      Found     : in out Landin.Diagnostics.Diagnostic_List;
      Sources   : in out Landin.Source.Sets.Source_Set;
      Clean     : out Boolean;
      Syntax    : in out Landin.Diagnostics.Diagnostic_List)
   is
      Entries : Landin.Platform.Path_List;
      Listed  : Landin.Platform.List_Status;
   begin
      Tests.Clear;
      Files := 0;
      Clean := True;
      Host.List_Directory (Directory, Entries, Listed);
      if Listed /= Landin.Platform.List_Ok then
         return;
      end if;
      Sorting.Sort (Entries);
      for Name of Entries loop
         declare
            Path : constant String :=
              Landin.Paths.Joined_Path (Directory, Name);
            Content : US.Unbounded_String;
            Read : Landin.Platform.Read_Status;
         begin
            if Landin.Paths.Is_Test_Source_Name (Name)
              and then not Host.Is_Directory (Path)
            then
               Host.Read_File (Path, Content, Read);
               if Read = Landin.Platform.Read_Ok then
                  Files := Files + 1;
                  declare
                     Id : constant Landin.Source.Source_Id :=
                       Sources.Add (Path, US.To_String (Content));
                     Names  : Landin.Source.Names.Table;
                     Stream : Landin.Tokens.Token_Stream;
                     Faults : Landin.Diagnostics.Diagnostic_List;
                  begin
                     Landin.Tokens.Lexer.Lex (Sources.Get (Id), Names, Stream);
                     Landin.Diagnostics.Lexical.Report (Stream, Faults);
                     declare
                        Tree : constant Syn.Tree :=
                          Syn.Parser.Parse (Stream, Names, Faults);
                        procedure Consider (Node : Syn.Node_Id);
                        procedure Consider (Node : Syn.Node_Id) is
                        begin
                           if Syn.Kind (Tree, Node) /= Syn.Function_Declaration
                           then
                              return;
                           end if;
                           declare
                              Spelled : constant String :=
                                Landin.Source.Names.Spelling
                                  (Names, Syn.Name (Tree, Node));
                           begin
                              if not Starts_With (Spelled, "test_") then
                                 return;
                              end if;
                              if Syn.Generic_Formal_Count (Tree, Node) /= 0
                                or else Syn.Parameter_Count (Tree, Node) /= 1
                                or else Syn.Returns_Of (Tree, Node)
                                  /= Syn.No_Node
                                or else Syn.Convention_Of
                                  (Tree, Syn.Nth_Parameter (Tree, Node, 1))
                                  /= Syn.Inout_Convention
                              then
                                 declare
                                    Shape : Landin.Diagnostics.Diagnostic :=
                                      Landin.Diagnostics.Make
                                        (Code => DC.Code (DC.Test_Shape),
                                         Level => Landin.Diagnostics.Error,
                                         Source => Id,
                                         Where => Syn.Anchor (Tree, Node),
                                         Message => Spelled
                                           & " is named as a test and is"
                                           & " not one: a test takes one"
                                           & " inout test.case and returns"
                                           & " nothing");
                                 begin
                                    Landin.Diagnostics.Add_Note
                                      (Shape,
                                       "D6363: write `" & Spelled
                                       & ": (inout each: test.case) ->"
                                       & " none`, with `! ERRORS` if it"
                                       & " fails, or name a routine that"
                                       & " is no test without the test_"
                                       & " prefix");
                                    Found.Append (Shape);
                                 end;
                              else
                                 Tests.Append
                                   (Found_Test'
                                      (Name =>
                                         US.To_Unbounded_String (Spelled),
                                       Fallible =>
                                         Syn.Error_Set_Of (Tree, Node)
                                           /= Syn.No_Node));
                              end if;
                           end;
                        end Consider;
                     begin
                        if Landin.Diagnostics.Has_Errors (Faults) then
                           Clean := False;
                           for Index in 1 .. Landin.Diagnostics.Count
                                               (Faults)
                           loop
                              Syntax.Append
                                (Landin.Diagnostics.Get (Faults, Index));
                           end loop;
                        else
                           for Index in 1 .. Syn.Declaration_Count (Tree) loop
                              Consider (Syn.Nth_Declaration (Tree, Index));
                           end loop;
                        end if;
                     end;
                  end;
               end if;
            end if;
         end;
      end loop;
   end Discover;

   function Selected
     (Name : String; Filters : Landin.Platform.Path_List) return Boolean;
   function Selected
     (Name : String; Filters : Landin.Platform.Path_List) return Boolean is
   begin
      if Filters.Is_Empty then
         return True;
      end if;
      for Filter of Filters loop
         if Ada.Strings.Fixed.Index (Name, Filter) /= 0 then
            return True;
         end if;
      end loop;
      return False;
   end Selected;

   --  D6365: where the run's module file goes, a name Directory does not
   --  hold already, so the run never hides a file of the module.
   function Free_Harness_Path
     (Host : Landin.Platform.Filesystem'Class; Directory : String)
      return String;
   function Free_Harness_Path
     (Host : Landin.Platform.Filesystem'Class; Directory : String)
      return String
   is
      Stem : constant String :=
        Harness_Name (Harness_Name'First .. Harness_Name'Last - 4);
   begin
      if not Host.Exists (Landin.Paths.Joined_Path (Directory, Harness_Name))
      then
         return Landin.Paths.Joined_Path (Directory, Harness_Name);
      end if;
      for Number in 2 .. Natural'Last loop
         declare
            Path : constant String := Landin.Paths.Joined_Path
              (Directory, Stem & "-" & Image (Number) & ".ldn");
         begin
            if not Host.Exists (Path) then
               return Path;
            end if;
         end;
      end loop;
      return Landin.Paths.Joined_Path (Directory, Harness_Name);
   end Free_Harness_Path;

   --  D6365: the module's file that runs each selected test in turn.
   function Hook_Source (Tests : Test_Vectors.Vector) return String;
   function Hook_Source (Tests : Test_Vectors.Vector) return String is
      Text : US.Unbounded_String := US.To_Unbounded_String
        ("--  Written by refine test for one run, and never on disk."
         & LF & "import core/test as refine_test_support" & LF & LF
         & "public " & Run_Routine
         & ": (inout each: refine_test_support.case) -> none =" & LF);
   begin
      if Tests.Is_Empty then
         US.Append (Text, "    _ = each" & LF);
      end if;
      for Index in Tests.First_Index .. Tests.Last_Index loop
         declare
            Name : constant String := US.To_String (Tests (Index).Name);
         begin
            US.Append (Text, "    refine_test_support.begin_test(each, "
              & Image (Index - 1) & ")" & LF);
            if Tests (Index).Fallible then
               US.Append (Text, "    " & Name & "(each) else (problem)" & LF
                 & "        _ = problem" & LF
                 & "        refine_test_support.returned(each)" & LF
                 & "    end" & LF);
            else
               US.Append (Text, "    " & Name & "(each)" & LF);
            end if;
            US.Append (Text, "    refine_test_support.end_test(each)" & LF);
         end;
      end loop;
      US.Append (Text, "end " & Run_Routine & LF);
      return US.To_String (Text);
   end Hook_Source;

   --  D6365, D6367: the entry module of the run.
   function Entry_Source (Logical : String; Firmware : Boolean) return String;
   function Entry_Source (Logical : String; Firmware : Boolean) return String
   is
      Head : constant String :=
        "--  Written by refine test for one run, and never on disk." & LF
        & (if Firmware then "" else "import core/io" & LF)
        & "import core/test as refine_test_support" & LF
        & (if Firmware then "" else "import hosted/blocking" & LF)
        & "import " & Logical & " as refine_tests_under" & LF & LF;
   begin
      if Firmware then
         return Head
           & "refine_test_write: (line: []u8) -> none =" & LF
           & "    _ = line" & LF
           & "end refine_test_write" & LF & LF
           & Firmware_Entry_Name & ": () -> none =" & LF
           & "    mut each := refine_test_support.start(refine_test_write,"
           & " true)" & LF
           & "    refine_tests_under." & Run_Routine & "(each)" & LF
           & "    _ = refine_test_support.close(each)" & LF
           & "end " & Firmware_Entry_Name & LF;
      end if;
      return Head
        & "refine_test_write: (line: []u8) -> none =" & LF
        & "    host := blocking.new()" & LF
        & "    io.write(host, io.out(host), line) else none" & LF
        & "end refine_test_write" & LF & LF
        & "public main: () -> (code: i32) =" & LF
        & "    mut each := refine_test_support.start(refine_test_write,"
        & " false)" & LF
        & "    refine_tests_under." & Run_Routine & "(each)" & LF
        & "    code = refine_test_support.close(each)" & LF
        & "end main" & LF;
   end Entry_Source;

   --  The source map's file names by number: `"file_id": N` and its
   --  `"path_hex"`, a library file under the library's own directory.
   procedure Read_File_Names
     (Host    : Landin.Platform.Filesystem'Class;
      Map     : String;
      Library : String;
      Names   : out Landin.Platform.Path_List);

   procedure Read_File_Names
     (Host    : Landin.Platform.Filesystem'Class;
      Map     : String;
      Library : String;
      Names   : out Landin.Platform.Path_List)
   is
      Content : US.Unbounded_String;
      Read : Landin.Platform.Read_Status;
      Text_From : Positive := 1;
      function Hex_Value (Letter : Character) return Natural;
      function Hex_Value (Letter : Character) return Natural is
        (case Letter is
            when '0' .. '9' => Character'Pos (Letter) - Character'Pos ('0'),
            when 'a' .. 'f' =>
              Character'Pos (Letter) - Character'Pos ('a') + 10,
            when 'A' .. 'F' =>
              Character'Pos (Letter) - Character'Pos ('A') + 10,
            when others => 0);
   begin
      Names.Clear;
      Host.Read_File (Map, Content, Read);
      if Read /= Landin.Platform.Read_Ok then
         return;
      end if;
      declare
         Text : constant String := US.To_String (Content);
      begin
         loop
            declare
               Key : constant Natural :=
                 Ada.Strings.Fixed.Index (Text, """file_id"":", Text_From);
               Number : Natural := 0;
               Cursor : Natural;
            begin
               exit when Key = 0;
               Cursor := Key + 10;
               while Cursor <= Text'Last and then Text (Cursor) = ' ' loop
                  Cursor := Cursor + 1;
               end loop;
               while Cursor <= Text'Last and then Text (Cursor) in '0' .. '9'
               loop
                  Number := Number * 10
                    + Character'Pos (Text (Cursor)) - Character'Pos ('0');
                  Cursor := Cursor + 1;
               end loop;
               declare
                  Hex : constant Natural :=
                    Ada.Strings.Fixed.Index (Text, """path_hex"":""", Cursor);
                  Path : US.Unbounded_String;
                  Digit : Natural;
               begin
                  exit when Hex = 0;
                  Digit := Hex + 12;
                  while Digit + 1 <= Text'Last
                    and then Text (Digit) /= '"'
                  loop
                     US.Append (Path, Character'Val
                       (Hex_Value (Text (Digit)) * 16
                        + Hex_Value (Text (Digit + 1))));
                     Digit := Digit + 2;
                  end loop;
                  while Natural (Names.Length) < Number loop
                     Names.Append ("");
                  end loop;
                  declare
                     Recorded : constant String := US.To_String (Path);
                     Prefix : constant String :=
                       Landin.Source_Maps.Library_Prefix & "/";
                  begin
                     if Number > 0 then
                        Names.Replace_Element
                          (Number,
                           (if Library /= ""
                              and then Starts_With (Recorded, Prefix)
                            then Landin.Paths.Joined_Path
                                   (Library, After (Recorded, Prefix))
                            else Trimmed (Recorded)));
                     end if;
                  end;
                  Text_From := Digit;
               end;
            end;
         end loop;
      end;
   end Read_File_Names;

   --  What a test came to.
   type Verdict is (Not_Run, Passed, Failed, Stopped);

   type Test_Record is record
      Verdict  : Testing.Verdict := Not_Run;
      Failures : US.Unbounded_String;
      Output   : US.Unbounded_String;
   end record;

   package Record_Vectors is new Ada.Containers.Vectors
     (Index_Type => Positive, Element_Type => Test_Record);

   --  D6366: read the run's standard output into each test's verdict and
   --  render the report, MODULE: NAME: VERDICT a line, each failure and,
   --  for a test that failed or stopped or when Verbose, what it wrote,
   --  indented beneath.  Ended says the run reached its end.
   procedure Report_Run
     (Module   : String;
      Tests    : Test_Vectors.Vector;
      Output   : String;
      Names    : Landin.Platform.Path_List;
      Ended_By : String;
      Verbose  : Boolean;
      Into     : in out US.Unbounded_String;
      All_Passed : out Boolean);

   procedure Report_Run
     (Module   : String;
      Tests    : Test_Vectors.Vector;
      Output   : String;
      Names    : Landin.Platform.Path_List;
      Ended_By : String;
      Verbose  : Boolean;
      Into     : in out US.Unbounded_String;
      All_Passed : out Boolean)
   is
      Records : Record_Vectors.Vector;
      Current : Natural := 0;
      Ended : Boolean := False;
      Outside : US.Unbounded_String;
      Line_First : Positive := Output'First;
      Count : array (Verdict) of Natural := [others => 0];

      function Field (Text : String; Number : Positive) return String;
      function Field (Text : String; Number : Positive) return String is
         First : Positive := Text'First;
         Seen : Natural := 0;
      begin
         for Index in Text'Range loop
            if Text (Index) = ' ' then
               Seen := Seen + 1;
               if Seen = Number then
                  return Text (First .. Index - 1);
               end if;
               First := Index + 1;
            end if;
         end loop;
         return (if Seen + 1 = Number then Text (First .. Text'Last) else "");
      end Field;

      --  Text after the first Count spaces.
      function Rest (Text : String; Count : Positive) return String;
      function Rest (Text : String; Count : Positive) return String is
         Seen : Natural := 0;
      begin
         for Index in Text'Range loop
            if Text (Index) = ' ' then
               Seen := Seen + 1;
               if Seen = Count then
                  return Text (Index + 1 .. Text'Last);
               end if;
            end if;
         end loop;
         return "";
      end Rest;

      --  Text as a decimal number of at most nine digits, or -1: no
      --  index, file, line or column of a record is that large, and the
      --  bound keeps the arithmetic far from Integer's end.
      function Number (Text : String) return Integer;
      function Number (Text : String) return Integer is
         Value : Natural := 0;
      begin
         if Text'Length not in 1 .. 9 then
            return -1;
         end if;
         for Letter of Text loop
            if Letter not in '0' .. '9' then
               return -1;
            end if;
            Value := Value * 10 + Character'Pos (Letter) - Character'Pos ('0');
         end loop;
         return Value;
      end Number;

      procedure Take (Line : String);

      function Is_Digits (Text : String) return Boolean;
      function Is_Digits (Text : String) return Boolean is
        (Number (Text) >= 0);

      --  Whether Said, what follows the prefix to the line's end, is a
      --  whole record as core/test writes it and as this run can hold it:
      --  `run N` for a test of the run, `done N` for the test running,
      --  `end`, or `fail FILE LINE COLUMN MESSAGE`, each number in bounds.
      function Is_Record (Said : String) return Boolean;
      function Is_Record (Said : String) return Boolean is
         Spaces : constant Natural :=
           Ada.Strings.Fixed.Count (Said, " ");
      begin
         if Said = "end" then
            return True;
         elsif Starts_With (Said, "run ") then
            return Number (After (Said, "run "))
              in 0 .. Natural (Records.Length) - 1;
         elsif Starts_With (Said, "done ") then
            return Current /= 0
              and then Number (After (Said, "done ")) = Current - 1;
         elsif Starts_With (Said, "fail ") then
            return Spaces >= 4
              and then Is_Digits (Field (Said, 2))
              and then Is_Digits (Field (Said, 3))
              and then Is_Digits (Field (Said, 4));
         end if;
         return False;
      end Is_Record;

      --  Where the first record on Line begins, or 0.  A record can follow
      --  what a test wrote without a line feed of its own, the prefix
      --  perhaps among it, so a prefix that does not begin a whole record
      --  to the line's end is the test's text.
      function Record_Start (Line : String) return Natural;
      function Record_Start (Line : String) return Natural is
         From : Positive := Line'First;
      begin
         loop
            declare
               At_Prefix : constant Natural :=
                 Ada.Strings.Fixed.Index
                   (Line (From .. Line'Last), Report_Prefix);
            begin
               if At_Prefix = 0 then
                  return 0;
               elsif Is_Record
                 (After (Line (At_Prefix .. Line'Last), Report_Prefix))
               then
                  return At_Prefix;
               end if;
               From := At_Prefix + 1;
               if From > Line'Last then
                  return 0;
               end if;
            end;
         end loop;
      end Record_Start;

      --  Text a test wrote, under the test running, or outside any.
      procedure Keep_Output (Text : String);
      procedure Keep_Output (Text : String) is
      begin
         if Current /= 0 then
            US.Append (Records (Current).Output, "    | " & Text & LF);
         elsif Text /= "" then
            US.Append (Outside, "    | " & Text & LF);
         end if;
      end Keep_Output;

      --  One whole record, its prefix first: what it says of the run.
      procedure Handle (Line : String);

      procedure Take (Line : String) is
         At_Record : constant Natural :=
           (if Line = "" then 0 else Record_Start (Line));
      begin
         if At_Record = 0 then
            Keep_Output (Line);
            return;
         end if;
         --  What comes before the record is the test's, kept as it is.
         if At_Record > Line'First then
            Keep_Output (Line (Line'First .. At_Record - 1));
         end if;
         Handle (Line (At_Record .. Line'Last));
      end Take;

      procedure Handle (Line : String) is
      begin
         declare
            Said : constant String := After (Line, Report_Prefix);
            Word : constant String := Field (Said, 1);
         begin
            if Word = "run" then
               --  Is_Record held it to a test of the run.
               Current := Number (Field (Said, 2)) + 1;
               Records (Current).Verdict := Stopped;
            elsif Word = "fail" and then Current /= 0 then
               declare
                  File : constant Natural := Number (Field (Said, 2));
                  --  Is_Record held each field to nine digits.
                  Message : constant String := Rest (Said, 4);
               begin
                  US.Append (Records (Current).Failures, "    "
                    & (if File = 0 then ""
                       else (if File <= Natural (Names.Length)
                               and then Names (File) /= ""
                             then Names (File) else "file " & Image (File))
                         & ":" & Field (Said, 3) & ":" & Field (Said, 4)
                         & ": ")
                    & Message & LF);
               end;
            elsif Word = "done" and then Current /= 0 then
               Records (Current).Verdict :=
                 (if US.Length (Records (Current).Failures) = 0
                  then Passed else Failed);
               Current := 0;
            elsif Word = "end" then
               Ended := True;
            end if;
         end;
      end Handle;
   begin
      for Index in 1 .. Natural (Tests.Length) loop
         Records.Append (Test_Record'(others => <>));
      end loop;
      for Index in Output'Range loop
         if Output (Index) = LF then
            Take (Output (Line_First .. Index - 1));
            Line_First := Index + 1;
         end if;
      end loop;
      if Line_First <= Output'Last then
         Take (Output (Line_First .. Output'Last));
      end if;
      for Index in Records.First_Index .. Records.Last_Index loop
         declare
            Item : Test_Record renames Records (Index);
         begin
            Count (Item.Verdict) := Count (Item.Verdict) + 1;
            US.Append (Into, Module & ": " & US.To_String (Tests (Index).Name)
              & ": "
              & (case Item.Verdict is
                    when Passed => "ok",
                    when Failed => "FAILED",
                    when Stopped => "STOPPED",
                    when Not_Run => "not run")
              & LF);
            US.Append (Into, Item.Failures);
            if Item.Verdict = Stopped then
               US.Append (Into, "    the program stopped in this test: "
                 & Ended_By & LF);
            end if;
            if Verbose or else Item.Verdict in Failed | Stopped then
               US.Append (Into, Item.Output);
            end if;
         end;
      end loop;
      if US.Length (Outside) > 0
        and then (Verbose or else not Ended or else Ended_By /= "")
      then
         US.Append (Into, Module & ": written outside any test:" & LF
           & Outside);
      end if;
      if not Ended and then Count (Stopped) = 0 then
         US.Append (Into, Module & ": the program ended before its tests"
           & " did: " & (if Ended_By = "" then "it exited" else Ended_By)
           & LF);
      end if;
      US.Append (Into, Module & ": " & Image (Count (Passed)) & " passed"
        & (if Count (Failed) > 0 then ", " & Image (Count (Failed))
           & " failed" else "")
        & (if Count (Stopped) > 0 then ", " & Image (Count (Stopped))
           & " stopped" else "")
        & (if Count (Not_Run) > 0 then ", " & Image (Count (Not_Run))
           & " not run" else "")
        & LF);
      All_Passed := Ended and then Ended_By = ""
        and then Count (Passed) = Natural (Records.Length);
   end Report_Run;

   --  The tests of each operand's module, with Forwarded and Runner as the
   --  command line and a project's manifests together give them, and the
   --  project's Packages.
   function Execute_Tests
     (Operands  : Landin.Platform.Path_List;
      Forwarded : Landin.Platform.Path_List;
      Filters   : Landin.Platform.Path_List;
      Runner    : String;
      List_Only : Boolean;
      Verbose   : Boolean;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Meter     : Landin.Platform.Resource_Meter'Class;
      Built_For : String;
      Policy    : Landin.Diagnostics.Warning_Policy.Policy;
      Protected_Inputs : Landin.Platform.Path_List;
      Protected_Identities : Landin.Platform.Identity_List;
      Packages  : Landin.Driver.Package_Rules)
      return Landin.Driver.Outcome;

   function Execute_Tests
     (Operands  : Landin.Platform.Path_List;
      Forwarded : Landin.Platform.Path_List;
      Filters   : Landin.Platform.Path_List;
      Runner    : String;
      List_Only : Boolean;
      Verbose   : Boolean;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Meter     : Landin.Platform.Resource_Meter'Class;
      Built_For : String;
      Policy    : Landin.Diagnostics.Warning_Policy.Policy;
      Protected_Inputs : Landin.Platform.Path_List;
      Protected_Identities : Landin.Platform.Identity_List;
      Packages  : Landin.Driver.Package_Rules)
      return Landin.Driver.Outcome
   is
      Result : Landin.Driver.Outcome;
      Sources : Landin.Source.Sets.Source_Set;
      Found : Landin.Diagnostics.Diagnostic_List;
      Roots : Landin.Platform.Path_List;
      Named_Target : US.Unbounded_String;
      Named_Library : US.Unbounded_String;
      Misused : Boolean := False;
      Any_Failed : Boolean := False;
      Any_Selected : Boolean := False;
      Nowhere : Landin.Source.Position;

      --  The index Path has in Result.Named, which every diagnostic's
      --  source is made to name, so a report of several compilations
      --  says each file's path.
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
   begin
      for Text of Forwarded loop
         if Starts_With (Text, "--root=") then
            Roots.Append (After (Text, "--root="));
         elsif Starts_With (Text, "--target=") then
            Named_Target := US.To_Unbounded_String (After (Text, "--target="));
         elsif Starts_With (Text, "--library=") then
            Named_Library := US.To_Unbounded_String
              (After (Text, "--library="));
         end if;
      end loop;
      if Operands.Is_Empty then
         Refuse ("test needs a module to test: refine test DIR, a library"
           & " module such as refine test core/fault, or no operand in a"
           & " project's directory, which holds its landin.package",
           DC.Unknown_Option);
         Result.Status := Landin.Driver.Status_Misuse;
         Result.Found := Found;
         Result.Report := US.To_Unbounded_String
           (Landin.Diagnostics.Text.Render (Found, Sources));
         return Result;
      end if;

      declare
         Target_Name : constant String := US.To_String (Named_Target);
         Has_Host : constant Boolean :=
           Landin.Targets.Selection.Has_Host_Default (Built_For);
         Known_Target : constant Boolean :=
           Target_Name = ""
           or else Landin.Targets.Selection.Is_Described (Target_Name);
         Facts : constant Landin.Targets.Target_Facts :=
           (if Target_Name /= "" and then Known_Target
            then Landin.Targets.Selection.Described (Target_Name)
            elsif Has_Host
            then Landin.Targets.Selection.Host_Default (Built_For)
            else Landin.Targets.Synthetic_32);
         Firmware : constant Boolean :=
           Known_Target and then (Target_Name /= "" or else Has_Host)
           and then Landin.Targets.Is_Firmware (Facts);
         Native : constant Boolean :=
           Has_Host and then Known_Target
           and then (Target_Name = ""
             or else Facts
               = Landin.Targets.Selection.Host_Default (Built_For));
         Library : constant String :=
           (if US.Length (Named_Library) > 0 then US.To_String (Named_Library)
            else Landin.Library.Located (Host));
      begin
         for Operand of Operands loop
            declare
               Module : constant Module_Under_Test :=
                 Resolve (Operand, Roots, Library, Host);
               Tests : Test_Vectors.Vector;
               Chosen : Test_Vectors.Vector;
               Files : Natural;
               Clean : Boolean;
               Logical : constant String := US.To_String (Module.Logical);
               Directory : constant String := US.To_String (Module.Directory);
               Shape_Errors : constant Natural :=
                 Landin.Diagnostics.Count (Found);
               Syntax : Landin.Diagnostics.Diagnostic_List;
            begin
               if Module.Walk_Failed then
                  Refuse (US.To_String (Module.Problem),
                          DC.Package_Unresolved);
                  Any_Failed := True;
                  goto Next_Operand;
               elsif US.Length (Module.Problem) > 0 then
                  Refuse (US.To_String (Module.Problem), DC.Unknown_Option);
                  Misused := True;
                  goto Next_Operand;
               end if;
               Discover (Host, Directory, Tests, Files, Found, Sources, Clean,
                         Syntax);
               if Landin.Diagnostics.Count (Found) > Shape_Errors
               then
                  Any_Failed := True;
                  goto Next_Operand;
               end if;
               if Files = 0 then
                  Refuse (Logical & " has no tests: its directory "
                    & Directory & " holds no *_test.ldn file; a test is a"
                    & " routine named test_NAME in one (D6362)",
                    DC.Unknown_Option);
                  Misused := True;
                  goto Next_Operand;
               end if;
               if Clean and then Tests.Is_Empty then
                  Refuse (Logical & " has no tests: its test files declare"
                    & " no routine named test_NAME (D6362)",
                    DC.Unknown_Option);
                  Misused := True;
                  goto Next_Operand;
               end if;
               for Item of Tests loop
                  if Selected (US.To_String (Item.Name), Filters) then
                     Chosen.Append (Item);
                  end if;
               end loop;
               if not Chosen.Is_Empty or else not Clean then
                  Any_Selected := True;
               end if;
               --  A test file that does not parse may hold tests no list
               --  can name: the list is refused with what is wrong, where
               --  a run reports it from the compilation.
               if List_Only and then not Clean then
                  for Index in 1 .. Landin.Diagnostics.Count (Syntax) loop
                     Found.Append (Landin.Diagnostics.Get (Syntax, Index));
                  end loop;
                  Any_Failed := True;
                  goto Next_Operand;
               end if;
               if List_Only then
                  for Item of Chosen loop
                     US.Append (Result.Output, Logical & ": "
                       & US.To_String (Item.Name) & LF);
                  end loop;
                  goto Next_Operand;
               end if;
               if Clean and then Chosen.Is_Empty then
                  US.Append (Result.Output, Logical
                    & ": no test matches --filter" & LF);
                  goto Next_Operand;
               end if;

               declare
                  Run_Directory : US.Unbounded_String;
                  Made : Landin.Platform.Write_Status;
                  Held : Landin.Platform.Overlays.Overlay (Host'Access);
                  Request : Landin.Platform.Path_List;
                  Compiled : Landin.Driver.Outcome;
                  Removed : Landin.Platform.Remove_Status;
               begin
                  Host.Make_Private_Directory
                    ("refine-test-", Run_Directory, Made);
                  if Made /= Landin.Platform.Write_Ok then
                     Refuse ("cannot make a private directory for the test"
                       & " program under TMPDIR or /tmp",
                       DC.Unwritable_Output);
                     Any_Failed := True;
                     goto Next_Operand;
                  end if;
                  declare
                     Base : constant String := US.To_String (Run_Directory);
                     Entry_File : constant String := Base & "/entry/main.ldn";
                     Program : constant String := Base & "/tests";
                  begin
                     Held.Hold
                       (Free_Harness_Path (Host, Directory),
                        Hook_Source (if Clean then Chosen
                                     else Test_Vectors.Empty_Vector));
                     Held.Hold (Entry_File, Entry_Source (Logical, Firmware));
                     Held.Pass_Writes;
                     if US.Length (Module.Root) > 0 then
                        Request.Append
                          ("--root=" & US.To_String (Module.Root));
                     end if;
                     for Text of Forwarded loop
                        Request.Append (Text);
                     end loop;
                     Request.Append ("--emit=exe");
                     Request.Append ("-o=" & Program);
                     if Firmware then
                        Request.Append ("--firmware-entry="
                          & Firmware_Entry_Name);
                     end if;
                     Request.Append (Entry_File);
                     Compiled := Landin.Driver.Execute
                       (Request, Held, Tools, Meter, Built_For,
                        Warnings => Policy,
                        Protected_Inputs => Protected_Inputs,
                        Protected_Identities => Protected_Identities,
                        Tests_Of => Logical,
                        Packages => Packages);
                     US.Append (Result.Report, Compiled.Report);
                     for Index in 1 .. Landin.Diagnostics.Count
                                         (Compiled.Found)
                     loop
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
                                 (if Index <= Natural
                                    (Compiled.Positions.Length)
                                  then Compiled.Positions (Index)
                                  else Nowhere));
                        end;
                     end loop;
                     if Compiled.Status /= Landin.Driver.Status_Success then
                        Any_Failed := True;
                        if Compiled.Status = Landin.Driver.Status_Misuse then
                           Misused := True;
                        end if;
                     elsif not Native and then Runner = "" then
                        US.Append (Result.Output, Logical & ": built "
                          & Image (Natural (Chosen.Length)) & " test"
                          & (if Natural (Chosen.Length) = 1 then "" else "s")
                          & " for " & Landin.Targets.Name (Facts)
                          & ", not run: this compiler runs programs for "
                          & (if Has_Host then Landin.Targets.Name
                               (Landin.Targets.Selection.Host_Default
                                  (Built_For))
                             else Built_For)
                          & "; --runner=COMMAND runs the image as"
                          & " COMMAND IMAGE" & LF);
                     else
                        declare
                           Ran : Landin.Platform.Tool_Result;
                           Names : Landin.Platform.Path_List;
                           Passed : Boolean;
                           Words : Landin.Platform.Path_List;
                           Started : Positive := Runner'First;
                        begin
                           Read_File_Names
                             (Host, Landin.Driver.Source_Map_Beside (Program),
                              Library, Names);
                           --  D6367: the runner's words, split at spaces,
                           --  and the image after them.
                           for Index in Runner'Range loop
                              if Runner (Index) = ' ' then
                                 if Index > Started then
                                    Words.Append
                                      (Runner (Started .. Index - 1));
                                 end if;
                                 Started := Index + 1;
                              end if;
                           end loop;
                           if Started <= Runner'Last then
                              Words.Append (Runner (Started .. Runner'Last));
                           end if;
                           begin
                              if Words.Is_Empty then
                                 Tools.Run
                                   (Program, Landin.Platform.No_Arguments,
                                    Ran, Landin.Platform.Merged);
                              else
                                 declare
                                    Command : constant String :=
                                      Words.First_Element;
                                 begin
                                    Words.Delete_First;
                                    Words.Append (Program);
                                    Tools.Run (Command, Words, Ran,
                                               Landin.Platform.Merged);
                                 end;
                              end if;
                              if Firmware then
                                 --  D6367: firmware writes no report line,
                                 --  so the runner's status is the verdict
                                 --  of the run as a whole.
                                 declare
                                    Clean_Exit : constant Boolean :=
                                      Ran.Ended = Landin.Platform.Exited
                                      and then Ran.Exit_Code = 0;
                                    Output : constant String :=
                                      US.To_String (Ran.Output);
                                 begin
                                    US.Append (Result.Output, Logical & ": "
                                      & Image (Natural (Chosen.Length))
                                      & " test"
                                      & (if Natural (Chosen.Length) = 1
                                         then "" else "s")
                                      & " ran under " & Runner & ", which "
                                      & (case Ran.Ended is
                                            when Landin.Platform.Exited =>
                                              "exited with status "
                                              & Ada.Strings.Fixed.Trim
                                                  (Integer'Image
                                                     (Ran.Exit_Code),
                                                   Ada.Strings.Left),
                                            when Landin.Platform.Signaled =>
                                              "a signal ended",
                                            when Landin.Platform.Timed_Out =>
                                              "ran past the time limit")
                                      & (if Clean_Exit then
                                           ": every check held"
                                         else ": a check failed, which"
                                           & " stops firmware at its call"
                                           & " site, or the program"
                                           & " stopped")
                                      & LF);
                                    if Output /= ""
                                      and then (Verbose or else not Clean_Exit)
                                    then
                                       for Index in Output'Range loop
                                          if Index = Output'First
                                            or else Output (Index - 1) = LF
                                          then
                                             US.Append
                                               (Result.Output, "    | ");
                                          end if;
                                          US.Append
                                            (Result.Output, Output (Index));
                                       end loop;
                                       if Output (Output'Last) /= LF then
                                          US.Append (Result.Output, LF);
                                       end if;
                                    end if;
                                    if not Clean_Exit then
                                       Any_Failed := True;
                                    end if;
                                 end;
                                 goto Ran_Firmware;
                              end if;
                              Report_Run
                                (Logical, Chosen, US.To_String (Ran.Output),
                                 Names,
                                 (case Ran.Ended is
                                     when Landin.Platform.Exited =>
                                       (if Ran.Exit_Code in 0 | 1 then ""
                                        else "it exited with status "
                                          & Ada.Strings.Fixed.Trim
                                              (Integer'Image (Ran.Exit_Code),
                                               Ada.Strings.Left)),
                                     when Landin.Platform.Signaled =>
                                       "a signal ended it",
                                     when Landin.Platform.Timed_Out =>
                                       "it ran past the time limit and was"
                                       & " stopped"),
                                 Verbose, Result.Output, Passed);
                              if Passed and then Ran.Ended
                                = Landin.Platform.Exited
                                and then Ran.Exit_Code = 1
                              then
                                 US.Append (Result.Output, Logical
                                   & ": the program exited with status 1,"
                                   & " a failed test, which its report"
                                   & " lines do not show" & LF);
                              end if;
                              if not Passed or else Ran.Ended
                                /= Landin.Platform.Exited
                                or else Ran.Exit_Code /= 0
                              then
                                 Any_Failed := True;
                              end if;
                              <<Ran_Firmware>>
                           exception
                              when Failure : Landin.External_Tool_Failed =>
                                 Refuse ("the test program could not be run: "
                                   & Landin.Platform.Tool_Failure_Reason
                                       (Tools, Failure),
                                   DC.Unknown_Option);
                                 Any_Failed := True;
                           end;
                        end;
                     end if;
                     Host.Remove_Tree (Base, Removed);
                     if Removed = Landin.Platform.Not_Removable then
                        US.Append (Result.Report, "refine: cannot remove "
                          & Base & ": " & Host.Removal_Failure_Reason & LF);
                     end if;
                  end;
               end;
               <<Next_Operand>>
            end;
         end loop;
      end;

      if not Filters.Is_Empty and then not Any_Selected
        and then not Misused and then not Any_Failed
      then
         Refuse ("no test matches --filter in "
           & (if Natural (Operands.Length) = 1 then "the module"
              else "any of the modules")
           & "; refine test --list names them (D6366)",
           DC.Unknown_Option);
         Misused := True;
      end if;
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
   end Execute_Tests;

   function Execute
     (Operands  : Landin.Platform.Path_List;
      Forwarded : Landin.Platform.Path_List;
      Filters   : Landin.Platform.Path_List;
      Runner    : String;
      List_Only : Boolean;
      Verbose   : Boolean;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Meter     : Landin.Platform.Resource_Meter'Class;
      Built_For : String;
      Policy    : Landin.Diagnostics.Warning_Policy.Policy;
      Protected_Inputs : Landin.Platform.Path_List :=
        Landin.Platform.No_Arguments;
      Protected_Identities : Landin.Platform.Identity_List :=
        Landin.Platform.Identity_Vectors.Empty_Vector;
      Profile   : String := "")
      return Landin.Driver.Outcome
   is
      package M renames Landin.Manifests;
      Sources : Landin.Source.Sets.Source_Set;
      Found : Landin.Diagnostics.Diagnostic_List;
      Project : M.Project;
      Status : M.Load_Status;
      Problem : US.Unbounded_String;

      --  A refusal of the project, rendered from its manifests.
      function Refused (Code : Natural) return Landin.Driver.Outcome;
      function Refused (Code : Natural) return Landin.Driver.Outcome is
         Outcome : Landin.Driver.Outcome;
      begin
         Outcome.Status := Code;
         Outcome.Found := Found;
         Outcome.Report := US.To_Unbounded_String
           (Landin.Diagnostics.Text.Render (Found, Sources));
         for Index in 1 .. Landin.Diagnostics.Count (Found) loop
            declare
               use type Landin.Source.Source_Id;
               --  Keep one controlled diagnostic alive across both the
               --  span check and the position lookup.
               Item : constant Landin.Diagnostics.Diagnostic :=
                 Landin.Diagnostics.Get (Found, Index);
               Label : constant Landin.Diagnostics.Label :=
                 Landin.Diagnostics.Primary (Item);
               Id : constant Landin.Source.Source_Id :=
                 Landin.Diagnostics.Source_Of (Label);
               Span : constant Landin.Source.Span :=
                 Landin.Diagnostics.Span_Of (Label);
            begin
               if Id /= Landin.Source.No_Source
                 and then Natural (Outcome.Named.Length) < Natural (Id)
               then
                  for Named in Natural (Outcome.Named.Length) + 1
                    .. Natural (Id)
                  loop
                     Outcome.Named.Append (Landin.Source.Name
                       (Sources.Get (Landin.Source.Source_Id (Named))));
                  end loop;
               end if;
               Outcome.Positions.Append
                 ((if Id /= Landin.Source.No_Source
                     and then Landin.Source.Is_Valid (Sources.Get (Id), Span)
                   then Landin.Source.Position_Of
                     (Sources.Get (Id), Span.First)
                   else (others => <>)));
            end;
         end loop;
         return Outcome;
      end Refused;

      procedure Refuse (Message : String);
      procedure Refuse (Message : String) is
      begin
         Found.Append
           (Landin.Diagnostics.Make
              (Code => DC.Code (DC.Unknown_Option),
               Level => Landin.Diagnostics.Error,
               Source => Landin.Source.No_Source,
               Where => Landin.Source.Empty_Span, Message => Message));
      end Refuse;
   begin
      --  D6374: in a project's directory, the project's packages, options
      --  and profile are the tests' too.
      if not Host.Exists (Landin.Paths.Manifest_Name)
        or else Host.Is_Directory (Landin.Paths.Manifest_Name)
      then
         if Profile /= "" then
            Refuse ("--profile=" & Profile & " names a profile of a"
              & " landin.package, and the working directory holds none");
            return Refused (Landin.Driver.Status_Misuse);
         end if;
         return Execute_Tests
           (Operands, Forwarded, Filters, Runner, List_Only, Verbose, Host,
            Tools, Meter, Built_For, Policy, Protected_Inputs,
            Protected_Identities, Landin.Driver.No_Packages);
      end if;
      Landin.Package_Locks.Load
        (Host, ".", Built_For, Sources, Found, Project, Status, Problem);
      case Status is
         when M.Missing =>
            Refuse (US.To_String (Problem));
            return Refused (Landin.Driver.Status_Misuse);
         when M.Refused =>
            return Refused (Landin.Driver.Status_Reported);
         when M.Read => null;
      end case;
      declare
         Profile_Found : Boolean;
         Chosen : constant M.Profile :=
           M.Profile_Of (Project, Profile, Profile_Found);
         Merged : Landin.Platform.Path_List;
         Modules : Landin.Platform.Path_List := Operands;
         Rules : Landin.Driver.Package_Rules := M.Rules (Project);
      begin
         if not Profile_Found then
            Refuse ("no profile " & Profile & " in "
              & Landin.Paths.Manifest_Name & ", which declares "
              & M.Profile_Names (Project));
            return Refused (Landin.Driver.Status_Misuse);
         end if;
         for Text of Forwarded loop
            if Starts_With (Text, "--root=") then
               Merged.Append (Text);
            end if;
         end loop;
         for Text of M.Roots (Project) loop
            Merged.Append (Text);
         end loop;
         for Text of M.Options (Project, Chosen, Forwarded) loop
            Merged.Append (Text);
         end loop;
         --  The entry is the run's own, which belongs to no package.
         Rules.Entry_Package := US.Null_Unbounded_String;
         if Modules.Is_Empty then
            declare
               Found_Modules : Landin.Platform.Path_List;
               Complete : Boolean;
               Why : US.Unbounded_String;
            begin
               Landin.Commands.Building.Find_Modules
                 (Host, ".", True, Found_Modules, Complete, Why);
               if not Complete then
                  Found.Append
                    (Landin.Diagnostics.Make
                       (Code => DC.Code (DC.Package_Unresolved),
                        Level => Landin.Diagnostics.Error,
                        Source => Project.Packages.First_Element.Source,
                        Where => Project.Packages.First_Element.Name_Span,
                        Message => US.To_String (Why)));
                  return Refused (Landin.Driver.Status_Reported);
               end if;
               --  Each by its directory, `./core/test` and not the
               --  library's `core/test` (D6374).
               for Module of Found_Modules loop
                  Modules.Append
                    (if Module = "." then "." else "./" & Module);
               end loop;
            end;
            if Modules.Is_Empty then
               Refuse ("test needs a module to test, and no directory of "
                 & US.To_String (Project.Packages.First_Element.Name)
                 & " holds a *_test.ldn file (D6362)");
               return Refused (Landin.Driver.Status_Misuse);
            end if;
         end if;
         return Execute_Tests
           (Modules, Merged, Filters,
            (if Runner = "" then US.To_String (Chosen.Runner) else Runner),
            List_Only, Verbose, Host, Tools, Meter, Built_For, Policy,
            Protected_Inputs, Protected_Identities, Rules);
      end;
   end Execute;

end Landin.Commands.Testing;
