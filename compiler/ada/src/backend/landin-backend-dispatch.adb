with Landin.Backend.Wasm;
with Landin.Backend.Trap_Reports;
with Landin.Backend.X86_64;
with Landin.Backend.Arm64;
with Landin.Backend.RiscV;
with Landin.Backend.Cortex_M;
with Landin.Backend.Xtensa;
with Landin.Backend.Toolchain;
with Landin.Targets.Capabilities;

package body Landin.Backend.Dispatch is

   use type Landin.Targets.Byte_Count;
   use type Landin.Targets.Capabilities.Backend_Kind;

   function Frame_Limit (Facts : Landin.Targets.Target_Facts) return String is
     (case Landin.Targets.Capabilities.Backend_For (Facts) is
         when Landin.Targets.Capabilities.X86_64_ELF
            | Landin.Targets.Capabilities.X86_64_COFF =>
            "signed 32-bit offsets this backend addresses",
         when Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
           | Landin.Targets.Capabilities.Arm64_ELF
           | Landin.Targets.Capabilities.Arm64_COFF =>
            "signed 32-bit frame budget of the arm64 backend",
         when Landin.Targets.Capabilities.RV64_ELF =>
            "signed 32-bit frame budget of the RV64 backend",
         when Landin.Targets.Capabilities.RV32_ELF =>
            "signed 32-bit frame budget of the RISC-V backend",
         when Landin.Targets.Capabilities.Cortex_M0_ELF =>
            "32-bit address budget of the Cortex-M backend",
         when Landin.Targets.Capabilities.Xtensa_ELF =>
            "32-bit frame budget of the Xtensa backend",
         when Landin.Targets.Capabilities.Wasm_Module =>
            "wasm32 shadow stack budget",
         when Landin.Targets.Capabilities.No_Backend =>
            "frame encoding of an unavailable backend");

   function Frame_Is_Addressable
     (Of_Unit : Landin.IR.Unit;
      Item    : Landin.IR.Item_Id;
      Facts   : Landin.Targets.Target_Facts;
      Options : Landin.Optimization.Options) return Boolean is
   begin
      case Landin.Targets.Capabilities.Backend_For (Facts) is
         when Landin.Targets.Capabilities.X86_64_ELF
            | Landin.Targets.Capabilities.X86_64_COFF =>
            return Landin.Backend.X86_64.Frame_Is_Addressable
              (Of_Unit, Item, Facts, Options);
         when Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
           | Landin.Targets.Capabilities.Arm64_ELF
           | Landin.Targets.Capabilities.Arm64_COFF =>
            return Landin.Backend.Arm64.Frame_Is_Addressable
              (Of_Unit, Item, Facts, Options);
         when Landin.Targets.Capabilities.RV64_ELF
           | Landin.Targets.Capabilities.RV32_ELF =>
            return Landin.Backend.RiscV.Frame_Is_Addressable
              (Of_Unit, Item, Facts, Options);
         when Landin.Targets.Capabilities.Cortex_M0_ELF =>
            return Landin.Backend.Cortex_M.Frame_Is_Addressable
              (Of_Unit, Item, Facts, Options);
         when Landin.Targets.Capabilities.Xtensa_ELF =>
            return Landin.Backend.Xtensa.Frame_Is_Addressable
              (Of_Unit, Item, Facts, Options);
         when Landin.Targets.Capabilities.Wasm_Module =>
            return Wasm.Frame_Fits (Of_Unit, Item);
         when Landin.Targets.Capabilities.No_Backend => return False;
      end case;
   end Frame_Is_Addressable;

   function Frame_Fits_Firmware_Stack
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Facts : Landin.Targets.Target_Facts) return Boolean is
   begin
      case Landin.Targets.Capabilities.Backend_For (Facts) is
         when Landin.Targets.Capabilities.Cortex_M0_ELF =>
            return Landin.Backend.Cortex_M.Frame_Fits_Firmware_Stack
              (Of_Unit, Item, Facts);
         when Landin.Targets.Capabilities.RV32_ELF =>
            return Landin.Backend.RiscV.Frame_Fits_Firmware_Stack
              (Of_Unit, Item, Facts);
         when Landin.Targets.Capabilities.Xtensa_ELF =>
            return Landin.Backend.Xtensa.Frame_Fits_Firmware_Stack
              (Of_Unit, Item, Facts);
         when others =>
            return True;
      end case;
   end Frame_Fits_Firmware_Stack;

   --  Each figure is the emitted code's own, read from its backend:
   --  x86-64's switch is CALL's return address, six pushes and the
   --  limit's (D472), its prepared frame the same seven words and the
   --  start routine's address, and its start routine calls the entry at
   --  the top; arm64 and RV64 save their callee-saved sets and the limit
   --  in one frame of 176 and 208 bytes that their start routines pop
   --  entirely before a call that pushes nothing; Cortex-M0 pushes
   --  forty-eight bytes, D460's frame with the limit and a word that
   --  keeps it eight-byte aligned.  Linux x86-64's report is a system call
   --  behind CALL's return address, FreeBSD's keeps a frame and calls
   --  `write`; arm64's keeps a frame record and calls `write` off Linux;
   --  RV64's keeps a frame record.
   function Stack_Facts_Of
     (Facts : Landin.Targets.Target_Facts;
      Float : Boolean := False) return Stack_Facts
   is
      use type Landin.Targets.Capabilities.Hosted_System;
      Linux : constant Boolean :=
        Landin.Targets.Capabilities.Hosted_System_Of (Facts)
          = Landin.Targets.Capabilities.Linux;
      Margin : constant Landin.Targets.Byte_Count :=
        Landin.Backend.Stack_Limit_Margin (Facts, Float);
      Unchecked : constant Landin.Targets.Byte_Count :=
        Landin.Backend.Unchecked_Stack_Bytes (Facts);
      Before : constant Landin.Targets.Byte_Count :=
        Landin.Backend.Handler_Entry_Bytes (Facts, Float);
      --  D5020: the reporter forms its line in this much of the stack it
      --  runs on.
      Reported_Line : constant Landin.Targets.Byte_Count :=
        Landin.Backend.Trap_Reports.Buffer_Bytes;
      Switch : constant Landin.Targets.Byte_Count :=
        Landin.Targets.Byte_Count
          (48 + (if Float then Landin.Backend.VFP_Switch_Bytes else 0));
   begin
      case Landin.Targets.Capabilities.Backend_For (Facts) is
         when Landin.Targets.Capabilities.X86_64_ELF =>
            return (Switch_Bytes => 64, Prepared_Bytes => 64,
                    Entry_Bytes => 0,
                    Report_Bytes => (if Linux then 16 else 24) + Reported_Line,
                    Report_Foreign => not Linux,
                    Limit_Margin => Margin, Unchecked => Unchecked,
                    Handler_Entry => Before);
         --  D2479: Windows' switch saves the TEB's three bounds too, and
         --  its first frame lays two zero words above the start routine's
         --  return address, below which the entry is called.
         when Landin.Targets.Capabilities.X86_64_COFF =>
            return (Switch_Bytes => 88, Prepared_Bytes => 104,
                    Entry_Bytes => 16, Report_Bytes => 24 + Reported_Line,
                    Report_Foreign => True,
                    Limit_Margin => Margin, Unchecked => Unchecked,
                    Handler_Entry => Before);
         when Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
           | Landin.Targets.Capabilities.Arm64_ELF =>
            return (Switch_Bytes => 176, Prepared_Bytes => 176,
                    Entry_Bytes => 0, Report_Bytes => 16 + Reported_Line,
                    Report_Foreign => not Linux,
                    Limit_Margin => Margin, Unchecked => Unchecked,
                    Handler_Entry => Before);
         when Landin.Targets.Capabilities.Arm64_COFF =>
            return (Switch_Bytes => 192, Prepared_Bytes => 208,
                    Entry_Bytes => 16, Report_Bytes => 16 + Reported_Line,
                    Report_Foreign => True,
                    Limit_Margin => Margin, Unchecked => Unchecked,
                    Handler_Entry => Before);
         when Landin.Targets.Capabilities.RV64_ELF =>
            return (Switch_Bytes => 208, Prepared_Bytes => 208,
                    Entry_Bytes => 0, Report_Bytes => 16 + Reported_Line,
                    Report_Foreign => False,
                    Limit_Margin => Margin, Unchecked => Unchecked,
                    Handler_Entry => Before);
         when Landin.Targets.Capabilities.Cortex_M0_ELF =>
            return (Switch_Bytes => Switch, Prepared_Bytes => Switch,
                    Entry_Bytes => 0, Report_Bytes => 0,
                    Report_Foreign => False,
                    Limit_Margin => Margin, Unchecked => Unchecked,
                    Handler_Entry => Before);
         --  D675: RV64's frame and record at XLEN 32; firmware has no
         --  default report.
         when Landin.Targets.Capabilities.RV32_ELF =>
            return (Switch_Bytes => 64, Prepared_Bytes => 64,
                    Entry_Bytes => 0, Report_Bytes => 0,
                    Report_Foreign => False,
                    Limit_Margin => Margin, Unchecked => Unchecked,
                    Handler_Entry => Before);
         when Landin.Targets.Capabilities.Xtensa_ELF =>
            return (Switch_Bytes => 336, Prepared_Bytes => 336,
                    Entry_Bytes => 32, Report_Bytes => 0,
                    Report_Foreign => False,
                    Limit_Margin => Margin, Unchecked => Unchecked,
                    Handler_Entry => Before);
         when Landin.Targets.Capabilities.Wasm_Module =>
            if Landin.Targets.Capabilities.Stack_Switching (Facts) then
               return (Prepared_Bytes => 16, Entry_Bytes => 16, others => <>);
            end if;
            return (others => <>);
         when Landin.Targets.Capabilities.No_Backend =>
            return (others => <>);
      end case;
   end Stack_Facts_Of;

   function Prepares_Stacks (Of_Unit : Landin.IR.Unit) return Boolean
     is (Landin.Backend.Prepares_Stacks (Of_Unit));

   procedure Emit
     (Of_Unit  : Landin.IR.Unit;
      Meanings : Landin.Resolution.Table;
      Names    : Landin.Source.Names.Table;
      Facts    : Landin.Targets.Target_Facts;
      Level    : Landin.Targets.Levels.Feature_Level;
      Options  : Landin.Optimization.Options;
      Assembly : out Ada.Strings.Unbounded.Unbounded_String;
      Report   : in out Landin.Build_Reports.Report;
      Hosted_Entry : Landin.IR.Item_Id := Landin.IR.No_Item;
      Debug : access constant Landin.Debugging.Information := null;
      Firmware_Entry : Landin.IR.Item_Id := Landin.IR.No_Item;
      Panic : access constant Landin.Panics.Plan := null) is
   begin
      if not Landin.Targets.Levels.Belongs_To (Level, Facts) then
         raise Compiler_Defect with "a level of another target's family";
      end if;
      case Landin.Targets.Capabilities.Backend_For (Facts) is
         when Landin.Targets.Capabilities.X86_64_ELF
            | Landin.Targets.Capabilities.X86_64_COFF =>
            Landin.Backend.X86_64.Emit
              (Of_Unit, Meanings, Names, Facts, Options, Assembly, Report,
               Hosted_Entry, Debug, Panic, Level);
         when Landin.Targets.Capabilities.Darwin_Arm64_Mach_O
           | Landin.Targets.Capabilities.Arm64_ELF
           | Landin.Targets.Capabilities.Arm64_COFF =>
            Landin.Backend.Arm64.Emit
              (Of_Unit, Meanings, Names, Facts, Options, Assembly, Report,
               Hosted_Entry, Debug, Panic, Level);
         when Landin.Targets.Capabilities.RV64_ELF
           | Landin.Targets.Capabilities.RV32_ELF =>
            Landin.Backend.RiscV.Emit
              (Of_Unit, Meanings, Names, Facts, Options, Assembly, Report,
               Hosted_Entry, Debug, Panic, Level, Firmware_Entry);
         when Landin.Targets.Capabilities.Cortex_M0_ELF =>
            Landin.Backend.Cortex_M.Emit
              (Of_Unit, Meanings, Names, Facts, Options, Assembly, Report,
               Hosted_Entry, Debug, Firmware_Entry, Panic, Level);
         when Landin.Targets.Capabilities.Xtensa_ELF =>
            Landin.Backend.Xtensa.Emit
              (Of_Unit, Meanings, Names, Facts, Options, Assembly, Report,
               Hosted_Entry, Debug, Panic, Level, Firmware_Entry);
         when Landin.Targets.Capabilities.Wasm_Module =>
            Wasm.Emit
              (Of_Unit, Hosted_Entry,
               Kept_Evidence_Entries
                 (Of_Unit, (if Panic = null then Landin.IR.No_Item
                            else Landin.Panics.Handler (Panic.all)),
                  Meanings, Names),
               Meanings, Names, Panic, Assembly, Report, Facts);
            return;
         when Landin.Targets.Capabilities.No_Backend =>
            raise Compiler_Defect with "target has no assembly emitter";
      end case;
      --  D810: the assembler puts the file symbol first in the object
      --  wherever the directive stands, so it follows the emitter's text
      --  rather than being spliced in front of it.
      Ada.Strings.Unbounded.Append
        (Assembly, Landin.Backend.Toolchain.File_Symbol (Facts));
   end Emit;

end Landin.Backend.Dispatch;
