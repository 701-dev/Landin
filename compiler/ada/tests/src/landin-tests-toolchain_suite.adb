--  How a target names its toolchain, and what [1970] requires of an entry.
--
--  These cases read command lines and never run one.  What this compiler
--  owns is the argv it hands a driver; whether that driver then assembles
--  and links is the driver's business, in the same way nothing here asserts
--  that GNU as understands `@function`.  The one case that runs a real
--  toolchain is the runtime fixture, and it is the only place a process is
--  started.

with Ada.Strings.Fixed;
with Landin.Backend.Entry_Point;
with Landin.Backend.Toolchain;
with Landin.IR;
with Landin.Platform;
with Landin.Source;
with Landin.Stages.Checking;
with Landin.Stages.Configuration;
with Landin.Stages.Lowering;
with Landin.Stages.Resolution;
with Landin.Stages.Syntax;
with Landin.Targets;
with Landin.Targets.Capabilities;
with Landin.Targets.Levels;

package body Landin.Tests.Toolchain_Suite is

   use type Landin.IR.Item_Id;
   use type Landin.Source.Source_Id;
   use type Landin.Targets.Capabilities.Backend_Kind;

   Frontend : aliased Landin.Stages.Syntax.Instance;
   Names    : aliased Landin.Stages.Resolution.Instance;
   Configurer : aliased Landin.Stages.Configuration.Instance;
   Checker  : aliased Landin.Stages.Checking.Instance;
   Lowerer  : aliased Landin.Stages.Lowering.Instance;

   LF : constant Character := Character'Val (10);

   --  What a link at x86-64's default level, x86-64-v3, ends with (D5154).
   X86_Default_Link : constant String :=
     "-Wa,-march=generic64+cx16+lahf_sahf+popcnt+sse3+ssse3+sse4.1"
     & "+sse4.2+avx+avx2+bmi+bmi2+f16c+fma+lzcnt+movbe+xsave" & LF
     & "-Wl,-z,x86-64-v3" & LF;

   procedure Lower
     (Work : in out Landin.Stages.Compilation;
      Text : String;
      Ran  : out Natural);

   procedure Lower
     (Work : in out Landin.Stages.Compilation;
      Text : String;
      Ran  : out Natural)
   is
      Order   : Landin.Stages.Pipeline;
      Written : constant Landin.Source.Source_Id :=
        Landin.Stages.Add_Source (Work, "entry.ldn", Text);
   begin
      pragma Assert (Written /= Landin.Source.No_Source);
      Landin.Stages.Append (Order, Frontend'Access);
         Landin.Stages.Append (Order, Configurer'Access);
      Landin.Stages.Append (Order, Names'Access);
      Landin.Stages.Append (Order, Checker'Access);
      Landin.Stages.Append (Order, Lowerer'Access);
      Ran := Landin.Stages.Run (Order, Work);
   end Lower;

   ------------------------------------------------------------------
   --  The triplet, and the driver it names
   ------------------------------------------------------------------

   --  Measured in the pinned image rather than recalled: the GNAT this
   --  repository pins installs itself as `x86_64-pc-linux-gnu-gcc` there.
   --  A target whose backend is No_Backend has no triplet, which is the
   --  postcondition on Triplet stated as a case.
   procedure A_Target_Names_Its_Toolchain
     (Item : in out Landin.Testing.Context);

   procedure A_Target_Names_Its_Toolchain
     (Item : in out Landin.Testing.Context) is
   begin
      Landin.Testing.Check_Equal
        (Item,
         Landin.Targets.Capabilities.Triplet (Landin.Targets.Linux_X86_64),
         "x86_64-pc-linux-gnu",
         "the first target carries the triplet its toolchain uses");

      Landin.Testing.Check_Equal
        (Item,
         Landin.Backend.Toolchain.Driver_For
           (Landin.Targets.Linux_X86_64, ""),
         "x86_64-pc-linux-gnu-gcc",
         "the driver is the triplet with the GNU convention's suffix");

      Landin.Testing.Check_Equal
        (Item,
         Landin.Backend.Toolchain.Driver_For
           (Landin.Targets.Linux_Arm64, ""),
         "aarch64-linux-gnu-gcc",
         "Linux arm64's driver is the name the pinned aarch64 GNAT has");

      Landin.Testing.Check_Equal
        (Item, Landin.Backend.Toolchain.Driver_For
           (Landin.Targets.FreeBSD_X86_64, ""),
         "x86_64-unknown-freebsd14.4-clang",
         "FreeBSD x86-64 selects a sysroot-aware Clang driver");
      Landin.Testing.Check_Equal
        (Item, Landin.Backend.Toolchain.Driver_For
           (Landin.Targets.FreeBSD_Arm64, ""),
         "aarch64-unknown-freebsd14.4-clang",
         "FreeBSD arm64 selects a sysroot-aware Clang driver");

      Landin.Testing.Check_Equal
        (Item,
         Landin.Targets.Capabilities.Triplet (Landin.Targets.Synthetic_32),
         "",
         "a target with no backend names no toolchain");

      Landin.Testing.Check
        (Item,
         Landin.Targets.Capabilities.Backend_For
           (Landin.Targets.Synthetic_32)
         = Landin.Targets.Capabilities.No_Backend,
         "and that is the same fact its backend column states");

      Landin.Testing.Check_Equal
        (Item,
         Landin.Backend.Toolchain.Driver_For
           (Landin.Targets.Synthetic_32, ""),
         "",
         "so no driver can be named for it");
   end A_Target_Names_Its_Toolchain;

   --  A host that spells its triplet another way -- Debian's
   --  `x86_64-linux-gnu`, LLVM's `x86_64-unknown-linux-gnu` -- says so
   --  rather than being guessed at, which is why no alias table exists.
   procedure A_Named_Toolchain_Overrides_The_Convention
     (Item : in out Landin.Testing.Context);

   procedure A_Named_Toolchain_Overrides_The_Convention
     (Item : in out Landin.Testing.Context) is
   begin
      Landin.Testing.Check_Equal
        (Item,
         Landin.Backend.Toolchain.Driver_For
           (Landin.Targets.Linux_X86_64, "x86_64-linux-gnu-gcc"),
         "x86_64-linux-gnu-gcc",
         "a named toolchain wins over the triplet");

      --  A named tool remains a request spelling. It does not enable a
      --  backend or its linker argument policy for an unsupported target.
      Landin.Testing.Check_Equal
        (Item,
         Landin.Backend.Toolchain.Driver_For
           (Landin.Targets.Synthetic_32, "zig"),
         "zig",
         "and a target with no triplet can still be given one");
   end A_Named_Toolchain_Overrides_The_Convention;

   ------------------------------------------------------------------
   --  The command line
   ------------------------------------------------------------------

   --  mold is why `--linker` exists, and its own README is why it is a
   --  pass-through: all three documented ways to use it go through a
   --  compiler driver, because the crt objects and the dynamic loader's
   --  path live there.  So selecting a linker adds one argument and
   --  changes nothing else about the invocation.
   procedure A_Linker_Is_Passed_Through_The_Driver
     (Item : in out Landin.Testing.Context);

   procedure A_Linker_Is_Passed_Through_The_Driver
     (Item : in out Landin.Testing.Context)
   is
      Plain : constant Landin.Platform.Path_List :=
        Landin.Backend.Toolchain.Link_Arguments
          ("main.s", "main", "", Facts => Landin.Targets.Linux_X86_64);
      Molded : constant Landin.Platform.Path_List :=
        Landin.Backend.Toolchain.Link_Arguments
          ("main.s", "main", "mold", Facts => Landin.Targets.Linux_X86_64);
   begin
      --  Joined terminates every element, so the expectation does too.
      Landin.Testing.Check_Equal
        (Item, Natural (Plain.Length), 6,
         "six arguments and no more, the level's note the sixth");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined (Plain),
         "main.s" & LF & "-o" & LF & "main" & LF
         & "-Wl,--gc-sections" & LF & X86_Default_Link,
         "the plain invocation collects unused sections at the level");

      Landin.Testing.Check_Equal
        (Item, Natural (Molded.Length), 7, "the linker adds exactly one");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined (Molded),
         "main.s" & LF & "-o" & LF & "main" & LF & "-fuse-ld=mold" & LF
         & "-Wl,--gc-sections" & LF & X86_Default_Link,
         "a named linker becomes -fuse-ld= and nothing else moves");
   end A_Linker_Is_Passed_Through_The_Driver;

   --  A static Linux link names no C runtime object, no C library
   --  and no dynamic loader, and enters at platform/linux's `_landin_start`;
   --  every Linux architecture spells it alike before the assembly operand,
   --  and the libc link keeps the invocation it had.
   procedure A_Static_Linux_Link_Has_No_C_Runtime
     (Item : in out Landin.Testing.Context);

   procedure A_Static_Linux_Link_Has_No_C_Runtime
     (Item : in out Landin.Testing.Context)
   is
      Prefix : constant String :=
        "-nostdlib" & LF & "-static" & LF & "-no-pie" & LF
        & "-Wl,-e,_landin_start" & LF & "main.s" & LF & "-o" & LF
        & "main" & LF;
   begin
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", Facts => Landin.Targets.Linux_X86_64,
               Static => True)),
         Prefix & "-Wl,--gc-sections" & LF & X86_Default_Link,
         "x86-64 links statically and collects unused sections");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", Facts => Landin.Targets.Linux_Arm64,
               Static => True)),
         Prefix & "-Wl,--gc-sections" & LF & "-Wa,-march=armv8-a" & LF,
         "arm64 links statically and collects unused sections too");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", Facts => Landin.Targets.Linux_RV64,
               Static => True)),
         Prefix & "-march=rv64gc" & LF & "-mabi=lp64d" & LF
         & "-Wa,--fatal-warnings" & LF & "-Wl,--gc-sections" & LF,
         "RV64 links statically with its own ABI options");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", Facts => Landin.Targets.Linux_Arm64,
               Static => False)),
         "main.s" & LF & "-o" & LF & "main" & LF
         & "-Wl,--gc-sections" & LF & "-Wa,-march=armv8-a" & LF,
         "the libc link of arm64 collects unreached sections too");
   end A_Static_Linux_Link_Has_No_C_Runtime;

   --  D4680: a static Linux link tells a Nix linker wrapper, by the name
   --  its suffix gives the target, not to search for run paths; a dynamic
   --  link, one of another system and a firmware link tell it nothing.
   procedure Only_A_Static_Linux_Link_Skips_The_Run_Path_Search
     (Item : in out Landin.Testing.Context);

   procedure Only_A_Static_Linux_Link_Skips_The_Run_Path_Search
     (Item : in out Landin.Testing.Context)
   is
      function Settings
        (Facts : Landin.Targets.Target_Facts; Static : Boolean)
         return String
      is (Landin.Platform.Joined
            (Landin.Backend.Toolchain.Link_Settings (Facts, Static)));
   begin
      Landin.Testing.Check_Equal
        (Item, Settings (Landin.Targets.Linux_X86_64, True),
         "NIX_DONT_SET_RPATH_x86_64_unknown_linux_gnu=1" & LF,
         "a static x86-64 link names the native wrapper's suffix");
      Landin.Testing.Check_Equal
        (Item, Settings (Landin.Targets.Linux_Arm64, True),
         "NIX_DONT_SET_RPATH_aarch64_unknown_linux_gnu=1" & LF,
         "a static arm64 link names the arm64 wrapper's suffix");
      Landin.Testing.Check_Equal
        (Item, Settings (Landin.Targets.Linux_RV64, True),
         "NIX_DONT_SET_RPATH_riscv64_unknown_linux_gnu=1" & LF,
         "a static RV64 link names the RV64 wrapper's suffix");
      Landin.Testing.Check_Equal
        (Item, Settings (Landin.Targets.Linux_X86_64, False), "",
         "a dynamic link keeps the wrapper's run paths");
      Landin.Testing.Check_Equal
        (Item, Settings (Landin.Targets.FreeBSD_X86_64, False), "",
         "a FreeBSD link sets nothing");
      Landin.Testing.Check_Equal
        (Item, Settings (Landin.Targets.Cortex_M, True), "",
         "a firmware link sets nothing");
   end Only_A_Static_Linux_Link_Skips_The_Run_Path_Search;

   --  D2188/D2189: a Windows executable links kernel32 and no C runtime,
   --  starts at platform/windows' entry, reserves an eight-megabyte stack
   --  and links with LLD through llvm-mingw's driver name.
   procedure A_Windows_Link_Has_No_C_Runtime
     (Item : in out Landin.Testing.Context);

   procedure A_Windows_Link_Has_No_C_Runtime
     (Item : in out Landin.Testing.Context)
   is
      Libraries : Landin.Platform.Path_List;
   begin
      Libraries.Append ("kernel32");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", Libraries => Libraries,
               Facts => Landin.Targets.Windows_X86_64)),
         "-nostdlib" & LF & "-Wl,-e,_landin_start" & LF
         & "-Wl,--stack,8388608" & LF & "-Wl,--gc-sections" & LF
         & "-Wl,-Xlink=-Brepro" & LF & "main.s" & LF & "-lkernel32" & LF
         & "-o" & LF & "main" & LF
         & "-fuse-ld=lld" & LF,
         "Windows links kernel32 alone, through LLD");
      --  D2289: source debugging links the PDB beside the image, which
      --  the image names by its file name alone.
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "out/main.exe", "", Libraries => Libraries,
               Facts => Landin.Targets.Windows_X86_64,
               Level => Landin.Targets.Levels.Default_Level
                 (Landin.Targets.Windows_X86_64),
               Full_Debug => True,
               Compilation_Directory => "/home/a,b")),
         "-nostdlib" & LF & "-Wl,-e,_landin_start" & LF
         & "-Wl,--stack,8388608" & LF & "-Wl,--gc-sections" & LF
         & "-Wl,-Xlink=-Brepro" & LF & "main.s" & LF & "-lkernel32" & LF
         & "-o" & LF & "out/main.exe"
         & LF & "-Wl,--pdb=out/main.pdb" & LF
         & "-Wl,-Xlink=/pdbaltpath:%_PDB%" & LF
         --  D2486: the object under a fixed name where the link runs, and
         --  the compilation directory in that one's place, whole.
         & "-save-temps=cwd" & LF & "-Xlinker" & LF
         & "-Xlink=/pdbsourcepath:/home/a,b" & LF
         & "-fuse-ld=lld" & LF,
         "source debugging links a PDB beside the image, reproducibly");
      Landin.Testing.Check_Equal
        (Item, Landin.Backend.Toolchain.PDB_Path ("main"), "main.pdb",
         "an image named without .exe has its PDB after its name");
      --  D2485: llvm-mingw's driver adds `.exe` to a name without an
      --  extension, and Microsoft's Clang does not.
      Landin.Testing.Check
        (Item, Landin.Backend.Toolchain.Linked_Image
           ("out/main", Landin.Targets.Windows_X86_64, "") = "out/main.exe"
         and then Landin.Backend.Toolchain.Linked_Image
           ("out.d/main", Landin.Targets.Windows_Arm64,
            "aarch64-w64-mingw32-clang") = "out.d/main.exe"
         and then Landin.Backend.Toolchain.Linked_Image
           ("out/main.exe", Landin.Targets.Windows_X86_64, "")
             = "out/main.exe"
         and then Landin.Backend.Toolchain.Linked_Image
           ("main.bin", Landin.Targets.Windows_X86_64, "") = "main.bin"
         and then Landin.Backend.Toolchain.Linked_Image
           ("main", Landin.Targets.Windows_X86_64,
            "x86_64-pc-windows-msvc-clang") = "main"
         and then Landin.Backend.Toolchain.Linked_Image
           ("main", Landin.Targets.Linux_X86_64, "") = "main",
         "the MinGW link of a name without an extension writes NAME.exe");
      Landin.Testing.Check_Equal
        (Item, Landin.Backend.Toolchain.Driver_For
           (Landin.Targets.Windows_X86_64, ""),
         "x86_64-w64-mingw32-clang", "Windows names llvm-mingw's driver");
   end A_Windows_Link_Has_No_C_Runtime;

   --  D2327: a driver named for Clang's MSVC target selects Microsoft's
   --  link, spelled for `link.exe` and `lld-link`, with the libraries as
   --  `NAME.lib`; a linker is passed only when one is named, and no other
   --  name, nor any other target, changes the policy.
   procedure A_Microsoft_Driver_Selects_Microsoft_Link
     (Item : in out Landin.Testing.Context);

   procedure A_Microsoft_Driver_Selects_Microsoft_Link
     (Item : in out Landin.Testing.Context)
   is
      Libraries : Landin.Platform.Path_List;
      Directories : Landin.Platform.Path_List;
      Facts : constant Landin.Targets.Target_Facts :=
        Landin.Targets.Windows_X86_64;
      Head : constant String :=
        "--target=x86_64-pc-windows-msvc" & LF & "-nostdlib" & LF
        & "-Wl,/ENTRY:_landin_start" & LF & "-Wl,/SUBSYSTEM:CONSOLE" & LF
        & "-Wl,/STACK:8388608" & LF & "-Wl,/NODEFAULTLIB" & LF
        & "-Wl,/OPT:REF" & LF & "-Wl,/INCREMENTAL:NO" & LF
        & "-Wl,/Brepro" & LF;
   begin
      Libraries.Append ("kernel32");
      Libraries.Append ("ws2_32");
      Directories.Append ("/sdk/lib");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main.exe", "", Libraries => Libraries,
               Facts => Facts, Level => Landin.Targets.Levels.Default_Level
                 (Facts),
               Directories => Directories,
               Driver => "/opt/llvm/bin/x86_64-pc-windows-msvc-clang")),
         Head & "-L/sdk/lib" & LF & "main.s" & LF & "-lkernel32" & LF
         & "-lws2_32" & LF & "-o" & LF & "main.exe" & LF
         & "-fuse-ld=link" & LF,
         "Microsoft's link names Visual Studio's link.exe");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main.exe", "lld", Facts => Facts,
               Level => Landin.Targets.Levels.Default_Level (Facts),
               Driver => "C:\LLVM\bin\X86_64-PC-Windows-MSVC-Clang.EXE")),
         Head & "main.s" & LF & "-o" & LF & "main.exe" & LF
         & "-fuse-ld=lld" & LF,
         "a Windows path and case still select it, and lld is lld-link");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main.exe", "", Facts => Facts, Full_Debug => True,
               Level => Landin.Targets.Levels.Default_Level (Facts),
               Driver => "x86_64-pc-windows-msvc-clang")),
         Head & "main.s" & LF & "-o" & LF & "main.exe" & LF
         & "-Wl,/DEBUG" & LF & "-Wl,/PDB:main.pdb" & LF
         & "-Wl,/PDBALTPATH:%_PDB%" & LF & "-save-temps=cwd" & LF
         & "-fuse-ld=link" & LF,
         "a full-debug Microsoft link writes the PDB beside the image");
      --  D2486: `lld-link` is told the fixed directory, and `link.exe`,
      --  which has no such option, is not.
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main.exe", "/opt/llvm/bin/lld", Facts => Facts,
               Full_Debug => True,
               Level => Landin.Targets.Levels.Default_Level (Facts),
               Driver => "x86_64-pc-windows-msvc-clang",
               Compilation_Directory => "/home/a")),
         Head & "main.s" & LF & "-o" & LF & "main.exe" & LF
         & "-Wl,/DEBUG" & LF & "-Wl,/PDB:main.pdb" & LF
         & "-Wl,/PDBALTPATH:%_PDB%" & LF & "-save-temps=cwd" & LF
         & "-Xlinker" & LF & "/PDBSOURCEPATH:/home/a" & LF
         & "-fuse-ld=/opt/llvm/bin/lld" & LF,
         "a full-debug lld-link link names the compilation directory");
      Landin.Testing.Check
        (Item, not Landin.Backend.Toolchain.Microsoft_Link
           (Facts, "x86_64-w64-mingw32-clang")
         and then not Landin.Backend.Toolchain.Microsoft_Link (Facts, "")
         and then not Landin.Backend.Toolchain.Microsoft_Link
           (Facts, "/opt/x86_64-pc-windows-msvc/bin/clang")
         and then not Landin.Backend.Toolchain.Microsoft_Link
           (Landin.Targets.Linux_X86_64, "x86_64-pc-windows-msvc-clang"),
         "only the driver's own name, on Windows, selects it");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Library_Files
              (Facts, "ws2_32", "x86_64-pc-windows-msvc-clang")),
         "ws2_32.lib" & LF, "Microsoft's link looks for NAME.lib alone");
      Landin.Testing.Check
        (Item, Ada.Strings.Fixed.Index
           (Landin.Backend.Toolchain.Install_Advice
              (Facts, "x86_64-pc-windows-msvc-clang", False),
            "--linker=lld") > 0,
         "a missing Microsoft driver's advice names lld-link's route");
      --  D2387: the same selection on windows-arm64, whose Clang target
      --  is the arm64 one.
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main.exe", "", Libraries => Libraries,
               Facts => Landin.Targets.Windows_Arm64,
               Level => Landin.Targets.Levels.Default_Level
                 (Landin.Targets.Windows_Arm64),
               Driver => "aarch64-pc-windows-msvc-clang.exe")),
         "--target=aarch64-pc-windows-msvc"
         & Head (Head'First + 31 .. Head'Last) & "main.s" & LF
         & "-lkernel32" & LF & "-lws2_32" & LF & "-o" & LF & "main.exe"
         & LF & "-fuse-ld=link" & LF,
         "windows-arm64's Microsoft link targets aarch64-pc-windows-msvc");
      Landin.Testing.Check
        (Item, Landin.Backend.Toolchain.Microsoft_Link
           (Landin.Targets.Windows_Arm64, "aarch64-pc-windows-msvc-clang")
         and then Ada.Strings.Fixed.Index
           (Landin.Backend.Toolchain.Install_Advice
              (Landin.Targets.Windows_Arm64,
               "aarch64-pc-windows-msvc-clang", False),
            "a Clang for aarch64-pc-windows-msvc") > 0
         and then Ada.Strings.Fixed.Index
           (Landin.Backend.Toolchain.Install_Advice
              (Facts, "x86_64-pc-windows-msvc-clang", False),
            "a Clang for x86_64-pc-windows-msvc") > 0,
         "each architecture's advice names its own Clang target");
   end A_Microsoft_Driver_Selects_Microsoft_Link;

   --  D660: an RV32 level reaches GCC as its ISA string with Zicsr and
   --  Zifencei and the soft-float ILP32 ABI, which together select the
   --  rv32imc or rv32imac multilib, and the firmware link is Cortex-M's
   --  apart from those: no start files, libgcc, a collected image, no
   --  build ID and the derived script.
   procedure RV32_Names_Its_Level_And_ABI
     (Item : in out Landin.Testing.Context);

   procedure RV32_Names_Its_Level_And_ABI
     (Item : in out Landin.Testing.Context)
   is
      package L renames Landin.Targets.Levels;
      RV32 : constant Landin.Targets.Target_Facts := Landin.Targets.RV32;
   begin
      Landin.Testing.Check_Equal
        (Item, Landin.Backend.Toolchain.Driver_For (RV32, ""),
         "riscv64-elf-gcc",
         "RV32 selects the pinned riscv64-elf driver");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Assemble_Arguments
              ("p.s", "p.o", RV32, Level => L.Default_Level (RV32))),
         "-march=rv32imc_zicsr_zifencei" & LF & "-mabi=ilp32" & LF
         & "-Wa,--fatal-warnings" & LF & "-x" & LF & "assembler" & LF
         & "-c" & LF & "p.s" & LF & "-o" & LF & "p.o" & LF,
         "rv32imc assembles with fatal warnings and no A extension");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("p.s", "p", "", Facts => RV32,
               Level => L.Level_Named (RV32, "rv32imac"))),
         "-march=rv32imac_zicsr_zifencei" & LF & "-mabi=ilp32" & LF
         & "-nostdlib" & LF & "-nostartfiles" & LF & "-nodefaultlibs" & LF
         & "p.o" & LF & "-lgcc" & LF
         & "-Xlinker" & LF & "--gc-sections" & LF
         & "-Xlinker" & LF & "--build-id=none" & LF
         & "-Xlinker" & LF & "--emit-relocs" & LF
         & "-Xlinker" & LF & "-T" & LF & "-Xlinker" & LF & "p.ld" & LF
         & "-Xlinker" & LF & "-Map" & LF & "-Xlinker" & LF & "p.map" & LF
         & "-o" & LF & "p" & LF,
         "rv32imac links its object alone against libgcc by the script");
   end RV32_Names_Its_Level_And_ABI;

   ------------------------------------------------------------------
   --  [1970]'s entry
   ------------------------------------------------------------------

   --  D12 lists "treat the return's name as immaterial" among the
   --  alternatives it did not take, so each of the five conditions is
   --  asked, and each of these programs fails exactly one of them.
   procedure The_Hosted_Entry_Is_One_Shape
     (Item : in out Landin.Testing.Context);

   procedure The_Hosted_Entry_Is_One_Shape
     (Item : in out Landin.Testing.Context)
   is
      procedure Check_Entry (Text : String; Found : Boolean; Why : String);

      procedure Check_Entry (Text : String; Found : Boolean; Why : String) is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         Ran  : Natural;
      begin
         Lower (Work, Text, Ran);
         Landin.Testing.Check
           (Item, not Landin.Stages.Failed (Work),
            "the program is accepted: " & Why);
         Landin.Testing.Check
           (Item,
            (Landin.Backend.Entry_Point.Hosted_Main
               (Landin.Stages.Code (Work).all,
                Landin.Stages.Meanings (Work).all,
                Landin.Stages.Modules (Work).all,
                Landin.Stages.Identities (Work).all)
             /= Landin.IR.No_Item) = Found,
            Why);
      end Check_Entry;
   begin
      Check_Entry
        ("public main: () -> (code: i32) =" & LF
         & "    code = 0" & LF & "end main" & LF,
         True, "[1970]'s shape is the entry");

      Check_Entry
        ("main: () -> (code: i32) =" & LF
         & "    code = 0" & LF & "end main" & LF,
         False, "a main that is not public is not an entry");

      Check_Entry
        ("public start: () -> (code: i32) =" & LF
         & "    code = 0" & LF & "end start" & LF,
         False, "a public routine not named main is not an entry");

      Check_Entry
        ("public main: () -> (status: i32) =" & LF
         & "    status = 0" & LF & "end main" & LF,
         False, "the named return must be `code`");

      Check_Entry
        ("public main: () -> (code: u32) =" & LF
         & "    code = 0" & LF & "end main" & LF,
         False, "the named return must be i32");

      Check_Entry
        ("public main: (n: i32) -> (code: i32) =" & LF
         & "    code = n" & LF & "end main" & LF,
         False, "[1970]'s entry takes no arguments");
   end The_Hosted_Entry_Is_One_Shape;

   --  Pure argv construction: these path spellings are never executed or
   --  created. Filesystem identity is unchanged by the native './' prefix.
   procedure File_Operands_Keep_Their_Identity
     (Item : in out Landin.Testing.Context);

   procedure File_Operands_Keep_Their_Identity
     (Item : in out Landin.Testing.Context)
   is
      Libraries : Landin.Platform.Path_List;

      procedure Check
        (Assembly, Output, Expected_Assembly, Expected_Output : String);

      procedure Check
        (Assembly, Output, Expected_Assembly, Expected_Output : String)
      is
         Args : constant Landin.Platform.Path_List :=
           Landin.Backend.Toolchain.Link_Arguments
             (Assembly, Output, "mold", "a1b2", Libraries,
              Landin.Targets.Linux_X86_64);
      begin
         Landin.Testing.Check_Equal
           (Item, Natural (Args.Length), 10,
            "file spelling adds no argument or response-file expansion");
         Landin.Testing.Check_Equal
           (Item, Landin.Platform.Joined (Args),
            Expected_Assembly & LF & "-lsupport" & LF
            & "-lsupport" & LF & "-o" & LF & Expected_Output & LF
            & "-fuse-ld=mold" & LF & "-Wl,--build-id=0xa1b2" & LF
            & "-Wl,--gc-sections" & LF & X86_Default_Link,
            "literal paths preserve ordered libraries and driver options");
      end Check;
   begin
      Landin.Platform.Add (Libraries, "support");
      Landin.Platform.Add (Libraries, "support");
      Check ("-notes.s", "-notes", "./-notes.s", "./-notes");
      Check ("@notes.s", "@notes", "./@notes.s", "./@notes");
      Check ("./-notes.s", "./@notes", "./-notes.s", "./@notes");
      Check ("/tmp/-notes.s", "/tmp/@notes", "/tmp/-notes.s", "/tmp/@notes");
      Check ("sub dir/-notes.s", "sub dir/@notes",
             "sub dir/-notes.s", "sub dir/@notes");
      Check ("notes.s", "notes", "notes.s", "notes");

      --  Linux arm64 takes the Linux archive spelling and build identity,
      --  and holds its assembler to the level, the baseline included.
      declare
         Args : constant Landin.Platform.Path_List :=
           Landin.Backend.Toolchain.Link_Arguments
             ("main.s", "main", "", "a1b2", Libraries,
              Landin.Targets.Linux_Arm64,
              Level => Landin.Targets.Levels.Level_Named
                (Landin.Targets.Linux_Arm64, "armv8.1-a"));
      begin
         Landin.Testing.Check_Equal
           (Item, Landin.Platform.Joined (Args),
            "main.s" & LF & "-lsupport" & LF
            & "-lsupport" & LF & "-o" & LF & "main" & LF
            & "-Wl,--build-id=0xa1b2" & LF & "-Wl,--gc-sections" & LF
            & "-Wa,-march=armv8.1-a" & LF,
            "Linux arm64 links as Linux and assembles at its level");
         Landin.Testing.Check_Equal
           (Item, Landin.Platform.Joined
              (Landin.Backend.Toolchain.Link_Arguments
                 ("main.s", "main", "",
                  Facts => Landin.Targets.Linux_Arm64)),
            "main.s" & LF & "-o" & LF & "main" & LF
            & "-Wl,--gc-sections" & LF & "-Wa,-march=armv8-a" & LF,
            "the arm64 baseline is named to the assembler too");
      end;
      --  FreeBSD shares ELF transport, with its Clang assembler interface.
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", "a1b2", Libraries,
               Landin.Targets.FreeBSD_X86_64,
               Level => Landin.Targets.Levels.Level_Named
                 (Landin.Targets.FreeBSD_X86_64, "x86-64-v3"))),
         "main.s" & LF & "-lsupport" & LF & "-lsupport" & LF
         & "-o" & LF & "main" & LF & "-Wl,--build-id=0xa1b2" & LF
         & "-Wl,--discard-locals" & LF & "-fno-integrated-as" & LF
         & "-Wl,--gc-sections" & LF
         & "-Wa,-march=generic64+cx16+lahf_sahf+popcnt+sse3+ssse3"
         & "+sse4.1+sse4.2+avx+avx2+bmi+bmi2+f16c+fma+lzcnt+movbe"
         & "+xsave" & LF,
         "FreeBSD x86 uses GNU as, discards local labels and makes"
         & " no Linux loader level promise");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", "a1b2", Libraries,
               Landin.Targets.FreeBSD_Arm64,
               Level => Landin.Targets.Levels.Level_Named
                 (Landin.Targets.FreeBSD_Arm64, "armv8.1-a"))),
         "main.s" & LF & "-lsupport" & LF & "-lsupport" & LF
         & "-o" & LF & "main" & LF & "-Wl,--build-id=0xa1b2" & LF
         & "-Wl,--discard-locals" & LF
         & "-Wl,--gc-sections" & LF & "-march=armv8.1-a" & LF & "-Wa,-L"
         & LF,
         "FreeBSD arm64 preserves public dot names, discards local labels"
         & " and constrains Clang");
   end File_Operands_Keep_Their_Identity;

   --  D523/D524/D525: each library is the driver's -lNAME after the
   --  assembly, on every hosted target; each directory is -LDIR and the
   --  runtime path before it, in the order given; and a failed link's
   --  library is looked for as the target's linker would name it.
   procedure Libraries_And_Directories_Reach_The_Driver
     (Item : in out Landin.Testing.Context);

   procedure Libraries_And_Directories_Reach_The_Driver
     (Item : in out Landin.Testing.Context)
   is
      Libraries, Directories : Landin.Platform.Path_List;
   begin
      Libraries.Append ("raylib");
      Libraries.Append ("m");
      Directories.Append ("/work/vendor");
      Directories.Append ("/work/game/lib");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", "", Libraries,
               Landin.Targets.Linux_X86_64,
               Directories => Directories)),
         "-L/work/vendor" & LF & "-L/work/game/lib" & LF
         & "-Wl,-rpath,/work/vendor" & LF & "-Wl,-rpath,/work/game/lib" & LF
         & "main.s" & LF & "-lraylib" & LF & "-lm" & LF
         & "-o" & LF & "main" & LF
         & "-Wl,--gc-sections" & LF & X86_Default_Link,
         "Linux names each directory, its runtime path, then each library");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", "", Libraries,
               Landin.Targets.Darwin_Arm64,
               Directories => Directories)),
         "-arch" & LF & "arm64" & LF & "-Wl,-dead_strip" & LF
         & "-L/work/vendor" & LF & "-L/work/game/lib" & LF
         & "-Wl,-rpath,/work/vendor" & LF & "-Wl,-rpath,/work/game/lib" & LF
         & "main.s" & LF & "-lraylib" & LF & "-lm" & LF
         & "-o" & LF & "main" & LF,
         "Darwin passes -lNAME as well, and no archive path it resolved");
      declare
         Comma : Landin.Platform.Path_List;
      begin
         Comma.Append ("/work/a,b");
         Landin.Testing.Check_Equal
           (Item, Landin.Platform.Joined
              (Landin.Backend.Toolchain.Link_Arguments
                 ("main.s", "main", "", "", Libraries,
                  Landin.Targets.FreeBSD_Arm64, Directories => Comma)),
            "-L/work/a,b" & LF & "-Xlinker" & LF & "-rpath" & LF
            & "-Xlinker" & LF & "/work/a,b" & LF
            & "main.s" & LF & "-lraylib" & LF & "-lm" & LF
            & "-o" & LF & "main" & LF & "-Wl,--discard-locals" & LF
            & "-Wl,--gc-sections" & LF & "-march=armv8-a" & LF & "-Wa,-L"
            & LF,
            "a directory -Wl would split at its comma is passed whole");
      end;
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Library_Files
              (Landin.Targets.Linux_Arm64, "raylib")),
         "libraylib.so" & LF & "libraylib.a" & LF,
         "an ELF link looks for the shared library, then the archive");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Library_Files
              (Landin.Targets.Darwin_Arm64, "raylib")),
         "libraylib.tbd" & LF & "libraylib.dylib" & LF & "libraylib.a" & LF,
         "Darwin looks for a stub and a dylib before the archive");
      --  D923: firmware links static archives alone, after its object and
      --  before libgcc, with the directories first and no runtime path.
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Link_Arguments
              ("main.s", "main", "", "", Libraries,
               Landin.Targets.Cortex_M,
               Directories => Directories)),
         "-mcpu=cortex-m0" & LF & "-mthumb" & LF & "-mfloat-abi=soft" & LF
         & "-mabi=aapcs" & LF & "-nostdlib" & LF & "-nostartfiles" & LF
         & "-nodefaultlibs" & LF & "-static" & LF
         & "-L/work/vendor" & LF & "-L/work/game/lib" & LF
         & "main.o" & LF & "-lraylib" & LF & "-lm" & LF & "-lgcc" & LF
         & "-Xlinker" & LF & "--gc-sections" & LF
         & "-Xlinker" & LF & "--build-id=none" & LF
         & "-Xlinker" & LF & "--emit-relocs" & LF
         & "-Xlinker" & LF & "-T" & LF & "-Xlinker" & LF & "main.ld" & LF
         & "-Xlinker" & LF & "-Map" & LF & "-Xlinker" & LF & "main.map" & LF
         & "-o" & LF & "main" & LF,
         "firmware links each archive statically between its object and"
         & " libgcc");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Library_Files
              (Landin.Targets.Cortex_M, "raylib")),
         "libraylib.a" & LF,
         "firmware looks for the archive alone");
   end Libraries_And_Directories_Reach_The_Driver;

   --  D810: a hosted ELF program's assembly names its own file symbol, so
   --  GNU ld does not name one after the driver's temporary object; Mach-O
   --  has none to name, and firmware links the object refine assembled.
   procedure A_Hosted_ELF_Program_Names_Its_File
     (Item : in out Landin.Testing.Context);

   procedure A_Hosted_ELF_Program_Names_Its_File
     (Item : in out Landin.Testing.Context)
   is
      type Facts_List is
        array (Positive range <>) of Landin.Targets.Target_Facts;
      Named : constant String :=
        Character'Val (9) & ".file ""landin""" & LF;
   begin
      for Facts of Facts_List'
        (Landin.Targets.Linux_X86_64, Landin.Targets.Linux_Arm64,
         Landin.Targets.Linux_RV64, Landin.Targets.FreeBSD_X86_64,
         Landin.Targets.FreeBSD_Arm64)
      loop
         Landin.Testing.Check_Equal
           (Item, Landin.Backend.Toolchain.File_Symbol (Facts), Named,
            Landin.Targets.Name (Facts) & " names its file symbol");
      end loop;
      for Facts of Facts_List'
        (Landin.Targets.Darwin_Arm64, Landin.Targets.Cortex_M,
         Landin.Targets.RV32, Landin.Targets.Synthetic_32)
      loop
         Landin.Testing.Check_Equal
           (Item, Landin.Backend.Toolchain.File_Symbol (Facts), "",
            Landin.Targets.Name (Facts) & " names none");
      end loop;
   end A_Hosted_ELF_Program_Names_Its_File;

   procedure Darwin_Debug_Objects_Name_Their_Output
     (Item : in out Landin.Testing.Context);

   procedure Darwin_Debug_Objects_Name_Their_Output
     (Item : in out Landin.Testing.Context)
   is
      Assemble : constant Landin.Platform.Path_List :=
        Landin.Backend.Toolchain.Assemble_Arguments
          ("input.s", "different.o", Landin.Targets.Darwin_Arm64,
           Debug => True, Level => Landin.Targets.Levels.Default_Level
             (Landin.Targets.Darwin_Arm64));
      Link : constant Landin.Platform.Path_List :=
        Landin.Backend.Toolchain.Link_Arguments
          ("different.o", "different", "",
           Facts => Landin.Targets.Darwin_Arm64, Full_Debug => True,
           Level => Landin.Targets.Levels.Default_Level
             (Landin.Targets.Darwin_Arm64), Assembly_Is_Object => True);
   begin
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined (Assemble),
         "-arch" & LF & "arm64" & LF & "-gdwarf-4" & LF & "-x" & LF
         & "assembler" & LF & "-c" & LF & "input.s" & LF & "-o" & LF
         & "different.o" & LF,
         "the assembler receives an explicit owned object output");
      Landin.Testing.Check
        (Item, Link.Contains ("different.o")
         and then not Link.Contains ("assembler")
         and then not Link.Contains ("-save-temps=obj"),
         "an object link cannot create an input-derived temporary object");
      Landin.Testing.Check_Equal
        (Item, Landin.Platform.Joined
           (Landin.Backend.Toolchain.Debug_Bundle_Arguments
              ("different", "different.dSYM")),
         "different" & LF & "-o" & LF & "different.dSYM" & LF,
         "dsymutil receives the reserved bundle output");
   end Darwin_Debug_Objects_Name_Their_Output;

   procedure Register (Into : in out Landin.Testing.Registry) is
   begin
      Landin.Testing.Register
        (Into, "toolchain", "Darwin debug objects name their output",
         Darwin_Debug_Objects_Name_Their_Output'Access);
      Landin.Testing.Register
        (Into, "toolchain", "a hosted ELF program names its file",
         A_Hosted_ELF_Program_Names_Its_File'Access);
      Landin.Testing.Register
        (Into, "toolchain", "file operands keep their identity",
         File_Operands_Keep_Their_Identity'Access);
      Landin.Testing.Register
        (Into, "toolchain", "libraries and directories reach the driver",
         Libraries_And_Directories_Reach_The_Driver'Access);
      Landin.Testing.Register
        (Into, "toolchain", "a target names its toolchain",
         A_Target_Names_Its_Toolchain'Access);
      Landin.Testing.Register
        (Into, "toolchain", "a named toolchain overrides the convention",
         A_Named_Toolchain_Overrides_The_Convention'Access);
      Landin.Testing.Register
        (Into, "toolchain", "a linker is passed through the driver",
         A_Linker_Is_Passed_Through_The_Driver'Access);
      Landin.Testing.Register
        (Into, "toolchain", "a static Linux link has no C runtime",
         A_Static_Linux_Link_Has_No_C_Runtime'Access);
      Landin.Testing.Register
        (Into, "toolchain",
         "only a static Linux link skips the run-path search",
         Only_A_Static_Linux_Link_Skips_The_Run_Path_Search'Access);
      Landin.Testing.Register
        (Into, "toolchain", "a Windows link has no C runtime",
         A_Windows_Link_Has_No_C_Runtime'Access);
      Landin.Testing.Register
        (Into, "toolchain", "a Microsoft driver selects Microsoft's link",
         A_Microsoft_Driver_Selects_Microsoft_Link'Access);
      Landin.Testing.Register
        (Into, "toolchain", "RV32 names its level and ABI",
         RV32_Names_Its_Level_And_ABI'Access);
      Landin.Testing.Register
        (Into, "toolchain", "the hosted entry is one shape",
         The_Hosted_Entry_Is_One_Shape'Access);
   end Register;

end Landin.Tests.Toolchain_Suite;
