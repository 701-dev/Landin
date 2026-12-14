with Ada.Characters.Handling;
with Ada.Strings.Fixed;

with Landin.Configuration;
with Landin.Package_Names;
with Landin.Package_Versions;
with Landin.Paths;
with Landin.Targets.Selection;

package body Landin.Manifests is

   package DC renames Landin.Diagnostics.Catalogue;
   package PV renames Landin.Package_Versions;

   use type Landin.Platform.Read_Status;
   use type Landin.Platform.Link_Status;
   use type US.Unbounded_String;

   --  Whether Text begins with Prefix.
   function Starts_With (Text, Prefix : String) return Boolean;
   function Starts_With (Text, Prefix : String) return Boolean
     is (Text'Length >= Prefix'Length
         and then Text (Text'First .. Text'First + Prefix'Length - 1)
           = Prefix);

   --  Whether Text ends with Suffix.
   function Ends_With (Text, Suffix : String) return Boolean
     is (Text'Length >= Suffix'Length
         and then Text (Text'Last - Suffix'Length + 1 .. Text'Last)
           = Suffix);

   --  The keywords of each place, for a refusal to list.
   Top_Words : constant String :=
     "package, kind, licence, program, needs, instead, option and profile";
   Profile_Words : constant String :=
     "target, level, option, layout, entry, build-mode, debug, runner and"
     & " end";

   function Is_Program_Name (Name : String) return Boolean is
      Stem_Last : Natural := Name'Last;
   begin
      if Name'Length = 0 or else Name'Length > 64
        or else Name (Name'First) not in 'a' .. 'z' | 'A' .. 'Z' | '0' .. '9'
        or else Name (Name'Last) = '.'
      then
         return False;
      end if;
      for Letter of Name loop
         if Letter not in 'a' .. 'z' | 'A' .. 'Z' | '0' .. '9' | '.' | '_'
           | '-'
         then
            return False;
         end if;
      end loop;
      for Position in Name'Range loop
         if Name (Position) = '.' then
            Stem_Last := Position - 1;
            exit;
         end if;
      end loop;
      declare
         Stem : constant String := Ada.Characters.Handling.To_Upper
           (Name (Name'First .. Stem_Last));
      begin
         return not
           (Stem in "CON" | "PRN" | "AUX" | "NUL"
            or else (Stem'Length = 4
              and then (Stem (Stem'First .. Stem'First + 2) = "COM"
                        or else Stem (Stem'First .. Stem'First + 2) = "LPT")
              and then Stem (Stem'Last) in '0' .. '9'));
      end;
   end Is_Program_Name;

   --  Why a `needs` path is refused, or "".
   function Need_Problem (Path : String) return String;
   function Need_Problem (Path : String) return String is
      Segment_First : Positive := Path'First;
   begin
      if Ada.Strings.Fixed.Index (Path, "\") /= 0 then
         return "a needs path is written with /, on every host";
      elsif Path (Path'First) = '/'
        or else (Path'Length >= 2 and then Path (Path'First + 1) = ':')
      then
         return "a needs path is relative to the directory of the"
           & " landin.package that writes it, so the project builds"
           & " wherever it is; a directory elsewhere on this machine is"
           & " named on the command line with --root=OWNER/NAME=DIR";
      elsif not (Path in "." | ".."
                 or else Starts_With (Path, "./")
                 or else Starts_With (Path, "../"))
      then
         return "a needs path names a local directory and begins with ./"
           & " or ../; a remote package is named with its version, as"
           & " needs example.com/owner/name v1.2.3 names one";
      end if;
      for Position in Path'First .. Path'Last + 1 loop
         if Position > Path'Last or else Path (Position) = '/' then
            if Position = Segment_First then
               return "a needs path has no empty segment, // or a final /";
            elsif Path (Segment_First) = '.'
              and then Path (Segment_First .. Position - 1) not in "." | ".."
            then
               --  `.landin`, where builds are written, and the like.
               return "a needs path names no hidden directory, as "
                 & Path (Segment_First .. Position - 1) & " is: one whose"
                 & " name begins with . holds a tool's files, a build's"
                 & " among them, and no package";
            end if;
            Segment_First := Position + 1;
         elsif Path (Position) not in
           'a' .. 'z' | 'A' .. 'Z' | '0' .. '9' | '.' | '_' | '-'
         then
            return "a needs path's segments hold letters, digits, ., _ and"
              & " - alone, which every host's file names can";
         end if;
      end loop;
      return "";
   end Need_Problem;

   --  D6389: whether a needs line's word names a remote package rather
   --  than a directory: it holds a `/` and begins with none of `.`, `/`
   --  and `\`, nor with a drive's letter.
   function Is_Remote_Word (Text : String) return Boolean
     is (Ada.Strings.Fixed.Index (Text, "/") > Text'First
         and then Text (Text'First) not in '.' | '/' | '\'
         and then Ada.Strings.Fixed.Index (Text, "\") = 0
         and then not (Text'Length >= 2 and then Text (Text'First + 1) = ':'));

   --  Whether Text is a value an option takes [1530]: true, false or an
   --  optional minus and up to twenty decimal digits.
   function Is_Option_Value (Text : String) return Boolean;
   function Is_Option_Value (Text : String) return Boolean is
      First : constant Integer :=
        (if Text'Length > 0 and then Text (Text'First) = '-'
         then Text'First + 1 else Text'First);
   begin
      if Text in "true" | "false" then
         return True;
      end if;
      return First <= Text'Last and then Text'Last - First < 20
        and then (for all Position in First .. Text'Last =>
                    Text (Position) in '0' .. '9');
   end Is_Option_Value;

   --  Whether Text is a word of lower-case letters, digits, `-` and `_`
   --  beginning with a letter, at most Most long.
   function Is_Plain_Word (Text : String; Most : Positive) return Boolean;
   function Is_Plain_Word (Text : String; Most : Positive) return Boolean
     is (Text'Length in 1 .. Most
         and then Text (Text'First) in 'a' .. 'z'
         and then (for all Letter of Text =>
                     Letter in 'a' .. 'z' | '0' .. '9' | '-' | '_' | '.'));

   procedure Parse
     (Text    : String;
      Path    : String;
      Sources : in out Landin.Source.Sets.Source_Set;
      Found   : in out Landin.Diagnostics.Diagnostic_List;
      Result  : out Manifest;
      Valid   : out Boolean)
   is
      Id : constant Landin.Source.Source_Id := Sources.Add (Path, Text);

      --  Words of the current line, by their first and last index.
      type Word is record
         First, Last : Positive;
      end record;
      type Word_List is array (1 .. 16) of Word;
      Words : Word_List;
      Count : Natural := 0;
      Too_Many_Words : Boolean := False;
      Line_First, Line_Last : Natural := 0;

      In_Profile : Natural := 0;
      Profile_At : Word := (1, 1);
      Seen_Package, Seen_Kind, Seen_Licence : Boolean := False;
      Kind_At : Word := (1, 1);
      Statements : Natural := 0;

      function Spelled (Which : Positive) return String
        is (Text (Words (Which).First .. Words (Which).Last));

      --  The rest of the line from word Which, its words joined by one
      --  space.
      function Rest (Which : Positive) return String;
      function Rest (Which : Positive) return String is
         Joined : US.Unbounded_String;
      begin
         for Index in Which .. Count loop
            if Index > Which then
               US.Append (Joined, " ");
            end if;
            US.Append (Joined, Spelled (Index));
         end loop;
         return US.To_String (Joined);
      end Rest;

      procedure Refuse_Span
        (First : Landin.Source.Byte_Offset;
         Last  : Landin.Source.Byte_Offset;
         Message : String);
      --  L0702 carries no note: its row admits none (D761), and the
      --  message says what the form wants.
      procedure Refuse_Span
        (First : Landin.Source.Byte_Offset;
         Last  : Landin.Source.Byte_Offset;
         Message : String)
      is
      begin
         Landin.Diagnostics.Append
           (Found,
            Landin.Diagnostics.Make
              (Code    => DC.Code (DC.Manifest_Invalid),
               Level   => Landin.Diagnostics.Error,
               Source  => Id,
               Where   => (First => First, Last => Last),
               Message => Message));
         Valid := False;
      end Refuse_Span;

      function Offset (Index : Natural) return Landin.Source.Byte_Offset
        is (Landin.Source.Byte_Offset (Index - Text'First));

      procedure Refuse (Which : Positive; Message : String);
      procedure Refuse (Which : Positive; Message : String) is
      begin
         Refuse_Span
           (Offset (Words (Which).First), Offset (Words (Which).Last + 1),
            Message);
      end Refuse;

      --  Refuse unless the statement has exactly Wanted words, naming
      --  what it takes.
      function Arity (Wanted : Positive; Form : String) return Boolean;
      function Arity (Wanted : Positive; Form : String) return Boolean is
      begin
         if Count < Wanted then
            Refuse (Count, Spelled (1) & " takes " & Form
              & (if Wanted - Count = 1 then "; a word is missing"
                 else "; words are missing"));
            return False;
         elsif Count > Wanted then
            Refuse (Wanted + 1, Spelled (1) & " takes " & Form
              & "; " & Spelled (Wanted + 1) & " is one word too many");
            return False;
         end if;
         return True;
      end Arity;

      --  One `option NAME VALUE` line into Into, refused when NAME is
      --  there already.
      procedure Take_Option (Into : in out Landin.Platform.Path_List);
      procedure Take_Option (Into : in out Landin.Platform.Path_List) is
         --  A profile's other settings are no options, so they do not
         --  count against the bound, wherever they stand.
         Counted : Natural := 0;
      begin
         if not Arity (3, "a name and a value: option NAME VALUE") then
            return;
         elsif not Landin.Configuration.Is_Option_Name (Spelled (2)) then
            Refuse (2, Spelled (2) & " is no option name; an option is"
              & " named as its declaration names it [1530]");
            return;
         elsif not Is_Option_Value (Spelled (3)) then
            Refuse (3, Spelled (3) & " is no option value: true, false or"
              & " a decimal integer of at most twenty digits [1530]");
            return;
         end if;
         for Earlier of Into loop
            if Starts_With (Earlier, "--option=" & Spelled (2) & "=") then
               Refuse (2, "option " & Spelled (2) & " is given twice");
               return;
            elsif Starts_With (Earlier, "--option=") then
               Counted := Counted + 1;
            end if;
         end loop;
         if Counted >= Most_Options then
            Refuse (1, "a landin.package holds at most"
              & Natural'Image (Most_Options)
              & " options");
            return;
         end if;
         Into.Append ("--option=" & Spelled (2) & "=" & Spelled (3));
      end Take_Option;

      --  How many needs lines, local and remote, are held.
      function Need_Count return Natural
        is (Natural (Result.Needs.Length) + Natural (Result.Remotes.Length));

      procedure Profile_Statement;
      procedure Profile_Statement is
         Keyword : constant String := Spelled (1);
         Current : Profile := Result.Profiles (In_Profile);

         --  A setting given once, as the compilation option Option.
         procedure Once (Option : String; Value : String);
         procedure Once (Option : String; Value : String) is
         begin
            for Earlier of Current.Settings loop
               if Starts_With (Earlier, Option & "=") then
                  Refuse (1, Keyword & " is given twice in profile "
                    & US.To_String (Current.Name));
                  return;
               end if;
            end loop;
            Current.Settings.Append (Option & "=" & Value);
         end Once;
      begin
         if Keyword = "end" then
            if Arity (2, "the profile's name: end "
                & US.To_String (Current.Name))
            then
               if Spelled (2) /= US.To_String (Current.Name) then
                  Refuse (2, "end " & Spelled (2) & " closes profile "
                    & US.To_String (Current.Name) & ", which is closed by"
                    & " end " & US.To_String (Current.Name));
               end if;
            end if;
            In_Profile := 0;
            return;
         elsif Keyword = "target" then
            if Arity (2, "a target's name: target TRIPLET") then
               if Spelled (2)'Length > Most_Word
                 or else not Landin.Targets.Selection.Is_Described
                   (Spelled (2))
               then
                  Refuse (2, "unknown target: " & Spelled (2)
                    & "; refine targets lists the targets");
               else
                  Once ("--target", Spelled (2));
               end if;
            end if;
         elsif Keyword = "level" then
            if Arity (2, "a feature level: level LEVEL") then
               if not Is_Plain_Word (Spelled (2), 64) then
                  Refuse (2, Spelled (2) & " is no feature level; refine"
                    & " targets lists each target's levels");
               else
                  Once ("--level", Spelled (2));
               end if;
            end if;
         elsif Keyword = "layout" then
            if Arity (2, "a firmware layout: layout boot or layout ram") then
               if Spelled (2) not in "boot" | "ram" then
                  Refuse (2, "a firmware layout is boot or ram");
               else
                  Once ("--firmware-layout", Spelled (2));
               end if;
            end if;
         elsif Keyword = "entry" then
            if Arity (2, "the firmware entry routine: entry NAME") then
               if not Landin.Package_Names.Is_Import_Path (Spelled (2))
                 or else Ada.Strings.Fixed.Index (Spelled (2), "/") /= 0
                 or else Spelled (2)'Length > Most_Word
               then
                  Refuse (2, Spelled (2) & " is no routine name");
               else
                  Once ("--firmware-entry", Spelled (2));
               end if;
            end if;
         elsif Keyword = "build-mode" then
            if Arity (2, "debug or release: build-mode MODE") then
               if Spelled (2) not in "debug" | "release" then
                  Refuse (2, "a build mode is debug or release");
               else
                  Once ("--build-mode", Spelled (2));
               end if;
            end if;
         elsif Keyword = "debug" then
            if Arity (2, "none, full or lines: debug WHAT") then
               if Spelled (2) not in "none" | "full" | "lines" then
                  Refuse (2, "debug information is none, full or lines");
               else
                  Once ("--debug", Spelled (2));
               end if;
            end if;
         elsif Keyword = "option" then
            Take_Option (Current.Settings);
         elsif Keyword = "runner" then
            if Count < 2 then
               Refuse (1, "runner takes the command refine test runs a"
                 & " program with: runner COMMAND WORDS...");
            elsif Current.Runner /= US.Null_Unbounded_String then
               Refuse (1, "runner is given twice in profile "
                 & US.To_String (Current.Name));
            else
               Current.Runner := US.To_Unbounded_String (Rest (2));
            end if;
         elsif Keyword = "profile" then
            Refuse (1, "profile " & US.To_String (Current.Name)
              & " is not closed: close it with end "
              & US.To_String (Current.Name) & " before another begins");
         else
            Refuse (1, Keyword & " is not a word of a profile, which takes "
              & Profile_Words);
         end if;
         Result.Profiles.Replace_Element (In_Profile, Current);
      end Profile_Statement;

      procedure Top_Statement;
      procedure Top_Statement is
         Keyword : constant String := Spelled (1);
      begin
         if not Seen_Package and then Keyword /= "package" then
            Refuse (1, "a landin.package begins with the package's name:"
              & " package OWNER/NAME");
            Seen_Package := True;
         end if;
         if Keyword = "package" then
            if Seen_Package and then Result.Name /= US.Null_Unbounded_String
            then
               Refuse (1, "package is given twice");
            elsif Arity (2, "the package's name: package OWNER/NAME") then
               if not Landin.Package_Names.Is_Package_Name (Spelled (2)) then
                  Refuse (2, Spelled (2) & " is no package name: "
                    & Landin.Package_Names.Package_Name_Problem
                        (Spelled (2)));
               else
                  Result.Name := US.To_Unbounded_String (Spelled (2));
                  Result.Name_Span :=
                    (First => Offset (Words (2).First),
                     Last => Offset (Words (2).Last + 1));
               end if;
            end if;
            Seen_Package := True;
         elsif Keyword = "kind" then
            if Seen_Kind then
               Refuse (1, "kind is given twice");
            elsif Arity (2, "program or library: kind program") then
               if Spelled (2) not in "program" | "library" then
                  Refuse (2, "a package's kind is program or library");
               else
                  Result.Is_Library := Spelled (2) = "library";
               end if;
            end if;
            Seen_Kind := True;
            Kind_At := Words (1);
         elsif Keyword = "licence" then
            if Seen_Licence then
               Refuse (1, "licence is given twice");
            elsif Count < 2 then
               Refuse (1, "licence takes the licence's terms, such as"
                 & " licence MIT OR Apache-2.0");
            else
               Result.Licence := US.To_Unbounded_String (Rest (2));
            end if;
            Seen_Licence := True;
         elsif Keyword = "program" then
            if Arity (3, "the executable's name and the module it starts"
                & " in: program NAME MODULE")
            then
               if not Is_Program_Name (Spelled (2)) then
                  Refuse (2, Spelled (2) & " is no program name: letters,"
                    & " digits, ., _ and -, beginning with a letter or"
                    & " digit, at most 64, and no Windows device's name");
               elsif Spelled (3) /= "."
                 and then (not Landin.Package_Names.Is_Import_Path
                             (Spelled (3))
                           or else Spelled (3)'Length > Most_Word)
               then
                  Refuse (3, Spelled (3) & " is no module of the package:"
                    & " its path below the package's directory, written"
                    & " as an import writes it, or . for the directory"
                    & " itself [1420]");
               elsif Natural (Result.Programs.Length) >= Most_Statements
               then
                  Refuse (1, "a landin.package holds at most"
                    & Natural'Image (Most_Statements)
                    & " programs");
               else
                  for Earlier of Result.Programs loop
                     if Ada.Characters.Handling.To_Lower
                          (US.To_String (Earlier.Name))
                        = Ada.Characters.Handling.To_Lower (Spelled (2))
                     then
                        Refuse (2, "program " & Spelled (2) & " is given"
                          & " twice, and two names that differ only in"
                          & " case are one file on some hosts");
                        return;
                     end if;
                  end loop;
                  Result.Programs.Append
                    (Program'(Name => US.To_Unbounded_String (Spelled (2)),
                      Module => US.To_Unbounded_String (Spelled (3))));
                  Result.Program_Spans.Append
                    (Landin.Source.Span'(First => Offset (Words (3).First),
                      Last => Offset (Words (3).Last + 1)));
               end if;
            end if;
         elsif Keyword = "needs" then
            if Count >= 2 and then Is_Remote_Word (Spelled (2)) then
               --  D6389: a remote package and its version.
               if Arity (3, "a remote package and its version: needs"
                   & " HOST/OWNER/NAME v1.2.3")
               then
                  if PV.Location_Problem (Spelled (2)) /= "" then
                     Refuse (2, Spelled (2) & " is no remote package: "
                       & PV.Location_Problem (Spelled (2)));
                  elsif PV.Version_Problem (Spelled (3)) /= "" then
                     Refuse (3, Spelled (3) & " is no version: "
                       & PV.Version_Problem (Spelled (3)));
                  elsif Need_Count >= Most_Statements then
                     Refuse (1, "a landin.package holds at most"
                       & Natural'Image (Most_Statements) & " needs lines");
                  else
                     for Earlier of Result.Remotes loop
                        if US.To_String (Earlier.Location) = Spelled (2)
                        then
                           Refuse (2, "needs " & Spelled (2)
                             & " is given twice");
                           return;
                        end if;
                     end loop;
                     Result.Remotes.Append
                       (Remote_Need'
                          (Location => US.To_Unbounded_String (Spelled (2)),
                           Version => US.To_Unbounded_String (Spelled (3)),
                           Span => (First => Offset (Words (2).First),
                                    Last => Offset (Words (2).Last + 1))));
                  end if;
               end if;
            elsif Arity (2, "the needed package's directory, needs ../DIR,"
                & " or a remote package and its version, needs"
                & " HOST/OWNER/NAME v1.2.3")
            then
               if Spelled (2)'Length > Most_Word then
                  Refuse (2, "a needs path is at most"
                    & Natural'Image (Most_Word) & " bytes");
               elsif Need_Problem (Spelled (2)) /= "" then
                  Refuse (2, Spelled (2) & ": " & Need_Problem (Spelled (2)));
               elsif Result.Needs.Contains (Spelled (2)) then
                  Refuse (2, "needs " & Spelled (2) & " is given twice");
               elsif Need_Count >= Most_Statements then
                  Refuse (1, "a landin.package holds at most"
                    & Natural'Image (Most_Statements) & " needs lines");
               else
                  Result.Needs.Append (Spelled (2));
                  Result.Need_Spans.Append
                    (Landin.Source.Span'(First => Offset (Words (2).First),
                      Last => Offset (Words (2).Last + 1)));
               end if;
            end if;
         elsif Keyword = "instead" then
            --  D6396: what stands for a remote package.
            if Count < 3 or else Count > 4 then
               Refuse ((if Count < 3 then Count else 5), "instead takes a"
                 & " remote package and what stands for it: instead"
                 & " HOST/OWNER/NAME ../DIR, or instead HOST/OWNER/NAME"
                 & " HOST/OTHER/NAME v1.2.3");
            elsif PV.Location_Problem (Spelled (2)) /= "" then
               Refuse (2, Spelled (2) & " is no remote package: "
                 & PV.Location_Problem (Spelled (2)));
            elsif Count = 3 and then Need_Problem (Spelled (3)) /= "" then
               Refuse (3, Spelled (3) & ": " & Need_Problem (Spelled (3)));
            elsif Count = 4 and then PV.Location_Problem (Spelled (3)) /= ""
            then
               Refuse (3, Spelled (3) & " is no remote package: "
                 & PV.Location_Problem (Spelled (3)));
            elsif Count = 4 and then Spelled (3) = Spelled (2) then
               Refuse (3, "instead " & Spelled (2) & " names the package"
                 & " itself; name a fork's location or a local directory");
            elsif Count = 4 and then PV.Version_Problem (Spelled (4)) /= ""
            then
               Refuse (4, Spelled (4) & " is no version: "
                 & PV.Version_Problem (Spelled (4)));
            elsif Natural (Result.Insteads.Length) >= Most_Statements then
               Refuse (1, "a landin.package holds at most"
                 & Natural'Image (Most_Statements) & " instead lines");
            else
               for Earlier of Result.Insteads loop
                  if US.To_String (Earlier.Location) = Spelled (2) then
                     Refuse (2, "instead " & Spelled (2)
                       & " is given twice");
                     return;
                  end if;
               end loop;
               Result.Insteads.Append
                 (Instead'
                    (Location => US.To_Unbounded_String (Spelled (2)),
                     Path => US.To_Unbounded_String
                       (if Count = 3 then Spelled (3) else ""),
                     By_Location => US.To_Unbounded_String
                       (if Count = 4 then Spelled (3) else ""),
                     By_Version => US.To_Unbounded_String
                       (if Count = 4 then Spelled (4) else ""),
                     Span => (First => Offset (Words (3).First),
                              Last => Offset (Words (3).Last + 1))));
            end if;
         elsif Keyword = "option" then
            Take_Option (Result.Options);
         elsif Keyword = "profile" then
            if Arity (2, "the profile's name: profile NAME") then
               if not Is_Plain_Word (Spelled (2), 32) then
                  Refuse (2, Spelled (2) & " is no profile name: a"
                    & " lower-case letter, then lower-case letters, digits,"
                    & " ., _ and -, at most 32");
               elsif Spelled (2) = Default_Profile then
                  Refuse (2, Default_Profile & " is the profile of a build"
                    & " that names none, and has no settings");
               elsif Natural (Result.Profiles.Length) >= Most_Statements
               then
                  Refuse (1, "a landin.package holds at most"
                    & Natural'Image (Most_Statements)
                    & " profiles");
               else
                  for Earlier of Result.Profiles loop
                     if US.To_String (Earlier.Name) = Spelled (2) then
                        Refuse (2, "profile " & Spelled (2)
                          & " is given twice");
                        return;
                     end if;
                  end loop;
                  Result.Profiles.Append
                    (Profile'(Name => US.To_Unbounded_String (Spelled (2)),
                      Settings => Landin.Platform.No_Arguments,
                      Runner => US.Null_Unbounded_String));
                  In_Profile := Natural (Result.Profiles.Length);
                  Profile_At := Words (1);
               end if;
            end if;
         elsif Keyword = "end" then
            Refuse (1, "end closes a profile, and none is open");
         elsif Keyword in "target" | "level" | "layout" | "entry"
           | "build-mode" | "debug" | "runner"
         then
            Refuse (1, Keyword & " is a setting of a profile; write it"
              & " between profile NAME and end NAME");
         else
            Refuse (1, Keyword & " is not a word of a landin.package,"
              & " whose statements begin with " & Top_Words);
         end if;
      end Top_Statement;

      Position : Natural := Text'First;
   begin
      Valid := True;
      Result := (others => <>);
      Result.Path := US.To_Unbounded_String (Path);
      Result.Source := Id;
      if Text'Length > Most_Bytes then
         Refuse_Span (0, 0, "a landin.package is at most"
           & Natural'Image (Most_Bytes) & " bytes, and this one is"
           & Natural'Image (Text'Length));
         return;
      end if;
      --  A byte-order mark an editor wrote is no part of the first line.
      if Text'Length >= 3
        and then Text (Text'First .. Text'First + 2)
          = Character'Val (16#EF#) & Character'Val (16#BB#)
            & Character'Val (16#BF#)
      then
         Position := Text'First + 3;
      end if;
      while Position <= Text'Last loop
         Line_First := Position;
         Line_Last := Position - 1;
         while Line_Last < Text'Last
           and then Text (Line_Last + 1) /= ASCII.LF
         loop
            Line_Last := Line_Last + 1;
         end loop;
         Position := Line_Last + 2;
         --  A line ended by CR LF, as a Windows editor writes it, is the
         --  line before the CR.
         if Line_Last >= Line_First and then Text (Line_Last) = ASCII.CR then
            Line_Last := Line_Last - 1;
         end if;
         if Line_Last - Line_First + 1 > Most_Line then
            Refuse_Span (Offset (Line_First), Offset (Line_First),
              "a line of a landin.package is at most"
              & Natural'Image (Most_Line) & " bytes");
            goto Next_Line;
         end if;
         Count := 0;
         Too_Many_Words := False;
         declare
            Index : Natural := Line_First;
         begin
            while Index <= Line_Last loop
               if Text (Index) in ' ' | ASCII.HT then
                  Index := Index + 1;
               else
                  declare
                     First : constant Positive := Index;
                     Bad : Natural := 0;
                  begin
                     while Index <= Line_Last
                       and then Text (Index) not in ' ' | ASCII.HT
                     loop
                        if Text (Index) not in ' ' .. '~' and then Bad = 0
                        then
                           Bad := Index;
                        end if;
                        Index := Index + 1;
                     end loop;
                     exit when Starts_With (Text (First .. Index - 1), "--");
                     if Bad /= 0 then
                        Refuse_Span (Offset (Bad), Offset (Bad + 1),
                          (if Text (Bad) < ' ' or else Text (Bad) = ASCII.DEL
                           then "a control character is no part of a"
                             & " landin.package line"
                           else "a word of a landin.package is ASCII;"
                             & " other text belongs in a -- comment"));
                        Count := 0;
                        goto Next_Line;
                     end if;
                     if Index - First > Most_Word then
                        Refuse_Span (Offset (First), Offset (Index),
                          "a word of a landin.package is at most"
                          & Natural'Image (Most_Word) & " bytes");
                        Count := 0;
                        goto Next_Line;
                     end if;
                     if Count = Words'Last then
                        Too_Many_Words := True;
                     else
                        Count := Count + 1;
                        Words (Count) := (First, Index - 1);
                     end if;
                  end;
               end if;
            end loop;
         end;
         if Count = 0 then
            goto Next_Line;
         end if;
         if Too_Many_Words then
            Refuse (Count, "a statement of a landin.package has at most"
              & Natural'Image (Words'Last) & " words");
            goto Next_Line;
         end if;
         Statements := Statements + 1;
         if In_Profile /= 0 then
            Profile_Statement;
         else
            Top_Statement;
         end if;
         <<Next_Line>>
      end loop;

      if In_Profile /= 0 then
         Refuse_Span (Offset (Profile_At.First), Offset (Profile_At.Last + 1),
           "profile " & US.To_String (Result.Profiles (In_Profile).Name)
           & " is not closed: end it with end "
           & US.To_String (Result.Profiles (In_Profile).Name));
      end if;
      if Statements = 0 then
         Refuse_Span (0, 0, "the landin.package is empty; it begins with"
           & " package OWNER/NAME and names its kind, as the whole one in"
           & " docs/commands.md does");
      elsif Result.Name = US.Null_Unbounded_String and then Valid then
         Refuse_Span (0, 0, "the landin.package names no package: write"
           & " package OWNER/NAME first");
      end if;
      if Statements > 0 and then not Seen_Kind then
         Refuse_Span (Landin.Source.Byte_Offset (Text'Length),
           Landin.Source.Byte_Offset (Text'Length),
           "the landin.package names no kind: add kind program or kind"
           & " library");
      elsif Seen_Kind and then not Result.Is_Library
        and then Result.Programs.Is_Empty
      then
         Refuse_Span (Offset (Kind_At.First), Offset (Kind_At.Last + 1),
           "a package of kind program names its programs: add program"
           & " NAME MODULE for each");
      elsif Result.Is_Library and then not Result.Programs.Is_Empty then
         Refuse_Span (Offset (Kind_At.First), Offset (Kind_At.Last + 1),
           "a package of kind library has no program lines; a package"
           & " that builds programs is kind program");
      end if;
   end Parse;

   --  Child joined to Directory with `.` segments left out and each
   --  `..` taking away the segment before it, as Windows and Go's
   --  filepath.Clean read a path: needs ../b from app is b, on every
   --  host, whatever links app's parent holds (D6372).
   function Joined (Directory, Child : String) return String is
      Whole : constant String :=
        (if Directory = "." then Child
         else Landin.Paths.Joined_Path (Directory, Child));
      Absolute : constant Boolean :=
        Whole'Length > 0 and then Whole (Whole'First) = '/';
      Kept : Landin.Platform.Path_List;
      First : Positive := Whole'First;
      Result : US.Unbounded_String;
   begin
      for Position in Whole'First .. Whole'Last + 1 loop
         if Position > Whole'Last or else Whole (Position) = '/' then
            declare
               Segment : constant String := Whole (First .. Position - 1);
            begin
               if Segment = "" or else Segment = "." then
                  null;
               elsif Segment = ".."
                 and then not Kept.Is_Empty
                 and then Kept.Last_Element /= ".."
               then
                  Kept.Delete_Last;
               elsif Segment = ".." and then Absolute then
                  null;
               else
                  Kept.Append (Segment);
               end if;
            end;
            First := Position + 1;
         end if;
      end loop;
      if Absolute then
         US.Append (Result, "/");
      end if;
      for Index in Kept.First_Index .. Kept.Last_Index loop
         if Index > Kept.First_Index then
            US.Append (Result, "/");
         end if;
         US.Append (Result, Kept (Index));
      end loop;
      return (if US.Length (Result) = 0 then "." else US.To_String (Result));
   end Joined;

   --  D6397: whether Path, walked one component at a time as the host
   --  resolves it, passes through or ends in Root's vendor/ or .landin/:
   --  each directory it enters, each link it follows and where it ends,
   --  checked before a `..` leaves it, so a fetch that replaced them
   --  would take nothing on the way.  What the walk cannot inspect counts
   --  as passing: a component the host cannot say is no link, a name
   --  longer than every host takes, a chain of more links than it follows.
   function Leads_Into_Fetched
     (Host : Landin.Platform.Filesystem'Class; Root, Path : String)
      return Boolean;
   function Leads_Into_Fetched
     (Host : Landin.Platform.Filesystem'Class; Root, Path : String)
      return Boolean
   is
      Real_Root : constant String := Host.Real_Path (Root);

      function Below (Item, Kept : String) return Boolean
      is (Starts_With (Item & "/", Kept & "/")
          or else Host.Same_File (Item, Kept));
      function Owned (Item : String) return Boolean
      is (Below (Item, Joined (Root, "vendor"))
          or else Below (Item, Joined (Root, ".landin"))
          or else (Real_Root /= ""
                   and then (Below (Item, Joined (Real_Root, "vendor"))
                             or else Below
                               (Item, Joined (Real_Root, ".landin")))));

      --  What is left to walk, and where the walk is: a directory with
      --  no link in it, "" for the working directory, "/" for the root.
      Rest : US.Unbounded_String := US.To_Unbounded_String (Path);
      Here : US.Unbounded_String :=
        US.To_Unbounded_String
          (if Path'Length > 0 and then Path (Path'First) = '/' then "/"
           else "");
      Links : Natural := 0;
      Kind : Landin.Platform.Link_Status;
      Target : US.Unbounded_String;
      --  The longest path every host takes whole, PATH_MAX less its NUL
      --  on Linux; Darwin's is shorter, and its own refusal fails closed.
      Longest_Path : constant := 4095;
   begin
      while US.Length (Rest) > 0 loop
         declare
            Left : constant String := US.To_String (Rest);
            Slash : constant Natural := Ada.Strings.Fixed.Index (Left, "/");
            Part : constant String :=
              (if Slash = 0 then Left else Left (Left'First .. Slash - 1));
            At_Now : constant String := US.To_String (Here);
         begin
            Rest := US.To_Unbounded_String
              (if Slash = 0 then "" else Left (Slash + 1 .. Left'Last));
            if Part = "" or else Part = "." then
               null;
            elsif Part = ".." then
               declare
                  Last : constant Natural := Ada.Strings.Fixed.Index
                    (At_Now, "/", Ada.Strings.Backward);
               begin
                  if At_Now = "/" then
                     null;
                  elsif At_Now = ""
                    or else At_Now = ".."
                    or else Ends_With (At_Now, "/..")
                  then
                     Here := US.To_Unbounded_String
                       ((if At_Now = "" then "" else At_Now & "/") & "..");
                  elsif Last = 0 then
                     Here := US.Null_Unbounded_String;
                  elsif Last = At_Now'First then
                     Here := US.To_Unbounded_String ("/");
                  else
                     Here := US.To_Unbounded_String
                       (At_Now (At_Now'First .. Last - 1));
                  end if;
               end;
            else
               declare
                  Next : constant String :=
                    (if At_Now = "" then Part
                     elsif At_Now = "/" then "/" & Part
                     else At_Now & "/" & Part);
               begin
                  --  Fail closed: a name the host may not take, or a
                  --  component it cannot say is no link, counts as
                  --  passing through them.
                  if Next'Length > Longest_Path or else Owned (Next) then
                     return True;
                  end if;
                  Host.Inspect_Link (Next, Kind, Target);
                  if Kind = Landin.Platform.Uninspectable then
                     return True;
                  elsif Kind = Landin.Platform.A_Link then
                     Links := Links + 1;
                     declare
                        Named : constant String := US.To_String (Target);
                     begin
                        if Links > 255 or else Named = "" then
                           return True;
                        end if;
                        Rest := US.To_Unbounded_String
                          (Named
                           & (if US.Length (Rest) = 0 then ""
                              else "/" & US.To_String (Rest)));
                        if Named (Named'First) = '/' then
                           Here := US.To_Unbounded_String ("/");
                        end if;
                     end;
                  else
                     Here := US.To_Unbounded_String (Next);
                  end if;
               end;
            end if;
         end;
      end loop;
      return False;
   end Leads_Into_Fetched;

   procedure Load
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Remote    : in out Remote_Source'Class;
      Sources   : in out Landin.Source.Sets.Source_Set;
      Found     : in out Landin.Diagnostics.Diagnostic_List;
      Result    : out Project;
      Status    : out Load_Status;
      Problem   : out US.Unbounded_String)
   is
      --  Who needs each package, by its index, for a refusal to name.
      Needed_By : Landin.Platform.Path_List;

      --  L0703 and the codes beside it carry no note: their rows admit
      --  none (D761).
      procedure Refuse_At
        (From : Manifest; Where : Landin.Source.Span; Message : String;
         Code : DC.Code_Name := DC.Package_Unresolved);
      procedure Refuse_At
        (From : Manifest; Where : Landin.Source.Span; Message : String;
         Code : DC.Code_Name := DC.Package_Unresolved)
      is
      begin
         Landin.Diagnostics.Append
           (Found,
            Landin.Diagnostics.Make
              (Code    => DC.Code (Code),
               Level   => Landin.Diagnostics.Error,
               Source  => From.Source,
               Where   => Where,
               Message => Message));
         Status := Refused;
      end Refuse_At;

      --  The manifest of the package in Package_Directory read into Into;
      --  Read_Ok false when it could not be read, which Problem says.
      procedure Read_One
        (Package_Directory : String;
         Into : out Manifest;
         Was_Read : out Boolean;
         Is_Valid : out Boolean);
      procedure Read_One
        (Package_Directory : String;
         Into : out Manifest;
         Was_Read : out Boolean;
         Is_Valid : out Boolean)
      is
         Path : constant String :=
           Joined (Package_Directory, Landin.Paths.Manifest_Name);
         Content : US.Unbounded_String;
         Read : Landin.Platform.Read_Status;
      begin
         Into := (others => <>);
         Is_Valid := False;
         if Host.Is_Directory (Path) then
            Was_Read := False;
            return;
         end if;
         Host.Read_File (Path, Content, Read);
         Was_Read := Read = Landin.Platform.Read_Ok;
         if Was_Read then
            Parse (US.To_String (Content), Path, Sources, Found, Into,
                   Is_Valid);
            Into.Directory := US.To_Unbounded_String (Package_Directory);
         end if;
      end Read_One;

      --  Current's need, written Written at Where, of the package in
      --  Place.  Fetched_From and Tree_Root are what the package found
      --  there was fetched as; Wanted the name its location gives it, or
      --  "" for a local need.  False when the read must stop.
      function Reach
        (Current      : Manifest;
         Where        : Landin.Source.Span;
         Written      : String;
         Place        : String;
         Fetched_From : String;
         Tree_Root    : String;
         Wanted       : String;
         From_Index   : Positive;
         Location     : String := "";
         Stood_In     : String := "") return Boolean;
      function Reach
        (Current      : Manifest;
         Where        : Landin.Source.Span;
         Written      : String;
         Place        : String;
         Fetched_From : String;
         Tree_Root    : String;
         Wanted       : String;
         From_Index   : Positive;
         Location     : String := "";
         Stood_In     : String := "") return Boolean
      is
         Other : Manifest;
         Was_Read, Is_Valid : Boolean;
         Known : Natural := 0;
      begin
         if not Host.Is_Directory (Place) then
            Refuse_At (Current, Where, "needs " & Written & ": no"
              & " directory " & Place & "; a needs path is"
              & " relative to the directory of the"
              & " landin.package that writes it");
            return True;
         end if;
         --  D6397: the project's vendor/ and .landin/ are refine fetch's,
         --  which may replace all of them, so no package of the project's
         --  own, nor its landin.package, is there or reached through them.
         if Fetched_From = "" then
            declare
               Root : constant String :=
                 US.To_String (Result.Packages.First_Element.Directory);
               Inside : constant Boolean :=
                 Leads_Into_Fetched (Host, Root, Place)
                 or else Leads_Into_Fetched
                   (Host, Root, Joined (Place, Landin.Paths.Manifest_Name));
            begin
               if Inside then
                  Refuse_At (Current, Where, "needs " & Written & ": "
                    & Place & " is in the project's vendor/ or .landin/,"
                    & " or reached through them or through a name refine"
                    & " cannot inspect, and they hold what refine fetch"
                    & " writes and nothing of the project's own; move the"
                    & " package out of them, by a short path of its own");
                  return True;
               end if;
            end;
         end if;
         if Host.Same_File (Place, US.To_String (Current.Directory)) then
            Refuse_At (Current, Where, "needs " & Written & " names "
              & US.To_String (Current.Name) & "'s own directory;"
              & " a package does not need itself");
            return True;
         end if;
         for Index in 1 .. Natural (Result.Packages.Length) loop
            if Host.Same_File
              (Place, US.To_String (Result.Packages (Index).Directory))
            then
               Known := Index;
               exit;
            end if;
         end loop;
         if Known = 0 then
            if Natural (Result.Packages.Length) >= Most_Packages then
               Refuse_At (Current, Where, "a project holds at most"
                 & Natural'Image (Most_Packages) & " packages");
               return False;
            end if;
            Read_One (Place, Other, Was_Read, Is_Valid);
            if not Was_Read then
               Refuse_At (Current, Where, "needs " & Written & ": "
                 & Place & " holds no readable "
                 & Landin.Paths.Manifest_Name & ", which a"
                 & " package's directory holds to name it");
               return True;
            elsif not Is_Valid then
               Status := Refused;
               return True;
            end if;
            Other.Fetched_From := US.To_Unbounded_String (Fetched_From);
            Other.Tree_Root := US.To_Unbounded_String (Tree_Root);
            if Wanted /= "" and then US.To_String (Other.Name) /= Wanted then
               --  D6389: a location names its package.
               Refuse_At (Current, Where, "needs " & Written & ": "
                 & Place & " is package " & US.To_String (Other.Name)
                 & ", and the location names " & Wanted & "; a remote"
                 & " package's landin.package names it by its location's"
                 & " last two segments, and a fork keeps the name of the"
                 & " package it stands for");
               return True;
            end if;
            for Index in 1 .. Natural (Result.Packages.Length) loop
               if Result.Packages (Index).Name = Other.Name then
                  Refuse_At (Current, Where, "needs " & Written & ": "
                    & Place & " is package "
                    & US.To_String (Other.Name) & ", and so is "
                    & US.To_String (Result.Packages (Index).Directory)
                    & (if Index = 1 then ", the project's own"
                       else ", which " & Needed_By (Index) & " needs")
                    & "; a program holds one package of each"
                    & " name [1470], so make every needs line of"
                    & " it name one directory or one remote package");
                  return True;
               end if;
            end loop;
            Result.Packages.Append (Other);
            Needed_By.Append (US.To_String (Current.Name));
            Known := Natural (Result.Packages.Length);
         elsif Wanted /= ""
           and then US.To_String (Result.Packages (Known).Name) /= Wanted
         then
            Refuse_At (Current, Where, "needs " & Written & ": "
              & Place & " is package "
              & US.To_String (Result.Packages (Known).Name)
              & ", and the location names " & Wanted);
            return True;
         end if;
         declare
            Pair : constant String := US.To_String (Current.Name)
              & " " & US.To_String (Result.Packages (Known).Name);
         begin
            if not Result.Needs.Contains (Pair) then
               Result.Needs.Append (Pair);
            end if;
         end;
         Result.Edges.Append
           (Edge'(From => From_Index, To => Known,
                  Written => US.To_Unbounded_String (Written),
                  Location => US.To_Unbounded_String (Location),
                  Stood_In => US.To_Unbounded_String (Stood_In)));
         return True;
      end Reach;

      Next : Positive := 1;
   begin
      Result := (others => <>);
      Status := Read;
      Problem := US.Null_Unbounded_String;
      declare
         First : Manifest;
         Was_Read, Is_Valid : Boolean;
      begin
         if not Host.Is_Directory (Directory) then
            Status := Missing;
            Problem := US.To_Unbounded_String
              ("no directory " & Directory & ": name the package's"
               & " directory, which holds its landin.package");
            return;
         end if;
         Read_One (Directory, First, Was_Read, Is_Valid);
         if not Was_Read then
            Status := Missing;
            Problem := US.To_Unbounded_String
              ((if Host.Exists (Joined (Directory, Landin.Paths.Manifest_Name))
                then Joined (Directory, Landin.Paths.Manifest_Name)
                  & " cannot be read"
                else "no " & Landin.Paths.Manifest_Name & " in "
                  & Directory & ": a project's directory holds one that"
                  & " describes its package, beginning package OWNER/NAME;"
                  & " docs/commands.md shows one"));
            return;
         end if;
         if not Is_Valid then
            Status := Refused;
            return;
         end if;
         --  D6397: nor the project's own landin.package.
         if Leads_Into_Fetched
           (Host, Directory, Joined (Directory, Landin.Paths.Manifest_Name))
         then
            Status := Missing;
            Problem := US.To_Unbounded_String
              (Joined (Directory, Landin.Paths.Manifest_Name) & " lies in,"
               & " or leads through, the project's vendor/ or .landin/,"
               & " or through a name refine cannot inspect, and they hold"
               & " what refine fetch writes and nothing of the project's"
               & " own; make it a file of the project's own");
            return;
         end if;
         Result.Packages.Append (First);
         Needed_By.Append ("");
      end;

      while Next <= Natural (Result.Packages.Length) loop
         declare
            Current : constant Manifest := Result.Packages (Next);
            Root : constant Manifest := Result.Packages.First_Element;
            Fetched : constant Boolean := Current.Fetched_From /= "";
         begin
            for Need in 1 .. Natural (Current.Needs.Length) loop
               declare
                  Written : constant String := Current.Needs (Need);
                  Place : constant String :=
                    Joined (US.To_String (Current.Directory), Written);
                  Tree : constant String := US.To_String (Current.Tree_Root);
               begin
                  --  D6397: a fetched package's local needs stay inside
                  --  the tree fetched, which is all that was verified.
                  if Fetched
                    and then not Starts_With (Place & "/", Tree & "/")
                  then
                     Refuse_At (Current, Current.Need_Spans (Need),
                       "needs " & Written & ": the package fetched for "
                       & US.To_String (Current.Fetched_From) & " needs "
                       & Place & ", outside the tree fetched for it; a"
                       & " fetched package needs another by its location");
                  else
                     exit when not Reach
                       (Current, Current.Need_Spans (Need), Written, Place,
                        US.To_String (Current.Fetched_From), Tree, "",
                        Next);
                  end if;
               end;
            end loop;
            for Each of Current.Remotes loop
               declare
                  Location : US.Unbounded_String := Each.Location;
                  Version : US.Unbounded_String := Each.Version;
                  Written : constant String :=
                    US.To_String (Each.Location) & " "
                    & US.To_String (Each.Version);
                  Wanted : constant String :=
                    PV.Identity (US.To_String (Each.Location));
                  Local : US.Unbounded_String;
                  Tree, Why : US.Unbounded_String;
                  Code : DC.Code_Name;
               begin
                  --  D6396: the project's own instead lines.
                  for Other of Root.Insteads loop
                     if Other.Location = Each.Location then
                        if Other.Path /= "" then
                           Local := Other.Path;
                        else
                           Location := Other.By_Location;
                           Version := Other.By_Version;
                        end if;
                     end if;
                  end loop;
                  if Local /= "" then
                     exit when not Reach
                       (Current, Each.Span, Written,
                        Joined (US.To_String (Root.Directory),
                                US.To_String (Local)),
                        "", "", Wanted, Next,
                        US.To_String (Each.Location),
                        US.To_String (Local));
                  else
                     Remote.Find (US.To_String (Location),
                                  US.To_String (Version), Tree, Why, Code);
                     if Why /= "" then
                        Refuse_At (Current, Each.Span,
                          "needs " & Written & ": " & US.To_String (Why),
                          Code);
                     else
                        exit when not Reach
                          (Current, Each.Span, Written, US.To_String (Tree),
                           US.To_String (Location), US.To_String (Tree),
                           Wanted, Next, US.To_String (Each.Location),
                           (if Location = Each.Location then ""
                            else US.To_String (Location) & " "
                              & US.To_String (Version)));
                     end if;
                  end if;
               end;
            end loop;
         end;
         Next := Next + 1;
      end loop;
   end Load;

   procedure Check_Programs
     (Host       : Landin.Platform.Filesystem'Class;
      Of_Project : Project;
      Found      : in out Landin.Diagnostics.Diagnostic_List;
      Valid      : out Boolean)
   is
   begin
      Valid := True;
      if Of_Project.Packages.Is_Empty then
         return;
      end if;
      declare
         Root : constant Manifest := Of_Project.Packages.First_Element;
         Base : constant String := US.To_String (Root.Directory);
      begin
         for Index in 1 .. Natural (Root.Programs.Length) loop
            declare
               Module : constant String :=
                 US.To_String (Root.Programs (Index).Module);
            begin
               --  Each directory from the package's down to the module's.
               for Position in Module'First .. Module'Last + 1 loop
                  if Module /= "." and then
                    (Position > Module'Last or else Module (Position) = '/')
                  then
                     declare
                        Below : constant String :=
                          Module (Module'First .. Position - 1);
                        Holder : constant String := Joined (Base, Below);
                     begin
                        if Host.Exists
                          (Joined (Holder, Landin.Paths.Manifest_Name))
                        then
                           declare
                              Made : Landin.Diagnostics.Diagnostic :=
                                Landin.Diagnostics.Make
                                  (Code    => DC.Code
                                     (DC.Nested_Package_Import),
                                   Level   => Landin.Diagnostics.Error,
                                   Source  => Root.Source,
                                   Where   => Root.Program_Spans (Index),
                                   Message => "program "
                                     & US.To_String
                                         (Root.Programs (Index).Name)
                                     & " starts in " & Module & ", which"
                                     & " is in " & Holder & ", a package"
                                     & " of its own: " & Holder
                                     & " holds a landin.package");
                           begin
                              Landin.Diagnostics.Add_Note
                                (Made, "D6370: a directory that holds a"
                                 & " landin.package is another package,"
                                 & " never a module of the one around it;"
                                 & " build that package from its own"
                                 & " directory");
                              Landin.Diagnostics.Append (Found, Made);
                              Valid := False;
                           end;
                           exit;
                        end if;
                     end;
                  end if;
               end loop;
            end;
         end loop;
      end;
   end Check_Programs;

   function Roots (Of_Project : Project) return Landin.Platform.Path_List is
      Result : Landin.Platform.Path_List;
   begin
      for Each of Of_Project.Packages loop
         Result.Append ("--root=" & US.To_String (Each.Name) & "="
           & US.To_String (Each.Directory));
      end loop;
      return Result;
   end Roots;

   function Rules (Of_Project : Project) return Landin.Driver.Package_Rules is
      Result : Landin.Driver.Package_Rules := Landin.Driver.No_Packages;
   begin
      for Each of Of_Project.Packages loop
         Result.Names.Append (US.To_String (Each.Name));
      end loop;
      Result.Needs := Of_Project.Needs;
      if not Of_Project.Packages.Is_Empty then
         Result.Entry_Package := Of_Project.Packages.First_Element.Name;
      end if;
      return Result;
   end Rules;

   function Profile_Of
     (Of_Project : Project; Name : String; Found : out Boolean)
      return Profile
   is
   begin
      Found := Name = "";
      if not Of_Project.Packages.Is_Empty and then Name /= "" then
         for Each of Of_Project.Packages.First_Element.Profiles loop
            if US.To_String (Each.Name) = Name then
               Found := True;
               return Each;
            end if;
         end loop;
      end if;
      return (Name => US.To_Unbounded_String
                (if Name = "" then Default_Profile else Name),
              Settings => Landin.Platform.No_Arguments,
              Runner => US.Null_Unbounded_String);
   end Profile_Of;

   function Profile_Names (Of_Project : Project) return String is
      Text : US.Unbounded_String;
   begin
      if Of_Project.Packages.Is_Empty
        or else Of_Project.Packages.First_Element.Profiles.Is_Empty
      then
         return "none";
      end if;
      declare
         Profiles : constant Profile_Vectors.Vector :=
           Of_Project.Packages.First_Element.Profiles;
         Last : constant Natural := Natural (Profiles.Length);
      begin
         for Index in 1 .. Last loop
            US.Append (Text,
              (if Index = 1 then ""
               elsif Index = Last then " and "
               else ", ") & US.To_String (Profiles (Index).Name));
         end loop;
      end;
      return US.To_String (Text);
   end Profile_Names;

   --  What a compilation option is replaced by: its stem, and for
   --  `--option=NAME=VALUE` the stem and the name.
   function Option_Key (Text : String) return String;
   function Option_Key (Text : String) return String is
      Equal : constant Natural := Ada.Strings.Fixed.Index (Text, "=");
   begin
      if Equal = 0 then
         return Text;
      elsif Text (Text'First .. Equal - 1) = "--option" then
         declare
            Second : constant Natural :=
              Ada.Strings.Fixed.Index (Text (Equal + 1 .. Text'Last), "=");
         begin
            return (if Second = 0 then Text
                    else Text (Text'First .. Second - 1));
         end;
      else
         return Text (Text'First .. Equal - 1);
      end if;
   end Option_Key;

   function Options
     (Of_Project : Project;
      Chosen     : Profile;
      Given      : Landin.Platform.Path_List) return Landin.Platform.Path_List
   is
      Result : Landin.Platform.Path_List;

      procedure Put (Text : String);
      procedure Put (Text : String) is
      begin
         for Index in 1 .. Natural (Result.Length) loop
            if Option_Key (Result (Index)) = Option_Key (Text) then
               Result.Replace_Element (Index, Text);
               return;
            end if;
         end loop;
         Result.Append (Text);
      end Put;
   begin
      if not Of_Project.Packages.Is_Empty then
         for Text of Of_Project.Packages.First_Element.Options loop
            Put (Text);
         end loop;
      end if;
      for Text of Chosen.Settings loop
         Put (Text);
      end loop;
      --  The command line's options are passed on as written, each one
      --  replacing the setting of its option the manifests gave; one
      --  given twice, or a repeatable one, `-L` and `--warn` among them,
      --  reaches the compiler as often as it was given.  The command
      --  line's roots are the caller's: they come before the project's.
      declare
         From_Manifests : constant Natural := Natural (Result.Length);
         Replaced : array (1 .. From_Manifests) of Boolean :=
           [others => False];
         Taken : Boolean;
      begin
         for Text of Given loop
            if not Starts_With (Text, "--root=") then
               Taken := False;
               for Index in 1 .. From_Manifests loop
                  if not Replaced (Index)
                    and then Option_Key (Result (Index)) = Option_Key (Text)
                  then
                     Result.Replace_Element (Index, Text);
                     Replaced (Index) := True;
                     Taken := True;
                     exit;
                  end if;
               end loop;
               if not Taken then
                  Result.Append (Text);
               end if;
            end if;
         end loop;
      end;
      return Result;
   end Options;

end Landin.Manifests;
