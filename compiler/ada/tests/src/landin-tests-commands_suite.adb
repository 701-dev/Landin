with Ada.Containers.Indefinite_Ordered_Sets;
with Ada.Directories;
with Ada.Strings.Fixed;
with Ada.Strings.Unbounded;
with GNAT.SHA256;
with Landin.Build_Identity;
with Landin.Commands;
with Landin.Commands.Catalogue;
with Landin.Commands.Documenting;
with Landin.Commands.Projects;
with Landin.Driver;
with Landin.Diagnostics;
with Landin.Source;
with Landin.Diagnostics.Catalogue;
with Landin.Json;
with Landin.Library_Roots;
with Landin.Package_Locks;
with Landin.Package_Versions;
with Landin.Platform;
with Landin.Splits.Bindings;
with Landin.Splits.Site;
with Landin.Splits.Svd;
with Landin.Platform.Native;
with Landin.Modules.Availability;
with Landin.Targets;
with Landin.Targets.Capabilities;
with Landin.Targets.Selection;
with Landin.Testing.Fakes;
with Landin.Testing.Lanes;

package body Landin.Tests.Commands_Suite is
   package US renames Ada.Strings.Unbounded;
   Source : constant String :=
     "public main: () -> (code: i32) = code = 0 end main";
   function Contains (Text, Needle : String) return Boolean is
     (Ada.Strings.Fixed.Index (Text, Needle) /= 0);

   --  D1292: `refine site` resolves a panic site or a caller's three
   --  coordinates against the build its table was written with, and no
   --  other: assembly by its SHA-256, an ELF by `.landin_id` or its GNU
   --  build ID, a Mach-O by `__TEXT,__landin_id` and its dSYM by UUID.
   --  Every file is the fake filesystem's.
   procedure Site_Is_A_Subcommand
     (Item : in out Landin.Testing.Context);

   procedure Site_Is_A_Subcommand
     (Item : in out Landin.Testing.Context)
   is
      Host  : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      LF : constant Character := Character'Val (10);
      NUL : constant Character := Character'Val (0);
      Build : constant String (1 .. 64) := [others => 'a'];
      Other : constant String (1 .. 64) := [others => 'b'];
      Assembly : constant String := "assembly" & LF;
      --  Filesystem bytes: a colon, a quote and a byte that is no UTF-8.
      Path : constant String :=
        "folder:with""quotes/" & Character'Val (16#FF#) & ".ldn";
      Path_Hex : constant String :=
        "666f6c6465723a776974682271756f7465732fff2e6c646e";

      function Table (Id : String) return String is
        ("{""build_id"":""" & Id & """,""assembly_sha256"":"""
         & GNAT.SHA256.Digest (Assembly) & """,""files"":["
         & "{""file_id"":2,""path_hex"":""" & Path_Hex & ""","
         & """panic_base"":101,""byte_length"":19,"
         & """line_offsets"":[0,5,12]}]}");

      --  VALUE in COUNT little-endian bytes.
      function LE (Value : Natural; Count : Positive) return String;
      function LE (Value : Natural; Count : Positive) return String is
         Result : String (1 .. Count);
         Rest : Natural := Value;
      begin
         for Byte of Result loop
            Byte := Character'Val (Rest mod 256);
            Rest := Rest / 256;
         end loop;
         return Result;
      end LE;

      function Padded (Text : String; Count : Positive) return String is
        (Text & [1 .. Count - Text'Length => NUL]);

      --  A little-endian ELF of one section, NAME holding CONTENT, and
      --  its section names.
      function ELF (Wide : Boolean; Name, Content : String) return String;
      function ELF (Wide : Boolean; Name, Content : String) return String
      is
         Header : constant Natural := (if Wide then 64 else 52);
         Entry_Size : constant Natural := (if Wide then 64 else 40);
         Names : constant String := NUL & Name & NUL & ".shstrtab" & NUL;
         Content_At : constant Natural := Header;
         Names_At : constant Natural := Content_At + Content'Length;
         Table_At : constant Natural := Names_At + Names'Length;

         function Section (Name_At, Offset, Size : Natural) return String is
           (if Wide
            then LE (Name_At, 4) & LE (1, 4) & LE (0, 8) & LE (0, 8)
              & LE (Offset, 8) & LE (Size, 8) & LE (0, 24)
            else LE (Name_At, 4) & LE (1, 4) & LE (0, 4) & LE (0, 4)
              & LE (Offset, 4) & LE (Size, 4) & LE (0, 16));
      begin
         return Character'Val (16#7F#) & "ELF"
           & Character'Val (if Wide then 2 else 1) & Character'Val (1)
           & Character'Val (1) & LE (0, 9)
           & LE (2, 2) & LE (0, 2) & LE (1, 4)
           & (if Wide
              then LE (0, 8) & LE (0, 8) & LE (Table_At, 8)
              else LE (0, 4) & LE (0, 4) & LE (Table_At, 4))
           & LE (0, 4) & LE (Header, 2) & LE (0, 2) & LE (0, 2)
           & LE (Entry_Size, 2) & LE (3, 2) & LE (2, 2)
           & Content & Names
           & Section (0, 0, 0)
           & Section (1, Content_At, Content'Length)
           & Section (Name'Length + 2, Names_At, Names'Length);
      end ELF;

      --  The 32 bytes a build ID's 64 digits spell, all 16#aa#.
      Note : constant String :=
        LE (4, 4) & LE (32, 4) & LE (3, 4) & "GNU" & NUL
        & [1 .. 32 => Character'Val (16#AA#)];

      --  A thin arm64 Mach-O: an executable (2) with `__landin_id`
      --  holding ID, or a dSYM's DWARF file (10), and its UUID.
      function Mach_O (Kind : Natural; UUID : Character; Id : String)
        return String;
      function Mach_O (Kind : Natural; UUID : Character; Id : String)
        return String
      is
         Segment : constant String :=
           LE (16#19#, 4) & LE (152, 4) & Padded ("__TEXT", 16)
           & LE (0, 8) & LE (0, 8) & LE (0, 8) & LE (0, 8)
           & LE (0, 4) & LE (0, 4) & LE (1, 4) & LE (0, 4)
           & Padded ("__landin_id", 16) & Padded ("__TEXT", 16)
           & LE (0, 8) & LE (Id'Length, 8) & LE (32 + 24 + 152, 4)
           & LE (0, 28);
         Commands : constant String :=
           LE (16#1B#, 4) & LE (24, 4) & [1 .. 16 => UUID]
           & (if Kind = 2 then Segment else "");
      begin
         return Character'Val (16#CF#) & Character'Val (16#FA#)
           & Character'Val (16#ED#) & Character'Val (16#FE#)
           & LE (16#0100000C#, 4) & LE (0, 4) & LE (Kind, 4)
           & LE ((if Kind = 2 then 2 else 1), 4)
           & LE (Commands'Length, 4) & LE (0, 4) & LE (0, 4)
           & Commands & (if Kind = 2 then Id else "");
      end Mach_O;

      --  `refine site WORDS` is `refine-site WORDS` (D1383).
      function Run (Words : Landin.Platform.Path_List)
        return Landin.Driver.Outcome;
      function Run (Words : Landin.Platform.Path_List)
        return Landin.Driver.Outcome
      is
         Rest : Landin.Platform.Path_List := Words;
      begin
         Rest.Delete_First;
         return Landin.Splits.Site.Execute (Rest, Host, Tools);
      end Run;

      procedure Answers (Words : Landin.Platform.Path_List; Line : String);
      procedure Answers (Words : Landin.Platform.Path_List; Line : String)
      is
         Got : constant Landin.Driver.Outcome := Run (Words);
      begin
         Landin.Testing.Check
           (Item, Got.Status = Landin.Driver.Status_Success
              and then US.To_String (Got.Output) = Line & LF,
            Line & " is answered: " & US.To_String (Got.Output)
            & US.To_String (Got.Report));
      end Answers;

      procedure Refuses
        (Words : Landin.Platform.Path_List; Code, Part : String);
      procedure Refuses
        (Words : Landin.Platform.Path_List; Code, Part : String)
      is
         Got : constant Landin.Driver.Outcome := Run (Words);
         Said : constant String := US.To_String (Got.Report);
      begin
         Landin.Testing.Check
           (Item, Got.Status = Landin.Driver.Status_Reported
              and then US.Length (Got.Output) = 0
              and then Contains (Said, "error[" & Code & "]")
              and then Contains (Said, Part),
            Code & " " & Part & " is reported: " & Said);
      end Refuses;

      function Kind_Name (Kind : Natural) return String is
        (case Kind is
            when 0 => "out_of_range", when 1 => "overflow",
            when 2 => "bad_conversion", when 3 => "unreachable",
            when others => "stack_exhausted");

      procedure Misused (Words : Landin.Platform.Path_List);
      procedure Misused (Words : Landin.Platform.Path_List) is
      begin
         Landin.Testing.Check_Equal
           (Item, Run (Words).Status, Landin.Driver.Status_Misuse,
            "one site or three coordinates are asked for");
      end Misused;
   begin
      Host.Add_File ("p.s", Assembly);
      Host.Add_File ("p.s.sources.json", Table (Build));
      Host.Add_File ("other.s", "another assembly" & LF);
      Host.Add_File ("other.json", Table (Other));
      Host.Add_File ("broken.json", "{""build_id"":");
      Host.Add_File ("bare.json", "{""files"":[]}");
      Host.Add_File ("fw.elf", ELF (False, ".landin_id", Build));
      Host.Add_File
        ("hosted", ELF (True, ".note.gnu.build-id", Note));
      Host.Add_File ("stripped", ELF (True, ".text", "code"));
      Host.Add_File ("cut.elf", ELF (False, ".landin_id", Build) (1 .. 60));
      Host.Add_File ("app", Mach_O (2, 'u', Build));
      Host.Add_File ("app.dwarf", Mach_O (10, 'u', ""));
      Host.Add_File ("wrong.dwarf", Mach_O (10, 'v', ""));
      --  All identity fields survive, but the declared table or
      --  command area extends one byte beyond the file.
      declare
         Image : constant String := ELF (True, ".note.gnu.build-id", Note);
         Symbols : String := Mach_O (10, 'u', "");
      begin
         Host.Add_File ("short.elf", Image (1 .. Image'Last - 1));
         Symbols (21 .. 24) := LE (Symbols'Length - 32 + 1, 4);
         Host.Add_File ("short.dwarf", Symbols);
      end;
      --  A site is five check families at each source byte.
      for Kind in 0 .. 4 loop
         Answers (["site", "p.s",
                   Ada.Strings.Fixed.Trim
                     (Natural'Image (101 + 5 * 14 + Kind),
                      Ada.Strings.Both)],
                  Path & ":3:3 (" & Kind_Name (Kind) & ")");
      end loop;
      Answers (["site", "p.s", "0xAC"], Path & ":3:3 (overflow)");
      Answers (["site", "p.s", "101"], Path & ":1:1 (out_of_range)");
      Answers (["site", "p.s", "200"], Path & ":3:8 (stack_exhausted)");
      --  A caller's coordinates name the file and are printed as given.
      Answers (["site", "p.s", "2", "42", "9"], Path & ":42:9");
      Answers (["site", "p.s", "2", "2147483648", "0xFFFFFFFF"],
               Path & ":2147483648:4294967295");
      Refuses (["site", "p.s", "2", "42", "4294967296"],
               "L0690", "must each fit in a u32");
      --  Each kind of build is held to the table's identity.
      Answers (["site", "--map=p.s.sources.json", "fw.elf", "172"],
               Path & ":3:3 (overflow)");
      Answers (["site", "hosted", "--map", "p.s.sources.json", "172"],
               Path & ":3:3 (overflow)");
      Answers (["site", "--map=p.s.sources.json", "app", "2", "1", "1"],
               Path & ":1:1");
      Answers (["site", "--map=p.s.sources.json", "--dsym=app.dwarf",
                "app", "172"], Path & ":3:3 (overflow)");
      Refuses (["site", "--map=p.s.sources.json", "other.s", "172"],
               "L0689", "other.s is not the build p.s.sources.json was"
               & " written with");
      Refuses (["site", "--map=other.json", "fw.elf", "172"], "L0689",
               "fw.elf is build " & Build & ", and other.json was written"
               & " with build " & Other);
      Refuses (["site", "--map=other.json", "hosted", "172"], "L0689",
               "hosted is build " & Build);
      Refuses (["site", "--map=other.json", "app", "172"], "L0689",
               "app is build " & Build);
      Refuses (["site", "--map=p.s.sources.json", "stripped", "172"],
               "L0689", "stripped carries no build identity");
      Refuses (["site", "--map=p.s.sources.json", "cut.elf", "172"],
               "L0689", "cut.elf is not a complete");
      Refuses (["site", "--map=p.s.sources.json", "short.elf", "172"],
               "L0689", "short.elf is not a complete");
      Refuses (["site", "--map=p.s.sources.json", "--dsym=short.dwarf",
                "app", "172"], "L0689", "short.dwarf is not a complete");
      Refuses (["site", "--map=p.s.sources.json", "--dsym=wrong.dwarf",
                "app", "172"], "L0689", "wrong.dwarf is not the dSYM of app");
      Refuses (["site", "--map=p.s.sources.json", "--dsym=app.dwarf",
                "fw.elf", "172"], "L0689", "app.dwarf is not the dSYM of");
      Refuses (["site", "--map=p.s.sources.json", "app.dwarf", "172"],
               "L0689", "name the executable");
      --  What the table does not hold.
      Refuses (["site", "p.s", "0"], "L0690", "site 0 is the compiler's");
      Refuses (["site", "p.s", "100"], "L0690", "site 100 is in no file");
      Refuses (["site", "p.s", "201"], "L0690", "site 201 is in no file");
      Refuses (["site", "p.s", "4294967296"], "L0690", "is not a site");
      Refuses (["site", "p.s", "12x"], "L0690", "`12x` is not a site");
      Refuses (["site", "p.s", "8", "42", "9"], "L0690",
               "file 8 is not one file of p.s.sources.json");
      Refuses (["site", "p.s", "2", "0", "9"], "L0690",
               "three positive numbers");
      --  A table that is none, and one that is not there.
      Refuses (["site", "--map=broken.json", "p.s", "172"], "L0688",
               "broken.json is not a source table refine wrote");
      Refuses (["site", "--map=bare.json", "p.s", "172"], "L0688",
               "it needs build_id, assembly_sha256 and files");
      Refuses (["site", "fw.elf", "172"], "L0003",
               "cannot read the source table fw.elf.sources.json: it does"
               & " not exist; refine compile --panic-map writes it");
      Refuses (["site", "absent", "172"], "L0003",
               "cannot read the build absent: it does not exist");
      Misused (["site"]);
      Misused (["site", "p.s"]);
      Misused (["site", "p.s", "2", "42"]);
      Misused (["site", "p.s", "2", "42", "9", "1"]);
      Landin.Testing.Check
        (Item, Tools.Run_Count = 0, "no tool is run to resolve a site");
   end Site_Is_A_Subcommand;

   procedure Help_And_Queries (Item : in out Landin.Testing.Context);
   procedure Help_And_Queries (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      procedure Help (Args : Landin.Platform.Path_List);
      procedure Help (Args : Landin.Platform.Path_List) is
         Result : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute (Args, Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal (Item, Result.Status, 0, "help succeeds");
         Landin.Testing.Check_Equal
           (Item, US.To_String (Result.Output),
            Landin.Commands.Catalogue.Usage
              (Landin.Commands.Catalogue.Compile),
            "all help routes describe the compile command");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Result.Output),
                            "firmware targets" & ASCII.LF
                            & "support --debug lines")
              and then Contains (US.To_String (Result.Output),
                                 "Select the firmware entry routine"),
            "compile help describes every firmware target");
      end Help;
   begin
      Host.Raise_On_Read;
      Help (["compile", "--help"]);
      Help (["--help", "compile"]);
      Help (["help", "compile"]);
      declare
         package J renames Landin.Json;
         Machine : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["targets", "--json"], Host, Tools, Meter);
         Human : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute (["targets"], Host, Tools, Meter);
         Doc : J.Document;
         Seen_Xtensa : Boolean := False;
      begin
         Landin.Testing.Check
           (Item, Machine.Status = 0 and then Human.Status = 0,
            "both target queries succeed");
         J.Parse (Doc, US.To_String (Machine.Output));
         Landin.Testing.Check
           (Item, J.Ok (Doc), "target query is structured JSON");
         declare
            Rows : constant J.Value :=
              J.Member (Doc, J.Root (Doc), "targets");
         begin
            Landin.Testing.Check_Equal
              (Item, J.Length (Doc, Rows),
               Landin.Targets.Selection.Described_Count,
               "every described target reports its debug capability");
            for Index in 1 .. J.Length (Doc, Rows) loop
               declare
                  Row : constant J.Value := J.Element (Doc, Rows, Index);
                  Name : constant String :=
                    J.Text (Doc, J.Member (Doc, Row, "name"));
                  Debug : constant J.Value := J.Member (Doc, Row, "debug");
                  Expected : constant String :=
                    (if Name in "synthetic-32" | "wasm32" | "wasm32-wasi"
                       | "wasm32-browser"
                     then "none"
                     elsif Name in "cortex-m0" | "rv32" | "xtensa"
                     then "lines" else "full");
               begin
                  Seen_Xtensa := Seen_Xtensa or Name = "xtensa";
                  if Name = "linux-x86-64" then
                     declare
                        Features : constant J.Value :=
                          J.Member (Doc, Row, "features");
                        V4 : constant J.Value :=
                          J.Member (Doc, Features, "x86-64-v4");
                     begin
                        Landin.Testing.Check_Equal
                          (Item, J.Length (Doc, J.Member
                             (Doc, Features, "x86-64-v1")), 0,
                           "the x86-64 baseline assumes no feature");
                        Landin.Testing.Check_Equal
                          (Item, J.Text (Doc, J.Element
                             (Doc, V4, J.Length (Doc, V4))), "avx512vl",
                           "x86-64-v4 lists its features, AVX-512 last");
                     end;
                  end if;
                  Landin.Testing.Check
                    (Item, J.Is_Kind (Doc, Debug, J.String_Value),
                     Name & " debug capability is a JSON string");
                  Landin.Testing.Check_Equal
                    (Item, J.Text (Doc, Debug), Expected,
                     Name & " names the supported debug mode");
                  Landin.Testing.Check
                    (Item, Contains (US.To_String (Human.Output),
                       Name
                       & (if Name = "synthetic-32"
                          then " (checking only)" else "") & ": "
                       & J.Text (Doc, J.Member (Doc, Row, "levels"))
                       & "; debug: " & Expected & ASCII.LF),
                     Name & " plain query names the same debug mode");
               end;
            end loop;
         end;
         Landin.Testing.Check
           (Item, Seen_Xtensa, "Xtensa is included in both target queries");
         --  Which cores each level is, in both queries.
         Landin.Testing.Check
           (Item, Contains (US.To_String (Human.Output),
              "cortex-m0: armv6-m, armv7-m, armv7e-m, armv8-m.main;"
              & " debug: lines" & ASCII.LF
              & "  cores by level: armv6-m: cortex-m0, cortex-m0plus;"
              & " armv7-m: cortex-m3; armv7e-m: cortex-m4, cortex-m7;"
              & " armv8-m.main: cortex-m33" & ASCII.LF)
            and then Contains (US.To_String (Human.Output),
              "  cores by level: rv32imc: esp-rv32imc; rv32imac: hazard3,"
              & " sifive-e31, esp-rv32imac-clic" & ASCII.LF)
            and then Contains (US.To_String (Human.Output),
              "  cores by level: xtensa-esp32: xtensa-lx6; xtensa-esp32s3:"
              & " xtensa-lx7" & ASCII.LF)
            and then not Contains (US.To_String (Human.Output),
              "x86-64-v4; debug: full" & ASCII.LF & "  cores"),
            "the plain query names each firmware level's cores: "
            & US.To_String (Human.Output));
         Landin.Testing.Check
           (Item, Contains (US.To_String (Machine.Output),
              """cores"":[{""name"":""cortex-m0"",""level"":""armv6-m""},"
              & "{""name"":""cortex-m0plus"",""level"":""armv6-m""},"
              & "{""name"":""cortex-m3"",""level"":""armv7-m""},"
              & "{""name"":""cortex-m4"",""level"":""armv7e-m""},"
              & "{""name"":""cortex-m7"",""level"":""armv7e-m""},"
              & "{""name"":""cortex-m33"",""level"":""armv8-m.main""}]")
            and then Contains (US.To_String (Machine.Output),
              """cores"":[]"),
            "the structured query lists each core with its level: "
            & US.To_String (Machine.Output));
      end;
      declare
         Result : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute (["version", "--json"], Host, Tools, Meter);
         Doc : Landin.Json.Document;
      begin
         Landin.Json.Parse (Doc, US.To_String (Result.Output));
         Landin.Testing.Check (Item, Landin.Json.Ok (Doc),
                               "version query is structured JSON");
      end;
      --  D530: `--full` is explain's own option, before or after what it
      --  is asked about, and the command line hands it to the driver.
      --  D1240: the text comes from the library's citations file, found
      --  beside refine or where `--library` says, an option explain takes
      --  as a compilation does.
      declare
         function With_Citations
           return Landin.Testing.Fakes.Fake_Filesystem;

         function With_Citations
           return Landin.Testing.Fakes.Fake_Filesystem is
         begin
            return Made : Landin.Testing.Fakes.Fake_Filesystem do
               Made.Add_Citations;
            end return;
         end With_Citations;

         Beside : constant Landin.Testing.Fakes.Fake_Filesystem :=
           With_Citations;
         Before : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["explain", "--full", "D280"], Beside, Tools, Meter);
         After : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["explain", "D280", "--full"], Beside, Tools, Meter);
         Nowhere : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["explain", "--library=/nowhere", "D280"], Beside, Tools,
              Meter);
         Spaced : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["explain", "D280", "--library", "/elsewhere"], Beside,
              Tools, Meter);
         Elsewhere : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["check", "--full", "main.ldn"], Host, Tools, Meter);
      begin
         Landin.Testing.Check
           (Item, Before.Status = 0
                  and then Ada.Strings.Fixed.Index
                    (US.To_String (Before.Output), "Chosen: ") > 0
                  and then US.To_String (After.Output)
                    = US.To_String (Before.Output),
            "explain --full answers wherever --full is written");
         Landin.Testing.Check_Equal
           (Item, Elsewhere.Status, 2, "--full is explain's alone");
         Landin.Testing.Check
           (Item, Nowhere.Status = 1
                  and then Ada.Strings.Fixed.Index
                    (US.To_String (Nowhere.Report),
                     "/nowhere/citations.txt, which is not there") > 0,
            "explain --library names where the citations are read");
         Landin.Testing.Check
           (Item, Spaced.Status = 1
                  and then Ada.Strings.Fixed.Index
                    (US.To_String (Spaced.Report),
                     "/elsewhere/citations.txt, which is not there") > 0,
            "the command line hands --library DIR to explain as one word");
      end;
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, 0, "informational commands write no files");
      Landin.Testing.Check_Equal
        (Item, Tools.Run_Count, 0, "informational commands invoke no tools");
      Landin.Testing.Check
        (Item, not Landin.Commands.Is_Server (["lsp", "--help"], Host),
         "server help never starts the protocol");
   end Help_And_Queries;

   procedure Actionable_Command_Guidance
     (Item : in out Landin.Testing.Context);

   procedure Actionable_Command_Guidance
     (Item : in out Landin.Testing.Context)
   is
      package C renames Landin.Commands.Catalogue;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Lsp : constant String := C.Usage (C.Server);
      Completion : constant String := C.Usage (C.Completion);
      Result : Landin.Driver.Outcome;
   begin
      Landin.Testing.Check
        (Item, Contains (Lsp, "--stdio") and then Contains (Lsp, "--help")
         and then not Contains (Lsp, "--color")
         and then not Contains (Lsp, "--diagnostics")
         and then not Contains (Lsp, "--verbose")
         and then not Contains (Lsp, "--quiet"),
         "server help advertises only supported options");
      Landin.Testing.Check
        (Item, Contains (C.Usage (C.Compile), "--color")
         and then Contains (C.Usage (C.Format), "--diagnostics"),
         "other commands retain their presentation options");
      --  A supervisor's route, which nothing else held the help to.
      Landin.Testing.Check
        (Item, Contains (C.Usage (C.Run),
           "Ctrl-C reaches the program through the terminal's" & ASCII.LF
           & "foreground process group. A supervisor that signals" & ASCII.LF
           & "refine alone should send SIGTERM or SIGHUP, which" & ASCII.LF
           & "refine forwards before it cleans up; SIGINT and" & ASCII.LF
           & "SIGQUIT sent to refine alone are ignored."),
         "run help says how a supervisor stops a program");
      --  Where the build report is described and where diagnostics go,
      --  in every command that compiles.
      for Command in C.Check .. C.Run loop
         Landin.Testing.Check
           (Item, Contains (C.Usage (Command),
              "The build report's fields are listed under ""The build"
              & ASCII.LF & "report"" in compiler/ada/README.md.")
            and then Contains (C.Usage (Command),
              "Diagnostic format on standard error: human (default),"
              & " short, json"),
            C.Name (Command) & " help names the build report's fields"
            & " and the diagnostics' stream");
      end loop;
      --  An option written as a word of a longer one is offered it.
      Result := Landin.Commands.Execute
        (["check", "--target=rv32", "--firmware=start", "main.ldn"],
         Host, Tools, Meter);
      Landin.Testing.Check
        (Item, Result.Status = 2
         and then Contains (US.To_String (Result.Report),
           "unknown option: --firmware=start; did you mean --firmware-entry"
           & " or --firmware-layout?"),
         "a word of two options offers both: "
         & US.To_String (Result.Report));
      Result := Landin.Commands.Execute
        (["check", "--target=rv32", "--entry=start", "main.ldn"],
         Host, Tools, Meter);
      Landin.Testing.Check
        (Item, Result.Status = 2
         and then Contains (US.To_String (Result.Report),
           "unknown option: --entry=start; did you mean --firmware-entry?"),
         "the last word of an option offers it: "
         & US.To_String (Result.Report));
      Landin.Testing.Check
        (Item, Contains (Completion, "source <(refine completion bash)")
         and then Contains (Completion, "autoload -Uz compinit; compinit")
         and then Contains (Completion, "source <(refine completion zsh)")
         and then Contains (Completion, "refine completion fish | source"),
         "each shell has an activation example");
      Result := Landin.Commands.Execute
        (["fmt", "--stdout", "-"], Host, Tools, Meter);
      Landin.Testing.Check
        (Item, Result.Status = 2
         and then Contains (US.To_String (Result.Report),
                            "fmt does not read standard input")
         and then Contains (US.To_String (Result.Report),
                            "refine fmt --stdout source.ldn")
         and then Contains (US.To_String (Result.Report), "refine lsp"),
         "stdin refusal names file and editor routes");
      Host.Add_File ("main.ldn", Source);
      Host.Add_File ("notes", "some data that is not Landin source");
      Result := Landin.Commands.Execute
        (["run", "--link=libc", "main.ldn", "notes"],
         Host, Tools, Meter, Built_For => "x86_64-pc-linux-gnu");
      Landin.Testing.Check
        (Item, Result.Status = 1
         and then Contains (US.To_String (Result.Report),
                            "refine run ""main.ldn"" -- ""notes"""),
         "data parsed as a second source gets the separator route: "
         & US.To_String (Result.Report));
      declare
         Structured : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["run", "--diagnostics=json", "--link=libc", "main.ldn",
               "notes"], Host, Tools, Meter,
              Built_For => "x86_64-pc-linux-gnu");
         Found, Rendered : Boolean := False;
      begin
         for Index in 1 .. Landin.Diagnostics.Count (Structured.Found) loop
            declare
               D : constant Landin.Diagnostics.Diagnostic :=
                 Landin.Diagnostics.Get (Structured.Found, Index);
            begin
               for N in 1 .. Landin.Diagnostics.Note_Count (D) loop
                  if Contains
                    (Landin.Diagnostics.Nth_Note (D, N),
                     "refine run ""main.ldn"" -- ""notes""")
                  then
                     Found := True;
                     Rendered := Rendered or else Contains
                       (US.To_String (Structured.Report), Landin.Json.Quoted
                          (Landin.Diagnostics.Nth_Note (D, N)));
                  end if;
               end loop;
            end;
         end loop;
         Landin.Testing.Check
           (Item, Structured.Status = 1 and then Found,
            "structured diagnostics retain the same separator repair");
         Landin.Testing.Check
           (Item, Rendered, "JSON rendering includes the separator repair");
      end;
      Result := Landin.Commands.Execute
        (["run", "--link=libc", "main.ldn", "--", "notes"],
         Host, Tools, Meter, Built_For => "x86_64-pc-linux-gnu");
      Landin.Testing.Check
        (Item, Result.Status = 0
         and then Natural (Result.Launch_Arguments.Length) = 1
         and then Result.Launch_Arguments (1) = "notes",
         "the suggested separator compiles and forwards the argument");
      Landin.Commands.Launch (Result, Host, Tools);
      Host.Add_File ("notes", "value: i32 = 1");
      Result := Landin.Commands.Execute
        (["run", "--link=libc", "main.ldn", "notes"],
         Host, Tools, Meter, Built_For => "x86_64-pc-linux-gnu");
      Landin.Testing.Check
        (Item, Result.Status = 0,
         "an additional source needs no .ldn suffix");
      Landin.Commands.Launch (Result, Host, Tools);
   end Actionable_Command_Guidance;

   procedure Version_Identity (Item : in out Landin.Testing.Context);
   procedure Version_Identity (Item : in out Landin.Testing.Context) is
      package BI renames Landin.Build_Identity;
      package J renames Landin.Json;
      use type J.Integer_Value;
      procedure Check_Identity
        (Release_Version, Revision, Source_Digest, Mode : String;
         Dirty : Boolean);
      procedure Check_Identity
        (Release_Version, Revision, Source_Digest, Mode : String;
         Dirty : Boolean)
      is
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Meter : Landin.Platform.Unmetered;
      begin
         Host.Raise_On_Read;
         declare
            Human : constant Landin.Driver.Outcome :=
              Landin.Commands.Execute
                (["version"], Host, Tools, Meter, Shipped => "");
            Alias_Result : constant Landin.Driver.Outcome :=
              Landin.Commands.Execute
                (["--version"], Host, Tools, Meter, Shipped => "");
            Machine : constant Landin.Driver.Outcome :=
              Landin.Commands.Execute
                (["version", "--json"], Host, Tools, Meter,
                 Built_For => "test-host");
            Machine_Alias : constant Landin.Driver.Outcome :=
              Landin.Commands.Execute
                (["--version", "--json"], Host, Tools, Meter,
                 Built_For => "test-host");
            Doc : J.Document;
            Expected : US.Unbounded_String :=
              US.To_Unbounded_String ("refine ");
            function Short (Text : String) return String is
              (Text (Text'First .. Text'First + 7));
            Origin : constant String :=
              (if Revision = "unknown" then "source " & Short (Source_Digest)
               else Short (Revision));
            procedure Text_Field (Name, Expected_Text : String);
            procedure Text_Field (Name, Expected_Text : String) is
               Value : constant J.Value := J.Member (Doc, J.Root (Doc), Name);
            begin
               Landin.Testing.Check
                 (Item, J.Is_Kind (Doc, Value, J.String_Value),
                  Name & " is a JSON string");
               if J.Is_Kind (Doc, Value, J.String_Value) then
                  Landin.Testing.Check_Equal
                    (Item, J.Text (Doc, Value), Expected_Text,
                     Name & " is retained");
               end if;
            end Text_Field;
         begin
            US.Append (Expected,
                       (if Release_Version = "" then "dev"
                        else Release_Version));
            if Release_Version = "" or else Dirty then
               US.Append (Expected, " (" & Origin
                          & (if Dirty then ", dirty" else "") & ")");
            end if;
            --  A fake host has no executable directory, so no library.
            US.Append (Expected, ASCII.LF & "library: none" & ASCII.LF
                       & "citations: none" & ASCII.LF
                       & "split commands: none" & ASCII.LF);
            Landin.Testing.Check_Equal
              (Item, Human.Status, 0, "version succeeds");
            Landin.Testing.Check_Equal
              (Item, US.To_String (Human.Output), US.To_String (Expected),
               "banner, library, citations and split commands");
            Landin.Testing.Check_Equal
              (Item, US.To_String (Alias_Result.Output),
               US.To_String (Human.Output),
               "version aliases have identical human output");
            Landin.Testing.Check_Equal
              (Item, US.To_String (Machine_Alias.Output),
               US.To_String (Machine.Output),
               "version aliases have identical JSON");
            J.Parse (Doc, US.To_String (Machine.Output));
            Landin.Testing.Check (Item, J.Ok (Doc), "identity is JSON");
            if J.Ok (Doc) then
               Text_Field ("compiler", "refine");
               Text_Field ("revision", Revision);
               Text_Field ("source_digest", Source_Digest);
               Text_Field ("mode", Mode);
               Text_Field ("host_triplet", "test-host");
               Landin.Testing.Check
                 (Item, J.Is_Kind
                    (Doc, J.Member (Doc, J.Root (Doc), "library"),
                     J.Null_Value), "no library is JSON null");
               if Release_Version = "" then
                  Landin.Testing.Check
                    (Item, J.Is_Kind
                       (Doc, J.Member (Doc, J.Root (Doc), "version"),
                        J.Null_Value), "dev version is JSON null");
               else
                  Text_Field ("version", Release_Version);
               end if;
               Landin.Testing.Check
                 (Item, J.Is_Kind (Doc, J.Member (Doc, J.Root (Doc), "dirty"),
                                  (if Dirty then J.True_Value
                                   else J.False_Value)),
                  "dirty is the recorded Boolean");
               Landin.Testing.Check
                 (Item, J.Is_Integer
                    (Doc, J.Member (Doc, J.Root (Doc), "schema"))
                  and then J.Integer_Of
                    (Doc, J.Member (Doc, J.Root (Doc), "schema")) = 1,
                  "identity retains schema 1");
            end if;
            Landin.Testing.Check_Equal
              (Item, Host.Write_Count, 0, "version writes no files");
            Landin.Testing.Check_Equal
              (Item, Tools.Run_Count, 0, "version invokes no tools");
         end;
      end Check_Identity;
   begin
      Check_Identity
        (BI.Release_Version, BI.Revision, BI.Source_Digest, BI.Mode, BI.Dirty);
   end Version_Identity;

   --  `refine version` says which library a compilation would use: the
   --  one beside the executable, or the one --library names, which must
   --  be one.
   procedure Version_Library (Item : in out Landin.Testing.Context);
   procedure Version_Library (Item : in out Landin.Testing.Context) is
      package J renames Landin.Json;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
   begin
      Host.Set_Executable_Directory ("/opt/landin/bin");
      Host.Add_Directory ("/opt/landin/lib/landin/core");
      Host.Add_Directory ("/elsewhere/core");
      Host.Add_Directory ("/empty");
      declare
         Human : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute (["version"], Host, Tools, Meter);
         Machine : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute (["version", "--json"], Host, Tools, Meter);
         Named : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["version", "--library=/elsewhere"], Host, Tools, Meter);
         Refused : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["version", "--library=/empty"], Host, Tools, Meter);
         Doc : J.Document;
      begin
         Landin.Testing.Check
           (Item, Contains (US.To_String (Human.Output),
                            ASCII.LF & "library: /opt/landin/lib/landin"
                            & ASCII.LF),
            "the installed library is reported");
         J.Parse (Doc, US.To_String (Machine.Output));
         Landin.Testing.Check
           (Item, J.Ok (Doc)
            and then J.Is_Kind
              (Doc, J.Member (Doc, J.Root (Doc), "library"), J.String_Value)
            and then J.Text (Doc, J.Member (Doc, J.Root (Doc), "library"))
              = "/opt/landin/lib/landin",
            "the installed library is a JSON string");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Named.Output),
                            ASCII.LF & "library: /elsewhere" & ASCII.LF),
            "--library replaces it");
         Landin.Testing.Check_Equal
           (Item, Refused.Status, Landin.Driver.Status_Misuse,
            "--library must name a library");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Refused.Report),
                            "--library=/empty holds no core, hosted,"
                            & " platform, numeric or strings directory"),
            "the refusal says what is missing: "
            & US.To_String (Refused.Report));
      end;
   end Version_Library;

   procedure Grammar (Item : in out Landin.Testing.Context);
   procedure Grammar (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      procedure Misuse (Args : Landin.Platform.Path_List);
      procedure Misuse (Args : Landin.Platform.Path_List) is
         Result : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute (Args, Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal
           (Item, Result.Status, 2, "invalid command grammar is misuse");
      end Misuse;
   begin
      Host.Raise_On_Read;
      Misuse (["--target=linux-x86-64", "compile", "a.ldn"]);
      Misuse (["check", "--emit=asm", "a.ldn"]);
      Misuse (["--target=linux-x86-64", "--version"]);
      Misuse (["compile", "--target=linux-x86-64", "--target=linux-arm64"]);
      Misuse (["compile", "--optimize=fast", "a.ldn"]);
      Misuse (["compile", "--firmware-layout=flash", "a.ldn"]);
      Misuse (["compile", "--target=linux-x86-64", "--firmware-layout=ram",
               "a.ldn"]);
      Misuse (["compile", "--firmware-layout=ram", "--firmware-layout=ram",
               "a.ldn"]);
      Misuse (["--quiet", "compile", "--verbose", "a.ldn"]);
      Misuse (["compile", "--output"]);
      Misuse (["build", "--emit=asm"]);
      Misuse (["build", "one", "two"]);
      Misuse (["doc", "one", "two"]);
      Misuse (["doc", "--emit=asm"]);
      Misuse (["compile", "--depfile="]);
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, 0, "misuse writes nothing");
   end Grammar;

   procedure Placement_And_Compatibility
     (Item : in out Landin.Testing.Context);
   procedure Placement_And_Compatibility (Item : in out Landin.Testing.Context)
   is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
   begin
      Host.Add_File ("main.ldn", Source);
      declare
         Before : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["--verbose", "check", "--target", "linux-x86-64", "main.ldn"],
            Host, Tools, Meter);
         After : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["check", "--target=linux-x86-64", "main.ldn", "-v"],
            Host, Tools, Meter);
         Plain : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["check", "--target=linux-x86-64", "main.ldn"], Host, Tools,
            Meter);
         Bare : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["--target=linux-x86-64", "main.ldn"], Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal (Item, Before.Status, 0, "check succeeds");
         Landin.Testing.Check_Equal
           (Item, Before.Status, After.Status,
            "shared option placement agrees");
         --  D1463: a source named without a command is refused.
         Landin.Testing.Check_Equal
           (Item, Bare.Status, Landin.Driver.Status_Misuse,
            "a bare source is refused");
         Landin.Testing.Check_Equal
           (Item, US.To_String (Before.Trace), US.To_String (After.Trace),
            "equal requests give equal verbose output");
         Landin.Testing.Check
           (Item, Contains (US.To_String (After.Trace),
                            "  source: ""main.ldn""" & ASCII.LF),
            "-v names every source the request read: "
            & US.To_String (After.Trace));
         Landin.Testing.Check
           (Item, US.Length (Plain.Trace) = 0,
            "a request without -v names none");
      end;
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, 0, "check produces no artifacts");
   end Placement_And_Compatibility;

   procedure Response_Files (Item : in out Landin.Testing.Context);
   procedure Response_Files (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
   begin
      Host.Add_File ("space name.ldn", Source);
      Host.Add_File
        ("request", "check --target linux-x86-64 'space name.ldn'");
      Host.Add_File ("cycle", "@cycle");
      declare
         Good : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["@request"], Host, Tools, Meter);
         Bad : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["@cycle"], Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal
           (Item, Good.Status, 0, "response quoting retains one spaced path");
         Landin.Testing.Check_Equal (Item, Bad.Status, 2, "cycles are misuse");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Bad.Report), "cycle"),
            "cycle report names the response file");
      end;
      Host.Add_File ("@literal.ldn", Source);
      Host.Add_File ("./-literal.ldn", Source);
      Host.Add_File ("./fmt", Source);
      for Name of Landin.Platform.Path_List'
        (["@literal.ldn", "-literal.ldn", "fmt"])
      loop
         declare
            Result : constant Landin.Driver.Outcome :=
              Landin.Commands.Execute
                (["check", "--", Name], Host, Tools, Meter);
         begin
            Landin.Testing.Check_Equal
              (Item, Result.Status, 0, "literal sources remain operands");
         end;
      end loop;
   end Response_Files;

   procedure Response_Inputs_Survive
     (Item : in out Landin.Testing.Context);
   procedure Response_Inputs_Survive
     (Item : in out Landin.Testing.Context) is
      Meter : Landin.Platform.Unmetered;
   begin
      for Attempt in 1 .. 4 loop
         declare
            Host : Landin.Testing.Fakes.Fake_Filesystem;
            Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
            Result : Landin.Driver.Outcome;
            Read : Landin.Platform.Read_Status;
            Content : US.Unbounded_String;
            Outer : constant String := "@inner";
            Inner : constant String :=
              "check --target=linux-x86-64 main.ldn";
            Option : constant String :=
              (case Attempt is
                  when 1 => "--build-report=outer",
                  when 2 => "--stage-report=inner",
                  when 3 => "--build-report=alias",
                  when 4 => "--stage-report=alias");
         begin
            Host.Add_File ("main.ldn", Source);
            Host.Add_File ("outer", Outer);
            Host.Add_File ("inner", Inner);
            Host.Add_Alias ("alias", "inner");
            Result := Landin.Commands.Execute
              (["@outer", Option], Host, Tools, Meter);
            Landin.Testing.Check
              (Item, Result.Status /= Landin.Driver.Status_Success
               and then Contains (US.To_String (Result.Report), "output")
               and then Contains (US.To_String (Result.Report), "retry"),
               "a response collision is actionable: "
               & US.To_String (Result.Report));
            Host.Read_File ("outer", Content, Read);
            Landin.Testing.Check_Equal
              (Item, US.To_String (Content), Outer,
               "outer response remains the consumed generation");
            Host.Read_File ("inner", Content, Read);
            Landin.Testing.Check_Equal
              (Item, US.To_String (Content), Inner,
               "nested response and its alias remain untouched");
         end;
      end loop;
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_File ("main.ldn", Source);
         Result := Landin.Commands.Execute
           (["compile", "--target=linux-x86-64", "--link=libc", "-vv",
             "main.ldn", "-o=program"], Host, Tools, Meter);
         Landin.Testing.Check
           (Item, Result.Status = Landin.Driver.Status_Success
            and then Contains (US.To_String (Result.Trace), "program.s")
            and then not Contains
              (US.To_String (Result.Trace), ".refine-publication"),
            "verbose tool traces retain logical output paths: "
            & US.To_String (Result.Trace));
      end;
   end Response_Inputs_Survive;

   procedure Emission_And_Depfile (Item : in out Landin.Testing.Context);
   procedure Emission_And_Depfile (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      procedure Refused (Args : Landin.Platform.Path_List);
      procedure Refused (Args : Landin.Platform.Path_List) is
         Count : constant Natural := Host.Write_Count;
         Result : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute (Args, Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal
           (Item, Result.Status, 2, "invalid dependency path is misuse");
         Landin.Testing.Check_Equal
           (Item, Host.Write_Count, Count, "refusal precedes all writes");
      end Refused;
   begin
      Host.Add_File ("main.ldn", Source);
      declare
         Result : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["compile", "--target=linux-x86-64", "--link=libc",
             "--emit", "asm",
             "main.ldn", "-o", "out.s", "--depfile", "out.d"],
            Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal (Item, Result.Status, 0, "compile emits");
         Landin.Testing.Check
           (Item, Host.Written ("out.s") /= "", "assembly is written");
         Landin.Testing.Check
           (Item, Contains (Host.Written ("out.d"), "out.s: main.ldn"),
            "depfile connects output to loaded source");
         Landin.Testing.Check_Equal (Item, Tools.Run_Count, 0,
                                     "assembly invokes no external tool");
      end;
      declare
         Count : constant Natural := Host.Write_Count;
         Result : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["compile", "--target=linux-x86-64", "--link=libc",
             "--emit=asm", "main.ldn",
             "--depfile=main.ldn"], Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal
           (Item, Result.Status, 2,
            "dependency output cannot overwrite source");
         Landin.Testing.Check_Equal
           (Item, Host.Write_Count, Count,
            "collision precedes artifact writes");
      end;
      Refused (["compile", "--emit=asm", "main.ldn", "-o=out.s",
                "--depfile=out.s"]);
      Refused (["compile", "--emit=asm", "main.ldn",
                "--depfile=report.json", "--stage-report=report.json"]);
      Refused (["compile", "--emit=asm", "main.ldn",
                "--depfile=report.json", "--build-report=report.json"]);
      Refused (["compile", "--emit=asm", "main.ldn",
                "-o=out" & ASCII.LF & ".s", "--depfile=out.d"]);
      Host.Add_File ("bad" & ASCII.LF & ".ldn", Source);
      Refused (["compile", "--emit=asm", "bad" & ASCII.LF & ".ldn",
                "--depfile=out.d"]);
   end Emission_And_Depfile;

   procedure Dry_Run (Item : in out Landin.Testing.Context);
   procedure Dry_Run (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
   begin
      Host.Add_File ("main.ldn", Source);
      declare
         Result : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["compile", "--target=linux-x86-64", "--link=libc", "--dry-run",
             "main.ldn",
             "--stage-report=stages.json", "--build-report=build.json",
             "--depfile=out.d"], Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal (Item, Result.Status, 0, "dry run checks");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Result.Output), "run ["),
            "dry run shows the argument vector");
         Landin.Testing.Check_Equal
           (Item, Host.Write_Count, 0, "dry run writes no report or artifact");
         Landin.Testing.Check_Equal
           (Item, Tools.Run_Count, 0, "dry run starts no tools");
      end;
      Host.Add_File ("bad.ldn", "@");
      Host.Add_File ("no-main.ldn", "public f: () -> none = end f");
      for Name of Landin.Platform.Path_List'(["bad.ldn", "no-main.ldn"])
      loop
         declare
            Result : constant Landin.Driver.Outcome :=
              Landin.Commands.Execute
                (["compile", "--dry-run", Name], Host, Tools, Meter);
         begin
            Landin.Testing.Check
              (Item, Result.Status /= 0, "dry run refuses invalid programs");
         end;
      end loop;
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, 0, "failed dry runs also write nothing");
      Landin.Testing.Check_Equal
        (Item, Tools.Run_Count, 0, "failed dry runs also start no tools");
   end Dry_Run;

   procedure Presentation (Item : in out Landin.Testing.Context);
   procedure Presentation (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
   begin
      Host.Add_File ("bad.ldn", "@");
      declare
         Short : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["check", "--diagnostics=short", "bad.ldn"], Host, Tools, Meter);
         JSON : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["--diagnostics=json", "check", "bad.ldn"], Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal
           (Item, Short.Status, JSON.Status, "presentation preserves refusal");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Short.Report), "bad.ldn:1:1:"),
            "short format names byte coordinates");
         Landin.Testing.Check
           (Item, Contains (US.To_String (JSON.Report), """labels"":"),
            "JSON carries structured diagnostic labels");
         Landin.Testing.Check
           (Item, Contains (US.To_String (JSON.Report), """fixes"":"),
            "JSON retains repairs");
      end;
   end Presentation;

   procedure JSON_Fixes (Item : in out Landin.Testing.Context);
   procedure JSON_Fixes (Item : in out Landin.Testing.Context) is
      package D renames Landin.Diagnostics;
      package J renames Landin.Json;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      procedure Check (Source : String; Status : Natural);
      procedure Check (Source : String; Status : Natural) is
         Result : Landin.Driver.Outcome;
         Cursor : Positive := 1;
      begin
         Host.Add_File ("fix.ldn", Source);
         Result := Landin.Commands.Execute
           (["check", "--diagnostics=json", "fix.ldn"], Host, Tools, Meter);
         Landin.Testing.Check_Equal
           (Item, Result.Status, Status, "JSON preserves source verdict");
         Landin.Testing.Check
           (Item, D.Count (Result.Found) > 0, "source supplies diagnostics");
         for Index in 1 .. D.Count (Result.Found) loop
            declare
               Text : constant String := US.To_String (Result.Report);
               Last : constant Natural :=
                 Ada.Strings.Fixed.Index (Text, "" & ASCII.LF, Cursor);
               Doc : J.Document;
               Expected : constant D.Diagnostic := D.Get (Result.Found, Index);
            begin
               Landin.Testing.Check
                 (Item, Last >= Cursor, "every diagnostic has one JSON line");
               if Last < Cursor then
                  return;
               end if;
               J.Parse (Doc, Text (Cursor .. Last - 1));
               Landin.Testing.Check
                 (Item, J.Ok (Doc), "fix-bearing diagnostics are valid JSON");
               if not J.Ok (Doc) then
                  return;
               end if;
               declare
                  Root : constant J.Value := J.Root (Doc);
                  Labels : constant J.Value := J.Member (Doc, Root, "labels");
                  Notes : constant J.Value := J.Member (Doc, Root, "notes");
                  Fixes : constant J.Value := J.Member (Doc, Root, "fixes");
               begin
                  Landin.Testing.Check_Equal
                    (Item, J.Text (Doc, J.Member (Doc, Root, "code")),
                     D.Code (Expected), "diagnostic order and codes survive");
                  Landin.Testing.Check_Equal
                    (Item, J.Length (Doc, Labels),
                     D.Label_Count (Expected) + 1,
                     "primary and secondary labels survive");
                  Landin.Testing.Check_Equal
                    (Item, J.Length (Doc, Notes), D.Note_Count (Expected),
                     "all notes survive");
                  for Position in 1 .. D.Note_Count (Expected) loop
                     Landin.Testing.Check_Equal
                       (Item, J.Text (Doc, J.Element (Doc, Notes, Position)),
                        D.Nth_Note (Expected, Position), "note bytes survive");
                  end loop;
                  Landin.Testing.Check_Equal
                    (Item, J.Length (Doc, Fixes), D.Fix_Count (Expected),
                     "every alternative fix survives");
                  for Position in 1 .. D.Fix_Count (Expected) loop
                     declare
                        Fix : constant D.Fix := D.Nth_Fix (Expected, Position);
                        Object : constant J.Value :=
                          J.Element (Doc, Fixes, Position);
                        Edits : constant J.Value :=
                          J.Member (Doc, Object, "edits");
                     begin
                        Landin.Testing.Check_Equal
                          (Item, J.Text
                             (Doc, J.Member (Doc, Object, "message")),
                           D.Message (Fix), "fix messages survive");
                        Landin.Testing.Check_Equal
                          (Item, J.Length (Doc, Edits), D.Edit_Count (Fix),
                           "edits are nested under their own fix");
                        for Number in 1 .. D.Edit_Count (Fix) loop
                           declare
                              Edit : constant D.Edit :=
                                D.Nth_Edit (Fix, Number);
                              Value : constant J.Value :=
                                J.Element (Doc, Edits, Number);
                           begin
                              Landin.Testing.Check_Equal
                                (Item, J.Text
                                   (Doc, J.Member (Doc, Value, "replacement")),
                                 D.Replacement (Edit),
                                 "ordered replacement bytes survive");
                           end;
                        end loop;
                     end;
                  end loop;
               end;
               Cursor := Last + 1;
            end;
         end loop;
         Landin.Testing.Check_Equal
           (Item, Cursor, US.Length (Result.Report) + 1,
            "every emitted JSON line was parsed");
      end Check;
   begin
      Check ("public f: () -> (result: i32) =" & ASCII.LF
        & "mut value: i32 = 1" & ASCII.LF
        & "unused: i32 = 42" & ASCII.LF
        & "result = value" & ASCII.LF & "end f" & ASCII.LF, 0);
      Check ("public f: () -> none = value: i32 = 1 value = 2 end f", 1);
      Check ("count: (value: u32) -> (result: u32) = value + 1 end count "
        & "cuona: (value: u32) -> (result: u32) = value + 2 end cuona "
        & "cuons: (value: u32) -> (result: u32) = value + 3 end cuons "
        & "total: (limit: u32) -> (result: u32) = mut sum: u32 = 0 "
        & "while sum < limt do sum = cuont(value: sum) end while "
        & "result = sum end total", 1);
   end JSON_Fixes;

   --  D1847: `refine fix` applies every exact fix and checks again, so a
   --  fix a refusal hid is applied once the refusal is mended; a likely
   --  fix is reported and never applied; `--check` writes nothing and says
   --  by its status that a fix would be applied.  Every file is the fake
   --  filesystem's.
   procedure Fix_Applies_Exact_Fixes
     (Item : in out Landin.Testing.Context);

   procedure Fix_Applies_Exact_Fixes
     (Item : in out Landin.Testing.Context)
   is
      Host  : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      LF : constant Character := ASCII.LF;
      Broken : constant String :=
        "public f: () -> (result: i32) =" & LF
        & "mut value: i32 = 1" & LF
        & "result = value" & LF
        & "end g" & LF;
      Fixed : constant String :=
        "public f: () -> (result: i32) =" & LF
        & "value: i32 = 1" & LF
        & "result = value" & LF
        & "end f" & LF;
      Guess : constant String :=
        "count: (value: u32) -> (result: u32) = value + 1 end count" & LF
        & "public total: () -> (result: u32) = result = cuont(value: 1)"
        & " end total" & LF;
      Result : Landin.Driver.Outcome;
      Writes : Natural;
   begin
      Host.Add_File ("broken.ldn", Broken);
      Writes := Host.Write_Count;
      Result := Landin.Commands.Execute
        (["fix", "--check", "broken.ldn"], Host, Tools, Meter);
      Landin.Testing.Check_Equal
        (Item, Result.Status, Landin.Driver.Status_Reported,
         "fix --check fails when a fix would be applied");
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, Writes, "fix --check writes nothing");
      Landin.Testing.Check
        (Item, Contains (US.To_String (Result.Report), "L0109"),
         "fix --check reports the program as it is");
      Landin.Testing.Check
        (Item, Contains (US.To_String (Result.Output), "L0326"),
         "fix --check lists the fix a later pass would apply");

      Result := Landin.Commands.Execute
        (["fix", "broken.ldn"], Host, Tools, Meter);
      Landin.Testing.Check_Equal
        (Item, Result.Status, Landin.Driver.Status_Success,
         "fix leaves a program with nothing to report");
      Landin.Testing.Check_Equal
        (Item, Host.Written ("broken.ldn"), Fixed,
         "the closer's fix and then the binding's, hidden until it was"
         & " applied, are written");
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Output),
         "broken.ldn:4:5: L0109: close it with `end f`" & LF
         & "broken.ldn:2:1: L0326: declare `value` without `mut`" & LF,
         "each fix applied is one line, in the order applied");
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Report), "",
         "the report is the fixed program's");

      Writes := Host.Write_Count;
      Result := Landin.Commands.Execute
        (["fix", "--check", "broken.ldn"], Host, Tools, Meter);
      Landin.Testing.Check_Equal
        (Item, Result.Status, Landin.Driver.Status_Success,
         "fix --check passes once there is nothing to fix");
      Result := Landin.Commands.Execute
        (["fix", "broken.ldn"], Host, Tools, Meter);
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, Writes,
         "fix writes nothing to a program with no fix");

      Host.Add_File ("guess.ldn", Guess);
      Writes := Host.Write_Count;
      Result := Landin.Commands.Execute
        (["fix", "guess.ldn"], Host, Tools, Meter);
      Landin.Testing.Check_Equal
        (Item, Result.Status, Landin.Driver.Status_Reported,
         "a refusal whose only fix is likely is left to the reader");
      Landin.Testing.Check
        (Item, Contains (US.To_String (Result.Report), "count"),
         "the likely fix is still offered in the report");
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Output), "",
         "and is not applied");
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, Writes, "nothing is written for it");

      --  D2186: `--code` applies only the named codes' fixes; the
      --  closer's is applied and the binding's, a warning's, is left in
      --  the report.
      Host.Add_File ("only.ldn", Broken);
      Result := Landin.Commands.Execute
        (["fix", "--code=L0109", "only.ldn"], Host, Tools, Meter);
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Output),
         "only.ldn:4:5: L0109: close it with `end f`" & LF,
         "fix --code applies only that code's fixes");
      Landin.Testing.Check
        (Item, Contains (US.To_String (Result.Report), "L0326"),
         "the fix left out is still reported");
      Landin.Testing.Check
        (Item, Contains (Host.Written ("only.ldn"), "mut value"),
         "and its edit is not written");
      Result := Landin.Commands.Execute
        (["fix", "--code=L0002", "only.ldn"], Host, Tools, Meter);
      Landin.Testing.Check_Equal
        (Item, Result.Status, Landin.Driver.Status_Misuse,
         "--code refuses a code that never carries a fix");

      Result := Landin.Commands.Execute
        (["check", "--check", "guess.ldn"], Host, Tools, Meter);
      Landin.Testing.Check_Equal
        (Item, Result.Status, Landin.Driver.Status_Misuse,
         "--check is fmt's and fix's, not check's");
   end Fix_Applies_Exact_Fixes;

   procedure Warning_Controls (Item : in out Landin.Testing.Context);
   procedure Warning_Controls (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      package D renames Landin.Diagnostics;
      package C renames Landin.Diagnostics.Catalogue;
      use type D.Severity;
      Mutable_Code : constant String := C.Code (C.Mutable_Never_Written);
      Unused_Code : constant String := C.Code (C.Unused_Pure_Local);
      Program : constant String :=
        "public main: () -> (code: i32) =" & ASCII.LF
        & "mut value: i32 = 1" & ASCII.LF
        & "unused: i32 = 42" & ASCII.LF
        & "code = value - 1" & ASCII.LF & "end main" & ASCII.LF;
      procedure Refused (Args : Landin.Platform.Path_List);
      procedure Refused (Args : Landin.Platform.Path_List) is
         Trap : Landin.Testing.Fakes.Fake_Filesystem;
         Result : Landin.Driver.Outcome;
      begin
         Trap.Raise_On_Read;
         Result := Landin.Commands.Execute (Args, Trap, Tools, Meter);
         Landin.Testing.Check_Equal
           (Item, Result.Status, 2, "warning misuse precedes source reads");
      end Refused;
   begin
      Refused (["check", "--warn=" & C.Code (C.Unknown_Option), "missing"]);
      Refused (["check", "--allow=L9999", "missing"]);
      Refused (["check", "--warn=L0001", "missing"]);
      Refused (["check", "--deny=bad", "missing"]);
      Refused (["check", "--warnings=some", "missing"]);
      Refused (["--warn=all", "check", "missing"]);
      Refused (["--warn=all", "missing"]);
      Refused (["fmt", "--warn=all", "missing"]);
      Refused (["lsp", "--warn=all"]);
      Refused (["--identify", "--warn=all"]);
      Host.Add_File ("main.ldn", Program);
      for Path of Landin.Platform.Path_List'
        (["out.s", "out.d", "build.json", "stage.json"])
      loop
         Host.Add_File (Path, "preserved");
      end loop;
      declare
         Count : constant Natural := Host.Write_Count;
         Result : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["compile", "--target=linux-x86-64", "main.ldn", "-o=out.s",
             "--deny=all", "--depfile=out.d", "--build-report=build.json",
             "--stage-report=stage.json"], Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal
           (Item, Result.Status, 1, "denied warnings refuse compilation");
         Landin.Testing.Check_Equal
           (Item, Host.Write_Count, Count, "denial precedes all writes");
         Landin.Testing.Check_Equal
           (Item, Tools.Run_Count, 0, "denial starts no native tools");
         Landin.Testing.Check_Equal
           (Item, D.Count (Result.Found), 2, "both warnings are denied");
         Landin.Testing.Check_Equal
           (Item, D.Code (D.Get (Result.Found, 1)), Mutable_Code,
            "mutable warning caused refusal");
         Landin.Testing.Check_Equal
           (Item, D.Code (D.Get (Result.Found, 2)), Unused_Code,
            "unused warning caused refusal");
         for Index in 1 .. D.Count (Result.Found) loop
            Landin.Testing.Check
              (Item, D.Fix_Count (D.Get (Result.Found, Index)) > 0,
               "promotion preserves exact fixes");
            Landin.Testing.Check
              (Item, D.Level (D.Get (Result.Found, Index)) = D.Error,
               "denied warning severity is error");
            Landin.Testing.Check
              (Item, D.Note_Count (D.Get (Result.Found, Index)) > 0,
               "denied warning retains notes");
         end loop;
      end;
      declare
         Base : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["compile", "--target=linux-x86-64", "--link=libc",
             "--emit=asm", "main.ldn",
             "-o=base.s"], Host, Tools, Meter);
         Allowed : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["compile", "--target=linux-x86-64", "--link=libc",
             "--emit=asm", "main.ldn",
             "-o=allowed.s", "--allow=all"], Host, Tools, Meter);
         Selected : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["check", "main.ldn", "--warn=" & Mutable_Code,
             "--warnings=none", "--deny=all", "--allow=all",
             "--warn=" & Unused_Code], Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal (Item, Base.Status, 0, "warnings lawful");
         Landin.Testing.Check_Equal
           (Item, Allowed.Status, 0, "allowed warnings compile");
         Landin.Testing.Check_Equal
           (Item, D.Count (Allowed.Found), 0, "allow filters only warnings");
         Landin.Testing.Check_Equal
           (Item, Host.Written ("base.s"), Host.Written ("allowed.s"),
            "warning selection preserves emitted assembly bytes");
         Landin.Testing.Check_Equal
           (Item, Selected.Status, 0, "last matching directive wins");
         Landin.Testing.Check_Equal
           (Item, D.Count (Selected.Found), 1,
            "only selected warning remains");
         Landin.Testing.Check_Equal
           (Item, D.Code (D.Get (Selected.Found, 1)), Unused_Code,
            "per-code control follows global control");
      end;
      Host.Add_File ("bad.ldn", "@");
      declare
         Result : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["check", "bad.ldn", "--warnings=none", "--allow=all"],
            Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal
           (Item, Result.Status, 1, "language errors cannot be suppressed");
         Landin.Testing.Check (Item, D.Has_Errors (Result.Found),
                               "language error data survives");
      end;
   end Warning_Controls;

   --  D384: an option written before its command, or
   --  with no command, is refused naming the commands it belongs to and
   --  where it goes, with the option as it was written.
   procedure Options_Before_Their_Command
     (Item : in out Landin.Testing.Context);
   procedure Options_Before_Their_Command
     (Item : in out Landin.Testing.Context)
   is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      procedure Refused (Args : Landin.Platform.Path_List; Says : String);
      procedure Refused (Args : Landin.Platform.Path_List; Says : String) is
         Result : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute (Args, Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal
           (Item, Result.Status, Landin.Driver.Status_Misuse,
            "a misplaced option is misuse");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Result.Report), Says),
            "the refusal says " & Says & ": "
            & US.To_String (Result.Report));
      end Refused;
   begin
      Host.Raise_On_Read;
      Refused (["--root=lib", "compile", "a.ldn"],
               "--root=lib is an option of check, compile, run, test, build,"
               & " doc and fix, and follows its command: refine compile"
               & " --root=lib ...");
      Refused (["--library", "/opt/lib", "compile", "a.ldn"],
               "--library=/opt/lib is an option of check, compile, run,"
               & " test, build, doc, fix, explain and version, and follows"
               & " its command:"
               & " refine compile --library=/opt/lib ...");
      Refused (["--emit=asm", "check", "a.ldn"],
               "--emit=asm is an option of compile, not of check, and"
               & " follows its command: refine compile --emit=asm ...");
      Refused (["--target=linux-x86-64", "--version"],
               "--target=linux-x86-64 is an option of check, compile,"
               & " run, test, build, doc and fix, not of version");
      --  D1463: with no command, the request is named again after the
      --  command of the option `check` does not take.
      Refused (["-o", "x.s", "main.ldn"],
               "unknown command: main.ldn; name the command first:"
               & " refine compile -o x.s main.ldn");
      Refused (["--library=/opt/lib", "--depfile=d", "main.ldn"],
               "name the command first: refine compile --library=/opt/lib"
               & " --depfile=d main.ldn");
      Refused (["--root=lib"],
               "--root=lib is an option of check, compile, run, test, build,"
               & " doc and fix, and follows its command: refine check"
               & " --root=lib ...");
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, 0, "misuse writes nothing");
   end Options_Before_Their_Command;

   --  D383: check takes the options that say what program is
   --  compiled, a single source file with --root, --firmware-entry,
   --  --link and --build-report among them, and holds them as compile
   --  does without emitting anything.
   procedure Check_Takes_What_Compile_Takes
     (Item : in out Landin.Testing.Context);
   procedure Check_Takes_What_Compile_Takes
     (Item : in out Landin.Testing.Context)
   is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      LF : constant Character := ASCII.LF;
      function Run (Args : Landin.Platform.Path_List)
        return Landin.Driver.Outcome
        is (Landin.Commands.Execute (Args, Host, Tools, Meter));
   begin
      Host.Add_File ("main.ldn", Source);
      Host.Add_File
        ("fw.ldn",
         "public start: () -> noreturn =" & LF & "    loop do" & LF
         & "    end loop" & LF & "end start" & LF);
      Host.Add_Directory ("lib");
      Host.Add_Directory ("lib/shapes");
      Host.Add_File
        ("lib/shapes/shapes.ldn",
         "public side: () -> (length: i32) = length = 2 end side");
      Host.Add_File
        ("rooted.ldn",
         "import shapes" & LF & LF
         & "public main: () -> (code: i32) = code = shapes.side() end main");
      declare
         Rooted : constant Landin.Driver.Outcome :=
           Run (["check", "--target=linux-x86-64", "--root=lib",
                 "rooted.ldn"]);
      begin
         Landin.Testing.Check_Equal
           (Item, Rooted.Status, Landin.Driver.Status_Success,
            "one source file with --root reaches the root's module: "
            & US.To_String (Rooted.Report));
      end;
      declare
         Entered : constant Landin.Driver.Outcome :=
           Run (["check", "--target=cortex-m0", "--firmware-entry=start",
                 "fw.ldn"]);
         Missing : constant Landin.Driver.Outcome :=
           Run (["check", "--target=cortex-m0", "--firmware-entry=absent",
                 "fw.ldn"]);
         Hosted : constant Landin.Driver.Outcome :=
           Run (["check", "--target=linux-x86-64", "--firmware-entry=start",
                 "fw.ldn"]);
      begin
         Landin.Testing.Check_Equal
           (Item, Entered.Status, Landin.Driver.Status_Success,
            "check takes the firmware entry: "
            & US.To_String (Entered.Report));
         Landin.Testing.Check
           (Item, Missing.Status = Landin.Driver.Status_Reported
                  and then Contains (US.To_String (Missing.Report),
                                     "--firmware-entry=absent"),
            "and refuses one that names no entry: "
            & US.To_String (Missing.Report));
         Landin.Testing.Check
           (Item, Hosted.Status = Landin.Driver.Status_Misuse
                  and then Contains (US.To_String (Hosted.Report),
                    "--firmware-entry requires a firmware target:"
                    & " --target=cortex-m0, --target=rv32 or"
                    & " --target=xtensa"),
            "a hosted target refuses it as compile does");
      end;
      declare
         Libc : constant Landin.Driver.Outcome :=
           Run (["check", "--target=linux-x86-64", "--link=libc",
                 "main.ldn"]);
         Firmware : constant Landin.Driver.Outcome :=
           Run (["check", "--target=cortex-m0", "--link=libc", "fw.ldn"]);
      begin
         Landin.Testing.Check_Equal
           (Item, Libc.Status, Landin.Driver.Status_Success,
            "check takes --link: " & US.To_String (Libc.Report));
         Landin.Testing.Check_Equal
           (Item, Firmware.Status, Landin.Driver.Status_Misuse,
            "and refuses it for a target with no hosted system");
      end;
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, 0, "none of these writes anything");
      declare
         Reported : constant Landin.Driver.Outcome :=
           Run (["check", "--target=linux-x86-64",
                 "--build-report=report.json", "main.ldn"]);
         Collides : constant Landin.Driver.Outcome :=
           Run (["check", "--target=linux-x86-64",
                 "--build-report=main.ldn", "main.ldn"]);
      begin
         Landin.Testing.Check_Equal
           (Item, Reported.Status, Landin.Driver.Status_Success,
            "check takes --build-report: "
            & US.To_String (Reported.Report));
         Landin.Testing.Check
           (Item, Contains (Host.Written ("report.json"),
                            """format"":""landin-build-report-1""")
                  and then Contains (Host.Written ("report.json"),
                                     """sources"":[")
                  and then Contains (Host.Written ("report.json"),
                                     """link"":""static"""),
            "and writes what it checked: " & Host.Written ("report.json"));
         Landin.Testing.Check
           (Item, Collides.Status = Landin.Driver.Status_Misuse
                  and then Host.Written ("main.ldn") = "",
            "a report over a source is refused, as compile refuses it");
      end;
   end Check_Takes_What_Compile_Takes;

   Linux_Host : constant String := "x86_64-pc-linux-gnu";

   --  D526: `run` compiles into a private directory, names the program
   --  after its entry, hands it what follows `--` exactly, exits with its
   --  status and removes the directory once it has run.
   procedure Run_Compiles_And_Runs (Item : in out Landin.Testing.Context);
   procedure Run_Compiles_And_Runs (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;
   begin
      Host.Add_File ("main.ldn", Source);
      Tools.Set_Result (0, "");
      Tools.Set_Program_Result (7);
      Result := Landin.Commands.Execute
        (["run", "--link=libc", "main.ldn", "--", "a", "", "-b", "--",
          "@file"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check_Equal
        (Item, Result.Status, 0,
         "the program compiles: " & US.To_String (Result.Report));
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Launch_Program),
         "/virtual/tmp/refine-run-1/main",
         "the executable is named after its entry, in a private directory");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined (Result.Launch_Arguments),
         "a" & ASCII.LF & ASCII.LF & "-b" & ASCII.LF & "--" & ASCII.LF
         & "@file" & ASCII.LF,
         "what follows the first -- is the program's, exactly");
      Landin.Testing.Check
        (Item, Tools.Run_Count = 1
           and then (for some Argument of Tools.Call_At (1).Arguments =>
                       Contains (Argument, "/main")
                       and then Argument /=
                         "/virtual/tmp/refine-run-1/main"),
         "the link writes a private generation before public launch");
      Landin.Testing.Check
        (Item, Host.Is_Directory ("/virtual/tmp/refine-run-1"),
         "the directory stays until the program has run");
      Landin.Commands.Launch (Result, Host, Tools);
      Landin.Testing.Check_Equal
        (Item, Result.Status, 7, "refine exits with the program's status");
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Report), "",
         "a program that exits is not described");
      Landin.Testing.Check
        (Item, Tools.Run_Count = 2 and then Tools.Call_At (2).Attached
           and then US.To_String (Tools.Call_At (2).Program)
             = "/virtual/tmp/refine-run-1/main"
           and then Natural (Tools.Call_At (2).Arguments.Length) = 5,
         "the program runs attached, with its arguments");
      Landin.Testing.Check
        (Item, not Host.Exists ("/virtual/tmp/refine-run-1")
           and then not Host.Exists ("/virtual/tmp/refine-run-1/main"),
         "the directory is removed once the program ends");
      Landin.Commands.Launch (Result, Host, Tools);
      Landin.Testing.Check_Equal
        (Item, Tools.Run_Count, 2, "a launched outcome runs nothing again");

      Host.Add_File ("./-tool.ldn", Source);
      Result := Landin.Commands.Execute
        (["run", "--link=libc", "./-tool.ldn"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Launch_Program),
         "/virtual/tmp/refine-run-2/-tool",
         "a source spelt with a leading hyphen is ./-name.ldn");
   end Run_Compiles_And_Runs;

   --  D6362-D6366: `refine test` on a fake host.  The library holds
   --  stand-ins for the three modules the run's entry imports, with the
   --  calls it makes, so the case is about the command and not core/test;
   --  the program's output is scripted as core/test writes it.
   procedure Add_Test_Library
     (Host : in out Landin.Testing.Fakes.Fake_Filesystem);
   procedure Add_Test_Library
     (Host : in out Landin.Testing.Fakes.Fake_Filesystem)
   is
      LF : constant Character := ASCII.LF;
      Library : constant String := "/opt/landin/lib/landin";
   begin
      Host.Set_Executable_Directory ("/opt/landin/bin");
      Host.Add_Directory (Library);
      Host.Add_Directory (Library & "/core");
      Host.Add_Directory (Library & "/core/io");
      Host.Add_Directory (Library & "/core/test");
      Host.Add_Directory (Library & "/hosted");
      Host.Add_Directory (Library & "/hosted/blocking");
      Host.Add_File
        (Library & "/core/test/test.ldn",
         "public line_writer: type = (line: []u8) -> none" & LF
         & "public case: type = struct" & LF
         & "    output: line_writer" & LF
         & "    failures: usize" & LF
         & "end case" & LF
         & "public start: (output: line_writer, stop_at_failure: bool)" & LF
         & "             -> (result: case) =" & LF
         & "    _ = stop_at_failure" & LF
         & "    result = (output: output, failures: 0)" & LF
         & "end start" & LF
         & "public begin_test: (inout each: case, index: usize) -> none =" & LF
         & "    _ = index" & LF
         & "    each.failures = 0" & LF
         & "end begin_test" & LF
         & "public end_test: (inout each: case) -> none =" & LF
         & "    each.failures = 0" & LF
         & "end end_test" & LF
         & "public returned: (inout each: case) -> none =" & LF
         & "    inc each.failures" & LF
         & "end returned" & LF
         & "public close: (each: case) -> (code: i32) =" & LF
         & "    code = i32(each.failures)" & LF
         & "end close" & LF);
      Host.Add_File
        (Library & "/core/io/io.ldn",
         "public io_failed: atom" & LF
         & "public out: (host: u32) -> (opened: u32) =" & LF
         & "    opened = host" & LF
         & "end out" & LF
         & "public write: (host: u32, opened: u32, bytes: []u8)" & LF
         & "             -> none ! io_failed =" & LF
         & "    fail io_failed when host + opened > 0 and lenof bytes > 0"
         & LF & "end write" & LF);
      Host.Add_File
        (Library & "/hosted/blocking/blocking.ldn",
         "public new: () -> (host: u32) =" & LF
         & "    host = 0" & LF
         & "end new" & LF);
   end Add_Test_Library;

   procedure Test_Runs_A_Module (Item : in out Landin.Testing.Context);
   procedure Test_Runs_A_Module (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;
      Module_Text : constant String :=
        "area: (width: u32, height: u32) -> (result: u32) =" & LF
        & "    result = width * height" & LF
        & "end area" & LF;
      Tests_Text : constant String :=
        "import core/test" & LF
        & "test_area: (inout each: test.case) -> none =" & LF
        & "    _ = area(2, 3)" & LF
        & "    test.returned(each)" & LF
        & "end test_area" & LF
        & "nope: atom" & LF
        & "test_fallible: (inout each: test.case) -> none ! nope =" & LF
        & "    _ = each" & LF
        & "end test_fallible" & LF
        & "test_stops: (inout each: test.case) -> none =" & LF
        & "    _ = each" & LF
        & "end test_stops" & LF
        & "helper: (inout each: test.case) -> none =" & LF
        & "    _ = each" & LF
        & "end helper" & LF;
   begin
      Add_Test_Library (Host);
      Host.Add_Directory ("src");
      Host.Add_Directory ("src/geometry");
      Host.Add_File ("src/geometry/geometry.ldn", Module_Text);
      Host.Add_File ("src/geometry/geometry_test.ldn", Tests_Text);

      --  --list names the tests in declaration order, helpers left out,
      --  and compiles nothing.
      Result := Landin.Commands.Execute
        (["test", "--list", "src/geometry"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Output),
         "geometry: test_area" & LF & "geometry: test_fallible" & LF
         & "geometry: test_stops" & LF,
         "--list names every test: " & US.To_String (Result.Report));
      Landin.Testing.Check_Equal
        (Item, Tools.Run_Count, 0, "--list runs no tool");
      Result := Landin.Commands.Execute
        (["test", "--list", "--filter=stop", "--filter=area", "src/geometry"],
         Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Output),
         "geometry: test_area" & LF & "geometry: test_stops" & LF,
         "a test runs when its name contains one --filter text");

      --  The run: the link, then the program, whose output says the first
      --  test passed, the second failed at a call site and the third
      --  stopped the program.
      Tools.Add_Result (0, "");
      Tools.Add_Result
        (0,
         "@landin-test run 0" & LF & "@landin-test done 0" & LF
         & "@landin-test run 1" & LF
         & "@landin-test fail 0 0 0 the test returned one of its declared"
         & " errors" & LF
         & "@landin-test done 1" & LF
         & "@landin-test run 2" & LF & "written by the test" & LF
         & "geometry/geometry.ldn:2:14: trap: overflow" & LF,
         Ended => Landin.Platform.Signaled);
      Result := Landin.Commands.Execute
        (["test", "--link=libc", "src/geometry"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Output),
         "geometry: test_area: ok" & LF
         & "geometry: test_fallible: FAILED" & LF
         & "    the test returned one of its declared errors" & LF
         & "geometry: test_stops: STOPPED" & LF
         & "    the program stopped in this test: a signal ended it" & LF
         & "    | written by the test" & LF
         & "    | geometry/geometry.ldn:2:14: trap: overflow" & LF
         & "geometry: 1 passed, 1 failed, 1 stopped" & LF,
         "each test's verdict, its failures and a stopped test's output: "
         & US.To_String (Result.Report));
      Landin.Testing.Check_Equal
        (Item, Result.Status, 1, "a failed test is status 1");
      Landin.Testing.Check
        (Item, Tools.Run_Count = 2
           and then US.To_String (Tools.Call_At (2).Program)
             = "/virtual/tmp/refine-test-1/tests",
         "the program is compiled into a private directory and run there");
      Landin.Testing.Check
        (Item, not Host.Exists ("/virtual/tmp/refine-test-1")
           and then not Host.Exists ("src/geometry/refine-test-harness.ldn"),
         "the directory is removed, and the held sources were never"
         & " written");

      --  Every test passed: status 0.
      Tools.Add_Result (0, "");
      Tools.Add_Result
        (0, "@landin-test run 0" & LF & "@landin-test done 0" & LF
            & "@landin-test end" & LF);
      Result := Landin.Commands.Execute
        (["test", "--link=libc", "--filter=area", "src/geometry"], Host,
         Tools,
         Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then US.To_String (Result.Output)
             = "geometry: test_area: ok" & LF & "geometry: 1 passed" & LF,
         "a filtered run that passed is status 0: "
         & US.To_String (Result.Output) & US.To_String (Result.Report));

      --  A record after what a test wrote without a line feed is still
      --  read, and what came before it is the test's.
      Tools.Add_Result (0, "");
      Tools.Add_Result
        (1, "@landin-test run 0" & LF
            & "hello@landin-test fail 0 0 0 bad value" & LF
            & "@landin-test done 0" & LF & "@landin-test end" & LF);
      Result := Landin.Commands.Execute
        (["test", "--link=libc", "--filter=area", "src/geometry"], Host,
         Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Output),
         "geometry: test_area: FAILED" & LF & "    bad value" & LF
         & "    | hello" & LF & "geometry: 0 passed, 1 failed" & LF,
         "a record mid-line is read: " & US.To_String (Result.Report));
      Landin.Testing.Check_Equal
        (Item, Result.Status, 1, "the unterminated failure is status 1");
      --  The prefix in what the test wrote, with a word core/test never
      --  writes after it, is the test's, and the record after it counts.
      Tools.Add_Result (0, "");
      Tools.Add_Result
        (1, "@landin-test run 0" & LF
            & "hello @landin-test sample@landin-test fail 0 0 0 bad value"
            & LF & "@landin-test done 0" & LF & "@landin-test end" & LF);
      Result := Landin.Commands.Execute
        (["test", "--link=libc", "--filter=area", "src/geometry"], Host,
         Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Output),
         "geometry: test_area: FAILED" & LF & "    bad value" & LF
         & "    | hello @landin-test sample" & LF
         & "geometry: 0 passed, 1 failed" & LF,
         "a prefix the test wrote does not hide the record after it: "
         & US.To_String (Result.Report));
      --  A marker that is no whole record, a word core/test writes among
      --  it, is the test's text as written, and the failure after it
      --  still fails the test.
      declare
         procedure Malformed (Marker : String; Feed : Boolean := False);
         procedure Malformed (Marker : String; Feed : Boolean := False) is
         begin
            Tools.Add_Result (0, "");
            Tools.Add_Result
              (1, "@landin-test run 0" & LF & "hello " & Marker
                  & (if Feed then [1 => LF] else "")
                  & "@landin-test fail 0 0 0 bad value" & LF
                  & "@landin-test done 0" & LF & "@landin-test end" & LF);
            Result := Landin.Commands.Execute
              (["test", "--link=libc", "--filter=area", "src/geometry"],
               Host, Tools, Meter, Built_For => Linux_Host);
            Landin.Testing.Check
              (Item, Result.Status = 1
                 and then US.To_String (Result.Output)
                   = "geometry: test_area: FAILED" & LF & "    bad value"
                     & LF & "    | hello " & Marker & LF
                     & "geometry: 0 passed, 1 failed" & LF,
               "the malformed marker '" & Marker & "' is the test's: "
               & US.To_String (Result.Output));
         end Malformed;
      begin
         Malformed ("@landin-test done");
         Malformed ("@landin-test done sample");
         Malformed ("@landin-test done 0x");
         Malformed ("@landin-test run");
         Malformed ("@landin-test run x");
         Malformed ("@landin-test fail 1 2");
         Malformed ("@landin-test fail a 2 3 m");
         Malformed ("@landin-test end of it");
         Malformed ("@landin-test endless");
         --  Numbers past what a run holds, past u64 among them, and an
         --  index that is not the running test's, are the test's text,
         --  on a line of their own or not, and never raise.
         for Feed in Boolean loop
            Malformed ("@landin-test run 18446744073709551616", Feed);
            Malformed ("@landin-test done 18446744073709551616", Feed);
            Malformed
              ("@landin-test fail 18446744073709551616 1 1 m", Feed);
            Malformed ("@landin-test fail 1 99999999999 1 m", Feed);
            Malformed ("@landin-test run 1", Feed);
            Malformed ("@landin-test done 1", Feed);
         end loop;
      end;

      --  D6366: a filter nothing matches is misuse, status 2.
      Result := Landin.Commands.Execute
        (["test", "--link=libc", "--filter=volume", "src/geometry"], Host,
         Tools,
         Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 2
           and then US.To_String (Result.Output)
             = "geometry: no test matches --filter" & LF
           and then Contains (US.To_String (Result.Report),
                              "no test matches --filter"),
         "no test matches: " & US.To_String (Result.Output)
         & US.To_String (Result.Report));

      --  D6366: test writes nothing beside its program, so an option
      --  that would is refused, and a response file is never replaced.
      Result := Landin.Commands.Execute
        (["test", "--build-report=src/geometry/geometry.ldn",
          "src/geometry"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 2
           and then Host.Written ("src/geometry/geometry.ldn") = "",
         "test takes no --build-report: " & US.To_String (Result.Report));

      --  A file of the module named like the run's own is the module's,
      --  and the run takes another name.
      Host.Add_File
        ("src/geometry/refine-test-harness.ldn", "this is not Landin" & LF);
      Result := Landin.Commands.Execute
        (["test", "--link=libc", "--filter=area", "src/geometry"], Host,
         Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "refine-test-harness.ldn:1:"),
         "the module's own file is compiled, not hidden: "
         & US.To_String (Result.Report));
   end Test_Runs_A_Module;

   --  D6362, D6363: test files join only the module under test; what is
   --  no module or holds no test, and a test_ routine of another shape,
   --  are refused.
   procedure Test_Refusals (Item : in out Landin.Testing.Context);
   procedure Test_Refusals (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;
   begin
      Add_Test_Library (Host);
      Host.Add_Directory ("app");
      Host.Add_File ("app/app.ldn", Source);
      Host.Add_File ("app/app_test.ldn", "this is not Landin" & LF);
      Result := Landin.Commands.Execute
        (["check", "--link=libc", "--root=.", "app"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check_Equal
        (Item, Result.Status, 0,
         "check leaves a module's test file out: "
         & US.To_String (Result.Report));
      Result := Landin.Commands.Execute
        (["test", "--list", "nowhere"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 2
           and then Contains (US.To_String (Result.Report), "no module at"),
         "an operand that is no module is refused: "
         & US.To_String (Result.Report));
      Host.Add_Directory ("plain");
      Host.Add_File ("plain/plain.ldn", Source);
      Result := Landin.Commands.Execute
        (["test", "plain"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 2
           and then Contains (US.To_String (Result.Report),
                              "plain has no tests"),
         "a module with no test file is refused: "
         & US.To_String (Result.Report));
      Host.Add_Directory ("shapes");
      Host.Add_File
        ("shapes/shapes_test.ldn",
         "test_nothing: () -> none =" & LF & "end test_nothing" & LF);
      Result := Landin.Commands.Execute
        (["test", "shapes"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "[" & "L0701" & "]")
           and then Contains (US.To_String (Result.Report),
                              "shapes/shapes_test.ldn:1:1")
           and then Tools.Run_Count = 0,
         "a test_ routine of another shape is L0701 at its declaration: "
         & US.To_String (Result.Report));
      declare
         Id : constant Natural :=
           (if Landin.Diagnostics.Count (Result.Found) = 0 then 0
            else Natural (Landin.Diagnostics.Source_Of
                    (Landin.Diagnostics.Primary
                       (Landin.Diagnostics.Get (Result.Found, 1)))));
      begin
         Landin.Testing.Check
           (Item, Id in 1 .. Natural (Result.Named.Length)
              and then Result.Named (Id) = "shapes/shapes_test.ldn",
            "L0701's source names its file for a structured report");
      end;
      Result := Landin.Commands.Execute
        (["test"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check_Equal
        (Item, Result.Status, 2, "test needs a module");

      --  A test file of helpers alone declares no test.
      Host.Add_Directory ("helpers");
      Host.Add_File ("helpers/helpers.ldn", Source);
      Host.Add_File
        ("helpers/helpers_test.ldn",
         "helper: () -> none =" & LF & "end helper" & LF);
      Result := Landin.Commands.Execute
        (["test", "helpers"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 2
           and then Contains (US.To_String (Result.Report),
                              "helpers has no tests"),
         "test files without a test are refused: "
         & US.To_String (Result.Report));

      --  A test file that does not parse is no empty list: listing it is
      --  refused with what is wrong, filter or not.
      Host.Add_Directory ("bad");
      Host.Add_File ("bad/b_test.ldn", "broken !!!" & LF);
      Result := Landin.Commands.Execute
        (["test", "--list", "--filter=typo", "bad"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then US.To_String (Result.Output) = ""
           and then Contains (US.To_String (Result.Report),
                              "bad/b_test.ldn:1:"),
         "a broken test file fails the list: "
         & US.To_String (Result.Output) & US.To_String (Result.Report));

      --  A library module's file named as the operand has to exist too.
      Result := Landin.Commands.Execute
        (["test", "--list", "core/test/no_file.ldn"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 2
           and then Contains (US.To_String (Result.Report),
                              "no file core/test/no_file.ldn"),
         "a missing library source names no module: "
         & US.To_String (Result.Report));

      --  A source operand has to exist; an import path under a --root
      --  names the module there.
      Result := Landin.Commands.Execute
        (["test", "--list", "plain/no_file.ldn"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 2
           and then Contains (US.To_String (Result.Report),
                              "no file plain/no_file.ldn"),
         "a missing source names no module: "
         & US.To_String (Result.Report));
      Host.Add_Directory ("src");
      Host.Add_Directory ("src/geom");
      Host.Add_File ("src/geom/geom.ldn", Source);
      Host.Add_File
        ("src/geom/geom_test.ldn",
         "test_one: (inout each: u32) -> none =" & LF & "    _ = each" & LF
         & "end test_one" & LF);
      Result := Landin.Commands.Execute
        (["test", "--list", "--root=src", "geom"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then US.To_String (Result.Output) = "geom: test_one" & LF,
         "geom under --root=src is that root's module: "
         & US.To_String (Result.Output) & US.To_String (Result.Report));

      --  D563: a first root's directory of tests alone holds no source of
      --  the module, so it still hides the later root's.
      Host.Add_Directory ("first");
      Host.Add_Directory ("first/lib");
      Host.Add_File
        ("first/lib/other_test.ldn",
         "test_x: (inout each: u32) -> none =" & LF & "    _ = each" & LF
         & "end test_x" & LF);
      Host.Add_Directory ("second");
      Host.Add_Directory ("second/lib");
      Host.Add_File
        ("second/lib/lib.ldn",
         "public value: () -> (result: i32) =" & LF & "    result = 0" & LF
         & "end value" & LF);
      Host.Add_File
        ("uses.ldn",
         "import lib" & LF & "public main: () -> (code: i32) =" & LF
         & "    code = lib.value()" & LF & "end main" & LF);
      Result := Landin.Commands.Execute
        (["check", "--root=first", "--root=second", "uses.ldn"], Host,
         Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status /= 0
           and then Contains (US.To_String (Result.Report),
                              "[" & "L0532" & "]"),
         "a directory of tests alone still hides a later root's module: "
         & US.To_String (Result.Report));
   end Test_Refusals;

   --  D526: a program a signal ended is named, with 128 and its number.
   procedure Run_Reports_A_Signal (Item : in out Landin.Testing.Context);
   procedure Run_Reports_A_Signal (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;
   begin
      Host.Add_File ("game.ldn", Source);
      Tools.Set_Result (0, "");
      Tools.Set_Program_Result (0, Signal => 11, Signal_Name => "SIGSEGV");
      Result := Landin.Commands.Execute
        (["run", "--link=libc", "game.ldn"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Commands.Launch (Result, Host, Tools);
      Landin.Testing.Check_Equal
        (Item, Result.Status, 139, "128 and the signal's number");
      Landin.Testing.Check_Equal
        (Item, US.To_String (Result.Report),
         "refine: game was ended by SIGSEGV (signal 11)" & ASCII.LF,
         "one line names the signal");
      Landin.Testing.Check
        (Item, not Host.Exists ("/virtual/tmp/refine-run-1"),
         "a killed program's directory is removed");
      --  D730: a termination sent to refine is passed on, and the program
      --  it ends is reported and its directory removed as for any other.
      Tools.Set_Program_Result (0, Signal => 15, Signal_Name => "SIGTERM");
      Result := Landin.Commands.Execute
        (["run", "--link=libc", "game.ldn"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Commands.Launch (Result, Host, Tools);
      Landin.Testing.Check
        (Item, Result.Status = 143
           and then US.To_String (Result.Report)
             = "refine: game was ended by SIGTERM (signal 15)" & ASCII.LF
           and then not Host.Exists ("/virtual/tmp/refine-run-2"),
         "a program a forwarded termination ended is reported, and its"
         & " directory removed: " & US.To_String (Result.Report));
      --  D1528: a closed pipe is its reader leaving, and ends refine as
      --  quietly as a shell's pipeline.
      Tools.Set_Program_Result (0, Signal => 13, Signal_Name => "SIGPIPE");
      Result := Landin.Commands.Execute
        (["run", "--link=libc", "game.ldn"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Commands.Launch (Result, Host, Tools);
      Landin.Testing.Check
        (Item, Result.Status = 141
           and then US.To_String (Result.Report) = ""
           and then not Host.Exists ("/virtual/tmp/refine-run-3"),
         "a program a closed pipe ended ends refine quietly: "
         & US.To_String (Result.Report));
   end Run_Reports_A_Signal;

   --  D526: the directory goes on every way out before the program runs.
   procedure Run_Removes_Its_Directory
     (Item : in out Landin.Testing.Context);
   procedure Run_Removes_Its_Directory
     (Item : in out Landin.Testing.Context)
   is
      Meter : Landin.Platform.Unmetered;
   begin
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_File ("bad.ldn", "public main: () -> (code: i32) = end");
         Result := Landin.Commands.Execute
           (["run", "--link=libc", "bad.ldn"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then US.Length (Result.Launch_Program) = 0
              and then Host.Private_Directory_Count = 1
              and then not Host.Exists ("/virtual/tmp/refine-run-1")
              and then Tools.Run_Count = 0,
            "a refused program leaves no directory and runs nothing");
      end;
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_File ("main.ldn", Source);
         Tools.Set_Result (1, "ld: refused" & ASCII.LF);
         Result := Landin.Commands.Execute
           (["run", "--link=libc", "main.ldn"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (US.To_String (Result.Report), "L0501")
              and then not Host.Exists ("/virtual/tmp/refine-run-1")
              and then Tools.Run_Count = 1,
            "a failed link leaves no directory and runs nothing");
      end;
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_File ("main.ldn", Source);
         Tools.Set_Result (0, "");
         Result := Landin.Commands.Execute
           (["run", "--link=libc", "main.ldn"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Tools.Raise_On_Run
           (Landin.External_Tool_Failed'Identity,
            "cannot start /virtual/tmp/refine-run-1/main");
         Landin.Commands.Launch (Result, Host, Tools);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then US.To_String (Result.Report)
                = "refine: cannot start /virtual/tmp/refine-run-1/main"
                  & ASCII.LF
              and then not Host.Exists ("/virtual/tmp/refine-run-1"),
            "a program that cannot start leaves no directory");
      end;
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_File ("main.ldn", Source);
         Host.Refuse_Private_Directories;
         Result := Landin.Commands.Execute
           (["run", "--link=libc", "main.ldn"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains
                (US.To_String (Result.Report),
                 "cannot make a private directory")
              and then Tools.Run_Count = 0,
            "no directory, nothing compiled");
      end;
   end Run_Removes_Its_Directory;

   --  D565: what an option needs of its request is the catalogue's, so
   --  the commands' parse and the driver refuse one combination with one
   --  sentence, and the catalogue's sentence is what a refusal says.
   procedure Option_Requirements_Are_One
     (Item : in out Landin.Testing.Context);
   procedure Option_Requirements_Are_One
     (Item : in out Landin.Testing.Context)
   is
      package Cat renames Landin.Commands.Catalogue;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      procedure Same
        (Command, Direct : Landin.Platform.Path_List; Expected : String);
      procedure Same
        (Command, Direct : Landin.Platform.Path_List; Expected : String)
      is
         Parsed : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (Command, Host, Tools, Meter, Built_For => Linux_Host);
         Driven : constant Landin.Driver.Outcome :=
           Landin.Driver.Execute (Direct, Host, Tools);
      begin
         Landin.Testing.Check
           (Item, Parsed.Status = Landin.Driver.Status_Misuse
              and then Driven.Status = Landin.Driver.Status_Misuse
              and then Contains (US.To_String (Parsed.Report), Expected)
              and then Contains (US.To_String (Driven.Report), Expected),
            Expected & ": " & US.To_String (Parsed.Report)
            & US.To_String (Driven.Report));
      end Same;
   begin
      Host.Add_File ("main.ldn", Source);
      Same (["compile", "--emit=ir", "--debug=full", "main.ldn"],
            ["--emit=ir", "--debug=full", "main.ldn"],
            Cat.Requirement_Problem (Cat.Debug, Cat.Emit_IR, True));
      Same (["compile", "--target=cortex-m0", "--emit=linker-script",
             "--debug=lines", "main.ldn"],
            ["--target=cortex-m0", "--emit=linker-script", "--debug=lines",
             "main.ldn"],
            Cat.Requirement_Problem
              (Cat.Debug, Cat.Emit_Linker_Script, True));
      Same (["compile", "--emit=asm", "--keep-asm", "main.ldn", "-o", "a.s"],
            ["--emit=asm", "--keep-asm", "main.ldn", "-o", "a.s"],
            Cat.Requirement_Problem (Cat.Keep_Asm, Cat.Emit_Asm, True));
      Same (["compile", "--target=cortex-m0", "--firmware-layout=ram"],
            ["--target=cortex-m0", "--firmware-layout=ram"],
            Cat.Requirement_Problem
              (Cat.Firmware_Layout, Cat.Emit_Exe, False));
      Same (["compile", "--optimize=speed"],
            ["--emit=exe", "--optimize=speed"],
            Cat.Requirement_Problem (Cat.Optimize, Cat.Emit_Exe, False));
      Same (["compile", "--optimize=fast", "main.ldn"],
            ["--optimize=fast", "main.ldn"],
            "--optimize does not take `fast`; it takes none, size or speed");
      Same (["compile", "--target=linux-x86-64", "--target=linux-arm64",
             "main.ldn"],
            ["--target=linux-x86-64", "--target=linux-arm64", "main.ldn"],
            Cat.Given_Twice ("--target"));
      --  A missing value is answered with the values, and a C compiler's
      --  `-g` with the option that gives what it asked for.
      Same (["compile", "main.ldn", "--debug"], ["main.ldn", "--debug="],
            "--debug needs a value");
      Same (["compile", "main.ldn", "--debug"], ["main.ldn", "--debug="],
            "; it takes none, full or lines");
      Same (["compile", "-g", "main.ldn"], ["-g", "main.ldn"],
            "unknown option: -g; did you mean --debug=full?");
      Same (["compile", "-g1", "main.ldn"], ["-g1", "main.ldn"],
            "unknown option: -g1; did you mean --debug=lines?");
      Same (["compile", "-g0", "main.ldn"], ["-g0", "main.ldn"],
            "unknown option: -g0; did you mean --debug=none?");
      Landin.Testing.Check_Equal
        (Item, Cat.Value_Problem (Cat.Debug, ""),
         "--debug needs a value; it takes none, full or lines",
         "a missing value names the values");
      Landin.Testing.Check_Equal
        (Item, Landin.Driver.Usage, Cat.Usage,
         "the driver's usage is the catalogue's overview");
   end Option_Requirements_Are_One;

   --  D526: what run refuses, before it makes a directory.
   procedure Run_Refusals (Item : in out Landin.Testing.Context);
   procedure Run_Refusals (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      procedure Refused (Args : Landin.Platform.Path_List; Expected : String);
      procedure Refused (Args : Landin.Platform.Path_List; Expected : String)
      is
         Result : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (Args, Host, Tools, Meter, Built_For => Linux_Host);
      begin
         Landin.Testing.Check
           (Item, Result.Status = Landin.Driver.Status_Misuse
              and then Contains (US.To_String (Result.Report), Expected),
            Expected & ": " & US.To_String (Result.Report));
      end Refused;
   begin
      Host.Add_File ("main.ldn", Source);
      Refused (["run", "--target=linux-arm64", "main.ldn"],
               "run runs a program on this compiler's own host, and not on"
               & " linux-arm64; build one for linux-arm64 with"
               & " refine compile --target=linux-arm64");
      Refused (["run"], "run needs a source to compile and run");
      Refused (["run", "--emit=exe", "main.ldn"],
               "--emit is not an option of run");
      Refused
        (["run", "-o", "prog", "main.ldn"], "-o is not an option of run");
      Refused (["run", "--keep-asm", "main.ldn"],
               "--keep-asm is not an option of run");
      Refused (["run", "--dry-run", "main.ldn"],
               "--dry-run is not an option of run");
      Refused (["run", "--depfile=x.d", "main.ldn"],
               "--depfile is not an option of run");
      Landin.Testing.Check_Equal
        (Item, Host.Private_Directory_Count, 0,
         "a refused request makes no directory");
      Landin.Testing.Check_Equal
        (Item, Tools.Run_Count, 0, "a refused request runs nothing");
      declare
         Result : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["run", "--target=linux-x86-64", "--link=libc", "main.ldn"],
              Host, Tools, Meter, Built_For => Linux_Host);
      begin
         Landin.Testing.Check_Equal
           (Item, US.To_String (Result.Launch_Program),
            "/virtual/tmp/refine-run-1/main",
            "the compiler's own host may be named");
      end;
   end Run_Refusals;

   --  D1463: a source named without a command is refused, naming the
   --  whole request after the command that takes it, as a shell reads it
   --  back; `refine check` stays silent (D526).
   procedure Bare_Form_Is_Refused
     (Item : in out Landin.Testing.Context);
   procedure Bare_Form_Is_Refused
     (Item : in out Landin.Testing.Context)
   is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      procedure Refused (Args : Landin.Platform.Path_List; Says : String);
      procedure Refused (Args : Landin.Platform.Path_List; Says : String) is
         Result : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (Args, Host, Tools, Meter, Built_For => Linux_Host);
      begin
         Landin.Testing.Check_Equal
           (Item, Result.Status, Landin.Driver.Status_Misuse,
            "a bare source is misuse: " & US.To_String (Result.Report));
         Landin.Testing.Check_Equal
           (Item, US.To_String (Result.Report),
            "error[L0002]: " & Says & ASCII.LF,
            "the refusal names the command");
      end Refused;
   begin
      Host.Raise_On_Read;
      Refused (["main.ldn"],
               "unknown command: main.ldn; name the command first:"
               & " refine check main.ldn");
      Refused (["-q", "main.ldn"],
               "unknown command: main.ldn; name the command first:"
               & " refine check -q main.ldn");
      Refused (["--target=cortex-m0", "--firmware-entry=start",
                "firmware.ldn"],
               "unknown command: firmware.ldn; name the command first:"
               & " refine check --target=cortex-m0 --firmware-entry=start"
               & " firmware.ldn");
      Refused (["--emit=asm", "main.ldn", "-o", "main.s"],
               "unknown command: main.ldn; name the command first:"
               & " refine compile --emit=asm main.ldn -o main.s");
      Refused (["my game.ldn"],
               "unknown command: my game.ldn; name the command first:"
               & " refine check 'my game.ldn'");
      Refused (["--", "-x.ldn"],
               "unknown command: -x.ldn; name the command first:"
               & " refine check -- -x.ldn");
      --  A typo of a command is refused the same way, with no source
      --  read.
      Refused (["chek", "main.ldn"],
               "unknown command: chek; refine help lists the commands; if"
               & " chek is a source: refine check chek main.ldn");
      Refused (["lib/"],
               "unknown command: lib/; name the command first:"
               & " refine check lib/");
      Landin.Testing.Check_Equal
        (Item, Host.Write_Count, 0, "a refusal writes nothing");
      declare
         Quiet_Host : Landin.Testing.Fakes.Fake_Filesystem;
         Result : Landin.Driver.Outcome;
      begin
         Quiet_Host.Add_File ("main.ldn", Source);
         Result := Landin.Commands.Execute
           (["check", "main.ldn"], Quiet_Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check_Equal
           (Item, Result.Status, 0, "check checks");
         Landin.Testing.Check_Equal
           (Item, US.To_String (Result.Report), "",
            "check says nothing of what it did not write");
      end;
   end Bare_Form_Is_Refused;

   --  D524: -L takes its directory as a C compiler's does, after a
   --  space, glued or after `=`, repeatably, on compile, run and check.
   procedure Library_Directory_Option
     (Item : in out Landin.Testing.Context);
   procedure Library_Directory_Option
     (Item : in out Landin.Testing.Context)
   is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
   begin
      Host.Add_File ("main.ldn", Source);
      Host.Add_Directory ("vendor");
      Host.Add_Directory ("other");
      Host.Add_Directory ("/opt/third");
      declare
         Result : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["compile", "--target=linux-x86-64", "--link=libc", "--dry-run",
             "-L", "vendor", "-Lother", "-L=/opt/third", "main.ldn", "-o",
             "prog"], Host, Tools, Meter);
      begin
         Landin.Testing.Check
           (Item, Result.Status = 0
              and then Contains
                (US.To_String (Result.Output),
                 "run [""x86_64-pc-linux-gnu-gcc"","
                 & """-L/virtual/compile/vendor"","
                 & """-L/virtual/compile/other"",""-L/opt/third"","
                 & """-Wl,-rpath,/virtual/compile/vendor"","
                 & """-Wl,-rpath,/virtual/compile/other"","
                 & """-Wl,-rpath,/opt/third"",""prog.s"""),
            "each spelling of -L reaches the link in order: "
            & US.To_String (Result.Output) & US.To_String (Result.Report));
      end;
      declare
         Result : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["fmt", "-L", "vendor", "main.ldn"], Host, Tools, Meter);
      begin
         Landin.Testing.Check
           (Item, Result.Status = Landin.Driver.Status_Misuse
              and then Contains
                (US.To_String (Result.Report), "-L is not an option of fmt"),
            "fmt takes no -L: " & US.To_String (Result.Report));
      end;
      declare
         Result : constant Landin.Driver.Outcome := Landin.Commands.Execute
           (["check", "--target=linux-x86-64", "--link=libc", "-L", "vendor",
             "main.ldn"], Host, Tools, Meter);
      begin
         Landin.Testing.Check_Equal
           (Item, Result.Status, 0, "check takes -L: "
            & US.To_String (Result.Report));
      end;
   end Library_Directory_Option;

   --  D3555: a program checks only the imported bodies it can reach, so
   --  the library is held to every body here.  One compilation with no
   --  `main`, which checks every body, imports every library module the
   --  lane's target admits (D267), and the native Linux x86-64 lane checks
   --  rv32 and xtensa too, which have no lane of their own.  It reads the
   --  checkout's library and writes its one source through the real
   --  filesystem, a deliberate exception: what is checked is the checkout.
   procedure Every_Library_Module_Checks_Whole
     (Item : in out Landin.Testing.Context);

   procedure Every_Library_Module_Checks_Whole
     (Item : in out Landin.Testing.Context)
   is
      package Name_Sets is new Ada.Containers.Indefinite_Ordered_Sets
        (Element_Type => String);
      Library : constant String := "../..";
      Modules : Name_Sets.Set;
      Host  : Landin.Platform.Native.Native_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Scratch : US.Unbounded_String;
      Made : Landin.Platform.Write_Status;
      use type Landin.Platform.Write_Status;

      --  Every directory under Logical that holds a source is a module.
      procedure Collect (Logical : String);

      procedure Collect (Logical : String) is
         use Ada.Directories;
         Search : Search_Type;
         Found  : Directory_Entry_Type;
      begin
         Start_Search (Search, Library & "/" & Logical, "");
         while More_Entries (Search) loop
            Get_Next_Entry (Search, Found);
            declare
               Name : constant String := Simple_Name (Found);
            begin
               if Kind (Found) = Directory then
                  if Name /= "." and then Name /= ".." then
                     Collect (Logical & "/" & Name);
                  end if;
               elsif Kind (Found) = Ordinary_File
                 and then Extension (Name) = "ldn"
                 and then Logical'Length > 0
                 and then Ada.Strings.Fixed.Index (Logical, "/") > 0
               then
                  Modules.Include (Logical);
               end if;
            end;
         end loop;
         End_Search (Search);
      end Collect;

      --  Check every module NAME admits but WITHOUT, at LEVEL when one is
      --  given: a device description of one core is refused at another's
      --  level (L0513), so xtensa is checked at each of its levels.
      procedure Check_Target
        (Name : String; Level : String := ""; Without : String := "");

      procedure Check_Target
        (Name : String; Level : String := ""; Without : String := "") is
         package Cap renames Landin.Targets.Capabilities;
         use type Cap.Hosted_System;
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Targets.Selection.Described (Name);
         Source : US.Unbounded_String;
         Path : constant String := US.To_String (Scratch) & "/library.ldn";
         Wrote : Landin.Platform.Write_Status;
         Count : Natural := 0;
      begin
         US.Append
           (Source,
            "--  Every library module " & Name & " admits." & ASCII.LF);
         for Logical of Modules loop
            if Landin.Modules.Availability.Permitted (Logical, Facts)
              and then Logical /= Without
            then
               US.Append (Source, "import " & Logical & ASCII.LF);
               Count := Count + 1;
            end if;
         end loop;
         Host.Write_File (Path, US.To_String (Source), Wrote);
         if Wrote /= Landin.Platform.Write_Ok then
            Landin.Testing.Fail (Item, Path & " cannot be written");
            return;
         end if;
         declare
            Result : constant Landin.Driver.Outcome :=
              Landin.Commands.Execute
                --  The complete import set includes hosted/sqlite, which
                --  requests a C library. Linux defaults to a static link
                --  and checks that restriction even without a main.
                ((if Cap.Hosted_System_Of (Facts) = Cap.Linux
                  then ["check", "--target=" & Name, "--link=libc",
                        "--library=" & Library, "--diagnostics=short", Path]
                  elsif Level = ""
                  then ["check", "--target=" & Name, "--library=" & Library,
                        "--diagnostics=short", Path]
                  else ["check", "--target=" & Name, "--level=" & Level,
                        "--library=" & Library, "--diagnostics=short",
                        Path]),
                 Host, Tools, Meter);
         begin
            Landin.Testing.Check
              (Item, Result.Status = 0 and then Count >= 20,
               "every body of the" & Count'Image & " library modules "
               & Name & (if Level = "" then "" else " at " & Level)
               & " admits checks, with no `main` to reach from: "
               & US.To_String (Result.Report));
         end;
      end Check_Target;
   begin
      for Root in Landin.Library_Roots.Root_Index loop
         Collect (Landin.Library_Roots.Name (Root));
      end loop;
      Landin.Testing.Check
        (Item, Natural (Modules.Length) >= 60,
         "the library's modules were read, and"
         & Modules.Length'Image & " were");
      Host.Make_Private_Directory ("landin-library-", Scratch, Made);
      if Made /= Landin.Platform.Write_Ok then
         Landin.Testing.Fail (Item, "no private directory could be made");
         return;
      end if;
      Check_Target (Landin.Testing.Lanes.Target_Name);
      if Landin.Testing.Lanes.Target_Name = "linux-x86-64" then
         Check_Target ("rv32");
         Check_Target
           ("xtensa", Without => "platform/xtensa/reference_lx7");
         Check_Target
           ("xtensa", "xtensa-esp32s3", "platform/xtensa/reference");
      end if;
      declare
         Removed : Landin.Platform.Remove_Status;
      begin
         Host.Remove_Tree (US.To_String (Scratch), Removed);
      end;
   end Every_Library_Module_Checks_Whole;

   --  `refine help reference` is recorded in
   --  compiler/tests/commands.reference, which check.py holds the front page's
   --  command table and docs/capabilities.md to, so a command or option
   --  the documents do not name is refused by a check that runs on every
   --  edit of them.  This case holds the record to the catalogue.  It
   --  reads the repository's file through the real filesystem, a
   --  deliberate exception: the record is of the checkout, not of a fake.
   procedure Reference_Is_Recorded
     (Item : in out Landin.Testing.Context);

   procedure Reference_Is_Recorded
     (Item : in out Landin.Testing.Context)
   is
      Host   : Landin.Platform.Native.Native_Filesystem;
      Text   : US.Unbounded_String;
      Status : Landin.Platform.Read_Status;
      use type Landin.Platform.Read_Status;
   begin
      Host.Read_File ("../tests/commands.reference", Text, Status);
      Landin.Testing.Check
        (Item, Status = Landin.Platform.Read_Ok,
         "compiler/tests/commands.reference is readable");
      if Status = Landin.Platform.Read_Ok then
         Landin.Testing.Check
           (Item, US.To_String (Text) = Landin.Commands.Catalogue.Reference,
            "compiler/tests/commands.reference is `refine help reference`;"
            & " after changing help, record it again from the checkout's"
            & " root with the refine this build made,"
            & " `REFINE help reference > compiler/tests/commands.reference`,"
            & " and run python3 check.py, which names any command or"
            & " option the documents do not");
      end if;
   end Reference_Is_Recorded;

   --  D1384, D1385, D1387, D1484-D1488: the dispatcher, on the fake host.
   --  A built-in command wins; a split command `refine` was built with is
   --  looked for beside it alone and refused when missing; any other name
   --  is looked for on the search path, the first directory winning.
   --  Each is asked to describe itself, within ten seconds, before it
   --  runs, and runs with the words after its name exactly as written and
   --  LANDIN_REFINE naming the refine that dispatched it.
   procedure Dispatcher (Item : in out Landin.Testing.Context);
   procedure Dispatcher (Item : in out Landin.Testing.Context) is
      use type Landin.Platform.Capture_Mode;
      Meter : Landin.Platform.Unmetered;
      Q : constant Character := '"';
      Shipped_Path : constant String :=
        "/opt/landin/libexec/landin/refine-probe";

      function Description
        (Name : String; Codes : String := "";
         Digest : String := Landin.Build_Identity.Source_Digest;
         Format : String := "landin-command-1") return String is
        ("{" & Q & "format" & Q & ":" & Q & Format & Q & ","
         & Q & "name" & Q & ":" & Q & Name & Q & ","
         & Q & "summary" & Q & ":" & Q & "the " & Name & " tool" & Q & ","
         & (if Digest = "" then ""
            else Q & "source_digest" & Q & ":" & Q & Digest & Q & ",")
         & Q & "codes" & Q & ":[" & Codes & "]}" & ASCII.LF);

      --  A host with refine in /opt/landin/bin.
      procedure Install (Host : in out Landin.Testing.Fakes.Fake_Filesystem);
      procedure Install (Host : in out Landin.Testing.Fakes.Fake_Filesystem)
      is
      begin
         Host.Set_Executable_Directory ("/opt/landin/bin");
         Host.Add_Directory ("/opt/landin/libexec/landin");
      end Install;

      procedure Refused
        (Result : Landin.Driver.Outcome; Code : String;
         Needles : Landin.Platform.Path_List; What : String);
      procedure Refused
        (Result : Landin.Driver.Outcome; Code : String;
         Needles : Landin.Platform.Path_List; What : String)
      is
         Report : constant String := US.To_String (Result.Report);
      begin
         Landin.Testing.Check
           (Item, Result.Status = Landin.Driver.Status_Reported
              and then Contains (Report, "error[" & Code & "]")
              and then US.Length (Result.Launch_Program) = 0,
            What & " is refused with " & Code & ", status 1: " & Report);
         for Needle of Needles loop
            Landin.Testing.Check
              (Item, Contains (Report, Needle),
               What & " names " & Needle & ": " & Report);
         end loop;
      end Refused;
   begin
      --  A built-in command wins over a refine-version on the path.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Tools.Add_Path_Program ("/usr/bin/refine-version");
         Result := Landin.Commands.Execute
           (["version"], Host, Tools, Meter, Shipped => "");
         Landin.Testing.Check
           (Item, Tools.Run_Count = 0 and then Result.Status = 0
              and then US.Length (Result.Launch_Program) = 0,
            "a built-in command is never looked for outside refine");
      end;

      --  V3-13: with refine at the prefix `/`, in /bin, its shipped
      --  commands are in /libexec/landin, not refused as unlocatable.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Host.Set_Executable_Directory ("/bin");
         Host.Add_Directory ("/libexec/landin");
         Host.Add_File ("/libexec/landin/refine-probe", "");
         Tools.Set_Result (0, Description ("probe"));
         Result := Landin.Commands.Execute
           (["probe"], Host, Tools, Meter, Shipped => "probe");
         Landin.Testing.Check_Equal
           (Item, US.To_String (Result.Launch_Program),
            "/libexec/landin/refine-probe",
            "a shipped command of a refine in /bin is in /libexec/landin: "
            & US.To_String (Result.Report));
      end;

      --  V3-16: a contributed command is the program named exactly
      --  refine-NAME, never one whose name only begins and ends so, which
      --  is not run, not even to describe itself.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Tools.Add_Path_Program ("/usr/bin/refine-xrefine-x");
         Tools.Set_Result (0, Description ("x"));
         Result := Landin.Commands.Execute
           (["x"], Host, Tools, Meter, Shipped => "");
         Landin.Testing.Check
           (Item, Tools.Run_Count = 0
              and then US.Length (Result.Launch_Program) = 0
              and then Contains (US.To_String (Result.Report),
                                 "unknown command"),
            "refine-xrefine-x is not refine x: "
            & US.To_String (Result.Report));
      end;

      --  A shipped command beside refine, described compatibly, runs with
      --  its words as written and the caller named.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Install (Host);
         Host.Add_File (Shipped_Path, "");
         Tools.Add_Path_Program ("/usr/bin/refine-probe");
         Tools.Set_Result (0, Description ("probe"));
         Result := Landin.Commands.Execute
           (["probe", "--json", "@words", "--", ""], Host, Tools, Meter,
            Shipped => "other probe");
         Landin.Testing.Check_Equal
           (Item, US.To_String (Result.Launch_Program), Shipped_Path,
            "a shipped command runs from libexec/landin beside refine");
         Landin.Testing.Check
           (Item, Natural (Result.Launch_Arguments.Length) = 4
              and then Result.Launch_Arguments (1) = "--json"
              and then Result.Launch_Arguments (2) = "@words"
              and then Result.Launch_Arguments (3) = "--"
              and then Result.Launch_Arguments (4) = "",
            "the words after its name are its own, exactly as written");
         Landin.Testing.Check_Equal
           (Item, US.To_String (Result.Launch_Setting),
            "LANDIN_REFINE=/opt/landin/bin/refine",
            "it is told the refine that dispatched it (D1486)");
         declare
            Asked : constant Landin.Testing.Fakes.Tool_Call :=
              Tools.Call_At (1);
            Words : constant Landin.Platform.Path_List := Asked.Arguments;
         begin
            Landin.Testing.Check
              (Item, Tools.Run_Count = 1
                 and then US.To_String (Asked.Program) = Shipped_Path
                 and then Natural (Words.Length) = 1
                 and then Words.First_Element = "--describe"
                 and then Asked.Within = 10.0
                 and then Asked.Capture = Landin.Platform.Output_Only,
               "it is asked to describe itself within ten seconds first");
         end;
      end;

      --  A shipped command that is missing is never looked for on PATH.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      begin
         Install (Host);
         Tools.Add_Path_Program ("/usr/bin/refine-probe");
         Refused
           (Landin.Commands.Execute
              (["probe"], Host, Tools, Meter, Shipped => "probe"),
            "L0694", [Shipped_Path, "reinstall the release"],
            "a missing shipped command");
         Landin.Testing.Check
           (Item, Tools.Run_Count = 0,
            "a missing shipped command runs nothing, not PATH's copy");
      end;

      --  A contributed command: the first directory on the path wins.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Install (Host);
         Tools.Add_Path_Program ("/first/refine-lint");
         Tools.Add_Path_Program ("/second/refine-lint");
         Tools.Set_Result (0, Description ("lint", Q & "LNT" & Q, ""));
         Result := Landin.Commands.Execute
           (["lint", "x.ldn"], Host, Tools, Meter, Shipped => "probe");
         Landin.Testing.Check_Equal
           (Item, US.To_String (Result.Launch_Program),
            "/first/refine-lint",
            "a contributed command is the first one on the path");
      end;

      --  A name found nowhere is the unknown command it was (D1463).
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Install (Host);
         Result := Landin.Commands.Execute
           (["nonesuch"], Host, Tools, Meter, Shipped => "probe");
         Landin.Testing.Check
           (Item, Result.Status = Landin.Driver.Status_Misuse
              and then Contains (US.To_String (Result.Report),
                                 "error[L0002]: unknown command: nonesuch"),
            "a name nothing answers is an unknown command: "
            & US.To_String (Result.Report));
      end;

      --  D1387's refusals, each with what came back and what to do.
      declare
         procedure Incompatible
           (Name : String; Shipped : Boolean; Exit_Code : Integer;
            Output : String; Needles : Landin.Platform.Path_List;
            What : String;
            Ended : Landin.Platform.Termination := Landin.Platform.Exited);
         procedure Incompatible
           (Name : String; Shipped : Boolean; Exit_Code : Integer;
            Output : String; Needles : Landin.Platform.Path_List;
            What : String;
            Ended : Landin.Platform.Termination := Landin.Platform.Exited)
         is
            Host : Landin.Testing.Fakes.Fake_Filesystem;
            Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         begin
            Install (Host);
            if Shipped then
               Host.Add_File
                 ("/opt/landin/libexec/landin/refine-" & Name, "");
            else
               Tools.Add_Path_Program ("/usr/bin/refine-" & Name);
            end if;
            Tools.Set_Result (Exit_Code, Output, Ended);
            Refused
              (Landin.Commands.Execute
                 ([Name], Host, Tools, Meter,
                  Shipped => (if Shipped then Name else "")),
               "L0695", Needles, What);
         end Incompatible;
         Other : constant String (1 .. 64) := [others => 'b'];
      begin
         Incompatible
           ("probe", True, 0, Description ("probe", Digest => Other),
            ["refine-probe --describe",
             "built from compiler sources bbbbbbbbbbbb",
             "reinstall the release"],
            "a shipped command of another digest");
         Incompatible
           ("probe", True, 2, "",
            ["exited with status 2", "rebuild both from one checkout"],
            "a shipped command without a description");
         Incompatible
           ("probe", True, 0, Description ("probe", Digest => ""),
            ["has no ""source_digest"" string"],
            "a shipped command that names no digest");
         Incompatible
           ("probe", True, 0, Description ("probe", Q & "PRB" & Q),
            ["claims the code prefix PRB"],
            "a shipped command claiming a prefix");
         Incompatible
           ("lint", False, 0, Description ("lint", Q & "L" & Q, ""),
            ["claims L", "update or remove it, or run it by its own name"],
            "a contributed command claiming L");
         Incompatible
           ("lint", False, 0, "not json",
            ["its answer is not JSON"], "an answer that is not JSON");
         Incompatible
           ("lint", False, 0, Description ("other", Digest => ""),
            ["names itself other"], "a command naming another");
         Incompatible
           ("lint", False, 0,
            Description ("lint", Digest => "", Format => "landin-command-2"),
            ["format landin-command-2", "reads landin-command-1"],
            "a newer format");
         Incompatible
           ("lint", False, 0, "", ["did not answer within 10 seconds"],
            "a command that does not answer",
            Ended => Landin.Platform.Timed_Out);
      end;

      --  D1385: a code of another prefix goes to the one contributed
      --  command claiming it, after a line saying whose it is.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Install (Host);
         Tools.Add_Path_Program ("/usr/bin/refine-lint");
         Tools.Set_Result (0, Description ("lint", Q & "LNT" & Q, ""));
         Result := Landin.Commands.Execute
           (["explain", "LNT0042"], Host, Tools, Meter, Shipped => "");
         Landin.Testing.Check
           (Item, US.To_String (Result.Launch_Program)
                = "/usr/bin/refine-lint"
              and then Natural (Result.Launch_Arguments.Length) = 2
              and then Result.Launch_Arguments (1) = "explain"
              and then Result.Launch_Arguments (2) = "LNT0042"
              and then US.To_String (Result.Output)
                = "LNT0042 is explained by refine-lint at"
                  & " /usr/bin/refine-lint, not by Landin" & ASCII.LF,
            "a claimed code is forwarded: "
            & US.To_String (Result.Output) & US.To_String (Result.Report));
         Result := Landin.Commands.Execute
           (["explain", "XYZ0042"], Host, Tools, Meter, Shipped => "");
         Landin.Testing.Check
           (Item, Result.Status = Landin.Driver.Status_Misuse
              and then Contains (US.To_String (Result.Report),
                                 "no refine-NAME command on PATH claims it"),
            "a prefix no command claims is refused: "
            & US.To_String (Result.Report));
         Result := Landin.Commands.Execute
           (["explain", "L9999"], Host, Tools, Meter, Shipped => "");
         Landin.Testing.Check
           (Item, Result.Status = Landin.Driver.Status_Misuse
              and then US.Length (Result.Launch_Program) = 0,
            "an L code outside the catalogue is unknown, never forwarded");
      end;
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Install (Host);
         Tools.Add_Path_Program ("/usr/bin/refine-aa");
         Tools.Add_Path_Program ("/usr/bin/refine-bb");
         Tools.Add_Result (0, Description ("aa", Q & "DUP" & Q, ""));
         Tools.Add_Result (0, Description ("bb", Q & "DUP" & Q, ""));
         Result := Landin.Commands.Execute
           (["explain", "DUP1"], Host, Tools, Meter, Shipped => "");
         Landin.Testing.Check
           (Item, Result.Status = Landin.Driver.Status_Misuse
              and then Contains (US.To_String (Result.Report),
                                 "refine-aa at /usr/bin/refine-aa,"
                                 & " refine-bb at /usr/bin/refine-bb")
              and then Contains (US.To_String (Result.Report),
                                 "refine-NAME explain DUP1"),
            "a prefix two commands claim is refused naming both: "
            & US.To_String (Result.Report));
      end;

      --  Help lists external commands under their own heading, and an
      --  external command's help is its own (D1488).
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Install (Host);
         Tools.Add_Path_Program ("/usr/bin/refine-lint");
         Tools.Add_Path_Program ("/usr/bin/refine-check");
         Tools.Add_Path_Program ("/usr/bin/refine-probe");
         Tools.Set_Result (0, Description ("lint", Digest => ""));
         Result := Landin.Commands.Execute
           (["help"], Host, Tools, Meter, Shipped => "probe");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Result.Output),
                            ASCII.LF & "External commands:" & ASCII.LF
                            & "  probe       missing: " & Shipped_Path
                            & ASCII.LF
                            & "  lint        the lint tool"
                            & " (/usr/bin/refine-lint)" & ASCII.LF)
              and then not Contains (US.To_String (Result.Output),
                                     "refine-check"),
            "help lists the external commands: "
            & US.To_String (Result.Output));
         Result := Landin.Commands.Execute
           (["help", "lint"], Host, Tools, Meter, Shipped => "probe");
         Landin.Testing.Check
           (Item, US.To_String (Result.Launch_Program)
                = "/usr/bin/refine-lint"
              and then Natural (Result.Launch_Arguments.Length) = 1
              and then Result.Launch_Arguments (1) = "--help",
            "help NAME runs refine-NAME --help");
      end;

      --  D6373: `build` is refine's own, so a refine-build on the path is
      --  neither run for it nor listed, helped or completed as `build`.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Install (Host);
         Tools.Add_Path_Program ("/usr/bin/refine-build");
         Tools.Set_Result (0, Description ("build", Q & "RB" & Q, ""));
         Result := Landin.Commands.Execute
           (["build", "app"], Host, Tools, Meter, Shipped => "probe");
         Landin.Testing.Check
           (Item, US.Length (Result.Launch_Program) = 0
              and then Result.Status = Landin.Driver.Status_Misuse
              and then Contains (US.To_String (Result.Report),
                                 "error[L0002]: no directory app: name the"
                                 & " package's directory"),
            "refine build is refine's own, whatever is on PATH: "
            & US.To_String (Result.Report));
         Result := Landin.Commands.Execute
           (["help"], Host, Tools, Meter, Shipped => "");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Result.Output),
                            "  build       Build a project's programs")
              and then not Contains (US.To_String (Result.Output),
                                     "/usr/bin/refine-build"),
            "help lists build as refine's own: "
            & US.To_String (Result.Output));
         Result := Landin.Commands.Execute
           (["help", "build"], Host, Tools, Meter, Shipped => "");
         Landin.Testing.Check
           (Item, US.Length (Result.Launch_Program) = 0
              and then Contains (US.To_String (Result.Output),
                                 "usage: refine build [options] [DIR]"),
            "help build is refine's own help: "
            & US.To_String (Result.Output));
      end;

      --  D1487: version describes the installation it runs from.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Install (Host);
         Host.Add_Directory ("/opt/landin/lib/landin/core");
         Host.Add_File (Shipped_Path, "");
         Tools.Set_Result (0, Description ("probe"));
         Result := Landin.Commands.Execute
           (["version"], Host, Tools, Meter, Shipped => "probe absent");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Result.Output),
                            "citations: /opt/landin/lib/landin/citations.txt,"
                            & " not there" & ASCII.LF
                            & "split command probe: " & Shipped_Path
                            & ASCII.LF
                            & "split command absent: missing,"
                            & " /opt/landin/libexec/landin/refine-absent"
                            & ASCII.LF),
            "version names the citations and the split commands: "
            & US.To_String (Result.Output));
      end;

      --  D1485: completion hands an external command's words to it.
      Landin.Testing.Check
        (Item, Contains (Landin.Commands.Catalogue.Shell_Completion ("bash"),
                         "--complete --")
           and then Contains
             (Landin.Commands.Catalogue.Shell_Completion ("zsh"),
              "--complete --")
           and then Contains
             (Landin.Commands.Catalogue.Shell_Completion ("fish"),
              "--complete --"),
         "every shell's completion delegates to refine-NAME --complete");
      Landin.Testing.Check
        (Item, Contains
                 (Landin.Commands.Catalogue.Shell_Completion ("bash"),
                  "|build|")
           and then Contains
             (Landin.Commands.Catalogue.Shell_Completion ("bash"),
              "|help) ;;"),
         "completion keeps build, refine's own, from refine-build (D6373)");
   end Dispatcher;

   --  D1485, D1544: each split command answers its process surface
   --  itself, and keeps the shared options and response files a built-in
   --  command takes; D1545: an option before a split's name is refine's.
   procedure Split_Surface (Item : in out Landin.Testing.Context);
   procedure Split_Surface (Item : in out Landin.Testing.Context) is
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;

      type Split is (Svd, Bindings, Site);

      function Run (Command : Split; Words : Landin.Platform.Path_List)
        return Landin.Driver.Outcome is
        (case Command is
            when Svd => Landin.Splits.Svd.Execute (Words, Host, Tools),
            when Bindings => Landin.Splits.Bindings.Execute
              (Words, Host, Tools, "x86_64-pc-linux-gnu"),
            when Site => Landin.Splits.Site.Execute (Words, Host, Tools));

      function Name (Command : Split) return String is
        (case Command is
            when Svd => "svd", when Bindings => "bindings",
            when Site => "site");

      function Own_Option (Command : Split) return String is
        (case Command is
            when Svd => "--policy", when Bindings => "--clang",
            when Site => "--map");
   begin
      Host.Add_File ("words", "--policy=toy.json" & ASCII.LF);
      for Command in Split loop
         declare
            Said : constant Landin.Driver.Outcome :=
              Run (Command, ["--describe"]);
            Text : constant String := US.To_String (Said.Output);
         begin
            Landin.Testing.Check
              (Item, Said.Status = 0
                 and then Contains (Text, """format"":""landin-command-1""")
                 and then Contains (Text, """name"":""" & Name (Command)
                                    & """")
                 and then Contains (Text, """source_digest"":"""
                   & Landin.Build_Identity.Source_Digest & """")
                 and then Contains (Text, """codes"":[]"),
               Name (Command) & " describes itself as shipped: " & Text);
         end;
         declare
            Said : constant Landin.Driver.Outcome :=
              Run (Command, ["--help"]);
            Text : constant String := US.To_String (Said.Output);
         begin
            Landin.Testing.Check
              (Item, Said.Status = 0
                 and then Text'Length > 0
                 and then Contains (Text, "usage: refine " & Name (Command)
                                    & " ")
                 and then Contains (Text, Own_Option (Command))
                 and then Contains (Text, "--diagnostics"),
               Name (Command) & " prints its own help: " & Text);
         end;
         declare
            Said : constant Landin.Driver.Outcome :=
              Run (Command, ["--complete", "--",
                             Own_Option (Command) (1 .. 4)]);
            Text : constant String := US.To_String (Said.Output);
         begin
            Landin.Testing.Check
              (Item, Said.Status = 0
                 and then Contains (Text, Own_Option (Command) & ASCII.LF),
               Name (Command) & " completes its own options: " & Text);
         end;
         declare
            Said : constant Landin.Driver.Outcome :=
              Run (Command, ["--colour=never", "x"]);
            Text : constant String := US.To_String (Said.Report);
         begin
            Landin.Testing.Check
              (Item, Said.Status = Landin.Driver.Status_Misuse
                 and then Contains (Text, "error[L0002]: unknown option:"
                   & " --colour=never; did you mean --color?"),
               Name (Command) & " refuses an unknown option: " & Text);
         end;
         declare
            Said : constant Landin.Driver.Outcome :=
              Run (Command, ["--diagnostics=json", "--color=never"]);
            Text : constant String := US.To_String (Said.Report);
         begin
            Landin.Testing.Check
              (Item, Said.Status = Landin.Driver.Status_Misuse
                 and then Contains (Text, """severity"":""error""")
                 and then Contains (Text, "L0002"),
               Name (Command) & " presents a refusal as --diagnostics asks: "
               & Text);
         end;
      end loop;
      --  A response file is read as before the split.
      declare
         Said : constant Landin.Driver.Outcome :=
           Run (Svd, ["@words", "toy.svd"]);
      begin
         Landin.Testing.Check
           (Item, Said.Status = Landin.Driver.Status_Misuse
              and then Contains (US.To_String (Said.Report),
                "svd needs the policy the SVD was reviewed against"),
            "svd reads its response file: " & US.To_String (Said.Report));
      end;
      declare
         Said : constant Landin.Driver.Outcome :=
           Run (Svd, ["--policy=a", "--policy=b", "--out-dir=o", "x.svd"]);
      begin
         Landin.Testing.Check
           (Item, Said.Status = Landin.Driver.Status_Misuse
              and then Contains (US.To_String (Said.Report),
                "--policy may be given once"),
            "a single option is given once: " & US.To_String (Said.Report));
      end;
      --  D1545: `refine --quiet svd ...` is told its form with the name
      --  first, and nothing is run.
      declare
         Said : constant Landin.Driver.Outcome :=
           Landin.Commands.Execute
             (["--quiet", "svd", "--policy=p.json", "x.svd"], Host, Tools,
              Meter, Shipped => "bindings site svd");
      begin
         Landin.Testing.Check
           (Item, Said.Status = Landin.Driver.Status_Misuse
              and then Tools.Run_Count = 0
              and then Contains (US.To_String (Said.Report),
                "an option before svd is refine's own, and svd takes its"
                & " options after its name: refine svd --quiet"
                & " --policy=p.json x.svd"),
            "an option before a split's name is placed after it: "
            & US.To_String (Said.Report));
      end;
   end Split_Surface;

   --  D6369-D6374: a project's packages, from their landin.package files.
   --  The fake host holds an application that needs a utility package,
   --  which needs a third; each builds with --link=libc so no library is
   --  needed beyond what the program names.
   procedure Add_Project
     (Host : in out Landin.Testing.Fakes.Fake_Filesystem);
   procedure Add_Project
     (Host : in out Landin.Testing.Fakes.Fake_Filesystem)
   is
      LF : constant Character := ASCII.LF;
   begin
      Host.Add_Directory ("app");
      Host.Add_Directory ("app/cmd");
      Host.Add_Directory ("app/cmd/hello");
      Host.Add_Directory ("app/greet");
      Host.Add_Directory ("util");
      Host.Add_Directory ("util/text");
      Host.Add_Directory ("deep");
      Host.Add_Directory ("deep/inner");
      Host.Add_File
        ("app/landin.package",
         "-- The application." & LF
         & "package  demo/app" & LF
         & "kind     program" & LF
         & "licence  MIT OR Apache-2.0" & LF
         & "program  hello  cmd/hello" & LF
         & "program  Hello-2.tool  cmd/hello   -- the same module twice" & LF
         & "needs    ../util" & LF
         & "option   loud false" & LF
         & "profile  big" & LF
         & ASCII.HT & "option loud true" & LF
         & "   build-mode release" & LF
         & "end big" & LF
         & "profile  win" & LF
         & "   target windows-x86-64" & LF
         & "end win" & LF);
      Host.Add_File
        ("util/landin.package",
         "package demo/util" & ASCII.CR & LF
         & "kind library" & ASCII.CR & LF
         & "needs ../deep" & ASCII.CR & LF
         & "needs ../app   -- a cycle back is one package" & ASCII.CR & LF);
      Host.Add_File
        ("deep/landin.package",
         Character'Val (16#EF#) & Character'Val (16#BB#)
         & Character'Val (16#BF#) & "package demo/deep" & LF
         & "kind library" & LF);
      Host.Add_File
        ("deep/inner/inner.ldn",
         "public seven: () -> (result: i32) =" & LF
         & "    result = 7" & LF
         & "end seven" & LF);
      Host.Add_File
        ("util/text/text.ldn",
         "import demo/deep/inner" & LF
         & "public twice: (value: i32) -> (result: i32) =" & LF
         & "    result = value * 2 + inner.seven() - 7" & LF
         & "end twice" & LF);
      Host.Add_File
        ("app/greet/greet.ldn",
         "import demo/util/text" & LF
         & "option loud: bool = false" & LF
         & "fixed if loud then" & LF
         & "public code: () -> (result: i32) =" & LF
         & "    result = text.twice(21)" & LF
         & "end code" & LF
         & "else" & LF
         & "public code: () -> (result: i32) =" & LF
         & "    result = text.twice(1)" & LF
         & "end code" & LF
         & "end if" & LF);
      Host.Add_File
        ("app/cmd/hello/main.ldn",
         "import demo/app/greet" & LF
         & "public main: () -> (code: i32) =" & LF
         & "    code = greet.code()" & LF
         & "end main" & LF);
   end Add_Project;

   procedure Build_Reads_A_Project (Item : in out Landin.Testing.Context);
   procedure Build_Reads_A_Project (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;

      --  Whether some tool call's arguments hold Text.
      function Ran_With (Text : String) return Boolean;
      function Ran_With (Text : String) return Boolean is
      begin
         for Index in 1 .. Tools.Run_Count loop
            for Argument of Tools.Call_At (Index).Arguments loop
               if Contains (Argument, Text) then
                  return True;
               end if;
            end loop;
         end loop;
         return False;
      end Ran_With;
   begin
      Add_Project (Host);
      Tools.Set_Result (0, "");
      Result := Landin.Commands.Execute
        (["build", "--link=libc", "app/"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then US.To_String (Result.Output)
             = "built hello: app/.landin/build/default/hello" & LF
               & "built Hello-2.tool: app/.landin/build/default/Hello-2.tool"
               & LF,
         "build compiles each program into .landin/build/default: "
         & US.To_String (Result.Output) & US.To_String (Result.Report));
      Landin.Testing.Check
        (Item, Host.Is_Directory ("app/.landin/build/default")
           and then Ran_With ("app/.landin/build/default/"),
         "the build directory is made and the program linked there");

      --  A profile's settings, and the command line over them.
      Result := Landin.Commands.Execute
        (["build", "--link=libc", "--profile=big", "app"], Host, Tools,
         Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then Contains (US.To_String (Result.Output),
                              "built hello: app/.landin/build/big/hello"),
         "a profile writes into its own directory: "
         & US.To_String (Result.Report));
      Result := Landin.Commands.Execute
        (["build", "--link=libc", "--profile=big", "--option=loud=maybe",
          "app"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "--option=loud=maybe is not a typed literal"),
         "the command line's option replaces the profile's: "
         & US.To_String (Result.Report));

      --  A Windows target names its executables .exe.
      Result := Landin.Commands.Execute
        (["build", "--profile=win", "app"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Contains (US.To_String (Result.Output),
                         "built hello: app/.landin/build/win/hello.exe"),
         "a Windows profile's programs end .exe: "
         & US.To_String (Result.Output) & US.To_String (Result.Report));

      --  A library is checked, module by module; from its own directory.
      Result := Landin.Commands.Execute
        (["build", "--link=libc", "util"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then US.To_String (Result.Output)
             = "checked demo/util/text" & LF,
         "a library's modules are checked: " & US.To_String (Result.Output)
         & US.To_String (Result.Report));

      --  D6371: a phantom import, of a package only another one needs.
      Host.Add_File
        ("app/greet/extra.ldn",
         "import demo/deep/inner" & LF
         & "extra: () -> (result: i32) =" & LF
         & "    result = inner.seven()" & LF
         & "end extra" & LF);
      Result := Landin.Commands.Execute
        (["build", "--link=libc", "app"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "error[" & "L0704" & "]: `demo/deep/inner`"
                              & " is a module"
                              & " of the package demo/deep, which demo/app"
                              & " does not need")
           and then Contains (US.To_String (Result.Report),
                              "--> app/greet/extra.ldn:1:1")
           and then Contains (US.To_String (Result.Report),
                              "add a needs line for demo/deep to demo/app's"
                              & " landin.package"),
         "a phantom import is L0704 at the import: "
         & US.To_String (Result.Report));
      declare
         Id : constant Natural :=
           (if Landin.Diagnostics.Count (Result.Found) = 0 then 0
            else Natural (Landin.Diagnostics.Source_Of
                    (Landin.Diagnostics.Primary
                       (Landin.Diagnostics.Get (Result.Found, 1)))));
      begin
         Landin.Testing.Check
           (Item, Id in 1 .. Natural (Result.Named.Length)
              and then Contains (Result.Named (Id), "greet/extra.ldn"),
            "L0704's source names its file for a structured report");
      end;
      Host.Add_File ("app/greet/extra.ldn", "");

      --  D6370: a directory with a manifest of its own is another
      --  package, never a module of the one around it.
      Host.Add_Directory ("app/vendored");
      Host.Add_Directory ("app/vendored/lib");
      Host.Add_File ("app/vendored/landin.package",
                     "package demo/vendored" & LF & "kind library" & LF);
      Host.Add_File ("app/vendored/lib/lib.ldn", Source);
      Host.Add_File
        ("app/greet/extra.ldn",
         "import demo/app/vendored/lib" & LF);
      Result := Landin.Commands.Execute
        (["build", "--link=libc", "app"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "error[" & "L0705"
                              & "]: `demo/app/vendored/lib` is")
           and then Contains (US.To_String (Result.Report),
                              "holds a landin.package of its own"),
         "an import into a nested package is L0705: "
         & US.To_String (Result.Report));
      Host.Add_File ("app/greet/extra.ldn", "");

      --  A root on the command line comes first: a fork of demo/util in
      --  another directory serves its package alone, and the rules stay
      --  the manifests'.
      Host.Add_Directory ("fork");
      Host.Add_Directory ("fork/text");
      Host.Add_File
        ("fork/text/text.ldn",
         "public twice: (value: i32) -> (result: i32) =" & LF
         & "    result = value" & LF
         & "end twice" & LF);
      Result := Landin.Commands.Execute
        (["build", "--link=libc", "--root=demo/util=fork", "app"], Host,
         Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0,
         "a command-line root serves its package before the project's: "
         & US.To_String (Result.Report));
   end Build_Reads_A_Project;

   --  D6369: every line out of the manifest's form is L0702 at its word.
   procedure Manifest_Refusals (Item : in out Landin.Testing.Context);
   procedure Manifest_Refusals (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Head : constant String :=
        "package demo/bad" & LF & "kind program" & LF
        & "program bad ." & LF;
      Bounded_Options : US.Unbounded_String;

      --  Text as bad/landin.package is refused, the report holding Says.
      procedure Refused (Text : String; Says : String;
                         Status : Natural := 1);
      procedure Refused (Text : String; Says : String;
                         Status : Natural := 1)
      is
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_File ("bad/landin.package", Text);
         Result := Landin.Commands.Execute
           (["build", "--link=libc", "bad"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = Status
              and then Contains (US.To_String (Result.Report), Says)
              and then Tools.Run_Count = 0,
            "refused, saying " & Says & ": " & US.To_String (Result.Report));
      end Refused;

      --  Text as bad/landin.package is taken.
      procedure Taken (Text : String; What : String);
      procedure Taken (Text : String; What : String) is
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_File ("bad/landin.package", Text);
         Result := Landin.Commands.Execute
           (["build", "--link=libc", "bad"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 0,
            What & ": " & US.To_String (Result.Report));
      end Taken;
   begin
      Host.Add_Directory (".");
      Host.Add_Directory ("bad");
      Host.Add_File ("bad/main.ldn", Source);
      Refused ("", "error[" & "L0702" & "]: the landin.package is empty");
      Refused ("   -- only a comment" & LF, "the landin.package is empty");
      Refused ("kind program" & LF,
               "a landin.package begins with the package's name");
      Refused ("kind program" & LF, "--> bad/landin.package:1:1");
      Refused ("package Demo/Bad" & LF & "kind library" & LF,
               "Demo/Bad is no package name: a package is named owner/name,"
               & " each a lower-case letter");
      Refused ("package core/bad" & LF & "kind library" & LF,
               "core is a root of refine's library");
      Refused ("package landin/bad" & LF & "kind library" & LF,
               "landin holds the toolchain modules");
      Refused ("package demo/bad/more" & LF & "kind library" & LF,
               "a package is named by two segments");
      Refused ("package demo/bad extra" & LF & "kind library" & LF,
               "extra is one word too many");
      Refused ("package" & LF & "kind library" & LF,
               "package takes the package's name: package OWNER/NAME; a word"
               & " is missing");
      Refused ("package demo/bad" & LF & "package demo/bad" & LF
               & "kind library" & LF, "package is given twice");
      Refused ("package demo/bad" & LF & "kind thing" & LF,
               "a package's kind is program or library");
      Refused ("package demo/bad" & LF,
               "names no kind: add kind program or kind library");
      Refused ("package demo/bad" & LF & "kind program" & LF,
               "a package of kind program names its programs");
      Refused ("package demo/bad" & LF & "kind library" & LF
               & "program bad ." & LF, "has no program lines");
      Refused (Head & "program Bad ." & LF,
               "program Bad is given twice, and two names that differ only"
               & " in case");
      Refused ("package demo/bad" & LF & "kind program" & LF
               & "program con.exe ." & LF, "no Windows device's name");
      Refused ("package demo/bad" & LF & "kind program" & LF
               & "program -bad ." & LF, "-bad is no program name");
      Refused ("package demo/bad" & LF & "kind program" & LF
               & "program bad ../main" & LF, "../main is no module of the"
               & " package");
      Refused (Head & "needs /opt/lib" & LF,
               "/opt/lib: a needs path is relative to the directory");
      Refused (Head & "needs C:/lib" & LF, "a needs path is relative");
      Refused (Head & "needs ..\lib" & LF, "is written with /, on every"
               & " host");
      Refused (Head & "needs github.com/owner/name" & LF,
               "needs takes a remote package and its version: needs"
               & " HOST/OWNER/NAME v1.2.3; a word is missing");
      Refused (Head & "needs owner" & LF,
               "a remote package is named with its version");
      Refused (Head & "needs example.com/owner/name 1.2.3" & LF,
               "1.2.3 is no version: a version is a release tag");
      Refused (Head & "needs example.com/owner/name v1.02.3" & LF,
               "no leading zero");
      Refused (Head & "needs example.com/owner/name v1.2.3+meta" & LF,
               "no build metadata");
      Refused (Head & "needs example.com/owner/name abc1234" & LF,
               "a commit is written whole");
      Refused (Head & "needs Example.com/owner/name v1.0.0" & LF,
               "is a lower-case DNS name");
      Refused (Head & "needs localhost/owner/name v1.0.0" & LF,
               "with a . in it");
      Refused (Head & "needs example.com/owner/Name v1.0.0" & LF,
               "its last two segments, owner/Name, are the package's name");
      Refused (Head & "needs example.com/core/name v1.0.0" & LF,
               "core is a root of refine's library");
      Refused (Head & "needs example.com/a/b/c v1.0.0" & LF,
               "three segments");
      Refused (Head & "needs example.com/o/n v1.0.0" & LF
               & "needs example.com/o/n v1.1.0" & LF,
               "needs example.com/o/n is given twice");
      Refused (Head & "needs example.com/demo/con v1.0.0" & LF,
               "a segment of it is a name Windows gives a device, as con is");
      Refused (Head & "needs aux.example/demo/words v1.0.0" & LF,
               "as aux.example is");
      Refused (Head & "instead example.com/o/n" & LF,
               "instead takes a remote package and what stands for it");
      Refused (Head & "instead example.com/o/n /abs" & LF,
               "a needs path is relative");
      Refused (Head & "instead example.com/o/n example.com/o/n v1.0.0" & LF,
               "names the package itself");
      Refused (Head & "instead example.com/o/n ../a" & LF
               & "instead example.com/o/n ../b" & LF,
               "instead example.com/o/n is given twice");
      Refused (Head & "instead example.com/o/n example.org/o/m v1" & LF,
               "v1 is no version");
      Refused (Head & "needs ../a//b" & LF, "no empty segment");
      Refused (Head & "needs ../a/" & LF, "no empty segment");
      Refused (Head & "needs ../a b" & LF, "b is one word too many");
      Refused (Head & "needs ../a" & LF & "needs ../a" & LF,
               "needs ../a is given twice");
      Refused (Head & "needs ../a:b" & LF, "segments hold letters, digits");
      Refused (Head & "option 9lives 1" & LF, "9lives is no option name");
      Refused (Head & "option size 1e9" & LF, "1e9 is no option value");
      Refused (Head & "option size 123456789012345678901" & LF,
               "is no option value");
      Refused (Head & "option size 1" & LF & "option size 2" & LF,
               "option size is given twice");
      Refused (Head & "option size" & LF, "option takes a name and a value");
      Refused (Head & "profile p" & LF & "target linux-x86-64" & LF,
               "profile p is not closed: end it with end p");
      Refused (Head & "end p" & LF, "end closes a profile, and none is open");
      Refused (Head & "profile p" & LF & "end q" & LF,
               "end q closes profile p, which is closed by end p");
      Refused (Head & "profile p" & LF & "profile q" & LF & "end q" & LF,
               "profile p is not closed: close it with end p before");
      Refused (Head & "target linux-x86-64" & LF,
               "target is a setting of a profile");
      Refused (Head & "profile p" & LF & "target vax" & LF & "end p" & LF,
               "unknown target: vax; refine targets lists the targets");
      Refused (Head & "profile p" & LF & "layout flash" & LF & "end p" & LF,
               "a firmware layout is boot or ram");
      Refused (Head & "profile p" & LF & "build-mode fast" & LF & "end p"
               & LF, "a build mode is debug or release");
      Refused (Head & "profile p" & LF & "debug some" & LF & "end p" & LF,
               "debug information is none, full or lines");
      Refused (Head & "profile p" & LF & "entry Start" & LF & "end p" & LF,
               "Start is no routine name");
      Refused (Head & "profile p" & LF & "level %" & LF & "end p" & LF,
               "% is no feature level");
      Refused (Head & "profile p" & LF & "target linux-x86-64" & LF
               & "target linux-arm64" & LF & "end p" & LF,
               "target is given twice in profile p");
      Refused (Head & "profile p" & LF & "runner a" & LF & "runner b" & LF
               & "end p" & LF, "runner is given twice in profile p");
      Refused (Head & "profile p" & LF & "kind library" & LF & "end p" & LF,
               "kind is not a word of a profile");
      Refused (Head & "profile default" & LF & "end default" & LF,
               "default is the profile of a build that names none");
      Refused (Head & "profile Big" & LF & "end Big" & LF,
               "Big is no profile name");
      Refused (Head & "profile p" & LF & "end p" & LF & "profile p" & LF
               & "end p" & LF, "profile p is given twice");
      Refused (Head & "requires ../a" & LF,
               "requires is not a word of a landin.package, whose statements"
               & " begin with package, kind");
      Refused (Head & "licence" & LF, "licence takes the licence's terms");
      Refused (Head & "licence MIT" & LF & "licence MIT" & LF,
               "licence is given twice");
      Refused (Head & "needs ../a" & Character'Val (1) & LF,
               "a control character is no part of a landin.package line");
      Refused (Head & "needs ../a" & ASCII.CR & "x" & LF,
               "a control character");
      Refused (Head & "needs ../caf" & Character'Val (16#C3#)
               & Character'Val (16#A9#) & LF,
               "a word of a landin.package is ASCII");
      Refused (Head & "--" & [1 .. 1100 => 'x'] & LF,
               "a line of a landin.package is at most 1024 bytes");
      Refused (Head & "licence " & [1 .. 300 => 'x'] & LF,
               "a word of a landin.package is at most 255 bytes");
      Refused (Head & "licence a b c d e f g h i j k l m n o p q" & LF,
               "a statement of a landin.package has at most 16 words");
      Refused (Head & [1 .. 70_000 => ' '],
               "a landin.package is at most 65536 bytes");
      --  Each count is bounded.
      declare
         Programs, Options, Needs, Profiles : US.Unbounded_String;
      begin
         for Index in 1 .. 65 loop
            declare
               Number : constant String :=
                 Ada.Strings.Fixed.Trim (Index'Image, Ada.Strings.Left);
            begin
               US.Append (Programs, "program p" & Number & " ." & LF);
               US.Append (Needs, "needs ../n" & Number & LF);
               US.Append (Profiles, "profile p" & Number & LF & "end p"
                          & Number & LF);
               US.Append (Options, "option a" & Number & " 1" & LF
                          & "option b" & Number & " 1" & LF);
            end;
         end loop;
         Refused (Head & US.To_String (Programs),
                  "a landin.package holds at most 64 programs");
         Refused (Head & US.To_String (Needs),
                  "a landin.package holds at most 64 needs lines");
         Refused (Head & US.To_String (Profiles),
                  "a landin.package holds at most 64 profiles");
         Refused (Head & US.To_String (Options),
                  "a landin.package holds at most 128 options");
      end;

      --  A profile's other settings do not count against its options,
      --  before them or after.
      declare
         Options : US.Unbounded_String;
      begin
         for Index in 1 .. 128 loop
            US.Append (Options, "option o"
              & Ada.Strings.Fixed.Trim (Index'Image, Ada.Strings.Left)
              & " 1" & LF);
         end loop;
         Refused (Head & "profile p" & LF & "target linux-x86-64" & LF
                  & US.To_String (Options) & "option o129 1" & LF
                  & "end p" & LF,
                  "a landin.package holds at most 128 options");
         Bounded_Options := Options;
      end;

      --  A position is the line's and the word's.
      Refused (Head & LF & "   option size x" & LF,
               "--> bad/landin.package:5:16");

      --  What the form admits.
      Taken (Head & "profile p" & LF & "target linux-x86-64" & LF
             & "build-mode release" & LF & US.To_String (Bounded_Options)
             & "end p" & LF,
             "128 options after other settings are taken");
      Taken (Head & "profile p" & LF & US.To_String (Bounded_Options)
             & "target linux-x86-64" & LF & "build-mode release" & LF
             & "end p" & LF,
             "128 options before other settings are taken");
      Taken (Head & "-- a comment" & LF & ASCII.HT & "licence  MIT OR"
             & " Apache-2.0  -- trailing" & LF,
             "comments, tabs and a licence are taken");
      Taken (Character'Val (16#EF#) & Character'Val (16#BB#)
             & Character'Val (16#BF#) & "package demo/bad" & ASCII.CR & LF
             & "kind program" & ASCII.CR & LF & "program bad ." & ASCII.CR
             & LF & "-- caf" & Character'Val (16#C3#) & Character'Val (16#A9#)
             & " in a comment" & LF,
             "a byte-order mark, CR LF line ends and UTF-8 in a comment are"
             & " taken");
      Taken (Head & "profile p" & LF & "runner qemu-system-arm -M virt" & LF
             & "layout ram" & LF & "entry start" & LF & "level armv8-a" & LF
             & "debug lines" & LF & "end p" & LF,
             "every profile setting is taken");

      --  The project's own refusals: no manifest, no profile, two
      --  operands, and a manifest that is a directory.
      declare
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_Directory ("none");
         Result := Landin.Commands.Execute
           (["build", "none"], Host, Tools, Meter, Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 2
              and then Contains (US.To_String (Result.Report),
                                 "error[L0002]: no landin.package in none: a"
                                 & " project's directory holds one"),
            "a directory with no manifest is misuse: "
            & US.To_String (Result.Report));
         Result := Landin.Commands.Execute
           (["build"], Host, Tools, Meter, Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 2
              and then Contains (US.To_String (Result.Report),
                                 "no landin.package in ."),
            "build with no operand reads the working directory: "
            & US.To_String (Result.Report));
         Host.Add_Directory ("odd");
         Host.Add_Directory ("odd/landin.package");
         Result := Landin.Commands.Execute
           (["build", "odd"], Host, Tools, Meter, Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 2,
            "a manifest that is a directory is none: "
            & US.To_String (Result.Report));
         Host.Add_File ("bad/landin.package", Head);
         Result := Landin.Commands.Execute
           (["build", "--profile=nope", "bad"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 2
              and then Contains (US.To_String (Result.Report),
                                 "no profile nope in bad/landin.package,"
                                 & " which declares none"),
            "an unknown profile is misuse: " & US.To_String (Result.Report));
         Result := Landin.Commands.Execute
           (["build", "bad", "none"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check_Equal
           (Item, Result.Status, 2, "build takes one directory");
         Result := Landin.Commands.Execute
           (["build", "--emit=asm", "bad"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 2
              and then Contains (US.To_String (Result.Report),
                                 "--emit is not an option of build"),
            "build writes where its manifest says: "
            & US.To_String (Result.Report));
         Host.Add_File ("bad/.landin", "a file in the way");
         Result := Landin.Commands.Execute
           (["build", "--link=libc", "bad"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (US.To_String (Result.Report),
                                 "cannot make the build directory"
                                 & " bad/.landin"),
            "a file where the build directory goes is refused: "
            & US.To_String (Result.Report));
      end;
   end Manifest_Refusals;

   --  D6372: needs lines that reach no package, and one name twice.
   procedure Package_Refusals (Item : in out Landin.Testing.Context);
   procedure Package_Refusals (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Head : constant String :=
        "package demo/top" & LF & "kind program" & LF
        & "program top ." & LF;

      procedure Refused (Text : String; Says : String);
      procedure Refused (Text : String; Says : String) is
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_File ("top/landin.package", Text);
         Result := Landin.Commands.Execute
           (["build", "--link=libc", "top"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (US.To_String (Result.Report), Says)
              and then Tools.Run_Count = 0,
            "refused, saying " & Says & ": " & US.To_String (Result.Report));
      end Refused;
   begin
      Host.Add_Directory ("top");
      Host.Add_File ("top/main.ldn", Source);
      Host.Add_Directory ("empty");
      Host.Add_Directory ("one");
      Host.Add_File ("one/landin.package",
                     "package demo/same" & LF & "kind library" & LF);
      Host.Add_Directory ("two");
      Host.Add_File ("two/landin.package",
                     "package demo/same" & LF & "kind library" & LF);
      Host.Add_Directory ("mid");
      Host.Add_File ("mid/landin.package",
                     "package demo/mid" & LF & "kind library" & LF
                     & "needs ../two" & LF);
      Host.Add_Directory ("broken");
      Host.Add_File ("broken/landin.package",
                     "package demo/broken" & LF & "kind gadget" & LF);
      Host.Add_Directory ("topclone");
      Host.Add_File ("topclone/landin.package",
                     "package demo/top" & LF & "kind library" & LF);
      Refused (Head & "needs ../missing" & LF,
               "needs ../missing: no directory missing");
      Refused (Head & "needs ../missing" & LF, "--> top/landin.package:4:7");
      Refused (Head & "needs ../empty" & LF,
               "error[" & "L0703" & "]: needs ../empty: empty holds no"
               & " readable"
               & " landin.package");
      Refused (Head & "needs ." & LF,
               "needs . names demo/top's own directory; a package does not"
               & " need itself");
      Refused (Head & "needs ../one" & LF & "needs ../mid" & LF,
               "--> mid/landin.package:3:7");
      Refused (Head & "needs ../one" & LF & "needs ../mid" & LF,
               "needs ../two: two is package demo/same, and so is one, which"
               & " demo/top needs");
      Refused (Head & "needs ../topclone" & LF,
               "topclone is package demo/top, and so is top, the project's"
               & " own");
      Refused (Head & "needs ../broken" & LF,
               "a package's kind is program or library");
      Refused (Head & "needs ../broken" & LF,
               "--> broken/landin.package:2:6");

      --  A chain of 257 packages is one too many.
      for Index in 1 .. 257 loop
         declare
            Number : constant String :=
              Ada.Strings.Fixed.Trim (Index'Image, Ada.Strings.Left);
            Next : constant String :=
              Ada.Strings.Fixed.Trim (Integer'Image (Index + 1),
                                      Ada.Strings.Left);
         begin
            Host.Add_Directory ("c" & Number);
            Host.Add_File ("c" & Number & "/landin.package",
                           "package chain/c" & Number & LF
                           & "kind library" & LF
                           & (if Index < 257 then "needs ../c" & Next & LF
                              else ""));
         end;
      end loop;
      Refused (Head & "needs ../c1" & LF,
               "a project holds at most 256 packages");
   end Package_Refusals;

   --  D6370: a root written OWNER/NAME=DIR is that package's directory,
   --  and serves its imports alone.
   procedure Mapped_Roots (Item : in out Landin.Testing.Context);
   procedure Mapped_Roots (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;

      procedure Check_With (Arguments : Landin.Platform.Path_List;
                            Status : Natural; Says : String; What : String);
      procedure Check_With (Arguments : Landin.Platform.Path_List;
                            Status : Natural; Says : String; What : String)
      is
      begin
         Result := Landin.Commands.Execute
           (Arguments, Host, Tools, Meter, Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = Status
              and then (Says = ""
                or else Contains (US.To_String (Result.Report), Says)),
            What & ": " & US.To_String (Result.Report));
      end Check_With;
   begin
      Host.Add_Directory ("src");
      Host.Add_Directory ("src/app");
      Host.Add_Directory ("libs");
      Host.Add_Directory ("libs/text");
      Host.Add_Directory ("libs/text/inner");
      Host.Add_Directory ("other");
      Host.Add_Directory ("other/text");
      Host.Add_Directory ("odd=name");
      Host.Add_Directory ("odd=name/demo");
      Host.Add_Directory ("odd=name/demo/text");
      Host.Add_File
        ("libs/text/text.ldn",
         "public size: () -> (result: i32) =" & LF
         & "    result = 3" & LF & "end size" & LF);
      Host.Add_File
        ("libs/text/inner/inner.ldn",
         "public deeper: () -> (result: i32) =" & LF
         & "    result = 4" & LF & "end deeper" & LF);
      Host.Add_File ("other/text/text.ldn", Source);
      Host.Add_File ("odd=name/demo/text/text.ldn",
         "public size: () -> (result: i32) =" & LF
         & "    result = 5" & LF & "end size" & LF);
      Host.Add_File
        ("src/app/main.ldn",
         "import demo/libs/text" & LF
         & "import demo/libs/text/inner" & LF
         & "public main: () -> (code: i32) =" & LF
         & "    code = text.size() + inner.deeper()" & LF
         & "end main" & LF);
      Check_With (["check", "--link=libc", "--root=demo/libs=libs",
                   "--root=src", "src/app"], 0, "",
                  "a mapped root's directory is the package's, so"
                  & " demo/libs/text is libs/text, not libs/libs/text");
      Host.Add_File
        ("src/app/main.ldn",
         "import demo/text" & LF
         & "import demo/text/inner" & LF
         & "public main: () -> (code: i32) =" & LF
         & "    code = text.size() + inner.deeper()" & LF
         & "end main" & LF);
      Check_With (["check", "--link=libc", "--root=demo/text=libs/text",
                   "--root=src", "src/app"], 0, "",
                  "a mapped root serves its package and the modules below");
      Check_With (["check", "--link=libc", "--root=demo/text=libs/text/",
                   "--root=src", "src/app"], 0, "",
                  "a mapped root's directory may end in /");
      Check_With (["check", "--link=libc", "--root=demo/text=libs/text",
                   "--root=demo/text=other/text", "--root=src", "src/app"],
                  0, "", "the first root of a package serves it");
      Check_With (["check", "--link=libc", "--root=demo/text=other/text",
                   "--root=demo/text=libs/text", "--root=src", "src/app"],
                  1, "module not found: demo/text/inner",
                  "a later root of the same package is not merged in");
      Check_With (["check", "--link=libc", "--root=demo/txt=libs/text",
                   "--root=src", "src/app"], 1,
                  "did you mean `txt`?",
                  "a misspelt package segment is offered the mapped one");
      Check_With (["check", "--link=libc", "--root=demo/text=nowhere",
                   "--root=src", "src/app"], 1,
                  "module not found: demo/text",
                  "a mapped root that is no directory holds nothing");
      Check_With (["check", "--link=libc", "--root=./odd=name", "src/app"],
                  1, "module not found: demo/text/inner",
                  "a root written with ./ is a plain directory, = and all");
      Check_With (["check", "--root=core/text=libs/text", "src/app"], 2,
                  "--root=core/text=libs/text: core/text is no package name:"
                  & " core is a root of refine's library",
                  "a library root cannot be mapped");
      Check_With (["check", "--root=demo/text/inner=libs/text", "src/app"],
                  2, "a package is named by two segments",
                  "a mapped root names a two-segment package");
      Check_With (["check", "--root=demo/text=", "src/app"], 2,
                  "--root=demo/text= names no directory for demo/text",
                  "a mapped root names its directory");
      Host.Add_File
        ("src/app/main.ldn",
         "import demo/absent/thing" & LF & Source & LF);
      Check_With (["check", "--link=libc", "--root=demo/text=libs/text",
                   "src/app"], 1,
                  "each root given as owner/name=DIR serves only its own"
                  & " package's imports (D6370); no root serves this one",
                  "an import no root serves says so");
      --  Under a mapped root a nested manifest is another package even
      --  without a project.
      Host.Add_File ("libs/text/inner/landin.package",
                     "package demo/inner" & LF & "kind library" & LF);
      Host.Add_File
        ("src/app/main.ldn",
         "import demo/text/inner" & LF & Source & LF);
      Check_With (["check", "--link=libc", "--root=demo/text=libs/text",
                   "src/app"], 1, "error[L0705]",
                  "an import into a nested package is L0705 under a mapped"
                  & " root");
   end Mapped_Roots;

   --  D6374: refine test in a project's directory reads its manifests.
   procedure Test_Reads_A_Project (Item : in out Landin.Testing.Context);
   procedure Test_Reads_A_Project (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;
   begin
      Add_Test_Library (Host);
      Host.Add_Directory (".");
      Host.Add_Directory ("lib");
      Host.Add_Directory ("lib/shapes");
      Host.Add_Directory ("lib/plain");
      Host.Add_Directory ("dep");
      Host.Add_Directory ("dep/size");
      Host.Add_Directory ("far");
      Host.Add_Directory ("far/away");
      Host.Add_File
        ("landin.package",
         "package demo/lib" & LF & "kind library" & LF & "needs ./dep" & LF
         & "profile arm" & LF & "target cortex-m0" & LF
         & "runner qemu-system-arm -M lm3s6965evb -kernel" & LF
         & "end arm" & LF);
      Host.Add_File ("dep/landin.package",
                     "package demo/dep" & LF & "kind library" & LF
                     & "needs ../far" & LF);
      Host.Add_File ("far/landin.package",
                     "package demo/far" & LF & "kind library" & LF);
      Host.Add_File ("far/away/away.ldn",
                     "public one: () -> (result: u32) =" & LF
                     & "    result = 1" & LF & "end one" & LF);
      Host.Add_File ("dep/size/size.ldn",
                     "public two: () -> (result: u32) =" & LF
                     & "    result = 2" & LF & "end two" & LF);
      Host.Add_File ("lib/plain/plain.ldn", Source);
      Host.Add_File
        ("lib/shapes/shapes.ldn",
         "import demo/dep/size" & LF
         & "area: () -> (result: u32) =" & LF
         & "    result = size.two()" & LF & "end area" & LF);
      Host.Add_File
        ("lib/shapes/shapes_test.ldn",
         "import core/test" & LF
         & "test_area: (inout each: test.case) -> none =" & LF
         & "    _ = area()" & LF
         & "    test.returned(each)" & LF
         & "end test_area" & LF);
      Result := Landin.Commands.Execute
        (["test", "--list"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then US.To_String (Result.Output)
             = "demo/lib/lib/shapes: test_area" & LF,
         "with no operand every module with a test file is tested, by"
         & " its import path: " & US.To_String (Result.Output)
         & US.To_String (Result.Report));
      Result := Landin.Commands.Execute
        (["test", "--list", "lib/shapes"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, US.To_String (Result.Output)
             = "demo/lib/lib/shapes: test_area" & LF,
         "a module named by its directory has its package's path");
      Tools.Add_Result (0, "");
      Tools.Add_Result
        (0, "@landin-test run 0" & LF & "@landin-test done 0" & LF
            & "@landin-test end" & LF);
      Result := Landin.Commands.Execute
        (["test", "--link=libc"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then US.To_String (Result.Output)
             = "demo/lib/lib/shapes: test_area: ok" & LF
               & "demo/lib/lib/shapes: 1 passed" & LF,
         "the project's tests run: " & US.To_String (Result.Output)
         & US.To_String (Result.Report));

      --  A test file is held to its package's needs too.
      Host.Add_File
        ("lib/shapes/far_test.ldn",
         "import core/test" & LF & "import demo/far/away" & LF
         & "test_far: (inout each: test.case) -> none =" & LF
         & "    _ = away.one()" & LF
         & "    test.returned(each)" & LF
         & "end test_far" & LF);
      Result := Landin.Commands.Execute
        (["test", "--link=libc"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "error[L0704]: `demo/far/away` is a module of"
                              & " the package demo/far, which demo/lib does"
                              & " not need"),
         "a test file's phantom import is L0704: "
         & US.To_String (Result.Report));
      Host.Add_File ("lib/shapes/far_test.ldn", "");

      --  The profile's target and runner.
      Result := Landin.Commands.Execute
        (["test", "--list", "--profile=nope"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 2
           and then Contains (US.To_String (Result.Report),
                              "no profile nope in landin.package, which"
                              & " declares arm"),
         "an unknown profile is misuse: " & US.To_String (Result.Report));

      --  A broken manifest stops the tests.
      Host.Add_File ("dep/landin.package", "package demo/dep" & LF);
      Result := Landin.Commands.Execute
        (["test", "--list"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "dep/landin.package")
           and then Contains (US.To_String (Result.Report), "[L0702]"),
         "a manifest the project reaches is held to the form: "
         & US.To_String (Result.Report));
      declare
         Id : constant Natural :=
           (if Landin.Diagnostics.Count (Result.Found) = 0 then 0
            else Natural (Landin.Diagnostics.Source_Of
                    (Landin.Diagnostics.Primary
                       (Landin.Diagnostics.Get (Result.Found, 1)))));
      begin
         Landin.Testing.Check
           (Item, Id in 1 .. Natural (Result.Named.Length)
              and then Result.Named (Id) = "dep/landin.package",
            "L0702's source names its manifest for a structured report");
         Landin.Testing.Check
           (Item, not Result.Positions.Is_Empty
              and then Landin.Source."="
                (Result.Positions.First_Element, (Line => 2, Column => 1)),
            "the missing kind points to the end of the manifest");
      end;

      --  Outside a project, --profile has nothing to name.
      declare
         Bare : Landin.Testing.Fakes.Fake_Filesystem;
      begin
         Result := Landin.Commands.Execute
           (["test", "--profile=arm", "x"], Bare, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 2
              and then Contains (US.To_String (Result.Report),
                                 "--profile=arm names a profile of a"
                                 & " landin.package, and the working"
                                 & " directory holds none"),
            "--profile outside a project is misuse: "
            & US.To_String (Result.Report));
      end;
   end Test_Reads_A_Project;

   --  What a review of refine build found, each pinned: a build never replaces
   --  a file the project reads, a program starts in its own package, a
   --  walk that meets its bounds refuses, only a program that was built is
   --  said to be, -v and -vv trace, repeatable options repeat, and a
   --  profile's settings do not count against its options.
   procedure Build_Regressions (Item : in out Landin.Testing.Context);
   procedure Build_Regressions (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;

      function Build (Arguments : Landin.Platform.Path_List)
        return Landin.Driver.Outcome;
      function Build (Arguments : Landin.Platform.Path_List)
        return Landin.Driver.Outcome is
      begin
         return Landin.Commands.Execute
           (Arguments, Host, Tools, Meter, Built_For => Linux_Host);
      end Build;
   begin
      Tools.Set_Result (0, "");
      Host.Add_Directory ("top");
      Host.Add_File ("top/main.ldn", Source);

      --  Only a program that was built is said to be.
      Host.Add_File
        ("top/landin.package",
         "package demo/top" & LF & "kind program" & LF
         & "program x nowhere" & LF & "program ok ." & LF
         & "program y absent" & LF);
      Result := Build (["build", "--link=libc", "top"]);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then US.To_String (Result.Output)
             = "built ok: top/.landin/build/default/ok" & LF,
         "a program that failed is not said to be built: "
         & US.To_String (Result.Output) & US.To_String (Result.Report));

      --  -v names the request; -vv traces each tool run as compile's do.
      Host.Add_File
        ("top/landin.package",
         "package demo/top" & LF & "kind program" & LF
         & "program ok ." & LF);
      Result := Build (["build", "--link=libc", "-vv", "top"]);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then Contains (US.To_String (Result.Trace),
                              "refine build: host=")
           and then Contains (US.To_String (Result.Trace), "run ["),
         "-vv traces the build and each tool it runs: "
         & US.To_String (Result.Trace));
      Result := Build (["build", "--link=libc", "-v", "top"]);
      Landin.Testing.Check
        (Item, Contains (US.To_String (Result.Trace),
                         "refine build: host=")
           and then not Contains (US.To_String (Result.Trace), "run ["),
         "-v says what was asked: " & US.To_String (Result.Trace));

      --  A repeatable option reaches the compiler each time it is given,
      --  so a library directory that is not there is refused as compile
      --  refuses it.
      declare
         Compiled : constant Landin.Driver.Outcome := Build
           (["compile", "--link=libc", "-L", "missing", "-L", ".",
             "top/main.ldn", "-o", "top/out"]);
      begin
         Result := Build
           (["build", "--link=libc", "-L", "missing", "-L", ".", "top"]);
         Landin.Testing.Check
           (Item, Compiled.Status /= 0
              and then Result.Status = Compiled.Status,
            "build passes each -L on, as compile takes them: "
            & US.To_String (Compiled.Report) & " / "
            & US.To_String (Result.Report));
      end;

      --  D6370: a program's entry in a nested package is refused.
      Host.Add_Directory ("top/child");
      Host.Add_File ("top/child/main.ldn", Source);
      Host.Add_File ("top/child/landin.package",
                     "package demo/child" & LF & "kind library" & LF);
      Host.Add_File
        ("top/landin.package",
         "package demo/top" & LF & "kind program" & LF
         & "program x child" & LF);
      Result := Build (["build", "--link=libc", "top"]);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "error[" & "L0705" & "]: program x starts in"
                              & " child, which is in top/child, a package"
                              & " of its own")
           and then Contains (US.To_String (Result.Report),
                              "--> top/landin.package:3:11")
           and then US.Length (Result.Output) = 0,
         "a program in a nested package is L0705 at its line: "
         & US.To_String (Result.Report));

      --  D6373: no program replaces a file the project reads, here a
      --  needed package's manifest reached through a link into the
      --  build's own directory.
      Host.Add_Directory ("top/.landin");
      Host.Add_Directory ("top/.landin/build");
      Host.Add_Directory ("top/.landin/build/default");
      Host.Add_File ("top/.landin/build/default/landin.package",
                     "package demo/dep" & LF & "kind library" & LF);
      Host.Add_Symbolic_Link ("dep", "top/.landin/build/default");
      Host.Add_File
        ("top/landin.package",
         "package demo/top" & LF & "kind program" & LF
         & "program landin.package ." & LF & "needs ../dep" & LF);
      Result := Build (["build", "--link=libc", "top"]);
      declare
         Kept : US.Unbounded_String;
         Read : Landin.Platform.Read_Status;
      begin
         Host.Read_File ("top/.landin/build/default/landin.package", Kept,
                         Read);
         Landin.Testing.Check
           (Item, Result.Status /= 0
              and then US.To_String (Kept)
                = "package demo/dep" & LF & "kind library" & LF
              and then US.Length (Result.Output) = 0,
            "a needed manifest is never replaced by a program: "
            & US.To_String (Result.Report));
      end;
      --  And a needs path into a hidden directory, `.landin` among them,
      --  is no package's.
      Host.Add_File
        ("top/landin.package",
         "package demo/top" & LF & "kind program" & LF
         & "program ok ." & LF & "needs ./.landin/build/default" & LF);
      Result := Build (["build", "--link=libc", "top"]);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "a needs path names no hidden directory, as"
                              & " .landin is"),
         "a needs path into .landin is refused: "
         & US.To_String (Result.Report));

      --  A library's walk that meets its bounds refuses rather than
      --  check a part of the package.
      declare
         Deep : US.Unbounded_String := US.To_Unbounded_String ("lib");
      begin
         Host.Add_Directory ("lib");
         Host.Add_File ("lib/landin.package",
                        "package demo/lib" & LF & "kind library" & LF);
         Host.Add_File ("lib/lib.ldn", Source);
         for Level in 1 .. 33 loop
            US.Append (Deep, "/d");
            Host.Add_Directory (US.To_String (Deep));
         end loop;
         Host.Add_File (US.To_String (Deep) & "/d.ldn", "broken (");
         Result := Build (["build", "--link=libc", "lib"]);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (US.To_String (Result.Report),
                                 "error[L0703]: the package in lib has a"
                                 & " module directory more than 32 levels"
                                 & " deep")
              and then US.Length (Result.Output) = 0,
            "a module deeper than the walk's bound is refused: "
            & US.To_String (Result.Report));
      end;

      --  And so does a walk that meets a directory it cannot list,
      --  which might hold a module that does not compile.
      Host.Add_Directory ("bare");
      Host.Add_File ("bare/landin.package",
                     "package demo/bare" & LF & "kind library" & LF);
      Host.Add_File ("bare/bare.ldn", Source);
      Host.Add_Unlistable_Directory ("bare/bad");
      Result := Build (["build", "--link=libc", "bare"]);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "error[L0703]: the package in bare has a"
                              & " directory it cannot list, bare/bad (its"
                              & " contents cannot be read)")
           and then US.Length (Result.Output) = 0,
         "an unlistable directory is refused, not skipped: "
         & US.To_String (Result.Report));
   end Build_Regressions;

   --  D6374: a test of a package's module is held to its needs however
   --  the module is spelt, and a module of the project is its own even
   --  when its path is a library's.
   procedure Test_Regressions (Item : in out Landin.Testing.Context);
   procedure Test_Regressions (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;
      Far_Test : constant String :=
        "import core/test" & LF & "import demo/far/away" & LF
        & "test_far: (inout each: test.case) -> none =" & LF
        & "    _ = away.one()" & LF
        & "    test.returned(each)" & LF
        & "end test_far" & LF;
      Shapes : constant String :=
        "area: () -> (result: u32) =" & LF
        & "    result = 2" & LF & "end area" & LF;
   begin
      Add_Test_Library (Host);
      Host.Add_Directory (".");
      Host.Add_File
        ("landin.package",
         "package demo/lib" & LF & "kind library" & LF & "needs ./dep"
         & LF);
      Host.Add_Directory ("dep");
      Host.Add_File ("dep/landin.package",
                     "package demo/dep" & LF & "kind library" & LF
                     & "needs ../far" & LF);
      Host.Add_Directory ("far");
      Host.Add_Directory ("far/away");
      Host.Add_File ("far/landin.package",
                     "package demo/far" & LF & "kind library" & LF);
      Host.Add_File ("far/away/away.ldn",
                     "public one: () -> (result: u32) =" & LF
                     & "    result = 1" & LF & "end one" & LF);
      Host.Add_Directory ("lib");
      Host.Add_Directory ("lib/shapes");
      Host.Add_File ("lib/shapes/shapes.ldn", Shapes);
      Host.Add_File ("lib/shapes/far_test.ldn", Far_Test);
      --  The same module at its absolute path, which names the working
      --  directory the host says "." is.
      Host.Add_Directory ("/virtual/compile");
      Host.Add_Alias ("/virtual/compile", ".");
      Host.Add_Directory ("/virtual/compile/lib");
      Host.Add_Directory ("/virtual/compile/lib/shapes");
      Host.Add_File ("/virtual/compile/lib/shapes/shapes.ldn", Shapes);
      Host.Add_File ("/virtual/compile/lib/shapes/far_test.ldn", Far_Test);
      --  And through a link outside the project straight to the
      --  module's directory, which never passes through the package's.
      Host.Add_Directory ("../alias");
      Host.Add_Alias ("../alias", "lib/shapes");
      Host.Add_File ("../alias/shapes.ldn", Shapes);
      Host.Add_File ("../alias/far_test.ldn", Far_Test);
      --  And under a plain root spelt through a link and `..`: on the
      --  host, dep/jump leads out of dep, so dep/jump/../alias is the
      --  module, while read lexically it would be dep/alias, a
      --  directory with tests of its own that pass.
      Host.Add_Directory ("dep/jump/..");
      Host.Add_Directory ("dep/jump/../alias");
      Host.Add_Alias ("dep/jump/../alias", "lib/shapes");
      Host.Add_File ("dep/jump/../alias/shapes.ldn", Shapes);
      Host.Add_File ("dep/jump/../alias/far_test.ldn", Far_Test);
      Host.Add_Directory ("dep/alias");
      Host.Add_File
        ("dep/alias/y_test.ldn",
         "import core/test" & LF
         & "test_unrelated: (inout each: test.case) -> none =" & LF
         & "    test.returned(each)" & LF
         & "end test_unrelated" & LF);
      for Operand of Landin.Platform.Path_List'
        ["lib/shapes", "lib/../lib/shapes", "/virtual/compile/lib/shapes",
         "../alias", "--root=. lib/shapes", "--root=.. alias",
         "--root=dep/jump/.. alias"]
      loop
         Result := Landin.Commands.Execute
           ((if Operand = "--root=. lib/shapes"
             then ["test", "--link=libc", "--root=.", "lib/shapes"]
             elsif Operand = "--root=.. alias"
             then ["test", "--link=libc", "--root=..", "alias"]
             elsif Operand = "--root=dep/jump/.. alias"
             then ["test", "--link=libc", "--root=dep/jump/..", "alias"]
             else ["test", "--link=libc", Operand]), Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (US.To_String (Result.Report),
                                 "error[L0704]: `demo/far/away` is a module"
                                 & " of the package demo/far, which"
                                 & " demo/lib does not need"),
            "test " & Operand & " is held to demo/lib's needs:"
            & Result.Status'Image & " " & US.To_String (Result.Output)
            & US.To_String (Result.Report));
      end loop;

      --  A module of the project at core/test is the project's, not the
      --  library's core/test.
      Host.Add_File
        ("lib/shapes/far_test.ldn",
         "import core/test" & LF
         & "test_area: (inout each: test.case) -> none =" & LF
         & "    _ = area()" & LF
         & "    test.returned(each)" & LF
         & "end test_area" & LF);
      Host.Add_Directory ("core");
      Host.Add_Directory ("core/test");
      Host.Add_File ("core/test/mine.ldn", Shapes);
      Host.Add_File
        ("core/test/mine_test.ldn",
         "import core/test" & LF
         & "test_mine: (inout each: test.case) -> none =" & LF
         & "    _ = area()" & LF
         & "    test.returned(each)" & LF
         & "end test_mine" & LF);
      Result := Landin.Commands.Execute
        (["test", "--list"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then US.To_String (Result.Output)
             = "demo/lib/core/test: test_mine" & LF
               & "demo/lib/lib/shapes: test_area" & LF,
         "a discovered core/test is the project's module: "
         & US.To_String (Result.Output) & US.To_String (Result.Report));

      --  A walk of the packages that cannot finish decides no owner, so
      --  a module reached through a link is refused rather than tested
      --  outside its package's needs.
      Host.Add_Unlistable_Directory ("bad");
      Result := Landin.Commands.Execute
        (["test", "--link=libc", "../alias"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (US.To_String (Result.Report),
                              "error[L0703]: the package in . has a"
                              & " directory it cannot list, bad")
           and then US.Length (Result.Output) = 0,
         "an unfinished walk refuses a linked operand:"
         & Result.Status'Image & " " & US.To_String (Result.Output)
         & US.To_String (Result.Report));
   end Test_Regressions;

   --  D6389-D6397: remote packages, landin.lock, vendor/ and the cache.
   procedure Remote_Packages (Item : in out Landin.Testing.Context);
   procedure Remote_Packages (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      package PL renames Landin.Package_Locks;
      package PV renames Landin.Package_Versions;
      Commit : constant String := [1 .. 40 => 'a'];
      Other_Commit : constant String := [1 .. 40 => 'b'];
      Words : constant String := "app/vendor/example.com/demo/words";
      Words_Manifest : constant String :=
        "package demo/words" & LF & "kind library" & LF;
      Words_Source : constant String :=
        "public seven: () -> (result: i32) =" & LF
        & "    result = 7" & LF & "end seven" & LF;
      App_Head : constant String :=
        "package demo/app" & LF & "kind program" & LF
        & "program hello ." & LF;
      App_Main : constant String :=
        "import demo/words/text" & LF
        & "public main: () -> (code: i32) =" & LF
        & "    code = text.seven()" & LF & "end main" & LF;

      --  The SHA-256 the lock holds for the tree in Directory.
      function Sum_Of
        (Host : Landin.Testing.Fakes.Fake_Filesystem; Directory : String)
         return String;
      function Sum_Of
        (Host : Landin.Testing.Fakes.Fake_Filesystem; Directory : String)
         return String
      is
         Sum, Why : US.Unbounded_String;
      begin
         PL.Tree_Sum (Host, Directory, Sum, Why);
         Landin.Testing.Check
           (Item, US.Length (Why) = 0, "the tree in " & Directory
            & " is summed: " & US.To_String (Why));
         return US.To_String (Sum);
      end Sum_Of;

      --  The lock refine fetch writes for one entry.
      function Lock_Of (Location, Version, Locked, Sum : String)
        return String;
      function Lock_Of (Location, Version, Locked, Sum : String)
        return String
      is
         Entries : PL.Entry_Vectors.Vector;
      begin
         Entries.Append
           (PL.Lock_Entry'(Location => US.To_Unbounded_String (Location),
                           Version => US.To_Unbounded_String (Version),
                           Commit => US.To_Unbounded_String (Locked),
                           Sum => US.To_Unbounded_String (Sum),
                           Span => Landin.Source.Empty_Span));
         return PL.Render (Entries);
      end Lock_Of;

      --  An application that needs words v1.0.0, vendored with its lock.
      procedure Add_Vendored
        (Host : in out Landin.Testing.Fakes.Fake_Filesystem);
      procedure Add_Vendored
        (Host : in out Landin.Testing.Fakes.Fake_Filesystem)
      is
      begin
         Add_Test_Library (Host);
         Host.Add_Directory (".");
         Host.Add_Directory ("app");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v1.0.0" & LF);
         Host.Add_File ("app/main.ldn", App_Main);
         Host.Add_Directory ("app/vendor");
         Host.Add_Directory ("app/vendor/example.com");
         Host.Add_Directory ("app/vendor/example.com/demo");
         Host.Add_Directory (Words);
         Host.Add_Directory (Words & "/text");
         Host.Add_File (Words & "/landin.package", Words_Manifest);
         Host.Add_File (Words & "/text/text.ldn", Words_Source);
         Host.Add_File ("app/landin.lock",
                        Lock_Of ("example.com/demo/words", "v1.0.0", Commit,
                                 Sum_Of (Host, Words)));
         Host.Add_File ("app/vendor/locked",
                        Landin.Package_Locks.Marker_Text
                          (Lock_Of ("example.com/demo/words", "v1.0.0",
                                    Commit, Sum_Of (Host, Words))));
      end Add_Vendored;

      function Run
        (Host : in out Landin.Testing.Fakes.Fake_Filesystem;
         Tools : in out Landin.Testing.Fakes.Fake_Tool_Runner;
         Arguments : Landin.Platform.Path_List;
         Built_For : String := Linux_Host) return Landin.Driver.Outcome;
      function Run
        (Host : in out Landin.Testing.Fakes.Fake_Filesystem;
         Tools : in out Landin.Testing.Fakes.Fake_Tool_Runner;
         Arguments : Landin.Platform.Path_List;
         Built_For : String := Linux_Host) return Landin.Driver.Outcome
      is
         Meter : Landin.Platform.Unmetered;
      begin
         return Landin.Commands.Execute
           (Arguments, Host, Tools, Meter, Built_For => Built_For);
      end Run;

      procedure Expect
        (Result : Landin.Driver.Outcome; Status : Natural; Says : String;
         What : String);
      procedure Expect
        (Result : Landin.Driver.Outcome; Status : Natural; Says : String;
         What : String) is
      begin
         Landin.Testing.Check
           (Item, Result.Status = Status
              and then (Says = ""
                        or else Contains (US.To_String (Result.Report)
                                          & US.To_String (Result.Output),
                                          Says)),
            What & ": " & US.To_String (Result.Output)
            & US.To_String (Result.Report));
      end Expect;
   begin
      --  Versions, by Semantic Versioning's precedence (D6390).
      Landin.Testing.Check
        (Item, PV.Less ("v1.0.0-rc.1", "v1.0.0")
           and then PV.Less ("v1.0.0-alpha", "v1.0.0-alpha.1")
           and then PV.Less ("v1.0.0-alpha.1", "v1.0.0-alpha.beta")
           and then PV.Less ("v1.0.0-beta.2", "v1.0.0-beta.11")
           and then PV.Less ("v1.9.0", "v1.10.0")
           and then not PV.Less ("v1.10.0", "v1.9.0")
           and then not PV.Less ("v1.2.3", "v1.2.3")
           and then PV.Compatible ("v1.2.3", "v1.9.0")
           and then not PV.Compatible ("v1.2.3", "v2.0.0")
           and then not PV.Compatible ("v1.2.3", Commit)
           and then PV.Compatible (Commit, Commit)
           and then not PV.Compatible (Commit, Other_Commit)
           and then PV.Satisfies ("v1.3.0", "v1.2.0")
           and then not PV.Satisfies ("v1.2.0", "v1.3.0")
           and then PV.Higher ("v0.9.0", "v0.10.0") = "v0.10.0",
         "tags compare by precedence, and a major or a commit is its own");
      Landin.Testing.Check
        (Item, PV.Is_Location ("example.com/demo/words")
           and then PV.Identity ("example.com/demo/words") = "demo/words"
           and then PV.Host_Of ("git.example.co.uk/a/b") = "git.example.co.uk"
           and then not PV.Is_Location ("example.com/demo")
           and then not PV.Is_Location ("-x.com/demo/words")
           and then not PV.Is_Location ("example.com:22/demo/words")
           and then not PV.Is_Location ("example.com/demo/my-words")
           and then not PV.Is_Version ("v1.2")
           and then not PV.Is_Version ("v1.2.3+build")
           and then not PV.Is_Version ("v01.2.3")
           and then not PV.Is_Version ("v1.2.3-01")
           and then PV.Is_Version ("v1.2.3-rc.01a")
           and then not PV.Is_Version ("AAAA" & Commit (5 .. 40)),
         "locations and versions are read as D6389 and D6390 say");
      --  What a fetched tree may hold (D6392).
      Landin.Testing.Check
        (Item, PL.Path_Problem ("src/a.ldn") = ""
           and then PL.Path_Problem ("a/CON.txt") /= ""
           and then PL.Path_Problem ("a/lpt1") /= ""
           and then PL.Path_Problem ("a\b") /= ""
           and then PL.Path_Problem ("a/b:c") /= ""
           and then PL.Path_Problem ("trail.") /= ""
           and then PL.Path_Problem (".GIT/config") /= ""
           and then PL.Path_Problem ("a/../b") /= ""
           and then PL.Path_Problem ("a//b") /= "",
         "a fetched path holds names every host's files can hold");

      --  The cache's place on each host (D6393).
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
      begin
         Landin.Testing.Check
           (Item, PL.Cache_Directory (Host, Linux_Host) = "",
            "with no HOME and no variable there is no cache");
         Host.Set_Variable ("HOME", "/home/u");
         Host.Set_Variable ("LOCALAPPDATA", "C:/Users/u/AppData/Local");
         Landin.Testing.Check
           (Item, PL.Cache_Directory (Host, Linux_Host)
                    = "/home/u/.cache/landin"
              and then PL.Cache_Directory (Host, "aarch64-apple-darwin23")
                    = "/home/u/Library/Caches/landin"
              and then PL.Cache_Directory (Host, "x86_64-w64-mingw32")
                    = "C:/Users/u/AppData/Local/landin/cache",
            "each host's own place for caches");
         Host.Set_Variable ("XDG_CACHE_HOME", "relative");
         Landin.Testing.Check
           (Item, PL.Cache_Directory (Host, Linux_Host)
                    = "/home/u/.cache/landin",
            "a relative XDG_CACHE_HOME is no XDG directory");
         Host.Set_Variable ("XDG_CACHE_HOME", "/xdg");
         Landin.Testing.Check
           (Item, PL.Cache_Directory (Host, Linux_Host) = "/xdg/landin",
            "XDG_CACHE_HOME on Linux");
         Host.Set_Variable ("LANDIN_CACHE", "/elsewhere");
         Landin.Testing.Check
           (Item, PL.Cache_Directory (Host, "x86_64-w64-mingw32")
                    = "/elsewhere",
            "LANDIN_CACHE over every host's own");
      end;

      --  A vendored project builds offline, and checks whole.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
         Removed : Landin.Platform.Remove_Status;
         Fine_Lock : US.Unbounded_String;
         Read : Landin.Platform.Read_Status;
      begin
         Add_Vendored (Host);
         Host.Read_File ("app/landin.lock", Fine_Lock, Read);
         Tools.Set_Result (0, "");
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 0, "built hello: app/.landin/build/default/hello",
                 "a vendored package builds from vendor/");
         Result := Run (Host, Tools, ["fetch", "--check", "--vendor", "app"]);
         Expect (Result, 0, "", "--check passes a vendored project");
         declare
            Before : constant Natural := Tools.Run_Count;
         begin
            Result := Run (Host, Tools, ["fetch", "app"]);
            Expect (Result, 0, "locked example.com/demo/words v1.0.0" & LF
                    & "vendored 1 package into app/vendor" & LF,
                    "a vendored project fetches without the network");
            Landin.Testing.Check
              (Item, Tools.Run_Count = Before,
               "a fetch the lock and vendor/ serve runs no Git");
         end;

         --  Tampering is caught each time the project is read.
         Host.Add_File (Words & "/text/text.ldn",
                        Words_Source & "-- changed" & LF);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "error[" & "L0707" & "]: needs"
                 & " example.com/demo/words v1.0.0: the tree in " & Words
                 & " is not the one"
                 & " landin.lock holds", "a changed tree is refused");
         Expect (Result, 1, "--> app/landin.package:4:7",
                 "at its needs line");
         Result := Run (Host, Tools, ["fetch", "--check", "app"]);
         Expect (Result, 1, "error[L0707]", "--check refuses it too");
         Host.Add_File (Words & "/text/text.ldn", Words_Source);
         Host.Add_File (Words & "/text/extra.ldn", Words_Source);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "is not the one landin.lock holds",
                 "a file added to a tree is refused");
         Host.Remove_File (Words & "/text/extra.ldn", Removed);

         --  An out-of-date or absent lock.
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v1.2.0"
                        & LF);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "app/landin.lock holds example.com/demo/words"
                 & " at v1.0.0, which is lower than v1.2.0; refine fetch"
                 & " --vendor chooses again", "a lower lock is refused");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v2.0.0"
                        & LF);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "which cannot stand for v2.0.0",
                 "another major is refused");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/other v1.0.0"
                        & LF);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "app/landin.lock holds no example.com/demo/other",
                 "a location the lock lacks is refused");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v1.0.0"
                        & LF);
         Host.Remove_File ("app/landin.lock", Removed);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "the project has no landin.lock",
                 "a project with a remote need and no lock is refused");

         --  The lock's form (D6391).
         declare
            procedure Lock_Refused (Text, Says : String);
            procedure Lock_Refused (Text, Says : String) is
            begin
               Host.Add_File ("app/landin.lock", Text);
               Expect (Run (Host, Tools, ["build", "--link=libc", "app"]), 1,
                       Says, "a lock out of form is refused");
            end Lock_Refused;
            Line : constant String := "fetched example.com/demo/words v1.0.0 "
              & Commit & " sha256:" & [1 .. 64 => 'c'];
         begin
            Lock_Refused ("", "error[" & "L0706"
                          & "]: the landin.lock is empty");
            Lock_Refused ("lock 2" & LF, "this refine reads the lock of form"
                          & " 1");
            Lock_Refused ("fetched x" & LF, "begins with its form's version");
            Lock_Refused ("lock 1" & LF & "fetched example.com/demo/words"
                          & LF, "fetched takes a remote package, its"
                          & " version");
            Lock_Refused ("lock 1" & LF & "fetched example.com/demo/words"
                          & " v1.0.0 " & Commit & " md5:00" & LF,
                          "md5:00 is no tree sum");
            Lock_Refused ("lock 1" & LF & "fetched example.com/demo/words"
                          & " v1.0.0 abc sha256:" & [1 .. 64 => 'c'] & LF,
                          "abc is no commit");
            Lock_Refused ("lock 1" & LF & Line & LF & Line & LF,
                          "is locked twice");
            Lock_Refused ("lock 1" & LF & Line & LF & Line & LF,
                          "--> app/landin.lock:3:9");
            Lock_Refused ("lock 1" & LF & "fetched example.com/demo/words "
                          & Other_Commit & " " & Commit & " sha256:"
                          & [1 .. 64 => 'c'] & LF,
                          "a package needed at a commit is locked at that"
                          & " commit");
            Lock_Refused ("lock 1" & LF & "fetched example.com/demo/words"
                          & " v1.0.0 " & Commit & " sha256:"
                          & [1 .. 64 => 'c'] & " " & Character'Val (7) & LF,
                          "no control character");
         end;

         --  --check holds the lock to what a fetch writes.
         Host.Add_File ("app/landin.lock",
                        US.To_String (Fine_Lock) & "-- mine" & LF);
         Result := Run (Host, Tools, ["fetch", "--check", "app"]);
         Expect (Result, 1, "error[L0706]: landin.lock holds what refine"
                 & " fetch writes, but not in its order and form",
                 "--check refuses a lock in another form");
         Host.Add_File ("app/landin.lock",
                        US.To_String (Fine_Lock)
                        & "fetched example.com/demo/stale v1.0.0 " & Commit
                        & " sha256:" & [1 .. 64 => 'c'] & LF);
         Result := Run (Host, Tools, ["fetch", "--check", "app"]);
         Expect (Result, 1, "landin.lock holds example.com/demo/stale, which"
                 & " no package of the project needs",
                 "--check refuses a stale lock line");
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 0, "built hello",
                 "a build passes over a lock line no package needs");
         Host.Add_File ("app/landin.lock", US.To_String (Fine_Lock));
         Host.Add_Directory ("app/vendor/example.com/demo/stale");
         Host.Add_File ("app/vendor/example.com/demo/stale/x.ldn", "");
         Result := Run (Host, Tools, ["fetch", "--check", "app"]);
         Expect (Result, 1, "app/vendor/example.com/demo/stale is no package"
                 & " landin.lock holds", "--check refuses a stale vendor/");
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 0, "vendored 1 package", "fetch rewrites vendor/");
         Landin.Testing.Check
           (Item, not Host.Exists ("app/vendor/example.com/demo/stale"),
            "and takes out what no lock line holds");
         Result := Run (Host, Tools, ["fetch", "--check", "--update", "app"]);
         Expect (Result, 2, "--check writes nothing and --update chooses"
                 & " afresh", "--check and --update are one too many");

         --  A link in vendor/ is refused, never followed.
         Host.Add_File ("/outside.ldn", Words_Source);
         Host.Add_Symbolic_Link (Words & "/text/evil.ldn", "/outside.ldn");
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "text/evil.ldn is a link; a fetched package"
                 & " holds files and directories alone",
                 "a link in a vendored tree is refused");
         Host.Remove_File (Words & "/text/evil.ldn", Removed);

         --  A link that leads nowhere and an entry of another kind are
         --  listed and refused, not passed over (D6392).
         Host.Add_Symbolic_Link (Words & "/text/gone.ldn", "/nowhere.ldn");
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "text/gone.ldn is a link",
                 "a link that leads nowhere is refused");
         Host.Remove_File (Words & "/text/gone.ldn", Removed);
         Host.Add_Special (Words & "/text/pipe");
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "text/pipe is neither a file nor a directory",
                 "a FIFO in a vendored tree is refused");
         Result := Run (Host, Tools, ["fetch", "--check", "app"]);
         Expect (Result, 1, "text/pipe is neither a file nor a directory",
                 "and --check refuses it");
         Host.Remove_File (Words & "/text/pipe", Removed);
         Host.Add_Unlistable_Directory ("app/vendor/example.com/other");
         Result := Run (Host, Tools, ["fetch", "--check", "app"]);
         Expect (Result, 1, "app/vendor/example.com/other is no package"
                 & " landin.lock holds", "--check names what it cannot list");
         Host.Remove_Tree ("app/vendor/example.com/other", Removed);

         --  vendor/ is staged and renamed into place: a vendor/ that
         --  cannot be moved aside is left as it was (D6397).
         Host.Add_Directory ("app/vendor/example.com/demo/stale");
         Host.Refuse_Rename ("app/vendor");
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 2, "cannot move app/vendor aside",
                 "a vendor/ that cannot be moved is refused");
         Landin.Testing.Check
           (Item, Host.Exists ("app/vendor/example.com/demo/stale")
              and then Host.Exists (Words & "/text/text.ldn"),
            "and nothing in it changed");

         --  A tree that cannot be listed is not taken as verified.
         Host.Remove_Tree (Words, Removed);
         Host.Add_Unlistable_Directory (Words);
         Result := Run (Host, Tools, ["fetch", "--check", "app"]);
         Expect (Result, 1, "cannot be verified: it cannot be listed",
                 "an unlistable vendored tree is refused");
      end;

      --  landin.lock is renamed after vendor/, and a lock that cannot be
      --  renamed puts vendor/ back (D6391, D6397).
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
         Lock_Text : US.Unbounded_String;
         Read : Landin.Platform.Read_Status;
      begin
         Add_Vendored (Host);
         Tools.Set_Result (0, "");
         Host.Add_File ("app/landin.lock",
                        Lock_Of ("example.com/demo/words", "v1.0.0", Commit,
                                 Sum_Of (Host, Words)) & "-- mine" & LF);
         Host.Add_Directory ("app/vendor/example.com/demo/stale");
         Host.Refuse_Rename ("app/.landin/landin.lock.new");
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 2, "cannot write app/landin.lock",
                 "a lock that cannot be renamed is refused");
         Expect (Result, 2, "it and vendor/ are as they were",
                 "and says nothing changed");
         Host.Read_File ("app/landin.lock", Lock_Text, Read);
         Landin.Testing.Check
           (Item, Host.Exists ("app/vendor/example.com/demo/stale")
              and then Host.Exists (Words & "/text/text.ldn")
              and then Ada.Strings.Fixed.Index
                (US.To_String (Lock_Text), "-- mine") > 0,
            "and vendor/ and landin.lock are as they were");
      end;

      --  Only a marker refine wrote lets a fetch replace vendor/, and no
      --  link leads a package of the project's own into vendor/ or
      --  .landin/ (D6397).
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
         Marker : US.Unbounded_String;
         Read : Landin.Platform.Read_Status;
      begin
         Add_Vendored (Host);
         Tools.Set_Result (0, "");
         Host.Read_File ("app/vendor/locked", Marker, Read);
         Host.Add_Directory ("app/vendor/lib");
         Host.Add_File ("app/vendor/lib/landin.package",
                        "package demo/lib" & LF & "kind library" & LF);
         Host.Add_File ("app/vendor/locked", "mine" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 2, "app/vendor/locked does not open with the line"
                 & " refine fetch --vendor writes",
                 "a marker refine did not write is refused");
         Landin.Testing.Check
           (Item, Host.Exists ("app/vendor/lib/landin.package"),
            "and vendor/ is left as it was");
         Host.Add_File ("app/vendor/locked", US.To_String (Marker));
         Host.Add_Symbolic_Link ("app/alias", "vendor/lib");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs ./alias" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "app/alias is in the project's vendor/ or"
                 & " .landin/", "a link into vendor/ is refused");
         Landin.Testing.Check
           (Item, Host.Exists ("app/vendor/lib/landin.package"),
            "and the package stays where it is");
         Host.Add_Directory ("app/.landin");
         Host.Add_Directory ("app/.landin/vendor.new");
         Host.Add_Directory ("app/.landin/vendor.new/lib");
         Host.Add_File ("app/.landin/vendor.new/lib/landin.package",
                        "package demo/lib" & LF & "kind library" & LF);
         Host.Add_Symbolic_Link ("app/staged", ".landin/vendor.new/lib");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs ./staged" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "app/staged is in the project's vendor/ or"
                 & " .landin/", "a link into .landin/ is refused");
         Landin.Testing.Check
           (Item, Host.Exists ("app/.landin/vendor.new/lib/landin.package"),
            "and the staged package stays where it is");
         --  Nor a link in vendor/ that a path passes through on its way
         --  out again.
         Host.Add_Directory ("/elsewhere");
         Host.Add_Directory ("/elsewhere/local");
         Host.Add_File ("/elsewhere/local/landin.package",
                        "package demo/local" & LF & "kind library" & LF);
         Host.Add_Symbolic_Link ("app/vendor/relay", "/elsewhere/local");
         Host.Add_Symbolic_Link ("app/relayed", "vendor/relay");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs ./relayed" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "app/relayed is in the project's vendor/ or"
                 & " .landin/", "a path through a link in vendor/ is"
                 & " refused");
         Landin.Testing.Check
           (Item, Host.Is_Link ("app/vendor/relay"),
            "and the link stays where it is");
         --  A component the host cannot say is no link counts as one
         --  that leads there: the walk fails closed.
         Host.Add_Symbolic_Link ("app/hidden", "/elsewhere/local");
         Host.Refuse_Link_Inspection ("app/hidden");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs ./hidden" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "app/hidden is in the project's vendor/ or"
                 & " .landin/, or reached through them or through a name"
                 & " refine cannot inspect",
                 "a link that cannot be inspected is refused");
      end;

      --  A vendor/ without its marker is the project's own (D6397).
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
         Removed : Landin.Platform.Remove_Status;
      begin
         Add_Vendored (Host);
         Host.Remove_File ("app/vendor/locked", Removed);
         Tools.Set_Result (0, "");
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "this host names no cache directory",
                 "a build reads no vendor/ refine fetch did not write");
         Result := Run (Host, Tools, ["fetch", "--vendor", "app"]);
         Expect (Result, 2, "app/vendor is there and holds no locked",
                 "fetch --vendor writes over no vendor/ of the project's");
         Result := Run (Host, Tools, ["fetch", "--check", "--vendor", "app"]);
         Expect (Result, 2, "has no vendor/ that refine fetch --vendor"
                 & " wrote", "--check --vendor asks for its marker");
         Landin.Testing.Check
           (Item, Host.Exists (Words & "/text/text.ldn"),
            "and the directory is left as it was");

         --  No package of the project's own is in vendor/.
         Host.Add_Directory ("app/vendor/lib");
         Host.Add_File ("app/vendor/lib/landin.package",
                        "package demo/lib" & LF & "kind library" & LF);
         Host.Add_File ("app/landin.package",
                        App_Head & "needs ./vendor/lib" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "app/vendor/lib is in the project's vendor/"
                 & " or .landin/", "a local package in vendor/ is refused");
         Landin.Testing.Check
           (Item, Host.Exists ("app/vendor/lib/landin.package"),
            "and stays where it is");
      end;

      --  The cache serves a project without vendor/; instead lines; a
      --  fetched package's needs stay in its tree.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
         Tree : constant String :=
           "/cache/trees/example.com/demo/words/" & Commit;
      begin
         Add_Test_Library (Host);
         Host.Set_Variable ("LANDIN_CACHE", "/cache");
         Host.Add_Directory (".");
         Host.Add_Directory ("app");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v1.0.0"
                        & LF);
         Host.Add_File ("app/main.ldn", App_Main);
         Host.Add_Directory (Tree);
         Host.Add_Directory (Tree & "/text");
         Host.Add_File (Tree & "/landin.package", Words_Manifest);
         Host.Add_File (Tree & "/text/text.ldn", Words_Source);
         Host.Add_File ("app/landin.lock",
                        Lock_Of ("example.com/demo/words", "v1.1.0", Commit,
                                 Sum_Of (Host, Tree)));
         Tools.Set_Result (0, "");
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 0, "built hello", "the cache serves a locked tree"
                 & " higher than the need, of its major");

         --  A fetched package names the package its location names.
         Host.Add_File (Tree & "/landin.package",
                        "package demo/other" & LF & "kind library" & LF);
         Host.Add_File ("app/landin.lock",
                        Lock_Of ("example.com/demo/words", "v1.1.0", Commit,
                                 Sum_Of (Host, Tree)));
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "error[L0703]: needs example.com/demo/words"
                 & " v1.0.0: " & Tree & " is package demo/other, and the"
                 & " location names demo/words", "a tree of another name");

         --  Its local needs stay inside it (D6397).
         Host.Add_File (Tree & "/landin.package",
                        Words_Manifest & "needs ../../../escape" & LF);
         Host.Add_File ("app/landin.lock",
                        Lock_Of ("example.com/demo/words", "v1.1.0", Commit,
                                 Sum_Of (Host, Tree)));
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "outside the tree fetched for it",
                 "a fetched package's needs path out of its tree");

         --  instead: a local directory stands for it (D6396).
         Host.Add_Directory ("words");
         Host.Add_Directory ("words/text");
         Host.Add_File ("words/landin.package", Words_Manifest);
         Host.Add_File ("words/text/text.ldn", Words_Source);
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v1.0.0"
                        & LF & "instead example.com/demo/words ../words"
                        & LF);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 0, "built hello", "an instead directory needs no"
                 & " lock line");
         --  A needed package's own instead lines serve its own builds,
         --  never its user's.
         Host.Add_File ("words/landin.package",
                        Words_Manifest & "instead example.com/demo/app"
                        & " ../nowhere" & LF);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 0, "built hello", "a needed package's instead"
                 & " line is not the project's");
         Host.Add_File ("words/landin.package",
                        "package demo/wrong" & LF & "kind library" & LF);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "words is package demo/wrong, and the location"
                 & " names demo/words", "an instead directory of another"
                 & " name is refused");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v1.0.0"
                        & LF & "instead example.com/demo/words"
                        & " example.com/fork/words v1.4.0" & LF);
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 1, "app/landin.lock holds no example.com/fork/words",
                 "a fork is served by its own lock line");
      end;

      --  Fetching: no Git, conflicts, and a fetch through scripted Git.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
         Greet : constant String := "app/vendor/example.com/demo/greet";
         Entries : PL.Entry_Vectors.Vector;
      begin
         Add_Vendored (Host);
         Host.Add_Directory (Greet);
         Host.Add_File (Greet & "/landin.package",
                        "package demo/greet" & LF & "kind library" & LF
                        & "needs example.com/demo/words v1.1.0" & LF);
         Entries.Append
           (PL.Lock_Entry'(Location => US.To_Unbounded_String
                             ("example.com/demo/greet"),
                           Version => US.To_Unbounded_String ("v1.0.0"),
                           Commit => US.To_Unbounded_String (Other_Commit),
                           Sum => US.To_Unbounded_String
                             (Sum_Of (Host, Greet)),
                           Span => Landin.Source.Empty_Span));
         Entries.Append
           (PL.Lock_Entry'(Location => US.To_Unbounded_String
                             ("example.com/demo/words"),
                           Version => US.To_Unbounded_String ("v2.0.0"),
                           Commit => US.To_Unbounded_String (Commit),
                           Sum => US.To_Unbounded_String
                             (Sum_Of (Host, Words)),
                           Span => Landin.Source.Empty_Span));
         Host.Add_File ("app/landin.lock", PL.Render (Entries));
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v2.0.0"
                        & LF & "needs example.com/demo/greet v1.0.0" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "error[L0703]: needs example.com/demo/words"
                 & " v1.1.0: example.com/demo/words is needed at v1.1.0 here"
                 & " and at v2.0.0 by another package",
                 "two majors of one package are refused");
         Expect (Result, 1, "--> " & Greet & "/landin.package:3:7",
                 "at the needs line of the package that needs the other");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v1.3.0"
                        & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "error[" & "L0708" & "]: needs"
                 & " example.com/demo/words v1.3.0: this host names no"
                 & " cache directory",
                 "a fetch with no cache directory");
         Host.Set_Variable ("LANDIN_CACHE", "/cache");
         Tools.Set_Available (False);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "error[L0708]: needs example.com/demo/words"
                 & " v1.3.0: refine fetch runs Git to fetch it, and no git is"
                 & " on PATH", "a fetch with no Git");
      end;

      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
         Lock : US.Unbounded_String;
         Read : Landin.Platform.Read_Status;
         Listing : constant String :=
           "100644 blob 1111111111111111111111111111111111111111"
           & Natural'Image (Words_Manifest'Length) & ASCII.HT
           & "landin.package" & LF
           & "100644 blob 2222222222222222222222222222222222222222"
           & Natural'Image (Words_Source'Length) & ASCII.HT
           & "text/text.ldn" & LF;
         Prompt_Off : Boolean := False;
      begin
         Add_Test_Library (Host);
         Host.Set_Variable ("LANDIN_CACHE", "/cache");
         Host.Add_Directory (".");
         Host.Add_Directory ("/cache");
         Host.Add_Directory ("app");
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v1.0.0"
                        & LF);
         Host.Add_File ("app/main.ldn", App_Main);
         Tools.Add_Result (0, Commit & ASCII.HT     --  ls-remote: SHA-1
                              & "refs/tags/v1.0.0" & LF);
         Tools.Add_Result (0, "");                  --  init --bare
         Tools.Add_Result (1, "");                  --  rev-parse: no tag
         Tools.Add_Result (0, "");                  --  fetch the tag
         Tools.Add_Result (0, Commit & LF);         --  rev-parse
         Tools.Add_Result (0, Listing);             --  ls-tree
         Tools.Add_Result (0, Words_Manifest);      --  cat-file
         Tools.Add_Result (0, Words_Source);        --  cat-file
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 0, "locked example.com/demo/words v1.0.0" & LF,
                 "a fetch through Git");
         Host.Read_File ("app/landin.lock", Lock, Read);
         Landin.Testing.Check
           (Item, Contains (US.To_String (Lock),
                            "lock 1" & LF & "fetched example.com/demo/words"
                            & " v1.0.0 " & Commit & " sha256:")
              and then Host.Written
                ("/cache/trees/example.com/demo/words/" & Commit
                 & "/text/text.ldn") = Words_Source,
            "the lock and the tree in the cache: " & US.To_String (Lock));
         for Index in 1 .. Tools.Run_Count loop
            Prompt_Off := Prompt_Off
              or else Tools.Call_At (Index).Environment.Contains
                ("GIT_TERMINAL_PROMPT=0");
            Landin.Testing.Check
              (Item, Tools.Call_At (Index).Isolated
                 and then US.To_String (Tools.Call_At (Index).Program)
                   = "git",
               "Git runs in an environment of its own");
         end loop;
         Landin.Testing.Check
           (Item, Prompt_Off and then Tools.Run_Count = 8,
            "Git asks for no password, eight runs");
         Landin.Testing.Check
           (Item, Tools.Call_At (1).Environment.Contains
                    ("GIT_CONFIG_KEY_2=core.hooksPath")
              and then Tools.Call_At (1).Environment.Contains
                    ("GIT_CONFIG_VALUE_2=/dev/null")
              and then Tools.Call_At (1).Environment.Contains
                    ("GIT_CONFIG_VALUE_3=false")
              and then Tools.Call_At (2).Arguments.Contains ("--template=")
              and then Tools.Call_At (2).Arguments.Contains
                    ("--object-format=sha1"),
            "no hook or template runs, and the repository takes the"
            & " server's object format");
         Tools.Set_Result (0, "");
         Result := Run (Host, Tools, ["build", "--link=libc", "app"]);
         Expect (Result, 0, "built hello", "what a fetch locked builds");
         Result := Run (Host, Tools, ["fetch", "--check", "app"]);
         Expect (Result, 0, "", "and checks");

         --  A tree a fetched package may not hold.
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words v1.1.0"
                        & LF);
         Host.Add_Directory ("/cache/git/example.com/demo/words.git");
         Tools.Add_Result (0, "sha1" & LF);         --  object format
         Tools.Add_Result (0, Other_Commit & LF);   --  rev-parse
         Tools.Add_Result
           (0, "120000 blob 3333333333333333333333333333333333333333"
               & "      11" & ASCII.HT & "text/link.ldn" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "error[L0708]: needs example.com/demo/words"
                 & " v1.1.0: the tree holds a link, text/link.ldn",
                 "a link in a fetched tree is refused");
         Tools.Add_Result (0, "sha1" & LF);         --  object format
         Tools.Add_Result (0, Other_Commit & LF);
         Tools.Add_Result
           (0, "160000 commit 3333333333333333333333333333333333333333"
               & "       -" & ASCII.HT & "sub" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "the tree holds a submodule, sub",
                 "a submodule is refused");
         Tools.Add_Result (0, "sha1" & LF);         --  object format
         Tools.Add_Result (0, Other_Commit & LF);
         Tools.Add_Result
           (0, "100644 blob 3333333333333333333333333333333333333333"
               & "       1" & ASCII.HT & "aux.txt" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "no Windows device's", "a device's name");
         Tools.Add_Result (0, "sha1" & LF);         --  object format
         Tools.Add_Result (0, Other_Commit & LF);
         Tools.Add_Result
           (0, "100644 blob 3333333333333333333333333333333333333333"
               & "       1" & ASCII.HT & "A.ldn" & LF
               & "100644 blob 3333333333333333333333333333333333333333"
               & "       1" & ASCII.HT & "a.ldn" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "differ only in case", "two names of one file");
         Tools.Add_Result (0, "sha1" & LF);         --  object format
         Tools.Add_Result (0, Other_Commit & LF);
         Tools.Add_Result
           (0, "100644 blob 3333333333333333333333333333333333333333"
               & "       1" & ASCII.HT & """odd\tname""" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "a name that is no printable ASCII",
                 "a name Git quotes");
         Tools.Add_Result (0, "sha1" & LF);         --  object format
         Tools.Add_Result (1, "");                  --  rev-parse
         Tools.Add_Result (128, "", Error_Output =>
                             "fatal: couldn't find remote ref");
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "Git could not fetch tag v1.1.0 from"
                 & " https://example.com/demo/words: fatal: couldn't find"
                 & " remote ref", "Git's own words");

         --  A SHA-256 commit asked of a SHA-1 repository is named so.
         Host.Add_File ("app/landin.package",
                        App_Head & "needs example.com/demo/words "
                        & [1 .. 64 => 'a'] & LF);
         Tools.Add_Result (0, "sha1" & LF);
         Result := Run (Host, Tools, ["fetch", "app"]);
         Expect (Result, 1, "holds sha1 objects, and a sha256 commit is"
                 & " asked of it", "a commit of another object format");

         --  A directory Git takes for no repository, as an interrupted
         --  fetch leaves, is made again, in the commit's format.
         declare
            Before : constant Natural := Tools.Run_Count;
         begin
            Tools.Add_Result (128, "", Error_Output => "not a git repository");
            Tools.Add_Result (0, "");                  --  init --bare
            Tools.Add_Result (1, "");                  --  cat-file -e: no
            Tools.Add_Result (1, "");                  --  fetch: no
            Tools.Add_Result (1, "");                  --  cat-file -e: no
            Tools.Add_Result (1, "", Error_Output => "unreachable");
            Tools.Add_Result (1, "");                  --  cat-file -e: no
            Result := Run (Host, Tools, ["fetch", "app"]);
            Expect (Result, 1, "Git found no commit " & [1 .. 64 => 'a'],
                    "a commit no server gives");
            Landin.Testing.Check
              (Item, Tools.Call_At (Before + 2).Arguments.Contains
                       ("--object-format=sha256"),
               "an interrupted repository is made again, in SHA-256");
         end;
      end;
   end Remote_Packages;

   --  D6401-D6403: refine doc on a fake filesystem: the pages of a
   --  project and the packages it needs, its links, a broken doc reference
   --  and what an earlier run left, and how a doc comment is rendered.
   procedure Project_Documentation (Item : in out Landin.Testing.Context);
   procedure Project_Documentation (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      Host : Landin.Testing.Fakes.Fake_Filesystem;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;
      Removed : Landin.Platform.Remove_Status;

      function Read (Path : String) return String;
      function Read (Path : String) return String is
         Content : US.Unbounded_String;
         Status : Landin.Platform.Read_Status;
      begin
         Host.Read_File (Path, Content, Status);
         return US.To_String (Content);
      end Read;

      function Occurrences (Text, Needle : String) return Natural
        is (Ada.Strings.Fixed.Count (Text, Needle));

      function Said return String
        is (US.To_String (Result.Output) & US.To_String (Result.Report));

      Text_Page : constant String :=
        "app/.landin/doc/demo/util/text/index.html";
      Inner : constant String :=
        "public seven: () -> (result: i32) =" & LF
        & "    result = 7" & LF & "end seven" & LF;

      --  How Rendered shows a doc comment, with `x` linked, `y` a
      --  declaration no page shows and anything else broken.
      Broken_At : US.Unbounded_String;
      function Resolve (Name : String)
        return Landin.Commands.Documenting.Reference
        is (if Name = "x"
            then (State => Landin.Commands.Documenting.Linked,
                  Target => US.To_Unbounded_String ("#item-x"),
                  others => <>)
            elsif Name = "y"
            then (State => Landin.Commands.Documenting.Shown, others => <>)
            else (State => Landin.Commands.Documenting.Broken,
                  Problem => US.To_Unbounded_String ("names nothing"),
                  others => <>));
      procedure Note (Line : Positive; First, Last : Positive;
                      Problem : String);
      procedure Note (Line : Positive; First, Last : Positive;
                      Problem : String) is
      begin
         US.Append (Broken_At, Line'Image & First'Image & Last'Image & " "
                    & Problem & ";");
      end Note;
      function Shown (Doc : String) return String
        is (Landin.Commands.Documenting.Rendered
              (Doc, Resolve'Access, Note'Access));
      Rendering : constant String :=
        Shown ("One [`x`], [`y`] & `a<b`." & LF & "Two." & LF & LF
               & "- [`z`] here" & LF & "  more" & LF & "- [`x`]" & LF
               & "```" & LF & "  [`x`] < 1" & LF & "```" & LF
               & "Odd ` stays." & LF & "And [`open too.");
   begin
      Landin.Testing.Check
        (Item, Rendering
           = "<p>One <a href=""#item-x""><code>x</code></a>,"
             & " <code>y</code> &amp; <code>a&lt;b</code>." & LF & "Two.</p>"
             & LF & "<ul>" & LF & "<li><code>z</code> here" & LF & "  more"
             & "</li>" & LF & "<li><a href=""#item-x""><code>x</code></a>"
             & "</li>" & LF & "</ul>" & LF & "<pre><code>  [`x`] &lt; 1" & LF
             & "</code></pre>" & LF & "<p>Odd ` stays." & LF
             & "And [`open too.</p>" & LF
           and then US.To_String (Broken_At) = " 4 3 7 names nothing;",
         "a doc comment's paragraphs, list, fence, code and references: "
         & Rendering & US.To_String (Broken_At));

      Add_Project (Host);
      Host.Add_File
        ("deep/inner/inner.ldn",
         "--- Seven: [`seven`], always." & LF & Inner);
      Host.Add_File
        ("util/text/text.ldn",
         "import demo/deep/inner" & LF
         & "--- Twice `value`, less what [`inner.seven`] takes back." & LF
         & "---" & LF
         & "--- - see [`demo/deep/inner`]" & LF
         & "public twice: (value: i32) -> (result: i32) =" & LF
         & "    result = value * 2 + inner.seven() - 7" & LF
         & "end twice" & LF
         & "hidden: () -> (result: i32) =" & LF
         & "    result = 0" & LF
         & "end hidden" & LF);
      Result := Landin.Commands.Execute
        (["doc", "app/"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then US.To_String (Result.Output)
             = "documented 3 packages and 4 modules in 8 pages:"
               & " app/.landin/doc/index.html" & LF,
         "doc writes a page for the project, each package and module: "
         & Said);
      Landin.Testing.Check
        (Item, Host.Exists ("app/.landin/doc/style.css")
           and then Host.Exists ("app/.landin/doc/demo/app/index.html")
           and then Host.Exists ("app/.landin/doc/demo/app/greet/index.html")
           and then Host.Exists ("app/.landin/doc/demo/deep/inner/index.html")
           and then not Host.Exists ("app/.landin/doc-next")
           and then not Host.Exists ("app/.landin/doc-old"),
         "the pages are in .landin/doc and nothing else is left");
      Landin.Testing.Check
        (Item, Contains (Read (Text_Page),
                         "<p>Twice <code>value</code>, less what <a href="""
                         & "../../../demo/deep/inner/index.html#item-seven"""
                         & "><code>inner.seven</code></a> takes back.</p>")
           and then Contains (Read (Text_Page),
                              "<li>see <a href=""../../../demo/deep/inner/"
                              & "index.html""><code>demo/deep/inner</code>"
                              & "</a></li>")
           and then Contains (Read (Text_Page),
                              "<pre><code>twice: (value: i32) -&gt;"
                              & " (result: i32)</code></pre>")
           and then Contains (Read (Text_Page),
                              "<link rel=""stylesheet"" href=""../../../"
                              & "style.css"">")
           and then not Contains (Read (Text_Page), "hidden")
           and then not Contains (Read (Text_Page), "<script"),
         "a module's page links its references: " & Read (Text_Page));
      Landin.Testing.Check
        (Item, Occurrences
           (Read ("app/.landin/doc/demo/app/greet/index.html"),
            "<section") = 1
           and then Contains
             (Read ("app/.landin/doc/demo/app/greet/index.html"),
              "greet/greet.ldn:8</p>")
           and then Contains
             (Read ("app/.landin/doc/demo/deep/inner/index.html"),
              "Seven: <a href=""#item-seven""><code>seven</code></a>"),
         "the fixed if branch the options choose is shown");
      --  A profile chooses the other.
      Result := Landin.Commands.Execute
        (["doc", "--profile=big", "app"], Host, Tools, Meter,
         Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then Contains
             (Read ("app/.landin/doc/demo/app/greet/index.html"),
              "greet/greet.ldn:4</p>"),
         "a profile's options choose what is documented: " & Said);

      --  A broken reference writes nothing, and says where it is.
      Host.Add_File
        ("deep/inner/inner.ldn", "--- Seven, not [`eight`]." & LF & Inner);
      Result := Landin.Commands.Execute
        (["doc", "app"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (Said,
                              "error[" & "L0709" & "]: the doc reference"
                              & " [`eight`] in"
                              & " seven's doc comment names nothing:")
           and then Contains (Said, "--> deep/inner/inner.ldn:1:16")
           and then Contains
             (Read ("app/.landin/doc/demo/deep/inner/index.html"),
              "Seven: <a href"),
         "a broken doc reference is L0709 and the pages stay: " & Said);
      Host.Add_File
        ("deep/inner/inner.ldn", "--- Seven, not [`hidden`]." & LF & Inner
         & "hidden: () -> (result: i32) =" & LF & "    result = 0" & LF
         & "end hidden" & LF);
      Result := Landin.Commands.Execute
        (["doc", "app"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (Said, "names hidden, which is not public"),
         "a reference to a declaration no page shows is broken: " & Said);

      --  A module gone since the last run has no page left.
      Host.Add_File ("deep/inner/inner.ldn", Inner);
      Host.Add_Directory ("util/extra");
      Host.Add_File ("util/extra/extra.ldn", Inner);
      Result := Landin.Commands.Execute
        (["doc", "app"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then Host.Exists ("app/.landin/doc/demo/util/extra/index.html"),
         "a new module has its page: " & Said);
      Host.Remove_File ("util/extra/extra.ldn", Removed);
      Result := Landin.Commands.Execute
        (["doc", "app"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 0
           and then not Host.Exists
             ("app/.landin/doc/demo/util/extra/index.html"),
         "a module removed has no page left: " & Said);

      --  What is not refine doc's own at its names is refused.
      Host.Add_File ("util/.landin/doc", "mine");
      Result := Landin.Commands.Execute
        (["doc", "util"], Host, Tools, Meter, Built_For => Linux_Host);
      Landin.Testing.Check
        (Item, Result.Status = 1
           and then Contains (Said, "util/.landin/doc is a link or a file")
           and then Read ("util/.landin/doc") = "mine",
         "a file at .landin/doc is refused and kept: " & Said);
   end Project_Documentation;

   --  D6401-D6403: what a review found refine doc getting wrong: a
   --  routine's body shown, a link into a needed package's page that
   --  leads nowhere, a response file removed with the pages and earlier
   --  pages lost when a swap could not be undone.
   procedure Documentation_Repairs (Item : in out Landin.Testing.Context);
   procedure Documentation_Repairs (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      HT : constant Character := ASCII.HT;
      Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
      Meter : Landin.Platform.Unmetered;
      Result : Landin.Driver.Outcome;

      function Read
        (Host : Landin.Testing.Fakes.Fake_Filesystem; Path : String)
         return String;
      function Read
        (Host : Landin.Testing.Fakes.Fake_Filesystem; Path : String)
         return String
      is
         Content : US.Unbounded_String;
         Status : Landin.Platform.Read_Status;
      begin
         Host.Read_File (Path, Content, Status);
         return US.To_String (Content);
      end Read;

      function Said return String
        is (US.To_String (Result.Output) & US.To_String (Result.Report));

      --  A library package me/one with one module, me/one/hdr.
      procedure Add_One (Host : in out Landin.Testing.Fakes.Fake_Filesystem);
      procedure Add_One (Host : in out Landin.Testing.Fakes.Fake_Filesystem)
      is
      begin
         Host.Add_Directory ("one");
         Host.Add_Directory ("one/hdr");
         Host.Add_File
           ("one/landin.package", "package me/one" & LF & "kind library" & LF);
         Host.Add_File
           ("one/hdr/hdr.ldn",
            "--- A." & LF
            & "public" & HT & "a: () -> (result: i32) = -- hello  " & LF
            & "    result = 1" & LF & "end a" & LF
            & "--- B." & LF
            & "public b: () -> (result: i32) =  " & HT & LF
            & "    result = 2" & LF & "end b" & LF
            & "--- C." & LF
            & "public c: ()" & LF & "    -> (result: i32) -- why" & LF
            & "    = result = 3" & LF & "end c" & LF);
      end Add_One;

      Page : constant String := "one/.landin/doc/me/one/hdr/index.html";
   begin
      --  A routine's header ends at the `=` token, whatever follows it.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
      begin
         Add_One (Host);
         Result := Landin.Commands.Execute
           (["doc", "one"], Host, Tools, Meter, Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 0
              and then Contains (Read (Host, Page),
                                 "<pre><code>a: () -&gt; (result: i32)"
                                 & "</code></pre>")
              and then Contains (Read (Host, Page),
                                 "<pre><code>b: () -&gt; (result: i32)"
                                 & "</code></pre>")
              and then Contains (Read (Host, Page),
                                 "<pre><code>c: ()" & LF
                                 & "    -&gt; (result: i32)"
                                 & "</code></pre>")
              and then not Contains (Read (Host, Page), "result =")
              and then not Contains (Read (Host, Page), "hello")
              and then not Contains (Read (Host, Page), "public"),
            "a routine's page shows its header and none of its body: "
            & Said & Read (Host, Page));

         --  A response file under .landin/doc is refused and kept.
         Host.Add_File ("one/.landin/doc/options", "--warnings=none" & LF);
         Result := Landin.Commands.Execute
           (["doc", "@one/.landin/doc/options", "one"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (Said, "one/.landin/doc holds"
                                 & " one/.landin/doc/options, a response"
                                 & " file this command was read from")
              and then Read (Host, "one/.landin/doc/options")
                = "--warnings=none" & LF
              and then Host.Exists (Page),
            "a response file in .landin/doc is refused and kept: " & Said);
      end;

      --  A swap that cannot be undone says where the earlier pages are,
      --  and they stay there.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
      begin
         Add_One (Host);
         Result := Landin.Commands.Execute
           (["doc", "one"], Host, Tools, Meter, Built_For => Linux_Host);
         Host.Refuse_Rename ("one/.landin/doc-next");
         Host.Refuse_Rename ("one/.landin/doc-old");
         Result := Landin.Commands.Execute
           (["doc", "one"], Host, Tools, Meter, Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (Said, "nor put the earlier pages back")
              and then Contains (Said, "they are kept in"
                                 & " one/.landin/doc-old")
              and then Host.Exists ("one/.landin/doc-old/me/one/hdr/"
                                    & "index.html"),
            "a failed swap and rollback say where the pages are: " & Said);
      end;

      --  Earlier pages left at doc-old are put back before anything is
      --  removed.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
      begin
         Add_One (Host);
         Host.Add_Directory ("one/.landin");
         Host.Add_Directory ("one/.landin/doc-old");
         Host.Add_File ("one/.landin/doc-old/mark", "earlier");
         Host.Refuse_Rename ("one/.landin/doc-next");
         Result := Landin.Commands.Execute
           (["doc", "one"], Host, Tools, Meter, Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (Said, "the earlier pages are back at"
                                 & " one/.landin/doc")
              and then Read (Host, "one/.landin/doc/mark") = "earlier",
            "pages left at doc-old are put back first: " & Said);
      end;

      --  The root package's option chooses a needed package's branch its
      --  own pages do not show; a reference to it is broken.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
      begin
         Host.Add_Directory ("main");
         Host.Add_Directory ("main/m");
         Host.Add_Directory ("dep");
         Host.Add_Directory ("dep/d");
         Host.Add_File
           ("main/landin.package",
            "package demo/main" & LF & "kind library" & LF
            & "needs ../dep" & LF & "option loud true" & LF);
         Host.Add_File
           ("dep/landin.package", "package demo/dep" & LF & "kind library"
            & LF);
         Host.Add_File
           ("dep/d/d.ldn",
            "option loud: bool = false" & LF
            & "fixed if loud then" & LF
            & "    public yes: type = i32" & LF
            & "else" & LF
            & "    public no: type = i32" & LF
            & "end if" & LF);
         Host.Add_File
           ("main/m/m.ldn",
            "import demo/dep/d as other" & LF
            & "--- See [`other.yes`]." & LF
            & "public x: type = i32" & LF);
         Result := Landin.Commands.Execute
           (["doc", "main"], Host, Tools, Meter, Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (Said, "error[" & "L0709" & "]: the doc"
                                 & " reference [`other.yes`] in x's doc"
                                 & " comment names yes in demo/dep/d, which"
                                 & " demo/dep/d's page does not show")
              and then Contains (Said, "main/m/m.ldn:2:9")
              and then not Host.Exists ("main/.landin/doc"),
            "a link into a needed package's page must find its section: "
            & Said);
      end;

      --  An import of the package's own module that an extra root
      --  answers from elsewhere names a declaration the module's page,
      --  made from the package's own file, does not show.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
      begin
         Host.Add_Directory ("minimal");
         Host.Add_Directory ("minimal/a");
         Host.Add_Directory ("minimal/b");
         Host.Add_Directory ("shadow");
         Host.Add_Directory ("shadow/demo");
         Host.Add_Directory ("shadow/demo/minimal");
         Host.Add_Directory ("shadow/demo/minimal/b");
         Host.Add_File
           ("minimal/landin.package",
            "package demo/minimal" & LF & "kind library" & LF);
         Host.Add_File ("minimal/b/b.ldn", "public local: type = i32" & LF);
         Host.Add_File
           ("shadow/demo/minimal/b/b.ldn",
            "public outsider: type = i32" & LF);
         Host.Add_File
           ("minimal/a/a.ldn",
            "import demo/minimal/b as g" & LF
            & "--- [`g.outsider`]" & LF
            & "public example: type = i32" & LF);
         Result := Landin.Commands.Execute
           (["doc", "--root=shadow", "minimal"], Host, Tools, Meter,
            Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (Said, "error[" & "L0709" & "]: the doc"
                                 & " reference [`g.outsider`] in example's"
                                 & " doc comment names outsider in"
                                 & " demo/minimal/b, which demo/minimal/b's"
                                 & " page does not show")
              and then Contains (Said, "minimal/a/a.ldn:2:5")
              and then not Host.Exists ("minimal/.landin/doc"),
            "a link must find its section on the page, whatever root"
            & " answered the import: " & Said);
      end;

      --  A selected import is refused (L0696, [1440]), so a doc
      --  reference never names what one would bind, as the documents
      --  once said it could.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
      begin
         Add_One (Host);
         Host.Add_Directory ("one/use");
         Host.Add_File
           ("one/use/use.ldn",
            "import me/one/hdr (a)" & LF
            & "--- Calls [`a`]." & LF
            & "public z: type = i32" & LF);
         Result := Landin.Commands.Execute
           (["doc", "one"], Host, Tools, Meter, Built_For => Linux_Host);
         Landin.Testing.Check
           (Item, Result.Status = 1
              and then Contains (Said, "error[" & "L0696" & "]")
              and then not Contains (Said, "L0709")
              and then not Host.Exists ("one/.landin/doc"),
            "a selected import is refused before any doc reference is"
            & " read: " & Said);
      end;
   end Documentation_Repairs;

   --  D6398-D6400: refine init, refine add and refine tree on a fake
   --  filesystem, and the edit refine add makes.
   procedure Project_Commands (Item : in out Landin.Testing.Context);
   procedure Project_Commands (Item : in out Landin.Testing.Context) is
      LF : constant Character := ASCII.LF;
      CR : constant Character := ASCII.CR;
      Meter : Landin.Platform.Unmetered;

      function Run
        (Host : in out Landin.Testing.Fakes.Fake_Filesystem;
         Tools : in out Landin.Testing.Fakes.Fake_Tool_Runner;
         Arguments : Landin.Platform.Path_List) return Landin.Driver.Outcome
      is (Landin.Commands.Execute
            (Arguments, Host, Tools, Meter, Built_For => Linux_Host));

      procedure Expect
        (Result : Landin.Driver.Outcome; Status : Natural; Says : String;
         What : String);
      procedure Expect
        (Result : Landin.Driver.Outcome; Status : Natural; Says : String;
         What : String) is
      begin
         Landin.Testing.Check
           (Item, Result.Status = Status
              and then (Says = ""
                        or else Contains (US.To_String (Result.Report)
                                          & US.To_String (Result.Output),
                                          Says)),
            What & ": " & US.To_String (Result.Output)
            & US.To_String (Result.Report));
      end Expect;

      function Read
        (Host : Landin.Testing.Fakes.Fake_Filesystem; Path : String)
         return String;
      function Read
        (Host : Landin.Testing.Fakes.Fake_Filesystem; Path : String)
         return String
      is
         Content : US.Unbounded_String;
         Status : Landin.Platform.Read_Status;
      begin
         Host.Read_File (Path, Content, Status);
         return US.To_String (Content);
      end Read;

      --  The text refine add leaves for Text and Need.
      function Edited (Text, Need : String; Version : String := "")
        return String;
      function Edited (Text, Need : String; Version : String := "")
        return String
      is
         Result, Said : US.Unbounded_String;
         Changed : Boolean;
      begin
         Landin.Commands.Projects.Edit_Needs
           (Text, Need, Version, Result, Changed, Said);
         return US.To_String (Result);
      end Edited;

      Head : constant String :=
        "-- My package." & LF & "package  me/app   -- its name" & LF
        & "kind     program" & LF & "program  app  cmd" & LF;
   begin
      --  The edit keeps every byte but the line it adds or changes.
      Landin.Testing.Check
        (Item, Edited (Head, "../util") = Head & "needs    ../util" & LF
           and then Edited (Head & "needs ../a" & LF & LF & "-- end" & LF,
                            "../b")
             = Head & "needs ../a" & LF & "needs ../b" & LF & LF & "-- end"
               & LF
           and then Edited ("package me/a" & CR & LF & "kind library" & CR
                            & LF, "../b")
             = "package me/a" & CR & LF & "kind library" & CR & LF
               & "needs ../b" & CR & LF
           and then Edited ("package me/a" & LF & "kind" & ASCII.HT
                            & "library", "../b")
             = "package me/a" & LF & "kind" & ASCII.HT & "library" & LF
               & "needs" & ASCII.HT & "../b" & LF
           and then Edited (Head & "profile big" & LF & "   option x 1" & LF
                            & "end big" & LF & "-- tail" & LF,
                            "example.com/demo/words", "v1.2.0")
             = Head & "needs    example.com/demo/words v1.2.0" & LF
               & "profile big" & LF & "   option x 1" & LF & "end big" & LF
               & "-- tail" & LF
           and then Edited (Head & "needs  example.com/demo/words  v1.0.0"
                            & "  -- pinned" & LF,
                            "example.com/demo/words", "v1.3.0")
             = Head & "needs  example.com/demo/words  v1.3.0  -- pinned" & LF
           and then Edited (Head & "needs ./../util" & LF, "../util")
             = Head & "needs ./../util" & LF
           and then Edited (Character'Val (16#EF#) & Character'Val (16#BB#)
                            & Character'Val (16#BF#) & "package me/a" & LF
                            & "kind library" & LF, "../b")
             = Character'Val (16#EF#) & Character'Val (16#BB#)
               & Character'Val (16#BF#) & "package me/a" & LF
               & "kind library" & LF & "needs ../b" & LF
           and then Edited (Head & "needs  ../a  -- one" & LF, "../b")
             = Head & "needs  ../a  -- one" & LF & "needs  ../b" & LF
           and then Edited ("package me/a" & LF & "kind library" & CR,
                            "../b")
             = "package me/a" & LF & "kind library" & CR & LF & "needs ../b"
               & LF,
         "refine add's edit keeps comments, layout and line endings");
      --  A manifest of many short lines is edited as a short one is: the
      --  lines are not counted out on the stack.
      declare
         Many : US.Unbounded_String :=
           US.To_Unbounded_String ("package me/a" & LF & "kind library" & LF);
      begin
         for Each in 1 .. 8_000 loop
            US.Append (Many, "-- test" & LF);
         end loop;
         Landin.Testing.Check
           (Item, Edited (US.To_String (Many), "../b")
              = "package me/a" & LF & "kind library" & LF & "needs ../b" & LF
                & US.Slice (Many, 27, US.Length (Many)),
            "refine add edits a manifest of 8,000 comment lines");
      end;

      --  refine init.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
      begin
         Host.Add_Directory (".");
         Result := Run (Host, Tools, ["init", "me/hello", "hello"]);
         Expect (Result, 0, "started program package me/hello in hello:",
                 "init starts a program package");
         Landin.Testing.Check
           (Item, Contains (Read (Host, "hello/landin.package"),
                            "package  me/hello" & LF & "kind     program"
                            & LF & "program  hello  cmd/hello" & LF)
              and then Contains (Read (Host, "hello/cmd/hello/main.ldn"),
                                 "import me/hello/greeting")
              and then Contains (Read (Host, "hello/greeting/greeting.ldn"),
                                 """hello from me/hello""")
              and then Contains
                (Read (Host, "hello/greeting/greeting_test.ldn"),
                 "test_line: (inout each: test.case) -> none =")
              and then not Host.Exists ("hello/.landin"),
            "init writes the manifest, the module, its test and the program,"
            & " and leaves no staging behind");
         Result := Run (Host, Tools, ["init", "--kind=library", "me/words",
                                      "words"]);
         Expect (Result, 0, "started library package me/words",
                 "init starts a library package");
         Landin.Testing.Check
           (Item, Contains (Read (Host, "words/landin.package"),
                            "kind     library" & LF)
              and then not Contains (Read (Host, "words/landin.package"),
                                     "program")
              and then not Host.Exists ("words/cmd"),
            "a library has no program");
         Host.Add_Directory ("taken");
         Host.Add_Directory ("taken/greeting");
         Host.Add_File ("taken/greeting/greeting.ldn", "-- mine" & LF);
         Host.Add_Symbolic_Link ("taken/landin.package", "nowhere");
         Result := Run (Host, Tools, ["init", "me/taken", "taken"]);
         Expect (Result, 2, "taken holds landin.package (a link),"
                 & " greeting/greeting.ldn; nothing was written",
                 "init writes nothing when a name it writes is taken");
         Landin.Testing.Check
           (Item, Read (Host, "taken/greeting/greeting.ldn") = "-- mine" & LF
              and then not Host.Exists ("taken/greeting/greeting_test.ldn")
              and then not Host.Exists ("taken/cmd"),
            "a refused init leaves the directory as it was");
         Expect (Run (Host, Tools, ["init", "me/con", "con"]), 2,
                 "con is a Windows device's name",
                 "init refuses a program no host can name");
         Expect (Run (Host, Tools, ["init", "core/x", "x"]), 2,
                 "core/x is no package name",
                 "init refuses a name no package has");
         --  Names its starter could not be built with, refused before
         --  anything is written.
         Expect (Run (Host, Tools, ["init", "me/if", "if"]), 2,
                 "if is a reserved word [1760]",
                 "init refuses a name its import could not write");
         Expect (Run (Host, Tools, ["init", "for/x", "forx"]), 2,
                 "for is a reserved word [1760]",
                 "init refuses an owner its import could not write");
         Expect (Run (Host, Tools, ["init", [1 .. 1_100 => 'a'] & "/x",
                                    "long"]), 2,
                 "a package's name is at most 255 bytes",
                 "init refuses a name longer than a manifest's word");
         Expect (Run (Host, Tools, ["init", "me/" & [1 .. 65 => 'b'],
                                    "longer"]), 2,
                 "a program's name is at most 64 bytes",
                 "init says why a long program name is refused");
         Expect (Run (Host, Tools, ["init", "--kind=library",
                                    "me/" & [1 .. 65 => 'b'], "longlib"]), 0,
                 "started library package",
                 "a library's name may be longer than a program's");
         Landin.Testing.Check
           (Item, not Host.Exists ("if") and then not Host.Exists ("forx")
              and then not Host.Exists ("long")
              and then not Host.Exists ("longer"),
            "a refused name writes nothing");
         --  A directory that goes back past a name may be another than the
         --  one it reads as.
         Expect (Run (Host, Tools, ["init", "me/new", "hello/../new"]), 2,
                 "hello/../new goes back with .. past a directory it names",
                 "init refuses a directory a link could make another");
         Landin.Testing.Check
           (Item, not Host.Exists ("new"), "and writes nothing");
         --  What an earlier init left in .landin/init is removed never.
         Host.Add_Directory ("left");
         Host.Add_Directory ("left/.landin");
         Host.Add_Directory ("left/.landin/init");
         Host.Add_File ("left/.landin/init/notes", "mine" & LF);
         Result := Run (Host, Tools, ["init", "me/left", "left"]);
         Expect (Result, 2, "left/.landin/init, which an earlier refine init"
                 & " left, is in the way",
                 "init refuses a staging directory it did not make");
         Landin.Testing.Check
           (Item, Read (Host, "left/.landin/init/notes") = "mine" & LF
              and then not Host.Exists ("left/greeting")
              and then not Host.Exists ("left/cmd"),
            "and leaves it, and writes nothing");
         Expect (Run (Host, Tools, ["init"]), 2,
                 "init takes the new package's name",
                 "init needs a name");
         --  A move that fails takes back what was written.
         Host.Fail_Move (At_Move => 3);
         Result := Run (Host, Tools, ["init", "me/half", "half"]);
         Expect (Result, 2, "refine init took back what it wrote",
                 "init takes back what it wrote");
         Landin.Testing.Check
           (Item, not Host.Exists ("half"),
            "the directory init made is gone again");
         --  In a directory that was there, a file that arrived in one init
         --  made stays, and so does that directory.
         Host.Add_Directory ("busy");
         Host.Add_Directory ("busy/greeting");
         Host.Add_File ("busy/greeting/other.ldn", "-- theirs" & LF);
         Host.Fail_Move (At_Move => 2);
         Result := Run (Host, Tools, ["init", "me/busy", "busy"]);
         Expect (Result, 2, "refine init took back what it wrote in busy",
                 "init takes back what it wrote beside another file");
         Landin.Testing.Check
           (Item, Read (Host, "busy/greeting/other.ldn") = "-- theirs" & LF
              and then not Host.Exists ("busy/landin.package")
              and then not Host.Exists ("busy/greeting/greeting.ldn")
              and then not Host.Exists ("busy/cmd")
              and then not Host.Exists ("busy/.landin"),
            "only what init made is taken back");
         --  A file that arrives in a directory init made, or in the
         --  .landin/ it made, while it takes back, stays, and so does the
         --  directory it is in.
         Host.Fail_Move (At_Move => 2);
         Host.Arrive_On_Failed_Move ("racing/greeting/mine", "theirs");
         Host.Arrive_On_Failed_Move ("racing/.landin/mine", "theirs");
         Result := Run (Host, Tools, ["init", "me/racing", "racing"]);
         Expect (Result, 2, "refine init took back what it wrote",
                 "init takes back what it wrote while files arrive");
         Landin.Testing.Check
           (Item, Read (Host, "racing/greeting/mine") = "theirs"
              and then Read (Host, "racing/.landin/mine") = "theirs"
              and then not Host.Exists ("racing/landin.package")
              and then not Host.Exists ("racing/greeting/greeting.ldn")
              and then not Host.Exists ("racing/cmd"),
            "a file that arrived is never removed with init's directory");
         --  A file that is already at a staged name when init makes its
         --  staging, as a hard link there would be, is neither written
         --  through nor published.
         Host.Arrive_On_New_Directory
           ("linked/.landin/init", "linked/.landin/init/1", "mine");
         Result := Run (Host, Tools, ["init", "me/linked", "linked"]);
         Expect (Result, 2, "which init did not put there",
                 "init writes no staged file it did not make");
         Landin.Testing.Check
           (Item, Read (Host, "linked/.landin/init/1") = "mine"
              and then not Host.Exists ("linked/landin.package"),
            "and leaves that file as it was");
         --  With no move that cannot replace, init refuses, and replaces
         --  nothing.
         Host.Fail_Move (At_Move => 1);
         Result := Run (Host, Tools, ["init", "me/flat", "flat"]);
         Expect (Result, 2, "a filesystem without hard links",
                 "init refuses where no move keeps what is there");
         Landin.Testing.Check
           (Item, not Host.Exists ("flat"),
            "and takes back the directory it made");
      end;

      --  refine add and refine tree.
      declare
         Host : Landin.Testing.Fakes.Fake_Filesystem;
         Tools : Landin.Testing.Fakes.Fake_Tool_Runner;
         Result : Landin.Driver.Outcome;
         Before : US.Unbounded_String;
      begin
         Add_Project (Host);
         Host.Add_Directory ("lib");
         Host.Add_File ("lib/landin.package",
                        "package demo/lib" & LF & "kind library" & LF);
         Before := US.To_Unbounded_String (Read (Host, "app/landin.package"));
         Result := Run (Host, Tools, ["add", "--project=app", "../lib"]);
         Expect (Result, 0, "added needs ../lib to app/landin.package",
                 "add adds a local need");
         Landin.Testing.Check
           (Item, Read (Host, "app/landin.package")
              = Ada.Strings.Fixed.Replace_Slice
                  (US.To_String (Before),
                   Ada.Strings.Fixed.Index (US.To_String (Before),
                                            "option   loud"),
                   Ada.Strings.Fixed.Index (US.To_String (Before),
                                            "option   loud") - 1,
                   "needs    ../lib" & LF),
            "the line goes after the last needs line, laid out as it is: "
            & Read (Host, "app/landin.package"));
         Expect (Run (Host, Tools, ["add", "--project=app", "./../lib"]), 0,
                 "already needs ../lib; nothing changed",
                 "add leaves a need that is there");
         Result := Run (Host, Tools, ["tree", "app"]);
         Expect (Result, 0, "", "tree shows the project");
         Landin.Testing.Check
           (Item, US.To_String (Result.Output)
              = "demo/app  app" & LF
                & "|-- demo/util  ../util" & LF
                & "|   |-- demo/deep  ../deep" & LF
                & "|   `-- demo/app  ../app (cycle)" & LF
                & "`-- demo/lib  ../lib" & LF,
            "tree marks a cycle: " & US.To_String (Result.Output));

         --  A fetch that fails puts landin.package back.
         Before := US.To_Unbounded_String (Read (Host, "app/landin.package"));
         Result := Run (Host, Tools, ["add", "--project=app", "../nowhere"]);
         Expect (Result, 1, "no directory nowhere",
                 "add refuses a need that reaches no package");
         Landin.Testing.Check
           (Item, Read (Host, "app/landin.package") = US.To_String (Before)
              and then Contains (US.To_String (Result.Output),
                                 "put app/landin.package back as it was")
              and then not Host.Exists ("app/.landin/landin.package.old")
              and then not Host.Exists ("app/.landin/landin.package.new"),
            "a failed add leaves landin.package as it was: "
            & US.To_String (Result.Output));
         --  A rename that fails changes nothing.
         Host.Refuse_Rename ("app/.landin/landin.package.new");
         Result := Run (Host, Tools, ["add", "--project=app", "../deep"]);
         Expect (Result, 2, "it is unchanged", "a refused rename is said");
         Landin.Testing.Check
           (Item, Read (Host, "app/landin.package") = US.To_String (Before),
            "a refused rename leaves landin.package as it was");

         --  One operand is one word: a line break in it would write a
         --  second statement.
         Result := Run (Host, Tools, ["add", "--project=app",
                                      "../lib" & LF & "needs ../deep"]);
         Expect (Result, 2, "each one word with no space or control",
                 "add refuses an operand with a line break");
         Expect (Run (Host, Tools, ["add", "--project=app",
                                    "example.com/demo/words",
                                    "v1.0.0 x"]), 2,
                 "each one word with no space or control",
                 "add refuses a version with a space");
         Landin.Testing.Check
           (Item, Read (Host, "app/landin.package") = US.To_String (Before),
            "and changes nothing");
         Expect (Run (Host, Tools, ["add", "--project=lib/../app",
                                    "../deep"]), 2,
                 "lib/../app goes back with .. past a directory it names",
                 "add refuses a project a link could make another");
         Expect (Run (Host, Tools, ["tree", "lib/../app"]), 2,
                 "goes back with .. past a directory it names",
                 "tree refuses it too");
         --  A last line ended by a CR alone stays the line it was.
         Host.Add_Directory ("bare");
         Host.Add_File ("bare/landin.package",
                        "package demo/bare" & LF & "kind library" & CR);
         Expect (Run (Host, Tools, ["add", "--project=bare", "../lib"]), 0,
                 "added needs ../lib", "add takes a last line ended by CR");
         Landin.Testing.Check
           (Item, Read (Host, "bare/landin.package")
              = "package demo/bare" & LF & "kind library" & CR & LF
                & "needs ../lib" & LF,
            "and adds its line after it");
         --  A directory at the staged text's name is no leftover of add's.
         Host.Add_Directory ("bare/.landin/landin.package.new");
         Host.Add_File ("bare/.landin/landin.package.new/mine", "mine" & LF);
         Expect (Run (Host, Tools, ["add", "--project=bare", "../util"]), 2,
                 "landin.package.new is a directory",
                 "add refuses a directory where it stages");
         Landin.Testing.Check
           (Item, Read (Host, "bare/.landin/landin.package.new/mine")
              = "mine" & LF,
            "and removes nothing in it");
         --  The text from before an add that was not put back is removed
         --  never; the next add asks for it to be.
         Host.Add_File ("bare/.landin/landin.package.old", "-- before" & LF);
         Expect (Run (Host, Tools, ["add", "--project=bare", "../util"]), 2,
                 "bare/.landin/landin.package.old holds",
                 "add refuses while an earlier text waits");
         Expect (Run (Host, Tools, ["add", "--project=bare", "../lib"]), 2,
                 "bare/.landin/landin.package.old holds",
                 "add refuses while an earlier text waits, even for a need"
                 & " that is there");
         Landin.Testing.Check
           (Item, Read (Host, "bare/.landin/landin.package.old")
              = "-- before" & LF,
            "and leaves it");
         Expect (Run (Host, Tools, ["add", "--project=app", "util"]), 2,
                 "begun with ./ or ../", "add refuses a bare name");
         Expect (Run (Host, Tools, ["add", "--project=app", "..\lib"]), 2,
                 "refine add ../lib writes it", "add refuses a backslash");
         Expect (Run (Host, Tools, ["add", "--project=app", "../lib",
                                    "v1.0.0"]), 2,
                 "with no version", "a local need takes no version");
         Expect (Run (Host, Tools, ["add", "--project=app",
                                    "example.com/x", "v1.0.0"]), 2,
                 "is no remote package", "add refuses a short location");
         Expect (Run (Host, Tools, ["add", "--project=app",
                                    "example.com/demo/words", "v1"]), 2,
                 "v1 is no version", "add refuses a version out of form");
         Expect (Run (Host, Tools, ["add", "--project=none", "../lib"]), 2,
                 "refine init starts one", "add needs a landin.package");
         Host.Add_Directory ("linked");
         Host.Add_Symbolic_Link ("linked/landin.package",
                                 "../lib/landin.package");
         Expect (Run (Host, Tools, ["add", "--project=linked", "../util"]),
                 2, "is a link", "add writes nothing through a link");
         Host.Add_Directory ("broken");
         Host.Add_File ("broken/landin.package", "package demo/broken" & LF
                        & "kind libary" & LF);
         Result := Run (Host, Tools, ["add", "--project=broken", "../lib"]);
         Expect (Result, 1, "error[L0702]",
                 "add refuses a landin.package out of form");
         Landin.Testing.Check
           (Item, Contains (US.To_String (Result.Report),
                            "broken/landin.package is unchanged"),
            "and says it changed nothing");
         --  An instead line's directory stands in, and tree says so.
         Host.Add_Directory ("words");
         Host.Add_File ("words/landin.package",
                        "package demo/words" & LF & "kind library" & LF);
         Host.Add_Directory ("user");
         Host.Add_File ("user/landin.package",
                        "package demo/user" & LF & "kind library" & LF
                        & "needs ../lib" & LF
                        & "needs example.com/demo/words v1.0.0" & LF
                        & "instead example.com/demo/words ../words" & LF);
         Result := Run (Host, Tools, ["tree", "user/"]);
         Landin.Testing.Check
           (Item, Result.Status = 0
              and then US.To_String (Result.Output)
                = "demo/user  user" & LF
                  & "|-- demo/lib  ../lib" & LF
                  & "`-- demo/words  example.com/demo/words v1.0.0"
                  & " (instead ../words)" & LF,
            "tree names what an instead line stood in: "
            & US.To_String (Result.Output) & US.To_String (Result.Report));
         --  A remote need is fetched; with no git, add says so.
         Result := Run (Host, Tools, ["add", "--project=lib",
                                      "example.com/demo/words"]);
         Expect (Result, 1, "", "add without a version asks Git");
      end;
   end Project_Commands;

   procedure Register (Into : in out Landin.Testing.Registry) is
   begin
      Landin.Testing.Register
        (Into, "commands", "actionable command guidance",
         Actionable_Command_Guidance'Access);
      Landin.Testing.Register
        (Into, "commands", "site is a subcommand",
         Site_Is_A_Subcommand'Access);
      Landin.Testing.Register
        (Into, "commands", "options before their command",
         Options_Before_Their_Command'Access);
      Landin.Testing.Register
        (Into, "commands", "check takes what compile takes",
         Check_Takes_What_Compile_Takes'Access);
      Landin.Testing.Register
        (Into, "commands", "version identity", Version_Identity'Access);
      Landin.Testing.Register
        (Into, "commands", "version names the library",
         Version_Library'Access);
      Landin.Testing.Register
        (Into, "commands", "warning controls", Warning_Controls'Access);
      Landin.Testing.Register
        (Into, "commands", "JSON fixes preserve structure", JSON_Fixes'Access);
      Landin.Testing.Register
        (Into, "commands", "fix applies exact fixes",
         Fix_Applies_Exact_Fixes'Access);
      Landin.Testing.Register (Into, "commands", "help and queries",
                              Help_And_Queries'Access);
      Landin.Testing.Register
        (Into, "commands", "command grammar", Grammar'Access);
      Landin.Testing.Register (Into, "commands", "placement and compatibility",
                              Placement_And_Compatibility'Access);
      Landin.Testing.Register
        (Into, "commands", "response inputs survive publication",
         Response_Inputs_Survive'Access);
      Landin.Testing.Register (Into, "commands", "response files",
                              Response_Files'Access);
      Landin.Testing.Register (Into, "commands", "emission and dependencies",
                              Emission_And_Depfile'Access);
      Landin.Testing.Register (Into, "commands", "dry run", Dry_Run'Access);
      Landin.Testing.Register
        (Into, "commands", "run compiles and runs",
         Run_Compiles_And_Runs'Access);
      Landin.Testing.Register
        (Into, "commands", "test runs a module's tests",
         Test_Runs_A_Module'Access);
      Landin.Testing.Register
        (Into, "commands", "test refusals", Test_Refusals'Access);
      Landin.Testing.Register
        (Into, "commands", "build reads a project",
         Build_Reads_A_Project'Access);
      Landin.Testing.Register
        (Into, "commands", "manifest refusals", Manifest_Refusals'Access);
      Landin.Testing.Register
        (Into, "commands", "package refusals", Package_Refusals'Access);
      Landin.Testing.Register
        (Into, "commands", "mapped roots", Mapped_Roots'Access);
      Landin.Testing.Register
        (Into, "commands", "remote packages", Remote_Packages'Access);
      Landin.Testing.Register
        (Into, "commands", "test reads a project",
         Test_Reads_A_Project'Access);
      Landin.Testing.Register
        (Into, "commands", "build regressions", Build_Regressions'Access);
      Landin.Testing.Register
        (Into, "commands", "test regressions", Test_Regressions'Access);
      Landin.Testing.Register
        (Into, "commands", "project commands", Project_Commands'Access);
      Landin.Testing.Register
        (Into, "commands", "project documentation",
         Project_Documentation'Access);
      Landin.Testing.Register
        (Into, "commands", "documentation repairs",
         Documentation_Repairs'Access);
      Landin.Testing.Register
        (Into, "commands", "run reports a signal",
         Run_Reports_A_Signal'Access);
      Landin.Testing.Register
        (Into, "commands", "run removes its directory",
         Run_Removes_Its_Directory'Access);
      Landin.Testing.Register
        (Into, "commands", "run refusals", Run_Refusals'Access);
      Landin.Testing.Register
        (Into, "commands", "option requirements are one",
         Option_Requirements_Are_One'Access);
      Landin.Testing.Register
        (Into, "commands", "the bare form is refused",
         Bare_Form_Is_Refused'Access);
      Landin.Testing.Register
        (Into, "commands", "-L names a library directory",
         Library_Directory_Option'Access);
      Landin.Testing.Register (Into, "commands", "diagnostic presentation",
                              Presentation'Access);
      Landin.Testing.Register
        (Into, "commands", "the help reference is recorded",
         Reference_Is_Recorded'Access);
      Landin.Testing.Register
        (Into, "commands", "the dispatcher", Dispatcher'Access);
      Landin.Testing.Register
        (Into, "commands", "every library module checks whole",
         Every_Library_Module_Checks_Whole'Access);
      Landin.Testing.Register
        (Into, "commands", "a split answers its own surface",
         Split_Surface'Access);
   end Register;
end Landin.Tests.Commands_Suite;
