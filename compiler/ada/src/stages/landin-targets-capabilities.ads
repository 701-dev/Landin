with Landin.Memory;
with Landin.Targets.Firmware;
with Landin.Targets.Levels;
--  Target backend availability.
--
--  This is a separate authority from Target_Facts: machine width and
--  alignment do not imply that the compiler has an object emitter or the
--  external tools needed to finish a program for that machine.
--
--  The triplet is here for that reason and not on Target_Facts, whose own
--  header says a description "says what the machine can hold and how it
--  must be aligned, and nothing about what a program may name".  A
--  toolchain's installed name is neither of those; it is exactly the
--  "external tools needed to finish a program" this package was created to
--  hold apart.

package Landin.Targets.Capabilities is

   --  Admitted source contracts, independent of instruction selection.
   --  The read-modify-writes, exchange, add and compare-exchange, are the
   --  one checking rule a level decides (D255, D690): RV32 admits them at
   --  a level with `a` and refuses them below it.  Every other operation
   --  and width is the target's alone, the same at each of its levels.
   function Memory_Access
     (Facts : Target_Facts; Level : Landin.Targets.Levels.Feature_Level;
      Op : Landin.Memory.Operation; Width : Scalar_Size) return Boolean
     with Pre => Landin.Targets.Levels.Belongs_To (Level, Facts);

   --  Whether some level of the target admits the access: what the
   --  target-neutral IR is held to, which no level reaches (D690), and
   --  what a register's volatile access needs, which no level changes.
   function Memory_Access_At_Some_Level
     (Facts : Target_Facts; Op : Landin.Memory.Operation;
      Width : Scalar_Size) return Boolean;

   --  The levels of the target that admit the access, comma separated, or
   --  "" when none does: what a refusal at another level offers instead.
   function Levels_Admitting
     (Facts : Target_Facts; Op : Landin.Memory.Operation;
      Width : Scalar_Size) return String;

   --  D3195: whether `compiler.square_root` of a float Width bytes wide,
   --  four or eight, is one instruction of the target's float unit at
   --  Level, Unit being a firmware description's: x86-64's `sqrtss` and
   --  `sqrtsd`, arm64's `fsqrt`, RISC-V's `fsqrt.s` and `fsqrt.d` at a
   --  level with F and D, and a Cortex-M unit's `vsqrt` at the precisions
   --  it has.  Xtensa's unit has no square root, and synthetic-32 has no
   --  float unit; the builtin is refused there, as on Cortex-M0 and RV32's
   --  levels, which have none, and `core/math` computes the root instead.
   function Square_Root
     (Facts : Target_Facts; Level : Landin.Targets.Levels.Feature_Level;
      Unit : Landin.Targets.Firmware.Float_Unit; Width : Scalar_Size)
      return Boolean
     with Pre => Landin.Targets.Levels.Belongs_To (Level, Facts);

   --  D5140: whether `compiler.fused_multiply_add` of floats Width bytes
   --  wide is one instruction of the target's float unit at Level: x86-64's
   --  `vfmadd231ss` and `vfmadd231sd` at a level with FMA (x86-64-v3),
   --  arm64's `fmadd`, RISC-V's `fmadd.s` and `fmadd.d` at a level with F
   --  and D, and a Cortex-M unit's `vfma` at the precisions it has.  Where
   --  Square_Root is False this is too.
   function Fused_Multiply_Add
     (Facts : Target_Facts; Level : Landin.Targets.Levels.Feature_Level;
      Unit : Landin.Targets.Firmware.Float_Unit; Width : Scalar_Size)
      return Boolean
     with Pre => Landin.Targets.Levels.Belongs_To (Level, Facts);

   --  D7981: whether `compiler.widen_half` and `compiler.narrow_half`
   --  between binary16 and a float Width bytes wide are one instruction of
   --  the target's float unit at Level: arm64's `fcvt`, from and to an
   --  `f32` or an `f64`, and x86-64's F16C `vcvtph2ps` and `vcvtps2ph` at a
   --  level with it (x86-64-v3), to and from an `f32` only, since rounding
   --  an `f64` through an `f32` would round twice.  Every other target
   --  converts in `numeric/reduced`: Cortex-M, whose half-precision
   --  instructions would change its firmware images, RISC-V without Zfh,
   --  Xtensa, WebAssembly and synthetic-32.
   function Half_Conversion
     (Facts : Target_Facts; Level : Landin.Targets.Levels.Feature_Level;
      Unit : Landin.Targets.Firmware.Float_Unit; Width : Scalar_Size)
      return Boolean
     with Pre => Landin.Targets.Levels.Belongs_To (Level, Facts);

   --  The critical section a program without an atomic access uses
   --  instead, as a refusal names it (D500, D690): the firmware platform
   --  module's, which masks the core's interrupts.  "" on a target with
   --  every access, which needs none.
   function Critical_Section (Facts : Target_Facts) return String;

   --  D450: whether the target's backend emits compiler.stack_prepare and
   --  compiler.stack_switch.  D450 admits both on every target with a
   --  native backend and neither on synthetic-32; each backend is enabled
   --  here once it emits them, and until then the checker refuses the two
   --  builtins on its targets as not yet emitted there.
   function Stack_Switching (Facts : Target_Facts) return Boolean;

   --  An ABI identity describes the intended boundary. Each implemented
   --  capability must be enabled explicitly; equal LP64 widths prove none.
   function C_Signatures (Facts : Target_Facts) return Boolean;
   function C_Records (Facts : Target_Facts) return Boolean;
   function C_Variadic_Calls (Facts : Target_Facts) return Boolean;

   type Object_Format is (No_Object_Format, ELF, Mach_O, COFF);
   function Object_Format_Of (Facts : Target_Facts) return Object_Format;

   --  COFF_CodeView: CodeView in the objects and a PDB beside the image.
   type Debug_Format is
     (No_Debug_Format, ELF_DWARF, Mach_O_DWARF, ELF_DWARF_Lines,
      COFF_CodeView);
   function Debug_Format_Of (Facts : Target_Facts) return Debug_Format;

   --  Logical external names acquire the platform prefix exactly once.
   --  Compiler-local labels and assembler quoting are separate concerns.
   function Link_Symbol (Facts : Target_Facts; Name : String) return String;

   --  D2954: a name LLVM's COFF assembler takes as its own label, which
   --  it refuses undefined and leaves out of the symbol table defined.  A
   --  COFF backend spells an import or export of such a name with
   --  COFF_Substitute_Prefix before it, and the object names the real one
   --  to the linker by `/alternatename` (Landin.Backend.COFF).
   function Is_COFF_Private (Name : String) return Boolean
     is (Name'Length >= 2
         and then Name (Name'First .. Name'First + 1) = ".L");

   COFF_Substitute_Prefix : constant String := "__landin_dot";

   type Backend_Kind is
     (No_Backend, X86_64_ELF, Darwin_Arm64_Mach_O, Arm64_ELF, RV64_ELF,
      Cortex_M0_ELF, RV32_ELF, Xtensa_ELF, X86_64_COFF, Arm64_COFF,
      Wasm_Module);

   function Backend_For (Facts : Target_Facts) return Backend_Kind;

   --  Whether the target's backend emits code: every named backend,
   --  RV32's being RV64's at XLEN 32 (D671).
   function Emits (Facts : Target_Facts) return Boolean
     is (Backend_For (Facts) /= No_Backend);

   --  D537: how far the backend's addressing of static data reaches, which
   --  bounds the written images of a program with no firmware profile:
   --  2 GiB under x86-64's small code model, Darwin's static image and
   --  RV64's AUIPC, 4 GiB under arm64's ADRP on ELF, and the 32-bit address
   --  space on Cortex-M, whose literal pools hold whole addresses, and on
   --  RV32, where AUIPC's 32-bit reach is the whole space.
   function Image_Reach (Facts : Target_Facts) return Byte_Count
     with Pre => Backend_For (Facts) /= No_Backend;

   --  What sets Image_Reach, as a refusal names it: "x86-64's small code
   --  model reaches on linux-x86-64".
   function Image_Reach_Source (Facts : Target_Facts) return String
     with Pre => Backend_For (Facts) /= No_Backend;

   --  The budget of a program with no firmware profile: its written images
   --  within Image_Reach, and its zero images within the address space.
   function Image_Budget_Of (Facts : Target_Facts) return Image_Budget
     with Pre => Backend_For (Facts) /= No_Backend;

   --  The operating system whose C library a hosted program runs on, which
   --  `compiler.os` names to source: `platform/libc` selects its errno
   --  function and `open` flags by it.  Neither the object format nor the
   --  C ABI decides it: FreeBSD's objects are ELF and its errno function is
   --  Darwin's.  Windows has no C library as its system interface: a
   --  hosted Windows program reaches the system through kernel32.  A
   --  target with no hosted system has none.
   type Hosted_System is
     (No_Hosted_System, Linux, Darwin, FreeBSD, Windows, Wasi, Browser);

   function Hosted_System_Of (Facts : Target_Facts) return Hosted_System;

   --  The target's toolchain triplet.  Linux and firmware use it as the
   --  prefix of their GNU compiler driver: `x86_64-pc-linux-gnu-gcc`,
   --  `aarch64-linux-gnu-gcc`, `arm-eabi-gcc` or `riscv64-elf-gcc`, whose
   --  multilibs build rv32 as well (D660).  Darwin carries
   --  `arm64-apple-darwin` as target metadata but defaults independently
   --  to Apple's `/usr/bin/clang`.
   --
   --  One spelling, carried verbatim, and deliberately not canonicalised.
   --  The same machine is `x86_64-pc-linux-gnu` to the pinned GNAT,
   --  `x86_64-linux-gnu` to Debian's cross packages and
   --  `x86_64-unknown-linux-gnu` to LLVM, and Autoconf's own manual says
   --  "You should not attempt to duplicate the canonicalization done by
   --  `config.sub' in your own code".  A host whose toolchain uses another
   --  spelling names a driver on the command line; recognising aliases here
   --  would be the second authority this compiler refuses everywhere else.
   --
   --  It is not a target name.  `--target=` still takes this repository's
   --  own names, so a triplet never becomes a second way to spell one.
   --
   --  A target with no backend has no triplet, and the empty string is what
   --  says so: nothing can be finished for a machine nothing emits for.
   function Triplet (Facts : Target_Facts) return String
     with Post => (Triplet'Result = "") =
                  (Backend_For (Facts) = No_Backend);

end Landin.Targets.Capabilities;
