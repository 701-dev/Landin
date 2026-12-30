with Ada.Characters.Handling;
with Ada.Strings.Fixed;
with Ada.Strings.Unbounded;
with Landin.Targets.Capabilities;

package body Landin.Backend.Toolchain is

   use type Landin.Targets.Capabilities.Backend_Kind;
   use type Landin.Targets.Capabilities.Hosted_System;
   use type Landin.Targets.Levels.Feature_Level;

   package Levels renames Landin.Targets.Levels;

   --  Whether LEVEL is its family's oldest, which no note or option of
   --  the tools needs to name.  It is the default but on x86-64, whose
   --  default `x86-64-v3` carries its note as any higher level does.
   function Is_Baseline
     (Level : Levels.Feature_Level; Facts : Landin.Targets.Target_Facts)
      return Boolean
     is (Level = Levels.Baseline_Level (Facts));

   --  The GNU assembler's name for each x86-64 feature, which is not
   --  always the psABI's: `cx16`, `lahf_sahf`, `bmi`, and dotted SSE4.
   function Gas_Spelling (Of_Feature : Levels.Feature) return String
     is (case Of_Feature is
            when Levels.Cmpxchg16b => "cx16",
            when Levels.Lahf       => "lahf_sahf",
            when Levels.Sse4_1     => "sse4.1",
            when Levels.Sse4_2     => "sse4.2",
            when Levels.Bmi1       => "bmi",
            when others            => Levels.Spelling (Of_Feature));

   function X86_Assembler_Architecture
     (Level : Levels.Feature_Level) return String
   is
      Result : Ada.Strings.Unbounded.Unbounded_String :=
        Ada.Strings.Unbounded.To_Unbounded_String ("generic64");
   begin
      for Each in Levels.Cmpxchg16b .. Levels.Avx512vl loop
         if Levels.Has (Level, Each) then
            Ada.Strings.Unbounded.Append (Result, "+" & Gas_Spelling (Each));
         end if;
      end loop;
      if Levels.Has (Level, Levels.Aesni) then
         Ada.Strings.Unbounded.Append (Result, "+aes+pclmul+sha");
      end if;
      return Ada.Strings.Unbounded.To_String (Result);
   end X86_Assembler_Architecture;

   --  An M-profile level's processor arguments.  ARMv6-M keeps the core it
   --  always named; a higher level names its architecture, which is also
   --  what selects that architecture's libgcc multilib.
   procedure Add_M_Profile
     (List : in out Landin.Platform.Path_List;
      Level : Levels.Feature_Level; Facts : Landin.Targets.Target_Facts);

   procedure Add_M_Profile
     (List : in out Landin.Platform.Path_List;
      Level : Levels.Feature_Level; Facts : Landin.Targets.Target_Facts) is
   begin
      if Is_Baseline (Level, Facts) then
         List.Append ("-mcpu=cortex-m0");
      else
         List.Append ("-march=" & Levels.Name (Level));
      end if;
   end Add_M_Profile;

   --  D660: an RV32 level's ISA with the Zicsr and Zifencei extensions
   --  the firmware's CSR accesses and fences need, which GCC names apart
   --  from I since ISA spec 20191213, and the soft-float ILP32 ABI.  The
   --  pair selects the rv32imc or rv32imac multilib of libgcc.
   procedure Add_RV32
     (List : in out Landin.Platform.Path_List;
      Level : Levels.Feature_Level);

   procedure Add_RV32
     (List : in out Landin.Platform.Path_List;
      Level : Levels.Feature_Level) is
   begin
      List.Append ("-march=" & Levels.Name (Level) & "_zicsr_zifencei");
      List.Append ("-mabi=ilp32");
   end Add_RV32;

   --  The processor arguments of a firmware target's level, and its
   --  float unit's.
   procedure Add_Firmware_Machine
     (List : in out Landin.Platform.Path_List;
      Level : Levels.Feature_Level; Facts : Landin.Targets.Target_Facts;
      Float : Landin.Targets.Firmware.Float_Unit);

   --  D617: soft float without a unit; with one, hard float and the unit,
   --  which name the libgcc multilib GCC selects, so refine names none.
   procedure Add_Float
     (List : in out Landin.Platform.Path_List;
      Float : Landin.Targets.Firmware.Float_Unit);

   procedure Add_Float
     (List : in out Landin.Platform.Path_List;
      Float : Landin.Targets.Firmware.Float_Unit)
   is
      use type Landin.Targets.Firmware.Float_Unit;
   begin
      if Float = Landin.Targets.Firmware.No_Float_Unit then
         List.Append ("-mfloat-abi=soft");
      else
         List.Append ("-mfloat-abi=hard");
         List.Append ("-mfpu=" & Landin.Targets.Firmware.Spelling (Float));
      end if;
   end Add_Float;

   procedure Add_Firmware_Machine
     (List : in out Landin.Platform.Path_List;
      Level : Levels.Feature_Level; Facts : Landin.Targets.Target_Facts;
      Float : Landin.Targets.Firmware.Float_Unit) is
   begin
      if Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Xtensa_ELF
      then
         --  The selected chip wrapper supplies its exact ISA plugin to
         --  both GCC and GAS, and its matching runtime multilib.
         List.Append ("-mabi=windowed");
         List.Append ("-Wa,--abi-windowed");
         List.Append ("-Wa,--auto-litpools");
         List.Append ("-Wa,--longcalls");
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.RV32_ELF
      then
         Add_RV32 (List, Level);
      else
         Add_M_Profile (List, Level, Facts);
         List.Append ("-mthumb");
         Add_Float (List, Float);
         List.Append ("-mabi=aapcs");
      end if;
   end Add_Firmware_Machine;

   function Identity_Section
     (Build_Id : String; Facts : Landin.Targets.Target_Facts) return String
   is
      LF : constant Character := Character'Val (10);
   begin
      if Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         --  A non-filename section contributing to Apple's linked UUID,
         --  retained even when optional debugger information is stripped.
         return ".section __TEXT,__landin_id,regular,no_dead_strip" & LF
           & ".ascii """ & Build_Id & """" & LF;
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        in Landin.Targets.Capabilities.Cortex_M0_ELF
         | Landin.Targets.Capabilities.RV32_ELF
         | Landin.Targets.Capabilities.Xtensa_ELF
      then
         --  Build identity belongs to the off-target debugger artifact.
         --  It must not consume the constrained firmware's load image.
         return ".section .landin_id,"""",%progbits" & LF
           & ".ascii """ & Build_Id & """" & LF;
      elsif Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        = Landin.Targets.Capabilities.Windows
      then
         --  D2291: a Windows image has no GNU build ID, so a section of
         --  its own holds the digest, as firmware's does.  LLD keeps a
         --  section no COMDAT groups; an image's section name has eight
         --  bytes at most, so it is `.landin`.
         return ".section .landin,""dr""" & LF
           & ".ascii """ & Build_Id & """" & LF;
      end if;
      return "";
   end Identity_Section;

   function File_Symbol (Facts : Landin.Targets.Target_Facts) return String
   is
   begin
      if Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        = Landin.Targets.Capabilities.No_Hosted_System
        or else Landin.Targets.Capabilities.Backend_For (Facts)
          = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         --  Mach-O has no file symbol and ld64 makes none; a firmware
         --  link reads the object refine assembled, named for its output.
         return "";
      end if;
      --  The name is a constant rather than a source's, because assembly
      --  without debugging records nothing about where it was built.
      return Character'Val (9) & ".file ""landin""" & Character'Val (10);
   end File_Symbol;

   function PDB_Path (Output : String) return String is
     (if Output'Length > 4
        and then Output (Output'Last - 3 .. Output'Last) = ".exe"
      then Output (Output'First .. Output'Last - 4) & ".pdb"
      else Output & ".pdb");

   function Debug_Artifacts
     (Output : String; Facts : Landin.Targets.Target_Facts;
      Host : Landin.Platform.Filesystem'Class)
      return Landin.Platform.Path_List
   is
      Result : Landin.Platform.Path_List;
      Slash : constant Natural := Ada.Strings.Fixed.Index
        (Output, "/", Ada.Strings.Backward);
      Name : constant String := Output
        ((if Slash = 0 then Output'First else Slash + 1) .. Output'Last);
      procedure Existing (Path : String);
      procedure Existing (Path : String) is
      begin
         if Host.Exists (Path) then
            Result.Append (Path);
         end if;
      end Existing;
   begin
      if Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         Result.Append (Output & ".o");
         Result.Append (Output & ".dSYM");
         --  Existing leaves may be hard links to source outside the bundle.
         --  Missing nested parents have no file identity; source ancestors
         --  are checked separately before any output effect.
         Existing (Output & ".dSYM/Contents/Info.plist");
         Existing (Output & ".dSYM/Contents/Resources/DWARF/" & Name);
         Existing (Output & ".dSYM/Contents/Resources/Relocations/aarch64/"
                   & Name & ".yml");
      elsif Landin.Targets.Capabilities."="
        (Landin.Targets.Capabilities.Debug_Format_Of (Facts),
         Landin.Targets.Capabilities.COFF_CodeView)
      then
         Result.Append (PDB_Path (Output));
      end if;
      return Result;
   end Debug_Artifacts;

   function Debug_Overwrites
     (Output, Source : String; Facts : Landin.Targets.Target_Facts;
      Host : Landin.Platform.Filesystem'Class) return Boolean
   is
   begin
      if Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         --  dsymutil owns the whole directory. Compare source ancestors
         --  through the host namespace, including symlink aliases.
         for Slash in Source'Range loop
            if Source (Slash) = '/' and then Slash > Source'First
              and then Host.Paths_Overlap
                (Output & ".dSYM", Source (Source'First .. Slash - 1))
            then
               return True;
            end if;
         end loop;
      end if;
      return False;
   end Debug_Overwrites;

   function Microsoft_Link
     (Facts : Landin.Targets.Target_Facts; Driver : String) return Boolean
   is
      First : Positive := Driver'First;
   begin
      if Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        /= Landin.Targets.Capabilities.Windows
      then
         return False;
      end if;
      for Index in Driver'Range loop
         if Driver (Index) in '/' | '\' then
            First := Index + 1;
         end if;
      end loop;
      declare
         Name : constant String := Ada.Characters.Handling.To_Lower
           (Driver (First .. Driver'Last));
      begin
         return Ada.Strings.Fixed.Index
           ((if Name'Length > 4 and then Name (Name'Last - 3 .. Name'Last)
               = ".exe"
             then Name (Name'First .. Name'Last - 4) else Name),
            "-windows-msvc") > 0;
      end;
   end Microsoft_Link;

   function Linked_Image
     (Output : String; Facts : Landin.Targets.Target_Facts;
      Driver : String) return String
   is
      Leaf : Positive := Output'First;
   begin
      if Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        /= Landin.Targets.Capabilities.Windows
        or else Microsoft_Link (Facts, Driver)
      then
         return Output;
      end if;
      for Index in Output'Range loop
         if Output (Index) = '/' then
            Leaf := Index + 1;
         end if;
      end loop;
      --  Clang's MinGW toolchain asks whether the name has an extension,
      --  which is whether its last component holds a `.` at all.
      if Ada.Strings.Fixed.Index (Output (Leaf .. Output'Last), ".") > 0 then
         return Output;
      end if;
      return Output & ".exe";
   end Linked_Image;

   function Microsoft_Triplet
     (Facts : Landin.Targets.Target_Facts) return String
   is
      Triplet : constant String :=
        Landin.Targets.Capabilities.Triplet (Facts);
      Dash : constant Natural := Ada.Strings.Fixed.Index (Triplet, "-");
   begin
      if Dash = 0 then
         raise Compiler_Defect with "a Microsoft link of a target with no"
           & " triple";
      end if;
      return Triplet (Triplet'First .. Dash - 1) & "-pc-windows-msvc";
   end Microsoft_Triplet;

   function Driver_For
     (Facts : Landin.Targets.Target_Facts;
      Named : String;
      Level : String := "") return String
   is
      Triplet : constant String :=
        Landin.Targets.Capabilities.Triplet (Facts);
   begin
      if Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Wasm_Module
      then
         return "";
      elsif Named /= "" then
         return Named;
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Xtensa_ELF
      then
         return (if Level = "xtensa-esp32s3"
                 then "xtensa-esp32s3-elf-gcc"
                 else "xtensa-esp32-elf-gcc");
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         return "/usr/bin/clang";
      elsif Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        in Landin.Targets.Capabilities.FreeBSD
         | Landin.Targets.Capabilities.Windows
      then
         return Triplet & "-clang";
      elsif Triplet = "" then
         return "";
      else
         return Triplet & "-gcc";
      end if;
   end Driver_For;

   function Driver_Candidates
     (Facts : Landin.Targets.Target_Facts;
      Named : String;
      Native : Boolean;
      Level : String := "") return Landin.Platform.Path_List
   is
      Result : Landin.Platform.Path_List;
      Preferred : constant String := Driver_For (Facts, Named, Level);
      Triplet : constant String :=
        Landin.Targets.Capabilities.Triplet (Facts);
      Dash : constant Natural := Ada.Strings.Fixed.Index (Triplet, "-");
      Machine : constant String :=
        (if Dash = 0 then Triplet else Triplet (Triplet'First .. Dash - 1));

      procedure Add (Name : String);
      procedure Add (Name : String) is
      begin
         if not Result.Contains (Name) then
            Result.Append (Name);
         end if;
      end Add;
   begin
      if Preferred = "" then
         return Result;
      end if;
      Add (Preferred);
      if Named = ""
        and then Landin.Targets.Capabilities.Hosted_System_Of (Facts)
          = Landin.Targets.Capabilities.Linux
      then
         Add (Machine & "-linux-gnu-gcc");
         Add (Machine & "-redhat-linux-gcc");
         Add (Machine & (if Machine = "x86_64" then "-pc" else "-unknown")
              & "-linux-gnu-gcc");
         if Native then
            Add ("gcc");
         end if;
      elsif Named = "" and then Native
        and then Landin.Targets.Capabilities.Hosted_System_Of (Facts)
          = Landin.Targets.Capabilities.FreeBSD
      then
         --  On its own host a FreeBSD program links with the base
         --  system's Clang, which every FreeBSD installation has as `cc`.
         Add ("cc");
      elsif Named = ""
        and then Landin.Targets.Capabilities.Backend_For (Facts)
          = Landin.Targets.Capabilities.Cortex_M0_ELF
      then
         --  D532: the same bare-metal GCC under the name Debian, Ubuntu,
         --  Fedora, Homebrew and Arm's own releases give it.
         Add ("arm-none-eabi-gcc");
      elsif Named = ""
        and then Landin.Targets.Capabilities.Backend_For (Facts)
          = Landin.Targets.Capabilities.RV32_ELF
      then
         --  D660: as D532, the bare-metal RISC-V GCC under the name
         --  Debian's and Ubuntu's gcc-riscv64-unknown-elf gives it.
         Add ("riscv64-unknown-elf-gcc");
      end if;
      return Result;
   end Driver_Candidates;

   function Install_Advice
     (Facts : Landin.Targets.Target_Facts;
      Named : String;
      Native : Boolean;
      Level : String := "") return String
   is
      Triplet : constant String :=
        Landin.Targets.Capabilities.Triplet (Facts);
      Dash : constant Natural := Ada.Strings.Fixed.Index (Triplet, "-");
      Machine : constant String :=
        (if Dash = 0 then Triplet else Triplet (Triplet'First .. Dash - 1));
      --  D364 as D384 amends it: only a link needs a driver, so a reader
      --  without one is told what still works.
      Without : constant String :=
        "; refine check, fmt and lsp, and compile --emit=asm or --emit=ir,"
        & " need no C driver";
   begin
      if Microsoft_Link (Facts, Named) then
         --  D2327: the driver is a Clang, which runs Microsoft's linker
         --  found through Visual Studio, or LLVM's under --linker=lld;
         --  either reads the Windows SDK's import libraries.
         return "install " & Named & ", a Clang for "
           & Microsoft_Triplet (Facts)
           & " (Visual Studio's C++ Clang tools or LLVM's release, under"
           & " that name), with Visual Studio's linker and the Windows SDK"
           & " (--linker=lld uses LLVM's lld-link, with the SDK's import"
           & " libraries where the LIB variable names them); or leave out"
           & " --toolchain for the default llvm-mingw link" & Without;
      elsif Named /= "" then
         return "install " & Named & ", or name another driver with"
           & " --toolchain=NAME" & Without;
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         return "install Apple's command line tools with"
           & " `xcode-select --install`, or name a driver with"
           & " --toolchain=NAME" & Without;
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Cortex_M0_ELF
      then
         return "install the Arm embedded GCC (Debian and Ubuntu:"
           & " `apt install gcc-arm-none-eabi`; Fedora:"
           & " `dnf install arm-none-eabi-gcc-cs`; or the gcc-arm-eabi"
           & " that refine is tested with, from 701-dev/nix-packages,"
           & " which gives arm-eabi-gcc), or name a driver with"
           & " --toolchain=NAME" & Without;
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.RV32_ELF
      then
         return "install a bare-metal RISC-V GCC (Debian and Ubuntu:"
           & " `apt install gcc-riscv64-unknown-elf`, which gives"
           & " riscv64-unknown-elf-gcc; or the gcc-riscv64-elf that"
           & " refine is tested with, from 701-dev/nix-packages, which"
           & " gives riscv64-elf-gcc), or name a driver with"
           & " --toolchain=NAME" & Without;
      elsif Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        = Landin.Targets.Capabilities.Windows
      then
         --  llvm-mingw's toolchain gives the driver by this name on Linux,
         --  macOS and Windows; MSYS2's CLANG64 environment gives it too.
         --  A Clang with LLD and MinGW-w64's import libraries serves as
         --  well, named with --toolchain or linked under this name.
         return "install llvm-mingw, which gives " & Triplet & "-clang"
           & " (on Windows, MSYS2's mingw-w64-clang-"
           & (if Machine = "aarch64" then "aarch64" else "x86_64")
           & "-toolchain does too), or name a Clang with LLD and"
           & " MinGW-w64's import libraries with --toolchain=NAME" & Without;
      elsif Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        = Landin.Targets.Capabilities.FreeBSD and then Native
      then
         --  The base system's Clang links; x86-64's assembly is GNU as's,
         --  which FreeBSD's binutils package installs.
         return "FreeBSD's own cc links"
           & (if Machine = "x86_64"
              then " and binutils' as assembles: install it with"
                   & " `pkg install binutils`"
              else "")
           & ", or name a driver with --toolchain=NAME" & Without;
      elsif Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        = Landin.Targets.Capabilities.Linux
      then
         if Native then
            return "install GCC (Debian and Ubuntu: `apt install gcc`;"
              & " Fedora: `dnf install gcc`; Nix: `nix-shell -p gcc`), or"
              & " name a driver with --toolchain=NAME" & Without;
         end if;
         return "install a GCC that targets " & Machine
           & " Linux (Debian and Ubuntu: `apt install gcc-"
           & (if Machine = "x86_64" then "x86-64" else Machine)
           & "-linux-gnu`), or name a driver with --toolchain=NAME"
           & Without;
      end if;
      return "install " & Driver_For (Facts, Named, Level)
        & ", or name another driver with --toolchain=NAME" & Without;
   end Install_Advice;

   function Library_Files
     (Facts : Landin.Targets.Target_Facts; Name : String;
      Driver : String := "")
      return Landin.Platform.Path_List
   is
      List : Landin.Platform.Path_List;
   begin
      if Microsoft_Link (Facts, Driver) then
         List.Append (Name & ".lib");
         return List;
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         List.Append ("lib" & Name & ".tbd");
         List.Append ("lib" & Name & ".dylib");
      elsif Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        = Landin.Targets.Capabilities.Windows
      then
         --  LLD's MinGW mode looks for an import library, MinGW's name
         --  first and Microsoft's second.
         List.Append ("lib" & Name & ".dll.a");
         List.Append (Name & ".lib");
      elsif not Landin.Targets.Is_Firmware (Facts) then
         List.Append ("lib" & Name & ".so");
      end if;
      List.Append ("lib" & Name & ".a");
      return List;
   end Library_Files;

   function File_Operand (Path : String) return String is
     (if Path'Length > 0 and then Path (Path'First) in '-' | '@'
      then "./" & Path else Path);

   function Debug_Bundle_Arguments (Executable, Output : String)
     return Landin.Platform.Path_List is
       ([File_Operand (Executable), "-o", File_Operand (Output)]);

   function Assemble_Arguments
     (Assembly, Output : String; Facts : Landin.Targets.Target_Facts;
      Debug : Boolean := False;
      Level : Landin.Targets.Levels.Feature_Level :=
        Landin.Targets.Levels.Default_Level (Landin.Targets.Cortex_M);
      Float : Landin.Targets.Firmware.Float_Unit :=
        Landin.Targets.Firmware.No_Float_Unit)
      return Landin.Platform.Path_List
   is
      List : Landin.Platform.Path_List;
   begin
      if Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         Landin.Platform.Add (List, "-arch");
         Landin.Platform.Add (List, "arm64");
         if Debug then
            List.Append ("-gdwarf-4");
         end if;
      elsif Landin.Targets.Is_Firmware (Facts) then
         Add_Firmware_Machine (List, Level, Facts, Float);
         List.Append ("-Wa,--fatal-warnings");
         if Debug then
            List.Append ("-Wa,--gdwarf-4");
         end if;
      else
         raise Compiler_Defect with "assembly requires firmware or Darwin";
      end if;
      List.Append ("-x");
      List.Append ("assembler");
      List.Append ("-c");
      List.Append (File_Operand (Assembly));
      List.Append ("-o");
      List.Append (File_Operand (Output));
      return List;
   end Assemble_Arguments;

   function Link_Arguments
     (Assembly : String;
      Output   : String;
      Linker   : String;
      Build_Id : String := "";
      Libraries : Landin.Platform.Path_List :=
        Landin.Platform.No_Arguments;
      Facts : Landin.Targets.Target_Facts;
      Full_Debug : Boolean := False;
      Static : Boolean := False;
      Directories : Landin.Platform.Path_List :=
        Landin.Platform.No_Arguments)
      return Landin.Platform.Path_List
     is (Link_Arguments
           (Assembly, Output, Linker, Build_Id, Libraries, Facts, Full_Debug,
            Levels.Default_Level (Facts), Static,
            Directories => Directories));

   function Link_Arguments
     (Assembly : String;
      Output   : String;
      Linker   : String;
      Build_Id : String := "";
      Libraries : Landin.Platform.Path_List :=
        Landin.Platform.No_Arguments;
      Facts : Landin.Targets.Target_Facts;
      Full_Debug : Boolean := False;
      Level : Landin.Targets.Levels.Feature_Level;
      Static : Boolean := False;
      Threads : Boolean := False;
      Directories : Landin.Platform.Path_List :=
        Landin.Platform.No_Arguments;
      Script : String := "";
      Float : Landin.Targets.Firmware.Float_Unit :=
        Landin.Targets.Firmware.No_Float_Unit;
      Assembly_Is_Object : Boolean := False;
      Driver : String := "";
      Compilation_Directory : String := "")
      return Landin.Platform.Path_List
   is
      List : Landin.Platform.Path_List;

   begin
      if not Levels.Belongs_To (Level, Facts) then
         raise Compiler_Defect with "a level of another target's family";
      end if;
      if Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.No_Backend
      then
         raise Compiler_Defect with "target has no linker argument policy";
      end if;
      if Landin.Targets.Is_Firmware (Facts) then
         Add_Firmware_Machine (List, Level, Facts, Float);
         List.Append ("-nostdlib");
         List.Append ("-nostartfiles");
         List.Append ("-nodefaultlibs");
         --  D923: a library is a static archive, never a shared object,
         --  which firmware has no loader for; the directories say where
         --  the archives are, and the archives come after the object
         --  that needs them and before libgcc, which they may need too.
         if not Libraries.Is_Empty then
            List.Append ("-static");
         end if;
         for Directory of Directories loop
            List.Append ("-L" & Directory);
         end loop;
         List.Append (File_Operand (Output & ".o"));
         for Library of Libraries loop
            List.Append ("-l" & Library);
         end loop;
         List.Append ("-lgcc");
         List.Append ("-Xlinker");
         List.Append ("--gc-sections");
         List.Append ("-Xlinker");
         List.Append ("--build-id=none");
         List.Append ("-Xlinker");
         List.Append ("--emit-relocs");
         List.Append ("-Xlinker");
         List.Append ("-T");
         List.Append ("-Xlinker");
         --  D546: a developer's script replaces the derived OUT.ld.
         List.Append (File_Operand
           (if Script = "" then Output & ".ld" else Script));
         List.Append ("-Xlinker");
         List.Append ("-Map");
         List.Append ("-Xlinker");
         List.Append (File_Operand (Output & ".map"));
         List.Append ("-o");
         List.Append (File_Operand (Output));
         if Linker /= "" then
            List.Append ("-fuse-ld=" & Linker);
         end if;
         return List;
      end if;
      if Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         Landin.Platform.Add (List, "-arch");
         Landin.Platform.Add (List, "arm64");
         --  The assembly splits into atoms at its symbols
         --  (`.subsections_via_symbols`); drop those nothing retained
         --  reaches, as --gc-sections does on ELF.
         Landin.Platform.Add (List, "-Wl,-dead_strip");
         if Full_Debug then
            Landin.Platform.Add (List, "-gdwarf-4");
            if not Assembly_Is_Object then
               --  Clang retains the assembled object and invokes dsymutil.
               --  An explicit object uses the driver's separate bundle job.
               Landin.Platform.Add (List, "-x");
               Landin.Platform.Add (List, "assembler");
               Landin.Platform.Add (List, "-save-temps=obj");
            end if;
         end if;
      end if;
      --  A Windows executable is the program and the system's own DLLs:
      --  no C runtime object and no C library.  The process starts at
      --  platform/windows' `_landin_start`, kernel32 is linked through
      --  the linker.library that module names, and the stack reserves
      --  eight megabytes, a Linux process's customary limit, where a
      --  Windows image would otherwise reserve one.  The assembler is
      --  Clang's own, as llvm-mingw's driver has no other, and the
      --  linker LLD in its MinGW mode.
      --  D2327: Microsoft's link of the same program.  Clang assembles
      --  for the MSVC target and hands the link to `link.exe` under
      --  `-fuse-ld=link`, or to `lld-link` under `-fuse-ld=lld`,
      --  translating `-LDIR` to `/LIBPATH:DIR` and `-lNAME` to
      --  `NAME.lib`; the rest is the
      --  linker's own spelling of what the MinGW link says.  `/Brepro`
      --  keeps the time out of the image, so two links of one assembly
      --  are the same bytes, and `/INCREMENTAL:NO` keeps `link.exe` from
      --  padding the image for a later incremental link.
      if Microsoft_Link (Facts, Driver) then
         Landin.Platform.Add
           (List, "--target=" & Microsoft_Triplet (Facts));
         Landin.Platform.Add (List, "-nostdlib");
         Landin.Platform.Add (List, "-Wl,/ENTRY:_landin_start");
         Landin.Platform.Add (List, "-Wl,/SUBSYSTEM:CONSOLE");
         Landin.Platform.Add (List, "-Wl,/STACK:8388608");
         Landin.Platform.Add (List, "-Wl,/NODEFAULTLIB");
         Landin.Platform.Add (List, "-Wl,/OPT:REF");
         Landin.Platform.Add (List, "-Wl,/INCREMENTAL:NO");
         Landin.Platform.Add (List, "-Wl,/Brepro");
         for Directory of Directories loop
            Landin.Platform.Add (List, "-L" & Directory);
         end loop;
         Landin.Platform.Add (List, File_Operand (Assembly));
         for Library of Libraries loop
            Landin.Platform.Add (List, "-l" & Library);
         end loop;
         Landin.Platform.Add (List, "-o");
         Landin.Platform.Add (List, File_Operand (Output));
         if Full_Debug then
            --  D2289 in the linker's own spelling: the objects' CodeView
            --  in a PDB beside the image, which names it by its file name
            --  alone.  /DEBUG would turn /OPT:REF off and /INCREMENTAL
            --  on, which the options above have already said otherwise.
            Landin.Platform.Add (List, "-Wl,/DEBUG");
            Landin.Platform.Add
              (List, "-Wl,/PDB:" & File_Operand (PDB_Path (Output)));
            Landin.Platform.Add (List, "-Wl,/PDBALTPATH:%_PDB%");
            --  D2486: the object under a fixed name in the directory the
            --  link runs in, and, for `lld-link`, the compilation
            --  directory in that one's place.  `link.exe` has no such
            --  option.
            Landin.Platform.Add (List, "-save-temps=cwd");
            if Compilation_Directory /= ""
              and then Ada.Strings.Fixed.Index
                (Linker (Natural'Max
                           (Linker'First, Ada.Strings.Fixed.Index
                              (Linker, "/", Ada.Strings.Backward) + 1)
                         .. Linker'Last), "lld") > 0
            then
               Landin.Platform.Add (List, "-Xlinker");
               Landin.Platform.Add
                 (List, "/PDBSOURCEPATH:" & Compilation_Directory);
            end if;
         end if;
         --  D2388: Visual Studio's `link.exe` by name, since a Clang's
         --  default linker is its build's choice: LLVM's arm64 Windows
         --  release defaults to `lld-link`.
         Landin.Platform.Add
           (List, "-fuse-ld=" & (if Linker /= "" then Linker else "link"));
         return List;
      elsif Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        = Landin.Targets.Capabilities.Windows
      then
         Landin.Platform.Add (List, "-nostdlib");
         Landin.Platform.Add (List, "-Wl,-e,_landin_start");
         Landin.Platform.Add (List, "-Wl,--stack,8388608");
         Landin.Platform.Add (List, "-Wl,--gc-sections");
         --  D2487: LLD writes the time of the link into the COFF header and
         --  the debug directory, which `--build-id` gives every image,
         --  unless SOURCE_DATE_EPOCH names one; `/Brepro` writes a hash of
         --  the image in its place, as Microsoft's link does (D2327).
         Landin.Platform.Add (List, "-Wl,-Xlink=-Brepro");
         for Directory of Directories loop
            Landin.Platform.Add (List, "-L" & Directory);
         end loop;
         Landin.Platform.Add (List, File_Operand (Assembly));
         for Library of Libraries loop
            Landin.Platform.Add (List, "-l" & Library);
         end loop;
         Landin.Platform.Add (List, "-o");
         Landin.Platform.Add (List, File_Operand (Output));
         if Full_Debug then
            --  D2289: LLD writes the objects' CodeView into a PDB beside
            --  the image, which names it by its file name alone, as
            --  Microsoft's /PDBALTPATH:%_PDB% does: a debugger looks for
            --  it beside the image, wherever the image was built.
            Landin.Platform.Add
              (List, "-Wl,--pdb=" & File_Operand (PDB_Path (Output)));
            Landin.Platform.Add (List, "-Wl,-Xlink=/pdbaltpath:%_PDB%");
            --  D2486: LLD names each object in the PDB by its path, and
            --  each relative path, a source's among them, against the
            --  directory the link ran in.  The driver's own object was a
            --  temporary file with a random name, and the directory is the
            --  publication's private one, random too, so two links of one
            --  program gave different PDBs and, through the PDB's GUID,
            --  different images.  `-save-temps=cwd` assembles to the
            --  assembly's own name with `.o` in the directory the link runs
            --  in, which the publication removes (Landin.Platform's Run),
            --  and `/pdbsourcepath:` puts the compilation directory, DWARF's
            --  `comp_dir`, in that one's place.  `-Xlinker` keeps a comma
            --  in it, where `-Wl` would split there.
            Landin.Platform.Add (List, "-save-temps=cwd");
            if Compilation_Directory /= "" then
               Landin.Platform.Add (List, "-Xlinker");
               Landin.Platform.Add
                 (List, "-Xlink=/pdbsourcepath:" & Compilation_Directory);
            end if;
         end if;
         Landin.Platform.Add (List, "-fuse-ld=" & (if Linker /= ""
                                                   then Linker else "lld"));
         return List;
      end if;
      --  A static Linux executable is the program alone.  No C
      --  runtime object, no C library and no dynamic loader: the process
      --  starts at platform/linux's `_landin_start`, at a fixed address.
      if Static then
         if Landin.Targets.Capabilities.Hosted_System_Of (Facts)
           /= Landin.Targets.Capabilities.Linux
         then
            raise Compiler_Defect with "a static link outside Linux";
         elsif not Libraries.Is_Empty or else not Directories.Is_Empty then
            raise Compiler_Defect with "a library in a static link";
         end if;
         Landin.Platform.Add (List, "-nostdlib");
         Landin.Platform.Add (List, "-static");
         Landin.Platform.Add (List, "-no-pie");
         Landin.Platform.Add (List, "-Wl,-e,_landin_start");
      end if;
      --  D524: where the libraries are, the command line's directories
      --  first, then the directives'; each is also where the executable
      --  looks at run time, in the same order, so a program linked against
      --  a shared library there starts where it was built.  `-Wl` splits
      --  its argument at commas, so a directory holding one is passed
      --  whole through `-Xlinker`.
      for Directory of Directories loop
         Landin.Platform.Add (List, "-L" & Directory);
      end loop;
      for Directory of Directories loop
         if (for some Byte of Directory => Byte = ',') then
            Landin.Platform.Add (List, "-Xlinker");
            Landin.Platform.Add (List, "-rpath");
            Landin.Platform.Add (List, "-Xlinker");
            Landin.Platform.Add (List, Directory);
         else
            Landin.Platform.Add (List, "-Wl,-rpath," & Directory);
         end if;
      end loop;
      Landin.Platform.Add (List, File_Operand (Assembly));
      if Full_Debug and then not Assembly_Is_Object and then
        Landin.Targets.Capabilities.Backend_For (Facts)
          = Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
      then
         Landin.Platform.Add (List, "-x");
         Landin.Platform.Add (List, "none");
      end if;
      --  D523: the driver resolves each library as it would for C, a
      --  shared library or an archive, so the C runtime's own libraries
      --  link as the driver links them.  Repeats matter to archives.
      for Library of Libraries loop
         Landin.Platform.Add (List, "-l" & Library);
      end loop;
      if Threads
        and then Landin.Targets.Capabilities.Hosted_System_Of (Facts)
          = Landin.Targets.Capabilities.FreeBSD
      then
         Landin.Platform.Add (List, "-lthr");
      end if;
      Landin.Platform.Add (List, "-o");
      Landin.Platform.Add (List, File_Operand (Output));

      if Linker /= "" then
         Landin.Platform.Add (List, "-fuse-ld=" & Linker);
      end if;

      if Build_Id /= "" and then
        Landin.Targets.Capabilities.Hosted_System_Of (Facts)
          in Landin.Targets.Capabilities.Linux
           | Landin.Targets.Capabilities.FreeBSD
      then
         Landin.Platform.Add (List, "-Wl,--build-id=0x" & Build_Id);
      end if;

      --  D475: FreeBSD's assembly keeps its private `.L` labels as local
      --  symbols, for the explicit link names spelled so (`-Wa,-L` below,
      --  and a driver's own), and its link discards every one of them, so
      --  that none sits at a routine's address in the image a debugger
      --  names frames from.  An explicit `.L` link name is global and kept.
      if Landin.Targets.Capabilities.Hosted_System_Of (Facts)
        = Landin.Targets.Capabilities.FreeBSD
      then
         Landin.Platform.Add (List, "-Wl,--discard-locals");
      end if;

      --  The assembler refuses what the level lacks, at every level, the
      --  baseline included, so an assembly block cannot use more than the
      --  build assumed.  On Linux, above baseline the linker also marks the
      --  executable with the level in its GNU property note, which the
      --  dynamic loader checks against the processor it is started on; the
      --  baseline is what every x86-64 processor has, and needs no mark.
      if Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.X86_64_ELF
      then
         if Landin.Targets.Capabilities.Hosted_System_Of (Facts)
           = Landin.Targets.Capabilities.FreeBSD
         then
            List.Append ("-fno-integrated-as");
         end if;
         --  Every routine and datum occupies its own input section.  Drop a
         --  library routine when no retained code or C object uses it.
         Landin.Platform.Add (List, "-Wl,--gc-sections");
         Landin.Platform.Add
           (List, "-Wa,-march=" & X86_Assembler_Architecture (Level));
         if not Is_Baseline (Level, Facts)
           and then Landin.Targets.Capabilities.Hosted_System_Of (Facts)
             = Landin.Targets.Capabilities.Linux
         then
            --  GNU properties encode psABI levels only. The static
            --  entry checks the additional CPUID bits separately.
            Landin.Platform.Add
              (List, "-Wl,-z," & (if Levels.Has (Level, Levels.Aesni)
                                  then "x86-64-v3" else Levels.Name (Level)));
         end if;
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.RV64_ELF
      then
         Landin.Platform.Add (List, "-march=" & Levels.Name (Level));
         Landin.Platform.Add (List, "-mabi=lp64d");
         Landin.Platform.Add (List, "-Wa,--fatal-warnings");
         Landin.Platform.Add (List, "-Wl,--gc-sections");
      elsif Landin.Targets.Capabilities.Backend_For (Facts)
        = Landin.Targets.Capabilities.Arm64_ELF
      then
         --  The GNU assembler takes Arm's own level names.  An arm64
         --  executable carries no level note for the loader to check.
         --  Every routine and datum occupies its own input section.
         Landin.Platform.Add (List, "-Wl,--gc-sections");
         Landin.Platform.Add
           (List, (if Landin.Targets.Capabilities.Hosted_System_Of (Facts)
                       = Landin.Targets.Capabilities.FreeBSD
                   then "-march=" else "-Wa,-march=") & Levels.Name (Level));
         if Landin.Targets.Capabilities.Hosted_System_Of (Facts)
           = Landin.Targets.Capabilities.FreeBSD
         then
            --  Foreign .L names are public symbols, not disposable labels.
            Landin.Platform.Add (List, "-Wa,-L");
         end if;
      end if;

      return List;
   end Link_Arguments;

   function Link_Settings
     (Facts : Landin.Targets.Target_Facts; Static : Boolean)
      return Landin.Platform.Path_List
   is
      Triplet : constant String :=
        Landin.Targets.Capabilities.Triplet (Facts);
      Dash : constant Natural := Ada.Strings.Fixed.Index (Triplet, "-");
      Result : Landin.Platform.Path_List;
   begin
      if Static
        and then not Landin.Targets.Is_Firmware (Facts)
        and then Landin.Targets.Capabilities.Hosted_System_Of (Facts)
          = Landin.Targets.Capabilities.Linux
        and then Dash > Triplet'First
      then
         --  The suffix is Nix's triple for the machine,
         --  `MACHINE-unknown-linux-gnu`, its dashes underscores.
         Result.Append
           ("NIX_DONT_SET_RPATH_" & Triplet (Triplet'First .. Dash - 1)
            & "_unknown_linux_gnu=1");
      end if;
      return Result;
   end Link_Settings;

end Landin.Backend.Toolchain;
