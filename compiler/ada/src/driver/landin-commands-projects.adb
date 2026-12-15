with Ada.Containers.Vectors;
with Ada.Strings.Fixed;
with Ada.Strings.Maps;

with Landin.Commands.Fetching;
with Landin.Diagnostics;
with Landin.Diagnostics.Catalogue;
with Landin.Diagnostics.Text;
with Landin.Manifests;
with Landin.Package_Locks;
with Landin.Package_Names;
with Landin.Package_Versions;
with Landin.Paths;
with Landin.Source;
with Landin.Source.Sets;
with Landin.Tokens.Lexer;

package body Landin.Commands.Projects is

   package US renames Ada.Strings.Unbounded;
   package DC renames Landin.Diagnostics.Catalogue;
   package M renames Landin.Manifests;
   package L renames Landin.Package_Locks;
   package PV renames Landin.Package_Versions;

   use type Landin.Manifests.Load_Status;
   use type Landin.Platform.Move_Status;
   use type Landin.Platform.Read_Status;
   use type Landin.Platform.Write_Status;
   use type US.Unbounded_String;

   LF : constant Character := ASCII.LF;
   CR : constant Character := ASCII.CR;

   Manifest_Name : constant String := Landin.Paths.Manifest_Name;
   Private_Name : constant String := ".landin";

   --  A package's name is one word of its landin.package, and a program's
   --  the most M.Is_Program_Name takes.
   Most_Name : constant := 255;
   Most_Program : constant := 64;

   function Starts_With (Text, Prefix : String) return Boolean
     is (Text'Length >= Prefix'Length
         and then Text (Text'First .. Text'First + Prefix'Length - 1)
           = Prefix);

   --  The operand as a directory: "." for none, a final `/` left out.
   function Directory_Of (Named : String) return String
     is (if Named = "" then "."
         elsif Named'Length > 1 and then Named (Named'Last) = '/'
         then Named (Named'First .. Named'Last - 1)
         else Named);

   --  Whether Path goes back with `..` past a directory it names, as
   --  `link/../new` does.  The driver joins paths as they are written, so
   --  `link/../new` is `new`, while the host, following link, finds the
   --  `new` beside where link leads; such a directory is refused rather
   --  than read as one and written as the other.
   function Goes_Back_Past_A_Name (Path : String) return Boolean;
   function Goes_Back_Past_A_Name (Path : String) return Boolean is
      First : Positive := Path'First;
      Named : Boolean := False;
   begin
      for Position in Path'First .. Path'Last + 1 loop
         if Position > Path'Last or else Path (Position) = '/' then
            declare
               Segment : constant String := Path (First .. Position - 1);
            begin
               if Segment = ".." then
                  if Named then
                     return True;
                  end if;
               elsif Segment not in "" | "." then
                  Named := True;
               end if;
            end;
            First := Position + 1;
         end if;
      end loop;
      return False;
   end Goes_Back_Past_A_Name;

   function Back_Past_A_Name (Path, Command : String) return String
     is (Path & " goes back with .. past a directory it names, and a link"
         & " there would lead elsewhere than the path reads; refine "
         & Command & " takes a directory named without a .. after a name");

   --  A command's refusals and output made into its outcome, as `refine
   --  fetch` makes its own.
   procedure Finish
     (Result  : in out Landin.Driver.Outcome;
      Found   : Landin.Diagnostics.Diagnostic_List;
      Sources : Landin.Source.Sets.Source_Set;
      Misused : Boolean;
      Failed  : Boolean);
   procedure Finish
     (Result  : in out Landin.Driver.Outcome;
      Found   : Landin.Diagnostics.Diagnostic_List;
      Sources : Landin.Source.Sets.Source_Set;
      Misused : Boolean;
      Failed  : Boolean) is
   begin
      if Landin.Diagnostics.Count (Found) > 0 then
         Result.Report := US.To_Unbounded_String
           (Landin.Diagnostics.Text.Render (Found, Sources));
         Result.Found := Found;
         for Index in 1 .. Landin.Diagnostics.Count (Found) loop
            declare
               use type Landin.Source.Source_Id;
               Label : constant Landin.Diagnostics.Label :=
                 Landin.Diagnostics.Primary
                   (Landin.Diagnostics.Get (Found, Index));
               Id : constant Landin.Source.Source_Id :=
                 Landin.Diagnostics.Source_Of (Label);
            begin
               if Id /= Landin.Source.No_Source
                 and then Natural (Result.Named.Length) < Natural (Id)
               then
                  for Named in Natural (Result.Named.Length) + 1
                    .. Natural (Id)
                  loop
                     Result.Named.Append (Landin.Source.Name
                       (Sources.Get (Landin.Source.Source_Id (Named))));
                  end loop;
               end if;
               Result.Positions.Append
                 ((if Id /= Landin.Source.No_Source
                     and then Landin.Source.Is_Valid
                       (Sources.Get (Id), Landin.Diagnostics.Span_Of (Label))
                   then Landin.Source.Position_Of
                     (Sources.Get (Id),
                      Landin.Diagnostics.Span_Of (Label).First)
                   else (others => <>)));
            end;
         end loop;
      end if;
      Result.Status :=
        (if Misused then Landin.Driver.Status_Misuse
         elsif Failed or else Landin.Diagnostics.Has_Errors (Found)
         then Landin.Driver.Status_Reported
         else Landin.Driver.Status_Success);
   end Finish;

   --  A refusal with no place in a file, the misuse status's.
   procedure Refuse_In
     (Found : in out Landin.Diagnostics.Diagnostic_List; Message : String);
   procedure Refuse_In
     (Found : in out Landin.Diagnostics.Diagnostic_List; Message : String) is
   begin
      Found.Append
        (Landin.Diagnostics.Make
           (Code => DC.Code (DC.Unknown_Option),
            Level => Landin.Diagnostics.Error,
            Source => Landin.Source.No_Source,
            Where => Landin.Source.Empty_Span, Message => Message));
   end Refuse_In;

   ------------------------------------------------------------------
   --  refine init
   ------------------------------------------------------------------

   function Manifest_Text
     (Name, Short : String; Program : Boolean) return String
   is ("-- The package " & Name & ". docs/commands.md says what each"
       & " statement" & LF
       & "-- means: refine build builds it, refine test runs its tests,"
       & " and" & LF
       & "-- refine add adds a package it needs." & LF
       & "package  " & Name & LF
       & "kind     " & (if Program then "program" else "library") & LF
       & (if Program then "program  " & Short & "  cmd/" & Short & LF
          else ""));

   function Module_Text (Name : String) return String
   is ("--  What the package says, in a module of its own so that a test"
       & LF & "--  can check it." & LF
       & "public line: () -> (result: []u8) =" & LF
       & "    result = ""hello from " & Name & """" & LF
       & "end line" & LF);

   function Test_Text (Name : String) return String
   is ("--  refine test runs each test_ routine of this file, which no other"
       & LF & "--  command reads." & LF
       & "import core/test" & LF & LF
       & "test_line: (inout each: test.case) -> none =" & LF
       & "    test.equal_bytes(each, line(), ""hello from " & Name & """)"
       & LF & "end test_line" & LF);

   function Main_Text (Name : String) return String
   is ("--  The program refine build makes: it prints the greeting and"
       & " returns 0." & LF
       & "import core/io" & LF
       & "import hosted/blocking" & LF
       & "import " & Name & "/" & Module_Name & LF & LF
       & "public main: () -> (code: i32) =" & LF
       & "    host := blocking.new()" & LF
       & "    line := " & Module_Name & ".line()" & LF
       & "    io.write_format(host, io.out(host), ""{}\n"","
       & " [any(addr line)]) else none" & LF
       & "    code = 0" & LF
       & "end main" & LF);

   function Initialize
     (Operands : Landin.Platform.Path_List;
      Kind     : String;
      Host     : Landin.Platform.Filesystem'Class)
      return Landin.Driver.Outcome
   is
      Result : Landin.Driver.Outcome;
      Found : Landin.Diagnostics.Diagnostic_List;
      Sources : Landin.Source.Sets.Source_Set;
      Misused : Boolean := False;
      Name : constant String :=
        (if Operands.Is_Empty then "" else Operands.First_Element);
      Directory : constant String :=
        Directory_Of (if Natural (Operands.Length) > 1
                      then Operands (2) else "");
      Program : constant Boolean := Kind /= "library";
      Slash : constant Natural := Ada.Strings.Fixed.Index (Name, "/");
      Short : constant String :=
        (if Slash = 0 then Name else Name (Slash + 1 .. Name'Last));

      procedure Refuse (Message : String);
      procedure Refuse (Message : String) is
      begin
         Refuse_In (Found, Message);
         Misused := True;
      end Refuse;

      --  What is written, below Directory, in this order; the directories
      --  made for it first, a parent before its child.
      Files, Texts, Directories : Landin.Platform.Path_List;

      function Under (Below : String) return String
        is (M.Joined (Directory, Below));

      --  The directory as a sentence names it.
      Named : constant String :=
        (if Directory = "." then "the working directory" else Directory);
   begin
      if Landin.Package_Names.Package_Name_Problem (Name) /= "" then
         Refuse (Name & " is no package name: "
           & Landin.Package_Names.Package_Name_Problem (Name)
           & "; a package is named OWNER/NAME, as refine init me/hello"
           & " names one");
      elsif Name'Length > Most_Name then
         Refuse ("a package's name is at most" & Natural'Image (Most_Name)
           & " bytes, one word of its landin.package, and " & Name (Name'First
             .. Name'First + 15) & "... is" & Natural'Image (Name'Length));
      elsif Landin.Tokens.Lexer.Is_Reserved (Name (Name'First .. Slash - 1))
        or else Landin.Tokens.Lexer.Is_Reserved (Short)
      then
         Refuse ((if Landin.Tokens.Lexer.Is_Reserved
                    (Name (Name'First .. Slash - 1))
                  then Name (Name'First .. Slash - 1) else Short)
           & " is a reserved word [1760], and the starter's import "
           & Name & "/" & Module_Name & " could not be written; choose"
           & " another name");
      elsif Program and then Short'Length > Most_Program then
         Refuse ("a program's name is at most" & Natural'Image (Most_Program)
           & " bytes, so that its executable is named alike on every host,"
           & " and " & Short & " is" & Natural'Image (Short'Length)
           & "; choose a shorter NAME, or start a library with"
           & " --kind=library");
      elsif Program and then not M.Is_Program_Name (Short) then
         Refuse (Short & " is a Windows device's name, so it cannot name"
           & " the program's executable on every host; choose another NAME,"
           & " or start a library with --kind=library");
      elsif Goes_Back_Past_A_Name (Directory) then
         Refuse (Back_Past_A_Name (Directory, "init"));
      end if;
      if Misused then
         Finish (Result, Found, Sources, True, False);
         return Result;
      end if;

      --  The manifest it writes is one refine reads, checked as every
      --  other is before anything is written.
      declare
         Parsed : M.Manifest;
         Valid : Boolean;
      begin
         M.Parse (Manifest_Text (Name, Short, Program),
                  M.Joined (Directory, Manifest_Name), Sources, Found, Parsed,
                  Valid);
         if not Valid then
            Refuse ("the landin.package refine init would write for " & Name
              & " is out of form, as above; nothing was written");
            Finish (Result, Found, Sources, True, False);
            return Result;
         end if;
      end;

      Files.Append (Manifest_Name);
      Texts.Append (Manifest_Text (Name, Short, Program));
      Directories.Append (Module_Name);
      Files.Append (Module_Name & "/" & Module_Name & ".ldn");
      Texts.Append (Module_Text (Name));
      Files.Append (Module_Name & "/" & Module_Name & "_test.ldn");
      Texts.Append (Test_Text (Name));
      if Program then
         Directories.Append ("cmd");
         Directories.Append ("cmd/" & Short);
         Files.Append ("cmd/" & Short & "/main.ldn");
         Texts.Append (Main_Text (Name));
      end if;

      --  Nothing is written while anything stands in the way.
      declare
         Taken : US.Unbounded_String;
         Count : Natural := 0;

         procedure Take (Below, Why : String);
         procedure Take (Below, Why : String) is
         begin
            Count := Count + 1;
            US.Append (Taken, (if Count = 1 then "" else ", ") & Below
              & (if Why = "" then "" else " (" & Why & ")"));
         end Take;
      begin
         if Host.Is_Link (Directory) and then not Host.Exists (Directory)
         then
            Refuse (Directory & " is a link that leads nowhere; refine init"
              & " writes into a directory that is there, or makes one");
         elsif Host.Exists (Directory)
           and then not Host.Is_Directory (Directory)
         then
            Refuse (Directory & " is there and is no directory; refine init"
              & " writes the package into a directory");
         elsif Host.Exists (Directory) then
            for Below of Directories loop
               if Host.Is_Link (Under (Below)) then
                  Take (Below, "a link");
               elsif Host.Exists (Under (Below))
                 and then not Host.Is_Directory (Under (Below))
               then
                  Take (Below, "no directory");
               end if;
            end loop;
            for Below of Files loop
               if Host.Is_Link (Under (Below)) then
                  Take (Below, "a link");
               elsif Host.Exists (Under (Below)) then
                  Take (Below, "");
               end if;
            end loop;
            if Host.Is_Link (Under (Private_Name)) then
               Take (Private_Name, "a link");
            elsif Host.Exists (Under (Private_Name))
              and then not Host.Is_Directory (Under (Private_Name))
            then
               Take (Private_Name, "no directory");
            end if;
            if Count > 0 then
               Refuse ("refine init writes only what is not there, and "
                 & Named & " holds " & US.To_String (Taken)
                 & "; nothing was written: start the package in another"
                 & " directory, or move "
                 & (if Count = 1 then "that" else "those") & " away");
            end if;
         end if;
      end;
      if Misused then
         Finish (Result, Found, Sources, True, False);
         return Result;
      end if;

      --  Each file staged in a .landin/init/ init made itself, created
      --  where nothing was, then moved into place without replacing
      --  anything, while init holds .landin/ as a fetch does.  A failure
      --  takes back only what init made: the files it moved, while they
      --  still say what it wrote, and the directories it made, each
      --  removed only while it is empty, in one step.
      declare
         Made_Directory : Boolean := False;
         Made_Private : Boolean := False;
         Private_Place : constant String := Under (Private_Name);
         Stage : constant String := M.Joined (Private_Place, "init");
         Made_Stage : Boolean := False;
         Hold : Integer := -1;
         Made_Below : Landin.Platform.Path_List;
         Moved_Files, Moved_Texts, Staged_Files : Landin.Platform.Path_List;
         Write : Landin.Platform.Write_Status;
         Moved : Landin.Platform.Move_Status;
         Removed : Landin.Platform.Remove_Status;
         There : Boolean;
         Why : US.Unbounded_String;
         Failed_At : US.Unbounded_String;

         function Staged (Index : Positive) return String
           is (M.Joined (Stage, Ada.Strings.Fixed.Trim
                           (Natural'Image (Index), Ada.Strings.Both)));

         --  Path made a directory: True when this call made it, False when
         --  a directory, not a link, was already there; Failed_At set
         --  otherwise.
         function Made (Path : String) return Boolean;
         function Made (Path : String) return Boolean is
         begin
            Host.Make_New_Directory (Path, Write);
            if Write = Landin.Platform.Write_Ok then
               return True;
            elsif Host.Is_Directory (Path) and then not Host.Is_Link (Path)
            then
               return False;
            end if;
            Failed_At := US.To_Unbounded_String ("cannot make " & Path);
            return False;
         end Made;

         --  The directories init made for staging removed while empty,
         --  .landin/ before the hold on it is given up.
         procedure Release;
         procedure Release is
         begin
            if Made_Stage then
               Host.Remove_Empty_Directory (Stage, Removed);
            end if;
            if Made_Private then
               Host.Remove_Empty_Directory (Private_Place, Removed);
            end if;
            if Hold >= 0 then
               Host.Unlock_Output (Hold);
               Hold := -1;
            end if;
         end Release;

         procedure Take_Back;
         procedure Take_Back is
            Now : US.Unbounded_String;
            Read : Landin.Platform.Read_Status;
         begin
            for Index in reverse 1 .. Natural (Moved_Files.Length) loop
               Host.Read_File (Moved_Files (Index), Now, Read);
               if Read = Landin.Platform.Read_Ok
                 and then not Host.Is_Link (Moved_Files (Index))
                 and then US.To_String (Now) = Moved_Texts (Index)
               then
                  Host.Remove_File (Moved_Files (Index), Removed);
               end if;
            end loop;
            for Each of Staged_Files loop
               Host.Remove_File (Each, Removed);
            end loop;
            for Index in reverse 1 .. Natural (Made_Below.Length) loop
               Host.Remove_Empty_Directory (Made_Below (Index), Removed);
            end loop;
            Release;
            if Made_Directory then
               Host.Remove_Empty_Directory (Directory, Removed);
            end if;
         end Take_Back;
      begin
         if not Host.Is_Directory (Directory) then
            Made_Directory := Made (Directory);
            if Failed_At /= US.Null_Unbounded_String then
               Refuse ("cannot make " & Directory & "; refine init makes the"
                 & " package's directory when its parent is there");
               Finish (Result, Found, Sources, Misused, False);
               return Result;
            end if;
         end if;
         Made_Private := Made (Private_Place);
         if Failed_At = US.Null_Unbounded_String then
            Host.Lock_Output
              (M.Joined (Private_Place, Fetching.Hold_Name), Hold);
            if Hold < 0 then
               Failed_At := US.To_Unbounded_String
                 ("cannot hold " & Private_Place & ", where refine init"
                  & " stages what it writes, against a fetch");
            else
               Host.Make_New_Directory (Stage, Write);
               if Write = Landin.Platform.Write_Ok then
                  Made_Stage := True;
               elsif Host.Exists (Stage) or else Host.Is_Link (Stage) then
                  Failed_At := US.To_Unbounded_String
                    (Stage & ", which an earlier refine init left, is in"
                     & " the way; refine init removes nothing it did not"
                     & " make: look at it, remove it and run refine init"
                     & " again");
               else
                  Failed_At := US.To_Unbounded_String ("cannot make " & Stage);
               end if;
            end if;
         end if;
         if Failed_At = US.Null_Unbounded_String then
            for Index in 1 .. Natural (Files.Length) loop
               Host.Create_New_File
                 (Staged (Index), Texts (Index), Write, There, Why);
               if Write /= Landin.Platform.Write_Ok then
                  Failed_At := US.To_Unbounded_String
                    ("cannot write " & Files (Index) & " into " & Stage
                     & ": " & US.To_String (Why)
                     & (if There then ", which init did not put there"
                        else ""));
                  exit;
               end if;
               Staged_Files.Append (Staged (Index));
            end loop;
         end if;
         if Failed_At = US.Null_Unbounded_String then
            for Below of Directories loop
               if Made (Under (Below)) then
                  Made_Below.Append (Under (Below));
               end if;
               exit when Failed_At /= US.Null_Unbounded_String;
            end loop;
         end if;
         if Failed_At = US.Null_Unbounded_String then
            for Index in 1 .. Natural (Files.Length) loop
               --  Only a move that cannot replace: a filesystem with no
               --  hard links, as FAT is, has none, and init refuses there
               --  rather than risk replacing a file that arrived.
               Host.Move_File (Staged (Index), Under (Files (Index)), Moved);
               if Moved /= Landin.Platform.Moved then
                  Failed_At := US.To_Unbounded_String
                    ("cannot move " & Files (Index) & " into place in "
                     & Directory
                     & (if Host.Exists (Under (Files (Index)))
                          or else Host.Is_Link (Under (Files (Index)))
                        then ", where it is there now, and refine init"
                          & " replaces nothing"
                        else ", since refine init moves a file only where"
                          & " the move cannot replace one, which a"
                          & " filesystem without hard links, as FAT is,"
                          & " cannot do"));
                  exit;
               end if;
               Moved_Files.Append (Under (Files (Index)));
               Moved_Texts.Append (Texts (Index));
               Staged_Files.Delete_First;
            end loop;
         end if;
         if Failed_At /= US.Null_Unbounded_String then
            Take_Back;
            Refuse (US.To_String (Failed_At) & "; refine init took back what"
              & " it wrote" & (if Made_Directory then ""
                               else " in " & Named));
            Finish (Result, Found, Sources, Misused, False);
            return Result;
         end if;
         Release;
      end;

      US.Append (Result.Output, "started " & (if Program then "program"
        else "library") & " package " & Name & " in " & Named & ":"
        & LF);
      for Below of Files loop
         US.Append (Result.Output, "  " & Below & LF);
      end loop;
      US.Append (Result.Output,
        (if Directory = "." then "" else "cd " & Directory & ", then ")
        & (if Program
           then "refine build makes .landin/build/default/" & Short
             & " and refine test runs greeting's test"
           else "refine build checks the module and refine test runs its"
             & " test")
        & LF);
      Finish (Result, Found, Sources, Misused, False);
      return Result;
   end Initialize;

   ------------------------------------------------------------------
   --  refine add
   ------------------------------------------------------------------

   --  One line of a landin.package: where it is, its terminator, and its
   --  words before a comment.
   type Word is record
      First, Last : Positive;
   end record;
   type Word_List is array (1 .. 16) of Word;

   type Line is record
      First, Last : Natural := 0;
      --  The terminator's first byte, past Last: LF, or CR of CR LF; or
      --  past the text when the line has none.
      Ending : Natural := 0;
      Words : Word_List := [others => (1, 1)];
      Count : Natural := 0;
      Top : Boolean := True;
   end record;

   package Line_Vectors is new Ada.Containers.Vectors (Positive, Line);

   procedure Edit_Needs
     (Text    : String;
      Need    : String;
      Version : String;
      Result  : out US.Unbounded_String;
      Changed : out Boolean;
      Said    : out US.Unbounded_String)
   is
      Remote : constant Boolean := Version /= "";
      Position : Natural := Text'First;
      --  On the heap, since a landin.package of short lines has many.
      Lines : Line_Vectors.Vector;
      Count : Natural := 0;
      In_Profile : Boolean := False;
      Crlf : Boolean := False;

      function Spelled (Of_Line : Line; Which : Positive) return String
        is (Text (Of_Line.Words (Which).First .. Of_Line.Words (Which).Last));
   begin
      Changed := False;
      Result := US.To_Unbounded_String (Text);
      Said := US.Null_Unbounded_String;
      --  A byte-order mark is no part of the first line.
      if Text'Length >= 3
        and then Text (Text'First .. Text'First + 2)
          = Character'Val (16#EF#) & Character'Val (16#BB#)
            & Character'Val (16#BF#)
      then
         Position := Text'First + 3;
      end if;
      while Position <= Text'Last loop
         declare
            Current : Line;
            Index : Natural;
         begin
            Current.First := Position;
            Current.Last := Position - 1;
            while Current.Last < Text'Last
              and then Text (Current.Last + 1) /= LF
            loop
               Current.Last := Current.Last + 1;
            end loop;
            Current.Ending := Current.Last + 1;
            Position := Current.Last + 2;
            if Current.Last >= Current.First and then Text (Current.Last) = CR
            then
               Current.Last := Current.Last - 1;
               Current.Ending := Current.Last + 1;
               if Current.Ending + 1 <= Text'Last then
                  Crlf := True;
               end if;
            end if;
            Index := Current.First;
            while Index <= Current.Last loop
               if Text (Index) in ' ' | ASCII.HT then
                  Index := Index + 1;
               else
                  declare
                     First : constant Positive := Index;
                  begin
                     while Index <= Current.Last
                       and then Text (Index) not in ' ' | ASCII.HT
                     loop
                        Index := Index + 1;
                     end loop;
                     exit when Starts_With (Text (First .. Index - 1), "--");
                     if Current.Count < Word_List'Last then
                        Current.Count := Current.Count + 1;
                        Current.Words (Current.Count) := (First, Index - 1);
                     end if;
                  end;
               end if;
            end loop;
            if Current.Count > 0 then
               if In_Profile then
                  Current.Top := False;
                  if Spelled (Current, 1) = "end" then
                     In_Profile := False;
                  end if;
               elsif Spelled (Current, 1) = "profile" then
                  Current.Top := False;
                  In_Profile := True;
               end if;
            end if;
            Count := Count + 1;
            Lines.Append (Current);
         end;
      end loop;

      --  The line there already.
      for Index in 1 .. Count loop
         declare
            Current : constant Line := Lines (Index);
         begin
            if Current.Top and then Current.Count >= 2
              and then Spelled (Current, 1) = "needs"
            then
               if Remote and then Current.Count = 3
                 and then Spelled (Current, 2) = Need
               then
                  if Spelled (Current, 3) = Version then
                     Said := US.To_Unbounded_String
                       ("already needs " & Need & " " & Version);
                  else
                     Result := US.To_Unbounded_String
                       (Text (Text'First .. Current.Words (3).First - 1)
                        & Version
                        & Text (Current.Words (3).Last + 1 .. Text'Last));
                     Changed := True;
                     Said := US.To_Unbounded_String
                       ("changed needs " & Need & " from "
                        & Spelled (Current, 3) & " to " & Version);
                  end if;
                  return;
               elsif not Remote and then Current.Count = 2
                 and then M.Joined (".", Spelled (Current, 2))
                   = M.Joined (".", Need)
               then
                  Said := US.To_Unbounded_String
                    ("already needs " & Spelled (Current, 2));
                  return;
               end if;
            end if;
         end;
      end loop;

      --  A new line after the last top-level needs line, or else after the
      --  last statement before the first profile.
      declare
         After : Natural := 0;
         Is_Needs : Boolean := False;
      begin
         for Index in 1 .. Count loop
            if Lines (Index).Top and then Lines (Index).Count > 0
              and then Spelled (Lines (Index), 1) = "needs"
            then
               After := Index;
               Is_Needs := True;
            end if;
         end loop;
         if After = 0 then
            --  The last top-level statement before the first profile.
            for Index in 1 .. Count loop
               exit when Lines (Index).Count > 0
                 and then not Lines (Index).Top;
               if Lines (Index).Count >= 2 then
                  After := Index;
               end if;
            end loop;
         end if;
         if After = 0 then
            After := Count;
         end if;
         declare
            Reference : constant Line := Lines (After);
            Indent : constant String :=
              (if Reference.Count >= 1
               then Text (Reference.First .. Reference.Words (1).First - 1)
               else "");
            Gap : constant String :=
              (if Reference.Count < 2 then " "
               elsif Is_Needs
               then Text (Reference.Words (1).Last + 1
                          .. Reference.Words (2).First - 1)
               elsif (for some Letter of Text (Reference.Words (1).Last + 1
                                              .. Reference.Words (2).First
                                                   - 1)
                      => Letter = ASCII.HT)
               then Text (Reference.Words (1).Last + 1
                          .. Reference.Words (2).First - 1)
               else [1 .. Integer'Max
                       (1, Reference.Words (2).First
                             - Reference.Words (1).First - 5) => ' ']);
            Inner : constant String :=
              (if Is_Needs and then Reference.Count >= 3
               then Text (Reference.Words (2).Last + 1
                          .. Reference.Words (3).First - 1)
               else " ");
            Ending : constant String := (if Crlf then CR & LF else [LF]);
            New_Line : constant String := Indent & "needs" & Gap & Need
              & (if Remote then Inner & Version else "");
            --  A last line ended by a CR alone, which the manifest's
            --  reader takes as the end of that line, has no terminator
            --  here: an LF after that CR makes it one.
            Bare_Cr : constant Boolean :=
              Reference.Ending = Text'Last and then Text (Text'Last) = CR;
            Has_End : constant Boolean :=
              Reference.Ending <= Text'Last and then not Bare_Cr;
            Insert_At : constant Natural :=
              (if not Has_End then Text'Last + 1
               elsif Text (Reference.Ending) = CR
               then Reference.Ending + 2
               else Reference.Ending + 1);
         begin
            if Count = 0 then
               Result := US.To_Unbounded_String
                 (Text & New_Line & Ending);
            elsif Has_End then
               Result := US.To_Unbounded_String
                 (Text (Text'First .. Insert_At - 1) & New_Line & Ending
                  & Text (Insert_At .. Text'Last));
            elsif Bare_Cr then
               Result := US.To_Unbounded_String
                 (Text & LF & New_Line & Ending);
            else
               Result := US.To_Unbounded_String
                 (Text & Ending & New_Line & Ending);
            end if;
            Changed := True;
            Said := US.To_Unbounded_String
              ("added needs " & Need & (if Remote then " " & Version else ""));
         end;
      end;
   end Edit_Needs;

   function Add
     (Operands  : Landin.Platform.Path_List;
      Project   : String;
      Verbose   : Boolean;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Built_For : String) return Landin.Driver.Outcome
   is
      Result : Landin.Driver.Outcome;
      Found : Landin.Diagnostics.Diagnostic_List;
      Sources : Landin.Source.Sets.Source_Set;
      Misused, Failed : Boolean := False;
      Directory : constant String := Directory_Of (Project);
      Manifest_Path : constant String := M.Joined (Directory, Manifest_Name);
      Private_Place : constant String := M.Joined (Directory, Private_Name);
      Staged_New : constant String :=
        M.Joined (Private_Place, Manifest_Name & ".new");
      Staged_Old : constant String :=
        M.Joined (Private_Place, Manifest_Name & ".old");
      Need : constant String :=
        (if Operands.Is_Empty then "" else Operands.First_Element);
      Given : constant String :=
        (if Natural (Operands.Length) > 1 then Operands (2) else "");
      Remote : constant Boolean :=
        PV.Is_Location (Need) or else
        (Ada.Strings.Fixed.Index (Need, "/") /= 0
         and then not Starts_With (Need, ".")
         and then not Starts_With (Need, "/")
         and then Ada.Strings.Fixed.Index
           (Need (Need'First .. Ada.Strings.Fixed.Index (Need & "/", "/")
                                  - 1), ".") /= 0);
      Old_Text : US.Unbounded_String;
      Version : US.Unbounded_String := US.To_Unbounded_String (Given);

      procedure Refuse (Message : String);
      procedure Refuse (Message : String) is
      begin
         Refuse_In (Found, Message);
         Misused := True;
      end Refuse;

      --  All add decides and writes, under the hold on .landin/.
      procedure Held;
      procedure Held is
         New_Text, Said : US.Unbounded_String;
         Changed : Boolean;
         Parsed : M.Manifest;
         Valid : Boolean;
         Staged : Boolean := False;
         Write : Landin.Platform.Write_Status;
         Moved : Landin.Platform.Move_Status;
         Removed : Landin.Platform.Remove_Status;
         Read : Landin.Platform.Read_Status;
         There : Boolean;
         Backup_Changed : Boolean := False;
         Why : US.Unbounded_String;
      begin
         --  The manifest as it is now that add holds .landin/.
         if Host.Is_Link (Manifest_Path)
           or else not Host.Is_Regular_File (Manifest_Path)
         then
            Refuse (Manifest_Path & " changed while refine add waited to"
              & " hold " & Private_Place & ", and is no file of its own"
              & " now; nothing was added");
         else
            Host.Read_File (Manifest_Path, Old_Text, Read);
            if Read /= Landin.Platform.Read_Ok then
               Refuse (Manifest_Path & " cannot be read");
            else
               M.Parse (US.To_String (Old_Text), Manifest_Path, Sources,
                        Found, Parsed, Valid);
               if not Valid then
                  Refuse_In (Found, "refine add changes a landin.package"
                    & " that is in form; " & Manifest_Path & " is"
                    & " unchanged");
                  Failed := True;
               end if;
            end if;
         end if;
         --  The text before an earlier add that could not be put back is
         --  the user's, and add removes it never: until it is gone, add
         --  decides nothing, not even that a need is there already.
         if not (Misused or else Failed)
           and then (Host.Exists (Staged_Old)
                     or else Host.Is_Link (Staged_Old))
         then
            Refuse (Staged_Old & " holds " & Manifest_Path & "'s text from"
              & " before an earlier refine add, which did not put it back;"
              & " compare the two, keep what you want, remove "
              & Staged_Old & " and add again");
         end if;
         if Misused or else Failed then
            Finish (Result, Found, Sources, Misused, Failed);
            return;
         end if;

         --  D6399: a remote package named alone is needed at its newest
         --  release.
         if Remote and then Given = "" then
            declare
               Problem : US.Unbounded_String;
            begin
               Fetching.Newest_Release (Need, Tools, Version, Problem);
               if Problem /= US.Null_Unbounded_String then
                  Refuse_In (Found, US.To_String (Problem));
                  Finish (Result, Found, Sources, Misused, True);
                  return;
               end if;
            end;
         end if;

         Edit_Needs (US.To_String (Old_Text), Need, US.To_String (Version),
                     New_Text, Changed, Said);
         if not Changed then
            US.Append (Result.Output, Manifest_Path & " "
              & US.To_String (Said) & "; nothing changed" & LF);
            Finish (Result, Found, Sources, Misused, Failed);
            return;
         end if;
         M.Parse (US.To_String (New_Text), Manifest_Path, Sources, Found,
                  Parsed, Valid);
         if not Valid then
            Refuse_In (Found, "the needs line refine add would write is out"
              & " of form, as above; " & Manifest_Path & " is unchanged");
            Finish (Result, Found, Sources, Misused, True);
            return;
         end if;

         declare
            Now : US.Unbounded_String;
         begin
            --  The text before an earlier add that could not be put back
            --  is the user's, and add removes it never; nor anything but
            --  a file, or a link, its own staging left at the new text's
            --  name.
            if Host.Is_Directory (Staged_New)
              and then not Host.Is_Link (Staged_New)
            then
               Refuse (Staged_New & " is a directory, where refine add stages"
                 & " the new text; refine add removes nothing it did not"
                 & " make: look at it, remove it and add again");
            else
               if Host.Exists (Staged_New) or else Host.Is_Link (Staged_New)
               then
                  Host.Remove_File (Staged_New, Removed);
               end if;
               --  Both texts are staged, each in a file add makes where
               --  nothing is, before anything is renamed, so putting the
               --  old one back is one rename.
               Host.Create_New_File (Staged_New, US.To_String (New_Text),
                                     Write, There, Why);
               if Write = Landin.Platform.Write_Ok then
                  Staged := True;
                  Host.Create_New_File (Staged_Old, US.To_String (Old_Text),
                                        Write, There, Why);
                  if Write /= Landin.Platform.Write_Ok then
                     Host.Remove_File (Staged_New, Removed);
                     Staged := False;
                  end if;
               end if;
               if Write /= Landin.Platform.Write_Ok then
                  Refuse ("cannot stage " & Manifest_Path & "'s new text in "
                    & Private_Place & ": " & US.To_String (Why) & "; it is"
                    & " unchanged");
               else
                  Host.Read_File (Manifest_Path, Now, Read);
                  if Host.Is_Link (Manifest_Path)
                    or else Read /= Landin.Platform.Read_Ok
                    or else Now /= Old_Text
                  then
                     Refuse (Manifest_Path & " changed while refine add read"
                       & " it; it is as that change left it, and nothing"
                       & " was added: add again");
                  else
                     Host.Rename (Staged_New, Manifest_Path, Moved, Why);
                     if Moved /= Landin.Platform.Moved then
                        Refuse ("cannot rename " & Staged_New & " to "
                          & Manifest_Path & ": " & US.To_String (Why)
                          & "; it is unchanged");
                     end if;
                  end if;
               end if;
            end if;
         end;
         if Misused then
            if Staged then
               Host.Remove_File (Staged_New, Removed);
               Host.Remove_File (Staged_Old, Removed);
            end if;
            Finish (Result, Found, Sources, Misused, Failed);
            return;
         end if;

         US.Append (Result.Output, US.To_String (Said) & " to "
           & Manifest_Path & LF);
         declare
            Fetched : constant Landin.Driver.Outcome :=
              Fetching.Execute
                (Landin.Platform.Arguments (Directory), Vendor => False,
                 Check => False, Update => False, Verbose => Verbose,
                 Host => Host, Tools => Tools, Built_For => Built_For,
                 Held => True);
            Output : constant US.Unbounded_String := Result.Output;
         begin
            Result := Fetched;
            if Fetched.Status = Landin.Driver.Status_Success then
               Result.Output := Output & Fetched.Output;
               Host.Remove_File (Staged_Old, Removed);
            else
               --  Put back only over the text add wrote: an edit made
               --  while the fetch ran stays, and so does the text before.
               --  And only the text add staged: a backup that is no longer
               --  that file, or no longer says that, is not put in place.
               declare
                  Now, Before : US.Unbounded_String;
                  Read_Before : Landin.Platform.Read_Status :=
                    Landin.Platform.Not_Readable;
               begin
                  Host.Read_File (Manifest_Path, Now, Read);
                  if Host.Is_Link (Manifest_Path)
                    or else Read /= Landin.Platform.Read_Ok
                    or else Now /= New_Text
                  then
                     Moved := Landin.Platform.Not_Movable;
                     Why := US.To_Unbounded_String
                       ("it changed while the fetch ran, and that change"
                        & " is kept");
                  else
                     if not Host.Is_Link (Staged_Old)
                       and then Host.Is_Regular_File (Staged_Old)
                     then
                        Host.Read_File (Staged_Old, Before, Read_Before);
                     end if;
                     if Host.Is_Link (Staged_Old)
                       or else not Host.Is_Regular_File (Staged_Old)
                       or else Read_Before /= Landin.Platform.Read_Ok
                       or else Before /= Old_Text
                     then
                        Moved := Landin.Platform.Not_Movable;
                        Backup_Changed := True;
                        Why := US.To_Unbounded_String
                          ("its staged text before changed while the fetch"
                           & " ran, so it holds the needs line refine add"
                           & " wrote");
                     else
                        Host.Rename (Staged_Old, Manifest_Path, Moved, Why);
                     end if;
                  end if;
               end;
               Result.Output := Fetched.Output
                 & (if Moved = Landin.Platform.Moved
                    then "refine add put " & Manifest_Path & " back as it"
                      & " was, since the fetch failed" & LF
                    else "refine add did not put " & Manifest_Path
                      & " back as it was, since the fetch failed ("
                      & US.To_String (Why) & ")"
                      & (if Backup_Changed
                         then ": " & Staged_Old & " no longer holds its text"
                           & " before refine add; the next refine add asks"
                           & " you to remove what is there"
                         else ": its text before refine add is in "
                           & Staged_Old & ", which the next refine add asks"
                           & " you to remove") & LF);
               if Result.Status = Landin.Driver.Status_Success then
                  Result.Status := Landin.Driver.Status_Reported;
               end if;
            end if;
         end;
      end Held;
   begin
      --  What to add.
      if (for some Letter of String'(Need & Given)
            => Letter not in '!' .. '~')
      then
         Refuse ("refine add takes a needs path or location, and a version,"
           & " each one word with no space or control character, since each"
           & " becomes a word of the needs line it writes");
      elsif Goes_Back_Past_A_Name (Directory) then
         Refuse (Back_Past_A_Name (Directory, "add --project"));
      elsif Ada.Strings.Fixed.Index (Need, "\") /= 0 then
         Refuse (Need & ": a needs path is written with /, on every host,"
           & " as refine add "
           & Ada.Strings.Fixed.Translate
               (Need, Ada.Strings.Maps.To_Mapping ("\", "/"))
           & " writes it");
      elsif Remote then
         if PV.Location_Problem (Need) /= "" then
            Refuse (Need & " is no remote package: "
              & PV.Location_Problem (Need));
         elsif Given /= "" and then PV.Version_Problem (Given) /= "" then
            Refuse (Given & " is no version: " & PV.Version_Problem (Given));
         end if;
      elsif Given /= "" then
         Refuse ("a local package is needed by its directory alone, with no"
           & " version: refine add " & Need);
      elsif not (Need in "." | ".." or else Starts_With (Need, "./")
                 or else Starts_With (Need, "../"))
      then
         Refuse (Need & ": a needed package is named by its directory,"
           & " begun with ./ or ../ and relative to the directory of the"
           & " landin.package, as refine add ../" & Need
           & (if Starts_With (Need, "/") then "" else " or ./" & Need)
           & " names one, or by its remote location and version, as"
           & " refine add example.com/owner/name v1.2.3 names one");
      end if;

      --  The landin.package to change: the project's own file.
      if not Misused then
         if Host.Is_Link (Manifest_Path) then
            Refuse (Manifest_Path & " is a link; refine add changes a"
              & " landin.package that is a file of the package's own, and"
              & " writes nothing through a link");
         elsif not Host.Exists (Manifest_Path) then
            Refuse ("no " & Manifest_Name & " in " & Directory & ": refine"
              & " add changes a package's landin.package; refine init"
              & " starts one");
         elsif not Host.Is_Regular_File (Manifest_Path) then
            Refuse (Manifest_Path & " is no file; refine add changes a"
              & " landin.package that is a file");
         else
            declare
               Read : Landin.Platform.Read_Status;
            begin
               Host.Read_File (Manifest_Path, Old_Text, Read);
               if Read /= Landin.Platform.Read_Ok then
                  Refuse (Manifest_Path & " cannot be read");
               end if;
            end;
         end if;
      end if;
      if not Misused then
         declare
            Parsed : M.Manifest;
            Valid : Boolean;
         begin
            M.Parse (US.To_String (Old_Text), Manifest_Path, Sources, Found,
                     Parsed, Valid);
            if not Valid then
               Refuse_In (Found, "refine add changes a landin.package that"
                 & " is in form; " & Manifest_Path & " is unchanged");
               Failed := True;
            end if;
         end;
      end if;
      if Misused or else Failed then
         Finish (Result, Found, Sources, Misused, Failed);
         return Result;
      end if;

      --  D6397, D6399: one fetch at a time holds .landin/, and add holds it
      --  before it decides anything, reading the manifest again under the
      --  hold, until its fetch is done: an add that waited sees what the
      --  one before it left, put back or not.
      if Fetching.Free_Of_Links (Host, Directory, Private_Name) /= "" then
         Refuse (Fetching.Free_Of_Links (Host, Directory, Private_Name)
           & " is a link; refine add stages what it writes in the"
           & " project's own " & Private_Name & "/");
         Finish (Result, Found, Sources, Misused, Failed);
         return Result;
      end if;
      declare
         Hold : Integer := -1;
         Write : Landin.Platform.Write_Status;
      begin
         Host.Make_Directory (Private_Place, Write);
         if Write /= Landin.Platform.Write_Ok
           or else Host.Is_Link (Private_Place)
         then
            Refuse ("cannot make " & Private_Place);
            Finish (Result, Found, Sources, Misused, Failed);
            return Result;
         end if;
         Host.Lock_Output (M.Joined (Private_Place, Fetching.Hold_Name),
                           Hold);
         if Hold < 0 then
            Refuse ("cannot hold " & Private_Place & ", where refine add"
              & " stages what it writes, against another fetch");
            Finish (Result, Found, Sources, Misused, Failed);
            return Result;
         end if;
         Held;
         Host.Unlock_Output (Hold);
      end;
      return Result;
   end Add;

   ------------------------------------------------------------------
   --  refine tree
   ------------------------------------------------------------------

   function Tree
     (Operands  : Landin.Platform.Path_List;
      Host      : Landin.Platform.Filesystem'Class;
      Built_For : String) return Landin.Driver.Outcome
   is
      Result : Landin.Driver.Outcome;
      Found : Landin.Diagnostics.Diagnostic_List;
      Sources : Landin.Source.Sets.Source_Set;
      Misused, Failed : Boolean := False;
      Directory : constant String :=
        Directory_Of
          (if Operands.Is_Empty then "" else Operands.First_Element);
      Locked : L.Locked_Source (Host'Unchecked_Access);
      Project : M.Project;
      Status : M.Load_Status;
      Problem : US.Unbounded_String;
      Valid : Boolean;
   begin
      if Goes_Back_Past_A_Name (Directory) then
         Refuse_In (Found, Back_Past_A_Name (Directory, "tree"));
         Finish (Result, Found, Sources, True, False);
         return Result;
      end if;
      Locked.Open (Directory, Built_For, Sources, Found, Valid);
      if Valid then
         M.Load (Host, Directory, Locked, Sources, Found, Project, Status,
                 Problem);
         if Status = M.Missing then
            Refuse_In (Found, US.To_String (Problem));
            Misused := True;
         elsif Status = M.Refused then
            Failed := True;
         end if;
      else
         Failed := True;
      end if;
      if Misused or else Failed then
         Finish (Result, Found, Sources, Misused, Failed);
         return Result;
      end if;

      declare
         Count : constant Natural := Natural (Project.Packages.Length);
         Shown : array (1 .. Count) of Boolean := [others => False];
         Open : array (1 .. Count) of Boolean := [others => False];

         function Name_Of (Index : Positive) return String
           is (US.To_String (Project.Packages (Index).Name));

         --  The version the lock chose for a remote edge, when it is not
         --  the one written.
         function Locked_Note (Each : M.Edge) return String;
         function Locked_Note (Each : M.Edge) return String is
            Stood : constant String := US.To_String (Each.Stood_In);
            Space : constant Natural := Ada.Strings.Fixed.Index (Stood, " ");
            Location : constant String :=
              (if Space /= 0 then Stood (Stood'First .. Space - 1)
               else US.To_String (Each.Location));
            Asked : constant String :=
              (if Space /= 0 then Stood (Space + 1 .. Stood'Last)
               else (declare
                       Written : constant String :=
                         US.To_String (Each.Written);
                       Gap : constant Natural :=
                         Ada.Strings.Fixed.Index (Written, " ");
                     begin
                       (if Gap = 0 then ""
                        else Written (Gap + 1 .. Written'Last))));
            At_Entry : constant Natural :=
              L.Index_Of (Locked.Entries, Location);
         begin
            if Each.Location = US.Null_Unbounded_String
              or else (Stood /= "" and then Space = 0)
              or else At_Entry = 0
              or else US.To_String (Locked.Entries (At_Entry).Version)
                = Asked
            then
               return "";
            end if;
            return " (locked "
              & US.To_String (Locked.Entries (At_Entry).Version) & ")";
         end Locked_Note;

         procedure Show (Index : Positive; Prefix : String);
         procedure Show (Index : Positive; Prefix : String) is
            Last : Natural := 0;
         begin
            Shown (Index) := True;
            Open (Index) := True;
            for Position in 1 .. Natural (Project.Edges.Length) loop
               if Project.Edges (Position).From = Index then
                  Last := Position;
               end if;
            end loop;
            for Position in 1 .. Last loop
               declare
                  Each : constant M.Edge := Project.Edges (Position);
                  Final : constant Boolean := Position = Last;
               begin
                  if Each.From = Index then
                     US.Append (Result.Output, Prefix
                       & (if Final then "`-- " else "|-- ")
                       & Name_Of (Each.To) & "  "
                       & US.To_String (Each.Written)
                       & (if Each.Stood_In = US.Null_Unbounded_String then ""
                          else " (instead " & US.To_String (Each.Stood_In)
                            & ")")
                       & Locked_Note (Each)
                       & (if Open (Each.To) then " (cycle)"
                          elsif Shown (Each.To) then " (shown above)"
                          else "")
                       & LF);
                     if not Shown (Each.To) then
                        Show (Each.To, Prefix
                          & (if Final then "    " else "|   "));
                     end if;
                  end if;
               end;
            end loop;
            Open (Index) := False;
         end Show;
      begin
         US.Append (Result.Output, Name_Of (1) & "  " & Directory & LF);
         Show (1, "");
      end;
      Finish (Result, Found, Sources, Misused, Failed);
      return Result;
   end Tree;

end Landin.Commands.Projects;
