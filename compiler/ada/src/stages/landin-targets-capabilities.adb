with Ada.Strings.Unbounded;

package body Landin.Targets.Capabilities is

   function Memory_Access
     (Facts : Target_Facts; Level : Landin.Targets.Levels.Feature_Level;
      Op : Landin.Memory.Operation; Width : Scalar_Size) return Boolean
   is
      use all type Landin.Memory.Operation;
   begin
      if Op in Landin.Memory.Stack_Operation then
         return Stack_Switching (Facts);
      elsif Op = No_Operation or else Width in Byte_16 | Byte_32 then
         return False;
      end if;
      case Architecture_Of (Facts) is
         when X86_64 | Arm64 | RV64 =>
            return True;
         when Cortex_M0 | Xtensa =>
            --  ARMv6-M has no exclusive pair, and no Thumb-2 level's is
            --  lowered yet, so no level admits a read-modify-write.
            return Width /= Byte_8
              and then Op not in Atomic_Exchange | Atomic_Add
                | Atomic_Compare_Exchange;
         when RV32 =>
            --  A's AMOs and LR/SC are four bytes wide; the narrower
            --  read-modify-writes are their masked word.
            return Width /= Byte_8
              and then (Op not in Atomic_Exchange | Atomic_Add
                          | Atomic_Compare_Exchange
                        or else Landin.Targets.Levels.Has
                          (Level, Landin.Targets.Levels.A));
         when Wasm32 =>
            return Op in Atomic_Load .. Thread_Fence;
         when Synthetic_32_Architecture =>
            return False;
      end case;
   end Memory_Access;

   function Memory_Access_At_Some_Level
     (Facts : Target_Facts; Op : Landin.Memory.Operation;
      Width : Scalar_Size) return Boolean
   is
     (for some Level of Landin.Targets.Levels.Family_Levels (Facts) =>
         Memory_Access (Facts, Level, Op, Width));

   function Levels_Admitting
     (Facts : Target_Facts; Op : Landin.Memory.Operation;
      Width : Scalar_Size) return String
   is
      Result : Ada.Strings.Unbounded.Unbounded_String;
   begin
      for Level of Landin.Targets.Levels.Family_Levels (Facts) loop
         if Memory_Access (Facts, Level, Op, Width) then
            if Ada.Strings.Unbounded.Length (Result) > 0 then
               Ada.Strings.Unbounded.Append (Result, ", ");
            end if;
            Ada.Strings.Unbounded.Append
              (Result, Landin.Targets.Levels.Name (Level));
         end if;
      end loop;
      return Ada.Strings.Unbounded.To_String (Result);
   end Levels_Admitting;

   function Critical_Section (Facts : Target_Facts) return String
     is (case Architecture_Of (Facts) is
            when Cortex_M0 =>
               "platform/cortex_m's critical section, disable_interrupts to"
               & " restore_interrupts",
            when RV32 =>
               "platform/riscv's critical section, disable_interrupts to"
               & " restore_interrupts",
            when Xtensa =>
               "platform/xtensa's critical section, disable_interrupts to"
               & " restore_interrupts",
            when X86_64 | Arm64 | RV64 | Wasm32
              | Synthetic_32_Architecture => "");

   function Square_Root
     (Facts : Target_Facts; Level : Landin.Targets.Levels.Feature_Level;
      Unit : Landin.Targets.Firmware.Float_Unit; Width : Scalar_Size)
      return Boolean
   is
      package Levels renames Landin.Targets.Levels;
   begin
      if Width not in Byte_4 | Byte_8 then
         return False;
      end if;
      case Architecture_Of (Facts) is
         when X86_64 | Arm64 | Wasm32 =>
            return True;
         when RV64 | RV32 =>
            return Levels.Has
              (Level, (if Width = Byte_4 then Levels.F else Levels.D));
         when Cortex_M0 =>
            return (if Width = Byte_4
                    then Landin.Targets.Firmware.Single_Precision (Unit)
                    else Landin.Targets.Firmware.Double_Precision (Unit));
         when Xtensa | Synthetic_32_Architecture =>
            return False;
      end case;
   end Square_Root;

   function Fused_Multiply_Add
     (Facts : Target_Facts; Level : Landin.Targets.Levels.Feature_Level;
      Unit : Landin.Targets.Firmware.Float_Unit; Width : Scalar_Size)
      return Boolean
   is
      package Levels renames Landin.Targets.Levels;
   begin
      if Width not in Byte_4 | Byte_8 then
         return False;
      end if;
      case Architecture_Of (Facts) is
         when X86_64 =>
            return Levels.Has (Level, Levels.Fma);
         when Arm64 =>
            return True;
         when RV64 | RV32 =>
            return Levels.Has
              (Level, (if Width = Byte_4 then Levels.F else Levels.D));
         when Cortex_M0 =>
            return (if Width = Byte_4
                    then Landin.Targets.Firmware.Single_Precision (Unit)
                    else Landin.Targets.Firmware.Double_Precision (Unit));
         when Xtensa | Wasm32 | Synthetic_32_Architecture =>
            return False;
      end case;
   end Fused_Multiply_Add;

   function Half_Conversion
     (Facts : Target_Facts; Level : Landin.Targets.Levels.Feature_Level;
      Unit : Landin.Targets.Firmware.Float_Unit; Width : Scalar_Size)
      return Boolean
   is
      pragma Unreferenced (Unit);
      package Levels renames Landin.Targets.Levels;
   begin
      case Architecture_Of (Facts) is
         when X86_64 =>
            return Width = Byte_4 and then Levels.Has (Level, Levels.F16c);
         when Arm64 =>
            return Width in Byte_4 | Byte_8;
         when RV64 | RV32 | Cortex_M0 | Xtensa | Wasm32
            | Synthetic_32_Architecture =>
            return False;
      end case;
   end Half_Conversion;

   --  Every native backend emits both: x86-64 for Linux and FreeBSD, arm64
   --  for Linux, FreeBSD and Darwin, RV64 for Linux, Cortex-M0, where a
   --  prepared stack runs on the process stack pointer, and RV32, RV64's
   --  switch at XLEN 32 (D675).
   function Stack_Switching (Facts : Target_Facts) return Boolean is
     (case Backend_For (Facts) is
         when X86_64_ELF | Darwin_Arm64_Mach_O | Arm64_ELF | RV64_ELF
            | Cortex_M0_ELF | RV32_ELF | X86_64_COFF | Arm64_COFF => True,
         when Xtensa_ELF => True,
         when Wasm_Module => Facts = Wasm32_Browser,
         when No_Backend => False);


   --  Every described C ABI supports fixed signatures and C records.
   function C_Signatures (Facts : Target_Facts) return Boolean is
     (C_ABI_Of (Facts) /= No_C_ABI);

   function C_Records (Facts : Target_Facts) return Boolean is
     (C_Signatures (Facts));

   --  D922: firmware C ABIs enable fixed signatures.  A program calls a
   --  fixed-arity C wrapper for a variadic function.
   function C_Variadic_Calls (Facts : Target_Facts) return Boolean is
     (case C_ABI_Of (Facts) is
         when SysV_AMD64_LP64 | Darwin_AAPCS64_LP64 | AAPCS64_LP64
            | RiscV_LP64D | Win64_LLP64 | Windows_AAPCS64_LLP64 => True,
         when No_C_ABI | Arm_AAPCS32_Soft | RiscV_ILP32
            | Xtensa_Windowed_ILP32 => False);

   function Object_Format_Of (Facts : Target_Facts) return Object_Format is
   begin
      if Facts = Linux_X86_64 or else Facts = FreeBSD_X86_64 then
         return ELF;
      elsif Facts = Windows_X86_64 or else Facts = Windows_Arm64 then
         return COFF;
      elsif Facts = Darwin_Arm64 then
         return Mach_O;
      elsif Facts = Linux_Arm64 or else Facts = FreeBSD_Arm64 then
         return ELF;
      elsif Facts = Linux_RV64 or else Facts = Cortex_M
        or else Facts = RV32 or else Facts = Xtensa
      then
         return ELF;
      elsif Facts = Synthetic_32 or else Architecture_Of (Facts) = Wasm32 then
         return No_Object_Format;
      else
         raise Compiler_Defect with "target has no stated object format";
      end if;
   end Object_Format_Of;

   function Debug_Format_Of (Facts : Target_Facts) return Debug_Format is
     (case Backend_For (Facts) is
         when X86_64_ELF => ELF_DWARF,
         when X86_64_COFF | Arm64_COFF => COFF_CodeView,
         when Darwin_Arm64_Mach_O => Mach_O_DWARF,
         when Arm64_ELF | RV64_ELF => ELF_DWARF,
         when Cortex_M0_ELF | RV32_ELF | Xtensa_ELF => ELF_DWARF_Lines,
         when Wasm_Module | No_Backend => No_Debug_Format);

   function Link_Symbol (Facts : Target_Facts; Name : String) return String is
   begin
      if Name = "" then
         raise Compiler_Defect with "an external symbol is empty";
      end if;
      if Facts = Wasm32_Wasi or else Facts = Wasm32_Browser then
         return Name;
      end if;
      case Object_Format_Of (Facts) is
         when ELF | COFF => return Name;
         when Mach_O => return "_" & Name;
         when No_Object_Format =>
            raise Compiler_Defect with "target has no object symbol spelling";
      end case;
   end Link_Symbol;

   function Backend_For (Facts : Target_Facts) return Backend_Kind is
   begin
      if Facts = Linux_X86_64 or else Facts = FreeBSD_X86_64 then
         return X86_64_ELF;
      elsif Facts = Windows_X86_64 then
         return X86_64_COFF;
      elsif Facts = Windows_Arm64 then
         return Arm64_COFF;
      elsif Facts = Darwin_Arm64 then
         return Darwin_Arm64_Mach_O;
      elsif Facts = Linux_Arm64 or else Facts = FreeBSD_Arm64 then
         return Arm64_ELF;
      elsif Facts = Linux_RV64 then
         return RV64_ELF;
      elsif Facts = Cortex_M then
         return Cortex_M0_ELF;
      elsif Facts = RV32 then
         return RV32_ELF;
      elsif Facts = Xtensa then
         return Xtensa_ELF;
      elsif Architecture_Of (Facts) = Wasm32 then
         return Wasm_Module;
      elsif Facts = Synthetic_32 then
         return No_Backend;
      else
         raise Compiler_Defect
           with "target has no stated backend capability";
      end if;
   end Backend_For;

   function Image_Reach (Facts : Target_Facts) return Byte_Count is
     (case Backend_For (Facts) is
         when X86_64_ELF | Darwin_Arm64_Mach_O | RV64_ELF | X86_64_COFF =>
            2 ** 31,
         --  A Windows image is held within 2 GiB, which its loader
         --  refuses past, whatever ADRP would reach.
         when Arm64_COFF => 2 ** 31,
         when Arm64_ELF => 2 ** 32,
         when Cortex_M0_ELF | RV32_ELF | Xtensa_ELF | Wasm_Module =>
            Maximum_Object_Size (Facts),
         when No_Backend =>
            raise Compiler_Defect with "no backend, so no reach");

   function Reach_Source (Facts : Target_Facts) return String is
     (case Backend_For (Facts) is
         when X86_64_ELF | X86_64_COFF =>
            "x86-64's small code model reaches",
         when Darwin_Arm64_Mach_O => "a Darwin static image holds",
         when Arm64_ELF => "arm64's ADRP reaches",
         when Arm64_COFF => "a Windows image holds",
         when RV64_ELF => "RV64's AUIPC reaches",
         when Cortex_M0_ELF | RV32_ELF | Xtensa_ELF | Wasm_Module =>
            "the 32-bit address space holds",
         when No_Backend =>
            raise Compiler_Defect with "no backend, so no reach");

   function Image_Reach_Source (Facts : Target_Facts) return String is
     (Reach_Source (Facts) & " on " & Name (Facts));

   function Image_Budget_Of (Facts : Target_Facts) return Image_Budget is
     ((Whole       => (if Backend_For (Facts) in X86_64_COFF | Arm64_COFF
                       then 2 ** 31
                       else Byte_Count'Last),
       Initialized => Image_Reach (Facts),
       Writable    => Image_Reach (Facts),
       Reserved    => Maximum_Object_Size (Facts)));

   function Hosted_System_Of (Facts : Target_Facts) return Hosted_System is
   begin
      if Facts = Linux_X86_64 or else Facts = Linux_Arm64
        or else Facts = Linux_RV64
      then
         return Linux;
      elsif Facts = Darwin_Arm64 then
         return Darwin;
      elsif Facts = FreeBSD_X86_64 or else Facts = FreeBSD_Arm64 then
         return FreeBSD;
      elsif Facts = Windows_X86_64 or else Facts = Windows_Arm64 then
         return Windows;
      elsif Facts = Wasm32_Browser then
         return Browser;
      elsif Facts = Wasm32_Wasi then
         return Wasi;
      else
         return No_Hosted_System;
      end if;
   end Hosted_System_Of;

   function Triplet (Facts : Target_Facts) return String is
   begin
      if Facts = FreeBSD_X86_64 then
         return "x86_64-unknown-freebsd14.4";
      elsif Facts = FreeBSD_Arm64 then
         return "aarch64-unknown-freebsd14.4";
      elsif Facts = Linux_X86_64 then
         return "x86_64-pc-linux-gnu";
      elsif Facts = Windows_X86_64 then
         return "x86_64-w64-mingw32";
      elsif Facts = Windows_Arm64 then
         return "aarch64-w64-mingw32";
      elsif Facts = Darwin_Arm64 then
         return "arm64-apple-darwin";
      elsif Facts = Linux_Arm64 then
         return "aarch64-linux-gnu";
      elsif Facts = Linux_RV64 then
         return "riscv64-linux-gnu";
      elsif Facts = Cortex_M then
         return "arm-eabi";
      elsif Facts = RV32 then
         return "riscv64-elf";
      elsif Facts = Xtensa then
         return "xtensa-esp32-elf";
      elsif Facts = Wasm32_Browser then
         return "wasm32-browser";
      elsif Facts = Wasm32_Wasi then
         return "wasm32-wasi";
      elsif Facts = Wasm32 then
         return "wasm32-unknown-unknown";
      elsif Facts = Synthetic_32 then
         return "";
      else
         raise Compiler_Defect
           with "target has no stated toolchain triplet";
      end if;
   end Triplet;

end Landin.Targets.Capabilities;
