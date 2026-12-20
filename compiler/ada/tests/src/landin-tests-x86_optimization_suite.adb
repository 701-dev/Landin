--  Host-independent allocation and selected-machine evidence.  These cases
--  inspect assembly; the separately recorded ABI/runtime fixtures execute it.
--
--  The assembly a case reads is what `refine compile` emits for its source
--  at the options the case names: Emitted lowers the source again and puts
--  it through Landin.IR.Pipeline, the driver's own passes, before the
--  backend sees it, so the slots, their use counts and the checks that
--  remain are the command line's, and an expectation learned from
--  `refine compile --emit=asm` holds here.  Lower puts its unit through the
--  same pipeline at the default options, or at the options a case names,
--  so a case that asks the allocator or the backend about that unit
--  directly (Alloc.Make, X86.Emit on Landin.Stages.Code) asks about the
--  unit the command line would emit too.
with Ada.Strings.Fixed;
with Ada.Strings.Unbounded;
with Ada.Unchecked_Conversion;
with Interfaces;

with Landin.Backend.Reciprocals;
with Landin.Backend.X86_64.Allocation;
with Landin.Backend.X86_64.Dwarf;
with Landin.Backend.X86_64.Machine;
with Landin.Build_Reports;
with Landin.Debugging;
with Landin.IR;
with Landin.IR.Pipeline;
with Landin.Optimization;
with Landin.Source;
with Landin.Stages.Checking;
with Landin.Stages.Configuration;
with Landin.Stages.Lowering;
with Landin.Stages.Resolution;
with Landin.Stages.Syntax;
with Landin.Targets;
with Landin.Targets.Levels;
with Landin.Types;

package body Landin.Tests.X86_Optimization_Suite is

   package X86 renames Landin.Backend.X86_64;
   package Alloc renames X86.Allocation;
   package Machine renames X86.Machine;
   package IR renames Landin.IR;
   package Opt renames Landin.Optimization;
   package Reports renames Landin.Build_Reports;
   package US renames Ada.Strings.Unbounded;
   use type Alloc.Location_Kind;
   use type Alloc.Locations;
   use type Alloc.Register_Id;
   use type Alloc.Register_Set;
   use type Alloc.SSE_Register_Set;
   use type IR.Block_Id;
   use type IR.Declaration_Id;
   use type IR.Opcode;
   use type IR.Slot_Id;
   use type IR.Value_Id;
   use type Landin.Source.Source_Id;
   use type Landin.Targets.Byte_Count;
   use type Landin.Types.Type_Kind;

   Frontend : aliased Landin.Stages.Syntax.Instance;
   Configurer : aliased Landin.Stages.Configuration.Instance;
   Resolver : aliased Landin.Stages.Resolution.Instance;
   Checker : aliased Landin.Stages.Checking.Instance;
   Lowerer : aliased Landin.Stages.Lowering.Instance;
   LF : constant Character := Character'Val (10);

   function Contains (Text, Needle : String) return Boolean is
     (Ada.Strings.Fixed.Index (Text, Needle) > 0);

   --  Whether TEXT holds SHAPE, an instruction in which each `@` stands
   --  for one register or local label number the judgement is not about:
   --  a run of letters and digits, so "movq %@, %rdi" is a move from any
   --  register into the first argument's and "jbe .L@_@" a branch to any
   --  local label.  A judgement names a register or a label outright only
   --  where the ABI or the case fixes it; what the allocator or the
   --  block numbering chose is written `@`, so another allocation or a
   --  renumbering does not fail a case about something else.
   function Shaped (Text, Shape : String) return Boolean;

   function Shaped (Text, Shape : String) return Boolean is
      function Is_Word (C : Character) return Boolean
        is (C in 'a' .. 'z' | 'A' .. 'Z' | '0' .. '9');

      function Matches_At (Start : Positive) return Boolean;

      function Matches_At (Start : Positive) return Boolean is
         At_Text : Natural := Start;
      begin
         for C of Shape loop
            if C = '@' then
               if At_Text > Text'Last or else not Is_Word (Text (At_Text))
               then
                  return False;
               end if;
               while At_Text <= Text'Last and then Is_Word (Text (At_Text))
               loop
                  At_Text := At_Text + 1;
               end loop;
            elsif At_Text > Text'Last or else Text (At_Text) /= C then
               return False;
            else
               At_Text := At_Text + 1;
            end if;
         end loop;
         return True;
      end Matches_At;
   begin
      return (for some Start in Text'Range => Matches_At (Start));
   end Shaped;

   --  The operand of the first instruction of TEXT that begins MNEMONIC
   --  and a space, to its line's end: the label a branch names.  "" when
   --  TEXT has no such instruction.
   function Operand_Of (Text, Mnemonic : String) return String;

   function Operand_Of (Text, Mnemonic : String) return String is
      Found : constant Natural :=
        Ada.Strings.Fixed.Index (Text, Mnemonic & " ");
      Last  : Natural;
   begin
      if Found = 0 then
         return "";
      end if;
      Last := Found + Mnemonic'Length;
      while Last < Text'Last and then Text (Last + 1) /= LF loop
         Last := Last + 1;
      end loop;
      return Text (Found + Mnemonic'Length + 1 .. Last);
   end Operand_Of;

   --  A judgement of emitted assembly.  When Condition fails, the failure
   --  shows Judged, the assembly the condition read, beneath its sentence,
   --  so a changed selection is read from the failure itself rather than
   --  by compiling the case's source again with `refine compile
   --  --emit=asm`.  Labelled names each text of a judgement that compares
   --  several, such as two objectives' or two levels'.
   procedure Check_Assembly
     (Item : in out Landin.Testing.Context; Judged : String;
      Condition : Boolean; Description : String);
   function Labelled (Name, Text : String) return String
     is ("[" & Name & "]" & LF & Text & (if Text'Length > 0
           and then Text (Text'Last) = LF then "" else [LF]));

   --  Judged, each line indented beneath the failure's sentence, as
   --  Landin.Testing.Check_Equal indents its expected and actual text.
   function Indented (Judged : String) return String;

   function Indented (Judged : String) return String is
      Result : US.Unbounded_String;
      First : Positive := Judged'First;
   begin
      for Index in Judged'Range loop
         if Judged (Index) = LF or else Index = Judged'Last then
            US.Append
              (Result, LF & "        | "
               & Judged (First .. (if Judged (Index) = LF then Index - 1
                                   else Index)));
            First := Index + 1;
         end if;
      end loop;
      return US.To_String (Result);
   end Indented;

   procedure Check_Assembly
     (Item : in out Landin.Testing.Context; Judged : String;
      Condition : Boolean; Description : String) is
   begin
      Landin.Testing.Check
        (Item, Condition,
         (if Condition then Description
          else Description & LF & "        judged assembly:"
            & (if Judged = ""
               then " none; Routine answers nothing for a missing name"
               else Indented (Judged))));
   end Check_Assembly;

   --  Text lowered into Work and put through Landin.IR.Pipeline at
   --  Options, as `refine compile` would at those options, so a case that
   --  asks the allocator or the backend about Work's unit directly asks
   --  about the unit the command line emits.
   procedure Lower
     (Item : in out Landin.Testing.Context;
      Work : in out Landin.Stages.Compilation; Text : String;
      Options : Opt.Options := Opt.Default_Options;
      Keep_Locals : Boolean := False);
   function Emitted
     (Work : Landin.Stages.Compilation;
      Options : Opt.Options := Opt.Default_Options) return String;
   procedure Selected_Instructions (Item : in out Landin.Testing.Context);
   procedure Canonical_Bodies (Item : in out Landin.Testing.Context);
   procedure Naked_Bodies (Item : in out Landin.Testing.Context);
   procedure Loop_Allocation (Item : in out Landin.Testing.Context);
   procedure Loop_Nesting (Item : in out Landin.Testing.Context);
   procedure Single_Block_Spans (Item : in out Landin.Testing.Context);
   procedure Slot_Intervals (Item : in out Landin.Testing.Context);
   procedure Pressure_And_C_Scalars (Item : in out Landin.Testing.Context);
   procedure Small_Array_Bounds (Item : in out Landin.Testing.Context);
   procedure Float_Registers (Item : in out Landin.Testing.Context);
   procedure Bounded_Probes (Item : in out Landin.Testing.Context);
   procedure C_Entry_Saves (Item : in out Landin.Testing.Context);
   procedure Final_Folding (Item : in out Landin.Testing.Context);
   procedure Level_Selects_Shifts (Item : in out Landin.Testing.Context);
   procedure Arrays_In_Vector_Registers
     (Item : in out Landin.Testing.Context);

   procedure Vector_Memory_Sources (Item : in out Landin.Testing.Context);
   procedure Vector_Copies_And_VEX_Forms
     (Item : in out Landin.Testing.Context);
   procedure AVX_Forms_Write_Their_Destination
     (Item : in out Landin.Testing.Context);
   procedure Speed_Unrolls_Transfers (Item : in out Landin.Testing.Context);
   procedure Slice_Elements_Check_Once
     (Item : in out Landin.Testing.Context);
   procedure Counted_Down_Slices (Item : in out Landin.Testing.Context);
   procedure Addresses_Reach_Accesses
     (Item : in out Landin.Testing.Context);
   procedure Arithmetic_Shapes (Item : in out Landin.Testing.Context);
   procedure Shifts_Rotate (Item : in out Landin.Testing.Context);
   procedure Carry_Flags (Item : in out Landin.Testing.Context);
   procedure High_Products (Item : in out Landin.Testing.Context);
   procedure Fused_Products_And_Bits
     (Item : in out Landin.Testing.Context);
   procedure Operands_In_Place (Item : in out Landin.Testing.Context);
   procedure Low_Float_Slots (Item : in out Landin.Testing.Context);
   procedure Floats_Stored_From_XMM (Item : in out Landin.Testing.Context);
   procedure Floats_Give_Back_Registers
     (Item : in out Landin.Testing.Context);
   procedure Fields_At_Their_Offsets
     (Item : in out Landin.Testing.Context);
   procedure Element_Addressing (Item : in out Landin.Testing.Context);
   function Merging_Moves (Text : String) return Natural;
   procedure Reciprocals_Divide_Exactly
     (Item : in out Landin.Testing.Context);
   procedure Speed_Multiplies_Known_Divisors
     (Item : in out Landin.Testing.Context);
   procedure Float_Branches_Read_Flags
     (Item : in out Landin.Testing.Context);
   procedure Conditions_Jump (Item : in out Landin.Testing.Context);
   procedure Small_Routines (Item : in out Landin.Testing.Context);
   procedure Caller_Saved_Slots (Item : in out Landin.Testing.Context);
   procedure Float_Sources (Item : in out Landin.Testing.Context);
   procedure Float_Constant_Pool (Item : in out Landin.Testing.Context);
   procedure Known_Atoms (Item : in out Landin.Testing.Context);
   procedure Counted_Flag_Adds (Item : in out Landin.Testing.Context);
   procedure Low_Half_From_Mul (Item : in out Landin.Testing.Context);
   procedure Choices_Move_Conditionally
     (Item : in out Landin.Testing.Context);
   procedure Speed_Places_Code (Item : in out Landin.Testing.Context);
   procedure Straight_Loop_Paths (Item : in out Landin.Testing.Context);
   procedure Steps_Divide_Together (Item : in out Landin.Testing.Context);
   procedure Failures_Show_Assembly (Item : in out Landin.Testing.Context);
   procedure Values_Out_Of_Frame (Item : in out Landin.Testing.Context);

   --  Source lowered, simplified and if-converted at Objective, as the
   --  driver does, then emitted; and the text of one routine in it.
   function Converted
     (Item : in out Landin.Testing.Context;
      Source : String;
      Objective : Opt.Objective) return String;
   function Routine (Text, Name : String) return String;

   procedure Lower
     (Item : in out Landin.Testing.Context;
      Work : in out Landin.Stages.Compilation; Text : String;
      Options : Opt.Options := Opt.Default_Options;
      Keep_Locals : Boolean := False)
   is
      Order : Landin.Stages.Pipeline;
      Written : constant Landin.Source.Source_Id :=
        Landin.Stages.Add_Source (Work, "x86-opt.ldn", Text);
   begin
      pragma Assert (Written /= Landin.Source.No_Source);
      Landin.Stages.Append (Order, Frontend'Access);
      Landin.Stages.Append (Order, Configurer'Access);
      Landin.Stages.Append (Order, Resolver'Access);
      Landin.Stages.Append (Order, Checker'Access);
      Landin.Stages.Append (Order, Lowerer'Access);
      declare
         Ran : constant Natural := Landin.Stages.Run (Order, Work);
      begin
         Landin.Testing.Check_Equal
           (Item, Ran, 5, "in-memory source reaches verified IR: "
            & Landin.Stages.Rendered_Report (Work));
         if Ran = 5 then
            declare
               Evidence : Reports.Report;
            begin
               Landin.IR.Pipeline.Run_Passes
                 (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
                  Landin.Stages.Level (Work), Options, Evidence, Keep_Locals);
               Landin.IR.Pipeline.Verify_Passes
                 (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work));
            end;
         end if;
      end;
   end Lower;

   function Emitted
     (Work : Landin.Stages.Compilation;
      Options : Opt.Options := Opt.Default_Options) return String
   is
      Fresh : Landin.Stages.Compilation :=
        Landin.Stages.Create
          (Landin.Stages.Target (Work), Landin.Stages.Level (Work));
      Order : Landin.Stages.Pipeline;
      Evidence : Reports.Report;
   begin
      for Index in 1 .. Landin.Stages.Source_Count (Work) loop
         declare
            Written : constant Landin.Source.Snapshot_Reference :=
              Landin.Stages.Source
                (Work, Landin.Stages.Nth_Source (Work, Index));
            Added : constant Landin.Source.Source_Id :=
              Landin.Stages.Add_Source
                (Fresh, Landin.Source.Name (Written.Element.all),
                 Landin.Source.Text (Written.Element.all));
         begin
            pragma Assert (Added /= Landin.Source.No_Source);
         end;
      end loop;
      Landin.Stages.Append (Order, Frontend'Access);
      Landin.Stages.Append (Order, Configurer'Access);
      Landin.Stages.Append (Order, Resolver'Access);
      Landin.Stages.Append (Order, Checker'Access);
      Landin.Stages.Append (Order, Lowerer'Access);
      if Landin.Stages.Run (Order, Fresh) /= 5 then
         raise Program_Error with "the source no longer lowers: "
           & Landin.Stages.Rendered_Report (Fresh);
      end if;
      --  At the compilation's own level, which the passes and the
      --  backend are each given.
      Landin.IR.Pipeline.Run_On_Verified
        (Landin.Stages.Code (Fresh).all, Landin.Stages.Target (Fresh),
         Landin.Stages.Level (Fresh), Options, Evidence);
      declare
         Assembly : US.Unbounded_String;
         Emitted_Report : Reports.Report;
      begin
         X86.Emit
           (Landin.Stages.Code (Fresh).all,
            Landin.Stages.Meanings (Fresh).all,
            Landin.Stages.Identities (Fresh).all,
            Landin.Stages.Target (Fresh), Options, Assembly, Emitted_Report,
            Level => Landin.Stages.Level (Fresh));
         return US.To_String (Assembly);
      end;
   end Emitted;

   --  Lines that move a float between two XMM registers with a scalar
   --  movss or movsd, which merges into the destination.
   function Merging_Moves (Text : String) return Natural is
      Count : Natural := 0;
      First : Positive := Text'First;
   begin
      for Index in Text'Range loop
         if Text (Index) = LF then
            declare
               Line : constant String := Text (First .. Index - 1);
            begin
               if (Contains (Line, "movsd %xmm")
                   or else Contains (Line, "movss %xmm"))
                 and then Contains (Line, ", %xmm")
               then
                  Count := Count + 1;
               end if;
            end;
            First := Index + 1;
         end if;
      end loop;
      return Count;
   end Merging_Moves;

   procedure Selected_Instructions (Item : in out Landin.Testing.Context) is
      Stream : Machine.Stream;
   begin
      Landin.Testing.Check
        (Item, Machine.Selected ("movq %rbx, %rbx") = ""
         and then Machine.Selected ("movb %r12b, %r12b") = ""
         and then Machine.Selected ("movw %r13w, %r13w") = ""
         and then Machine.Selected ("movl %ebx, %ebx") = "movl %ebx, %ebx",
         "self moves disappear only without upper-half effects");
      Landin.Testing.Check
        (Item, Machine.Selected ("movabsq $2147483647, %rax") =
           "movq $2147483647, %rax"
         and then Machine.Selected ("movabsq $-2147483648, %rax") =
           "movq $-2147483648, %rax"
         and then Machine.Selected ("movabsq $2147483648, %rax") =
           "movabsq $2147483648, %rax",
         "immediate selection respects sign-extension boundaries");
      Landin.Testing.Check
        (Item, Machine.Fits_Arithmetic_Immediate (0)
         and then Machine.Fits_Arithmetic_Immediate (2_147_483_647)
         and then not Machine.Fits_Arithmetic_Immediate (2_147_483_648)
         and then not Machine.Fits_Arithmetic_Immediate (4_294_967_295)
         and then not Machine.Fits_Arithmetic_Immediate
           (18_446_744_073_709_551_615),
         "target byte counts cannot use sign-extended negative immediates");
      Machine.Instruction (Stream, "pushq %rbp");
      Machine.Instruction (Stream, "movq -8(%rbp), %rax");
      Machine.Instruction (Stream, "movq %rax, -16(%rbp)");
      Machine.Instruction (Stream, "addq $1, -16(%rbp)");
      Machine.Instruction (Stream, "leaq -16(%rbp), %rdi");
      Machine.Instruction (Stream, "call target");
      Machine.Instruction (Stream, "call *%r11");
      Machine.Instruction (Stream, "popq %rbp");
      Machine.Instruction (Stream, "ret");
      Machine.Seal (Stream);
      declare
         Counts : constant Reports.Routine_Statistics :=
           Machine.Statistics (Stream);
      begin
         Landin.Testing.Check
           (Item, Counts.Instructions = 9 and then Counts.Stack_Loads = 4
            and then Counts.Stack_Stores = 5
            and then Counts.Direct_Calls = 1
            and then Counts.Indirect_Calls = 1,
            "selected sites and explicit stack traffic are counted once");
      end;
   end Selected_Instructions;

   procedure Canonical_Bodies (Item : in out Landin.Testing.Context) is
      Left, Right, Relocation, Width, Condition : Machine.Stream;

      procedure Fill
        (Into : in out Machine.Stream;
         Label_Name, Symbol, Load, Jump : String);

      procedure Fill
        (Into : in out Machine.Stream; Label_Name, Symbol, Load, Jump : String)
      is
      begin
         Machine.Define_Label (Into, Label_Name);
         Machine.Instruction (Into, Load);
         Machine.Instruction (Into, "leaq " & Symbol & "+8(%rip), %rdi");
         Machine.Instruction (Into, Jump & " " & Label_Name);
         Machine.Instruction (Into, "ret");
         Machine.Seal (Into);
      end Fill;
   begin
      Fill (Left, ".L1_check", "external", "movl %ebx, %eax", "jne");
      Fill (Right, ".L9_check", "external", "movl %ebx, %eax", "jne");
      Fill (Relocation, ".L8_check", "other", "movl %ebx, %eax", "jne");
      Fill (Width, ".L7_check", "external", "movq %rbx, %rax", "jne");
      Fill (Condition, ".L6_check", "external", "movl %ebx, %eax", "je");
      Landin.Testing.Check
        (Item, Machine.Equivalent (Left, Right)
         and then not Machine.Equivalent (Left, Relocation)
         and then not Machine.Equivalent (Left, Width)
         and then not Machine.Equivalent (Left, Condition),
         "local labels canonicalize but relocations widths and checks do not");
   end Canonical_Bodies;

   procedure Naked_Bodies (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "extern(naked) first: () -> none =" & LF
        & "    assembler.block(""ret"")" & LF & "end first" & LF
        & "extern(naked) second: () -> none =" & LF
        & "    assembler.block(""ret"")" & LF & "end second" & LF
        & "public main: () -> (code: i32) = code = 0 end main";
   begin
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
         begin
            Check_Assembly
              (Item, Text,
               Contains (Routine (Text, "first"), "ret" & LF)
               and then Contains (Routine (Text, "second"), "ret" & LF)
               and then not Contains (Text, ".set first,")
               and then not Contains (Text, ".set second,"),
               "private naked entries emit independently at "
               & Opt.Objective'Image (Objective));
         end;
      end loop;
   end Naked_Bodies;

   procedure Loop_Allocation (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Reference, Optimized : Reports.Report;
      Before, After : US.Unbounded_String;
   begin
      --  The call keeps `i` and `total` live across it, so they need the
      --  callee-saved registers a leaf would not; without it the routine
      --  `refine compile` emits is a leaf whose values all fit
      --  caller-saved registers, which Small_Routines covers.
      Lower
        (Item, Work,
         "public sum: (limit: i32) -> (result: i32) =" & LF
         & "mut i: i32 = 0 mut total: i32 = 0" & LF
         & "while i < limit do total = total + step(i) inc i end while" & LF
         & "result = total end sum" & LF
         & "step: (x: i32) -> (r: i32) = r = x end step");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Stages.Target (Work);
         Plan : constant Alloc.Plan :=
           Alloc.Make (Code, 1, Facts, Opt.Default_Options);
         Again : constant Alloc.Plan :=
           Alloc.Make (Code, 1, Facts, Opt.Default_Options);
         Promoted : Natural := 0;
      begin
         for Place of Plan.Slot loop
            if Place.Kind = Alloc.GP then
               Promoted := Promoted + 1;
            end if;
         end loop;
         Landin.Testing.Check
           (Item, Promoted >= 2 and then Alloc.Save_Count (Plan) > 0
            and then Plan.Slot = Again.Slot and then Plan.Value = Again.Value
            and then Plan.Used = Again.Used,
            "loop scalars promote with a repeatable physical register plan:"
            & Natural'Image (Promoted) & " promoted," & Natural'Image
              (Alloc.Save_Count (Plan)) & " saved");
         Landin.Testing.Check
           (Item, X86.Frame_Is_Addressable (Code, 1, Facts,
                                           Opt.Default_Options),
            "preflight accepts the same optimized frame");
         X86.Emit
           (Code, Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all, Facts,
            Opt.Reference_Options, Before, Reference);
         X86.Emit
           (Code, Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all, Facts,
            Opt.Default_Options, After, Optimized);
         declare
            Old : constant Reports.Routine_Statistics :=
              Reports.Nth_Routine (Reference, 1);
            New_Counts : constant Reports.Routine_Statistics :=
              Reports.Nth_Routine (Optimized, 1);
         begin
            Landin.Testing.Check
              (Item, New_Counts.Stack_Loads + New_Counts.Stack_Stores
                 < Old.Stack_Loads + Old.Stack_Stores
               and then New_Counts.Frame_Bytes < Old.Frame_Bytes
               and then New_Counts.Register_Count = Alloc.Held_Count (Plan),
               "loop traffic frame and reports reflect actual allocation");
         end;
         Check_Assembly
           (Item,
            Labelled ("reference", US.To_String (Before))
            & Labelled ("default", US.To_String (After)),
            US.To_String (After) = Emitted (Work)
            and then Contains (US.To_String (Before), "setl %al")
            and then not Contains (US.To_String (After), "setl %al")
            and then Contains (US.To_String (After), "ud2"),
            "emission repeats and fuses comparisons without lost traps");
         declare
            Again_Report : Reports.Report;
            Again_Text : US.Unbounded_String;
         begin
            X86.Emit
              (Code, Landin.Stages.Meanings (Work).all,
               Landin.Stages.Identities (Work).all, Facts,
               Opt.Default_Options, Again_Text, Again_Report);
            Check_Assembly
              (Item,
               Labelled ("first", US.To_String (After))
               & Labelled ("again", US.To_String (Again_Text)),
               Reports.JSON (Optimized, Facts, Opt.Default_Options)
                 = Reports.JSON (Again_Report, Facts, Opt.Default_Options)
               and then US.To_String (Again_Text) = US.To_String (After),
               "typed reports and assembly repeat together");
         end;
      end;
   end Loop_Allocation;

   --  Twelve conditional updates give the u32 local, the first u32 slot,
   --  the most static references; the nested loop gives usize the weight.
   --  The call in the inner loop leaves the slots only the callee-saved
   --  registers, fewer than the slots, so each objective must rank them.
   procedure Loop_Nesting (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Speed : constant Opt.Options := (Opt.Speed, Opt.Auto);
      Updates : US.Unbounded_String;
      HT : constant Character := Character'Val (9);
   begin
      --  Each arm also stores to a module variable, so if-conversion,
      --  which at size and speed turns an arm that touches only private
      --  slots into a choice, leaves the twelve branches and their blocks.
      for Bound in 1 .. 12 loop
         US.Append
           (Updates, "if limit >" & Natural'Image (Bound)
            & " then setup = setup + 1 seen = 1 end if" & LF);
      end loop;
      Lower
        (Item, Work,
         "public walk: (limit: usize) -> (result: usize) =" & LF
         & "mut setup: u32 = 0" & LF & US.To_String (Updates)
         & "mut i: usize = 0 mut total: usize = 0" & LF
         & "while i < limit do mut j: usize = 0" & LF
         & "while j < limit do total = total + step(j) + i inc j"
         & " end while" & LF
         & "inc i end while" & LF
         & "result = total + usize(setup) end walk" & LF
         & "step: (x: usize) -> (r: usize) = r = x end step" & LF
         & "mut seen: u32 = 0");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Stages.Target (Work);
         Compact : constant Alloc.Plan :=
           Alloc.Make (Code, 1, Facts, Opt.Default_Options);
         Fast : constant Alloc.Plan := Alloc.Make (Code, 1, Facts, Speed);
         Setup, Promoted : Natural := 0;
         Shared : Boolean := False;
      begin
         for Index in 1 .. IR.Slot_Count (Code, 1) loop
            if Setup = 0 and then IR.Type_Of (Code, 1, IR.Slot_Id (Index))
              = Landin.Types.U32
            then
               Setup := Index;
            end if;
            --  A register over the slot's live interval.
            if Fast.Slot (Index).Kind = Alloc.GP then
               Promoted := Promoted + 1;
            end if;
         end loop;
         Landin.Testing.Check
           (Item, Setup /= 0
            and then Compact.Slot (Setup).Kind = Alloc.GP
            and then Fast.Slot (Setup).Kind = Alloc.Stack
            and then Promoted >= 3,
            "speed weights slot references by loop nesting; size counts");
         for Index in 1 .. IR.Value_Count (Code, 1) loop
            for Position in 1 .. IR.Operand_Count
              (Code, 1, IR.Value_Id (Index))
            loop
               declare
                  Defined : Alloc.Location renames Compact.Value (Index);
                  Operand : Alloc.Location renames Compact.Value
                    (Positive (IR.Nth_Operand
                       (Code, 1, IR.Value_Id (Index), Position)));
               begin
                  Shared := Shared
                    or else (Defined.Kind = Alloc.GP
                             and then Operand.Kind = Alloc.GP
                             and then Defined.Register = Operand.Register);
               end;
            end loop;
         end loop;
         Landin.Testing.Check
           (Item, Shared,
            "a result may take the register its last operand frees");
         Check_Assembly
           (Item,
            Labelled ("size", Emitted (Work))
            & Labelled ("speed", Emitted (Work, Speed)),
            Shaped (Emitted (Work), "jbe .L@_@" & LF)
            and then Shaped (Emitted (Work, Speed), "jbe .L@_@" & LF)
            and then not Contains
              (Emitted (Work), ":" & LF & HT & "jmp .L")
            and then not Contains
              (Emitted (Work, Speed), ":" & LF & HT & "jmp .L"),
            "no block that only jumps on is emitted (D2096)");
      end;
   end Loop_Nesting;

   --  `step` is stored and then read in the loop body alone, so it is dead
   --  on entering that block and after its last read there.
   procedure Single_Block_Spans (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Speed : constant Opt.Options := (Opt.Speed, Opt.Auto);
   begin
      Lower
        (Item, Work,
         "public spans: (limit: usize) -> (result: usize) =" & LF
         & "mut total: usize = 0 mut i: usize = 0" & LF
         & "while i < limit do step: usize = i * 3" & LF
         & "total = total + step + step inc i end while" & LF
         & "result = total end spans");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Stages.Target (Work);
         Compact : constant Alloc.Plan :=
           Alloc.Make (Code, 1, Facts, Opt.Default_Options);
         Fast : constant Alloc.Plan := Alloc.Make (Code, 1, Facts, Speed);
         Spanned : Boolean := False;
         Kept : Boolean := True;
      begin
         for Index in 1 .. IR.Slot_Count (Code, 1) loop
            declare
               Place : Alloc.Location renames Fast.Slot (Index);
            begin
               if IR.Declares (Code, 1, IR.Slot_Id (Index))
                 /= IR.No_Declaration
                 and then Place.From /= IR.No_Value
               then
                  Spanned := Spanned
                    or else (Place.Kind = Alloc.GP
                             and then IR.Op_Of (Code, 1, Place.From)
                               = IR.Store
                             and then IR.Block_Of (Code, 1, Place.From)
                               = IR.Block_Of (Code, 1, Place.Through));
                  Kept := Kept
                    and then (Compact.Slot (Index).Kind = Alloc.Stack
                              or else Compact.Slot (Index).From
                                = IR.No_Value);
               end if;
            end;
         end loop;
         Landin.Testing.Check
           (Item, Spanned and then Kept,
            "speed spans a single-block variable; size holds it throughout");
         Check_Assembly
           (Item, Emitted (Work, Speed),
            Emitted (Work, Speed) = Emitted (Work, Speed)
            and then Fast.Slot = Alloc.Make (Code, 1, Facts, Speed).Slot,
            "single-block spans repeat");
      end;
   end Single_Block_Spans;

   --  Four counters live in four loops one after another, beside the
   --  address an inout array arrives as: more than three slots hold a
   --  register, and counters whose intervals are disjoint share one.
   procedure Slot_Intervals (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Speed : constant Opt.Options := (Opt.Speed, Opt.Auto);
   begin
      Lower
        (Item, Work,
         "public walk: (inout values: [8]u8, limit: usize)" & LF
         & "-> (result: usize) =" & LF
         & "mut total: usize = 0 mut a: usize = 0" & LF
         & "while a < limit do total = total + usize(values[a]) inc a"
         & " end while" & LF
         & "mut b: usize = 0" & LF
         & "while b < limit do total = total + b inc b end while" & LF
         & "mut c: usize = 0" & LF
         & "while c < limit do total = total + c inc c end while" & LF
         & "mut d: usize = 0" & LF
         & "while d < limit do total = total + d inc d end while" & LF
         & "result = total end walk");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Stages.Target (Work);
         Fast : constant Alloc.Plan := Alloc.Make (Code, 1, Facts, Speed);
         Held, Narrowed : Natural := 0;
         Shared, Address, Caller_Saved : Boolean := False;
      begin
         for Index in 1 .. IR.Slot_Count (Code, 1) loop
            if Fast.Slot (Index).Kind = Alloc.GP then
               Held := Held + 1;
               Address := Address
                 or else IR.Is_Address (Code, 1, IR.Slot_Id (Index));
               if Fast.Slot (Index).From /= IR.No_Value then
                  Narrowed := Narrowed + 1;
               end if;
               for Other in 1 .. Index - 1 loop
                  Shared := Shared
                    or else (Fast.Slot (Other).Kind = Alloc.GP
                             and then Fast.Slot (Other).Register
                               = Fast.Slot (Index).Register);
               end loop;
            end if;
         end loop;
         for Index in 1 .. IR.Value_Count (Code, 1) loop
            Caller_Saved := Caller_Saved
              or else (Fast.Value (Index).Kind = Alloc.GP
                       and then Fast.Value (Index).Register
                         in Alloc.Caller_Saved);
         end loop;
         Landin.Testing.Check
           (Item, Held > 3 and then Narrowed > 3 and then Shared,
            "slots with disjoint intervals share a register");
         Landin.Testing.Check
           (Item, Address, "an address slot holds a register");
         Landin.Testing.Check
           (Item, Caller_Saved,
            "a value with no call in its interval holds a caller-saved"
            & " register");
         Landin.Testing.Check
           (Item, Fast.Slot = Alloc.Make (Code, 1, Facts, Speed).Slot,
            "slot intervals repeat");
      end;
   end Slot_Intervals;

   procedure Float_Registers (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Speed : constant Opt.Options := (Opt.Speed, Opt.Auto);
      Before, After : US.Unbounded_String;
      Old_Report, New_Report : Reports.Report;
   begin
      Lower
        (Item, Work,
         "public twice: (value: f64) -> (result: f64) = "
         & "working: f64 = value "
         & "result = working * 2.0 + working end twice "
         & "public caller: (value: f64) -> (result: f64) = "
         & "result = twice(value) + value end caller", Keep_Locals => True);
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Stages.Target (Work);
         Plan : constant Alloc.Plan := Alloc.Make (Code, 1, Facts, Speed);
         Again : constant Alloc.Plan := Alloc.Make (Code, 1, Facts, Speed);
         Calling : constant Alloc.Plan := Alloc.Make (Code, 2, Facts, Speed);
         Compact : constant Alloc.Plan := Alloc.Make
           (Code, 1, Facts, Opt.Default_Options);
         Plain : constant Alloc.Plan := Alloc.Make
           (Code, 1, Facts, (Opt.None, Opt.Off));
         Slots, Values : Natural := 0;

         --  SysV preserves no XMM register across a call, so no value
         --  defined before one may be read from an XMM register after it.
         function Spans_Call
           (Of_Plan : Alloc.Plan; Routine : IR.Item_Id) return Boolean;

         function Spans_Call
           (Of_Plan : Alloc.Plan; Routine : IR.Item_Id) return Boolean
         is
            Defined : array (1 .. IR.Value_Count (Code, Routine)) of Natural
              := [others => 0];
            Called : Natural;
         begin
            for Block in 1 .. IR.Block_Count (Code, Routine) loop
               Called := 0;
               for Position in 1 .. IR.Length
                 (Code, Routine, IR.Block_Id (Block))
               loop
                  declare
                     Value : constant IR.Value_Id := IR.Nth_Value
                       (Code, Routine, IR.Block_Id (Block), Position);
                  begin
                     Defined (Positive (Value)) := Position;
                     for Which in 1 .. IR.Operand_Count
                       (Code, Routine, Value)
                     loop
                        declare
                           Operand : constant Positive := Positive
                             (IR.Nth_Operand (Code, Routine, Value, Which));
                        begin
                           if Of_Plan.Value (Operand).Kind = Alloc.SSE
                             and then Defined (Operand) < Called
                           then
                              return True;
                           end if;
                        end;
                     end loop;
                     if IR.Op_Of (Code, Routine, Value)
                       in IR.Call | IR.Indirect_Call
                     then
                        Called := Position;
                     end if;
                  end;
               end loop;
            end loop;
            return False;
         end Spans_Call;
      begin
         for Place of Plan.Slot loop
            if Place.Kind = Alloc.SSE then
               Slots := Slots + 1;
            end if;
         end loop;
         for Place of Plan.Value loop
            if Place.Kind = Alloc.SSE then
               Values := Values + 1;
            end if;
         end loop;
         Landin.Testing.Check
           (Item, Slots > 0 and then Values > 0
            and then Plan.Slot = Again.Slot
            and then Plan.Value = Again.Value
            and then Plan.Used_SSE = Again.Used_SSE
            and then Alloc.SSE_Count (Calling) > 0
            and then not Spans_Call (Calling, 2)
            and then Alloc.SSE_Count (Compact) > 0
            and then Alloc.SSE_Count (Plain) = 0,
            "size and speed floats use repeatable XMM locations no call"
            & " clobbers, and none uses none (D1625)");
         X86.Emit
           (Code, Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all, Facts,
            Opt.Default_Options, Before, Old_Report);
         X86.Emit
           (Code, Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all, Facts,
            Speed, After, New_Report);
         declare
            Old : constant Reports.Routine_Statistics :=
              Reports.Nth_Routine (Old_Report, 1);
            New_Counts : constant Reports.Routine_Statistics :=
              Reports.Nth_Routine (New_Report, 1);
         begin
            Check_Assembly
              (Item, US.To_String (After),
               New_Counts.Stack_Loads + New_Counts.Stack_Stores
                 < Old.Stack_Loads + Old.Stack_Stores
               and then New_Counts.Frame_Bytes < Old.Frame_Bytes
               and then New_Counts.Register_Count = Alloc.Held_Count (Plan)
               and then Alloc.Held_Count (Plan)
                 >= Alloc.Save_Count (Plan) + Alloc.SSE_Count (Plan)
               and then Contains (US.To_String (After), "%xmm8")
               and then Contains (US.To_String (After), "mulsd"),
               "float allocation reduces measured stack traffic and frame");
            Check_Assembly
              (Item, US.To_String (After),
               Merging_Moves (US.To_String (After)) = 0,
               "register float copies move whole registers, not merging");
         end;
         --  D5397: x86-64-v3, the default, reads a copy's source in its
         --  place, so the copies are seen at the baseline.
         declare
            Baseline : US.Unbounded_String;
            Baseline_Report : Reports.Report;
         begin
            X86.Emit
              (Code, Landin.Stages.Meanings (Work).all,
               Landin.Stages.Identities (Work).all, Facts,
               Speed, Baseline, Baseline_Report,
               Level => Landin.Targets.Levels.Level_Named
                 (Facts, "x86-64-v1"));
            Check_Assembly
              (Item, US.To_String (Baseline),
               Contains (US.To_String (Baseline), "movapd %xmm")
               and then Merging_Moves (US.To_String (Baseline)) = 0,
               "baseline float copies move whole registers, not merging");
         end;
         declare
            Info : aliased Landin.Debugging.Information
              (Landin.Stages.Trees (Work), Landin.Stages.Sources (Work));
            Debug_Text : US.Unbounded_String;
            Debug_Report : Reports.Report;
         begin
            Landin.Debugging.Append
              (Info, Landin.Stages.Source (Work, 1));
            X86.Emit
              (Code, Landin.Stages.Meanings (Work).all,
               Landin.Stages.Identities (Work).all, Facts, Speed,
               Debug_Text, Debug_Report, Debug => Info'Access);
            Check_Assembly
              (Item, US.To_String (Debug_Text),
               Contains (US.To_String (Debug_Text), "working")
               and then Contains
                 (US.To_String (Debug_Text), ".byte 105"),
               "promoted float local has an XMM8 DWARF location");
         end;
      end;
   end Float_Registers;

   procedure Pressure_And_C_Scalars (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Native_Source : constant String :=
        "consume: (a: i64, b: i64, c: i64, d: i64, e: i64, f: i64, "
        & "g: i64, h: i64) -> (r: i64) = r = a+b+c+d+e+f+g+h end consume "
        & "public pressure: (x: i64) -> (r: i64) = "
        & "r = consume(x+1,x+2,x+3,x+4,x+5,x+6,x+7,x+8) "
        & "+ consume(x+11,x+12,x+13,x+14,x+15,x+16,x+17,x+18) end pressure";
      C_Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work, Native_Source);
      declare
         Plan : constant Alloc.Plan := Alloc.Make
           (Landin.Stages.Code (Work).all, 2, Landin.Stages.Target (Work),
            Opt.Default_Options);
         Stack_Values : Natural := 0;
      begin
         for Place of Plan.Value loop
            if Place.Kind = Alloc.Stack then
               Stack_Values := Stack_Values + 1;
            end if;
         end loop;
         Landin.Testing.Check
           (Item, Alloc.Save_Count (Plan) = 5 and then Plan.Spill_Homes > 0
            and then Plan.Spill_Homes < Stack_Values,
            "simultaneous arguments pressure all GP homes and reuse spills");
         Check_Assembly
           (Item, Emitted (Work),
            Contains (Emitted (Work), "call "),
            "pressure emission retains the native call");
      end;
      Lower
        (Item, C_Work,
         "extern(c) link(symbol: ""foreign_step"") step: "
         & "(x: i64) -> (r: i64) "
         & "public caller: (x: i64) -> (r: i64) = "
         & "r = x + step(x+1) + step(x+2) + x end caller");
      declare
         Code : IR.Unit renames Landin.Stages.Code (C_Work).all;
         Plan : constant Alloc.Plan := Alloc.Make
           (Code, 2, Landin.Stages.Target (C_Work), Opt.Default_Options);
         Calls : Natural := 0;
         Register_Arguments : Natural := 0;
      begin
         for Index in 1 .. IR.Value_Count (Code, 2) loop
            declare
               Value : constant IR.Value_Id := IR.Value_Id (Index);
            begin
               if IR.Op_Of (Code, 2, Value) = IR.Call then
                  Calls := Calls + 1;
                  Landin.Testing.Check
                    (Item, Plan.Value (Index).Kind = Alloc.Stack
                     and then Plan.Value (Index).Address_Required,
                     "C result has a distinct live addressable home");
                  for Position in 1 .. IR.Operand_Count (Code, 2, Value) loop
                     declare
                        Argument : constant Positive := Positive
                          (IR.Nth_Operand (Code, 2, Value, Position));
                     begin
                        Landin.Testing.Check
                          (Item, not Plan.Value (Argument).Address_Required,
                           "scalar C arguments do not require an address");
                        if Plan.Value (Argument).Kind = Alloc.GP then
                           Register_Arguments := Register_Arguments + 1;
                        end if;
                     end;
                  end loop;
               end if;
            end;
         end loop;
         Check_Assembly
           (Item, Emitted (C_Work),
            Calls = 2 and then Register_Arguments > 0
            and then Contains (Emitted (C_Work), "foreign_step")
            and then Shaped (Emitted (C_Work), "movq %@, %rdi")
            and then not Shaped
              (Emitted (C_Work), "movq 0(%@), %@" & LF & Character'Val (9)
               & "movq %@, %rdi"),
            "foreign calls load scalar values without address roundtrips");
      end;
   end Pressure_And_C_Scalars;

   procedure Bounded_Probes (Item : in out Landin.Testing.Context) is
      type Length_Array is array (Positive range <>) of Positive;
      Lengths : constant Length_Array := [4096, 8192, 1048583];
   begin
      for Length of Lengths loop
         declare
            Work : Landin.Stages.Compilation :=
              Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         begin
            Lower
              (Item, Work,
               "public probe: () -> (r: u8) = mut bytes: ["
               & Ada.Strings.Fixed.Trim (Integer'Image (Length),
                                         Ada.Strings.Both)
               & "]u8 = zeroed bytes[0] = 7 r = bytes[0] end probe");
            for Objective in Opt.Objective loop
               declare
                  Text : constant String := Emitted
                    (Work, (Objective, Opt.Off));
               begin
                  Check_Assembly
                    (Item, Text,
                     Contains (Text, "subq $4096, %rsp")
                     and then Contains (Text, "orq $0, (%rsp)")
                     and then Shaped (Text, "cmpq %@, %rsp")
                     and then Text'Length < 20000,
                     "page probing is bounded code even for a megabyte frame");
               end;
            end loop;
         end;
      end loop;
   end Bounded_Probes;

   procedure C_Entry_Saves (Item : in out Landin.Testing.Context) is
      Empty : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Mixed : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Empty,
             "public extern(c) empty: () -> (r: i32) = "
             & "r = 42 end empty");
      declare
         Text : constant String := Emitted (Empty);
      begin
         Check_Assembly
           (Item, Text,
            not Contains (Text, "subq $112, %rsp")
            and then not Contains (Text, "addq $112, %rsp")
            and then not Contains (Text, "(%rsp)"),
            "an empty C entry does not stage argument registers");
      end;

      Lower (Item, Mixed,
             "public extern(c) mixed: (i: i64, f: f64) -> (r: i64) = "
             & "r = i end mixed");
      declare
         Text : constant String := Emitted (Mixed);
      begin
         Check_Assembly
           (Item, Text,
            Contains (Text, "movq %rdi, 0(%rsp)")
            and then Contains (Text, "movq %xmm0, 8(%rsp)")
            and then Shaped (Text, "movq 8(%rsp), %@")
            and then not Contains (Text, "movq %rsi, 8(%rsp)")
            and then not Contains (Text, "movq %xmm1, 16(%rsp)"),
            "a mixed C entry saves only the used register prefixes");
      end;
   end C_Entry_Saves;

   procedure Final_Folding (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Observed : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower
        (Item, Work,
         "first: (x: i32) -> (r: i32) = r = x end first "
         & "second: (x: u32) -> (r: u32) = r = x end second "
         & "public visible: (x: i32) -> (r: i32) = r = x end visible "
         & "public extern(c) exported: (x: i32) -> (r: i32) = r = x "
         & "end exported");
      declare
         Text : constant String := Emitted (Work);
         Reference : constant String := Emitted (Work, Opt.Reference_Options);
      begin
         --  D415: an export keeps its own entry; `public` alone does not.
         Check_Assembly
           (Item,
            Labelled ("default", Text)
            & Labelled ("reference", Reference),
            Contains (Text, ".set ")
            and then not Contains (Reference, ".set ")
            and then Contains (Text, "exported:")
            and then not Contains (Text, ".set exported,")
            and then not Contains (Text, "%rbx")
            and then Text = Emitted (Work),
            "ordinary final bodies fold without merging an export's entry"
            & " identity or charging a tiny leaf for callee saves");
      end;
      Lower
        (Item, Observed,
         "callback: type = (x: i32) -> (r: i32) "
         & "first_observed: (x: i32) -> (r: i32) = "
         & "r = x end first_observed "
         & "second_observed: (x: i32) -> (r: i32) = "
         & "r = x end second_observed "
         & "mut current: callback = first_observed "
         & "public invoke: (x: i32) -> (r: i32) = "
         & "current = second_observed r = current(x) end invoke");
      Check_Assembly
        (Item, Emitted (Observed),
         not Contains (Emitted (Observed), ".set "),
         "static image and runtime function addresses both prevent folding");
   end Final_Folding;

   --  D255: at x86-64-v3 a variable 32- or 64-bit shift is BMI2's, which
   --  shifts by any register, and at the baseline it is the legacy shift by
   --  %cl.  The 8- and 16-bit shifts BMI2 has no form for stay legacy at
   --  both, and every guard [0320] and [1950] ask for is kept at both.
   --  D4560: an array of a vector register's size is held in one, its
   --  element-wise float and wrapping arithmetic one instruction a lane
   --  operation: 16-byte arrays in XMM registers at x86-64-v1 in the SSE2
   --  forms, and 32-byte ones in YMM registers at x86-64-v3 in the VEX
   --  forms.  D5158: a call to code refine did not write, a C import's,
   --  and a return to it, from a routine C calls, then clear the upper
   --  halves; a return to refine's own code clears nothing.  A
   --  32-byte array below v3, and a checked integer operation at any
   --  level, keep D209's element loop.  The kernel's sums stay in their
   --  registers across its loop, at size and speed.
   procedure Arrays_In_Vector_Registers
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "public lanes: (a: [2]f64, b: [4]f32, c: [16]u8, d: [4]f64,"
        & " e: [4]i32) -> (r: f64) =" & LF
        & "    f := a * 2.0 + a" & LF
        & "    g := -b - b" & LF
        & "    h := c +% c" & LF
        & "    k := d * d" & LF
        & "    m := e + e" & LF
        & "    r = f[1] + f64(g[3]) + f64(h[15]) + k[2] + f64(m[0])" & LF
        & "end lanes" & LF
        & "public sums: (a: []f64, n: usize) -> (r: f64) =" & LF
        & "    mut s: [2]f64 = zeroed" & LF
        & "    for p in 0..<n do" & LF
        & "        s = s + a[p]" & LF
        & "    end for" & LF
        & "    r = s[0] + s[1]" & LF
        & "end sums" & LF
        & "extern(c) seen: (x: f64) -> none" & LF
        & "public calls_out: (d: [4]f64) -> (r: f64) =" & LF
        & "    k := d * d" & LF
        & "    seen(k[0])" & LF
        & "    r = k[1]" & LF
        & "end calls_out" & LF
        & "public extern(c) returns_to_c: (x: f64) -> (r: f64) =" & LF
        & "    d: [4]f64 = [x, x, x, x]" & LF
        & "    k := d * d" & LF
        & "    r = k[1]" & LF
        & "end returns_to_c" & LF;
      Linux : constant Landin.Targets.Target_Facts :=
        Landin.Targets.Linux_X86_64;
      HT : constant Character := Character'Val (9);

      function At_Level
        (Name : String; Objective : Opt.Objective;
         Facts : Landin.Targets.Target_Facts := Linux) return String;

      function At_Level
        (Name : String; Objective : Opt.Objective;
         Facts : Landin.Targets.Target_Facts := Linux) return String
      is
         Level : constant Landin.Targets.Levels.Feature_Level :=
           Landin.Targets.Levels.Level_Named (Facts, Name);
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Facts, Level);
         Assembly : US.Unbounded_String;
         Report : Reports.Report;
      begin
         Lower (Item, Work, Source, (Objective, Opt.Off));
         X86.Emit
           (Landin.Stages.Code (Work).all,
            Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all, Facts,
            (Objective, Opt.Off), Assembly, Report, Level => Level);
         return US.To_String (Assembly);
      end At_Level;

      function Routine (Text, Name : String) return String
        is (Text (Ada.Strings.Fixed.Index (Text, Name & ":")
                  .. Ada.Strings.Fixed.Index (Text, ".size " & Name)));
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Base : constant String := At_Level ("x86-64-v1", Objective);
            Three : constant String := At_Level ("x86-64-v3", Objective);
            Base_Lanes : constant String := Routine (Base, "lanes");
            Three_Lanes : constant String := Routine (Three, "lanes");
            Base_Sums : constant String := Routine (Base, "sums");
         begin
            Check_Assembly
              (Item, Base_Lanes,
               Contains (Base_Lanes, "mulpd ")
               and then Contains (Base_Lanes, "addpd ")
               and then Contains (Base_Lanes, "subps ")
               and then Contains (Base_Lanes, "xorps ")
               and then Contains (Base_Lanes, "paddb ")
               and then not Contains (Base_Lanes, "%ymm")
               and then not Contains (Base_Lanes, "vzeroupper"),
               "x86-64-v1 holds 16-byte arrays in XMM registers");
            Check_Assembly
              (Item, Three_Lanes,
               Contains (Three_Lanes, "vmulpd %ymm")
               and then Contains (Three_Lanes, "vmulpd ")
               and then Contains (Three_Lanes, "vpaddb ")
               and then not Contains (Three_Lanes, "vzeroupper"),
               "x86-64-v3 holds 32-byte arrays in YMM registers, and"
               & " returns to refine's own code clearing nothing");
            Check_Assembly
              (Item, Routine (Three, "calls_out")
                 & Routine (Three, "returns_to_c"),
               Contains (Routine (Three, "calls_out"),
                         "vzeroupper" & LF & HT & "call seen")
               and then Contains (Routine (Three, "returns_to_c"),
                                  "vzeroupper" & LF & HT & "movq %rbp, %rsp"
                                  & LF & HT & "popq %rbp" & LF & HT & "ret"),
               "a call to C and a return to C clear the upper halves,"
               & " the return before its teardown");
            --  D5702: Windows' unwinder reads an epilogue only as the
            --  stack pointer's restore, the pops and `ret`, so the clear
            --  comes before them.
            declare
               Windows : constant String := At_Level
                 ("x86-64-v3", Objective, Landin.Targets.Windows_X86_64);
            begin
               Check_Assembly
                 (Item, Windows,
                  Contains (Windows, "vzeroupper")
                  and then Contains (Windows, "leaq (%rbp), %rsp" & LF
                                     & HT & "popq %rbp" & LF & HT & "ret")
                  and then not Contains (Windows, "popq %rbp" & LF & HT
                                         & "vzeroupper")
                  and then not Contains (Windows, "vzeroupper" & LF & HT
                                         & "ret"),
                  "a Windows return to C clears the upper halves before"
                  & " its epilogue");
            end;
            Check_Assembly
              (Item, Base_Lanes & Three_Lanes,
               not Contains (Base_Lanes, "paddd ")
               and then not Contains (Three_Lanes, "vpaddd "),
               "a checked integer operation keeps its element loop");
            Check_Assembly
              (Item, Base_Sums,
               Contains (Base_Sums, "addpd %xmm")
               and then not Contains (Base_Sums, "movupd -"),
               "a loop's sums stay in a register");
         end;
      end loop;
   end Arrays_In_Vector_Registers;

   procedure Vector_Memory_Sources (Item : in out Landin.Testing.Context) is
      Facts : constant Landin.Targets.Target_Facts :=
        Landin.Targets.Linux_X86_64;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create
          (Facts, Landin.Targets.Levels.Level_Named (Facts, "x86-64-v3"));
      Source : constant String :=
        "public doubles: (p: ptr f64, a: ptr [4]f64) -> (r: f64) = "
        & "mut s: [4]f64 = zeroed b: [4]f64 = [of p.val] "
        & "s = compiler.fused_multiply_add(b, a.val, s) "
        & "r = s[0] + b[1] end doubles "
        & "public singles: (p: ptr f32, a: ptr [8]f32) -> (r: f32) = "
        & "mut s: [8]f32 = zeroed b: [8]f32 = [of p.val] "
        & "s = compiler.fused_multiply_add(a.val, b, s) "
        & "r = s[0] end singles "
        & "public shared: (a: ptr [4]f64) -> (r: f64) = "
        & "mut s: [4]f64 = zeroed x := a.val "
        & "s = compiler.fused_multiply_add(x, x, s) "
        & "r = s[0] end shared "
        & "public changed: (a: ptr mut [4]f64, b: [4]f64) -> (r: f64) = "
        & "mut s: [4]f64 = zeroed x := a.val a.val = b "
        & "s = compiler.fused_multiply_add(x, b, s) "
        & "r = s[0] end changed";
   begin
      Lower (Item, Work, Source, (Opt.Speed, Opt.Off));
      declare
         Text : constant String := Emitted (Work, (Opt.Speed, Opt.Off));
         D : constant String := Routine (Text, "doubles");
         S : constant String := Routine (Text, "singles");
      begin
         Check_Assembly
           (Item, D, Contains (D, "vbroadcastsd (")
            and then Contains (D, "vfmadd231pd ("),
            "broadcast and fused product read f64 memory operands");
         Check_Assembly
           (Item, S, Contains (S, "vbroadcastss (")
            and then Contains (S, "vfmadd231ps ("),
            "broadcast and fused product read f32 memory operands");
         for Changed in Boolean
         loop
            declare
               Body_Text : constant String :=
                 Routine (Text, (if Changed then "changed" else "shared"));
            begin
               Check_Assembly
                 (Item, Body_Text, Contains (Body_Text, "vmovupd (")
                  and then Contains (Body_Text, "vfmadd")
                  and then not Contains (Body_Text, "vfmadd231pd (")
                  and then not Contains (Body_Text, "vfmadd132pd ("),
                  "a second read or a store keeps the vector load");
            end;
         end loop;
      end;
   end Vector_Memory_Sources;

   --  D4982: a whole array of a vector register's size read through an
   --  address, an element of a `[][2]f64` slice here, is one vector load.
   --  D4983: at x86-64-v3 the scalar arithmetic and moves beside a YMM
   --  value are VEX forms, no legacy SSE instruction among them.  D4984:
   --  one scalar multiplying two arrays is broadcast once.
   procedure Vector_Copies_And_VEX_Forms
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "public through: (a: []f64, at: usize, n: usize) -> (r: f64) =" & LF
        & "    mut s: [2]f64 = zeroed" & LF
        & "    first: ptr [1][2]f64 = ptr(usize(addr a[at]))" & LF
        & "    mut steps: [][2]f64 = first.val[0..<1]" & LF
        & "    unchecked begin" & LF
        & "        steps = steps[0..<n]" & LF
        & "        for p in 0..<n do" & LF
        & "            s = s + steps[p] * a[p]" & LF
        & "        end for" & LF
        & "    end unchecked" & LF
        & "    r = s[0] + s[1]" & LF
        & "end through" & LF
        & "public twice: (x: [2]f64, y: [2]f64, b: f64) -> (r: f64) =" & LF
        & "    u := x * b" & LF
        & "    v := y * b" & LF
        & "    r = u[0] + v[1]" & LF
        & "end twice" & LF
        & "public scalar: (x: f64, y: f64, d: [4]f64) -> (r: f64) =" & LF
        & "    k := d * d" & LF
        & "    r = x * y + k[1]" & LF
        & "end scalar" & LF;
      Facts : constant Landin.Targets.Target_Facts :=
        Landin.Targets.Linux_X86_64;

      function At_Level
        (Name : String; Objective : Opt.Objective) return String;

      function At_Level
        (Name : String; Objective : Opt.Objective) return String
      is
         Level : constant Landin.Targets.Levels.Feature_Level :=
           Landin.Targets.Levels.Level_Named (Facts, Name);
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Facts, Level);
         Assembly : US.Unbounded_String;
         Report : Reports.Report;
      begin
         Lower (Item, Work, Source, (Objective, Opt.Off));
         X86.Emit
           (Landin.Stages.Code (Work).all,
            Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all, Facts,
            (Objective, Opt.Off), Assembly, Report, Level => Level);
         return US.To_String (Assembly);
      end At_Level;

      function Routine (Text, Name : String) return String
        is (Text (Ada.Strings.Fixed.Index (Text, Name & ":")
                  .. Ada.Strings.Fixed.Index (Text, ".size " & Name)));
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Base : constant String := At_Level ("x86-64-v1", Objective);
            Three : constant String := At_Level ("x86-64-v3", Objective);
            Through : constant String := Routine (Base, "through");
            Twice : constant String := Routine (Base, "twice");
            Scalar : constant String := Routine (Three, "scalar");
         begin
            Check_Assembly
              (Item, Through,
               Contains (Through, "movupd (")
               and then not Contains (Through, "movupd -"),
               "a whole copy through an address is one vector access");
            Check_Assembly
              (Item, Scalar,
               Contains (Scalar, "vmulsd ")
               and then Contains (Scalar, "vmulpd %ymm")
               and then not Contains (Scalar, ASCII.HT & "mulsd ")
               and then not Contains (Scalar, ASCII.HT & "movsd ")
               and then not Contains (Scalar, ASCII.HT & "addsd "),
               "an AVX level writes scalar SSE in its VEX form");
            Check_Assembly
              (Item, Twice,
               Ada.Strings.Fixed.Count (Twice, "unpcklpd") = 1,
               "a broadcast is computed once");
         end;
      end loop;
   end Vector_Copies_And_VEX_Forms;

   --  D5397: at x86-64-v3 an operation that SSE writes as a copy of its
   --  first operand into the destination and then an operation in place
   --  is one VEX form reading that operand where it is; x86-64-v1 keeps
   --  the copy, its only form.  `x * x` reads the copy's source twice.
   procedure AVX_Forms_Write_Their_Destination
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "public escape: (cx: f64, cy: f64, n: u32) -> (r: u32) =" & LF
        & "    mut x: f64 = 0.0" & LF
        & "    mut y: f64 = 0.0" & LF
        & "    mut i: u32 = 0" & LF
        & "    while i < n and x * x + y * y < 4.0 do" & LF
        & "        t := x * x - y * y + cx" & LF
        & "        y = 2.0 * x * y + cy" & LF
        & "        x = t" & LF
        & "        i = i + 1" & LF
        & "    end while" & LF
        & "    r = i" & LF
        & "end escape" & LF;
      Facts : constant Landin.Targets.Target_Facts :=
        Landin.Targets.Linux_X86_64;

      function At_Level
        (Name : String; Objective : Opt.Objective) return String;

      function At_Level
        (Name : String; Objective : Opt.Objective) return String
      is
         Level : constant Landin.Targets.Levels.Feature_Level :=
           Landin.Targets.Levels.Level_Named (Facts, Name);
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Facts, Level);
         Assembly : US.Unbounded_String;
         Report : Reports.Report;
      begin
         Lower (Item, Work, Source, (Objective, Opt.Off));
         X86.Emit
           (Landin.Stages.Code (Work).all,
            Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all, Facts,
            (Objective, Opt.Off), Assembly, Report, Level => Level);
         return US.To_String (Assembly);
      end At_Level;

      --  How many whole-register copies Text holds that the next line
      --  then operates on in place, `movapd A, B` and then an operation
      --  whose last operand, and first source, is B.
      function Copies_Then_In_Place (Text : String) return Natural;

      function Copies_Then_In_Place (Text : String) return Natural is
         Count : Natural := 0;
         Start : Positive := Text'First;
         Previous_Into : US.Unbounded_String;
      begin
         while Start <= Text'Last loop
            declare
               Stop : constant Natural :=
                 Ada.Strings.Fixed.Index (Text (Start .. Text'Last), "" & LF);
               Last : constant Natural :=
                 (if Stop = 0 then Text'Last else Stop - 1);
               Line : constant String :=
                 Ada.Strings.Fixed.Trim
                   (Text (Start .. Last), Ada.Strings.Both);
               Into : constant String := US.To_String (Previous_Into);
               Comma : constant Natural :=
                 Ada.Strings.Fixed.Index
                   (Line, ", ", Going => Ada.Strings.Backward);
            begin
               if Into /= ""
                 and then Line'Length > Into'Length * 2 + 2
                 and then Line (Line'Last - Into'Length * 2 - 1 .. Line'Last)
                   = Into & ", " & Into
               then
                  Count := Count + 1;
               end if;
               Previous_Into := US.Null_Unbounded_String;
               if Comma > 0
                 and then
                   (Ada.Strings.Fixed.Index (Line, "movapd %xmm") = Line'First
                    or else Ada.Strings.Fixed.Index (Line, "vmovapd %xmm")
                      = Line'First)
               then
                  Previous_Into := US.To_Unbounded_String
                    (Line (Comma + 2 .. Line'Last));
               end if;
               exit when Stop = 0;
               Start := Stop + 1;
            end;
         end loop;
         return Count;
      end Copies_Then_In_Place;
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Base : constant String := At_Level ("x86-64-v1", Objective);
            Three : constant String := At_Level ("x86-64-v3", Objective);
         begin
            Check_Assembly
              (Item, Base,
               Contains (Base, ASCII.HT & "movapd %xmm")
               and then Contains (Base, ASCII.HT & "mulsd "),
               "x86-64-v1 copies a first operand and multiplies in place");
            Check_Assembly
              (Item, Three,
               Contains (Three, ASCII.HT & "vmulsd ")
               and then Copies_Then_In_Place (Three) = 0,
               "x86-64-v3's VEX forms read a copy's source in its place");
         end;
      end loop;
   end AVX_Forms_Write_Their_Destination;

   procedure Level_Selects_Shifts (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "public shifts: (a: u32, b: i64, c: u64, d: u8, e: i16)"
        & " -> (r: u32, s: i64, t: u64, u: u8, v: i16) =" & LF
        & "    r = a << a" & LF
        & "    s = b >> b" & LF
        & "    t = c >> c" & LF
        & "    u = d << d" & LF
        & "    v = e >> e" & LF
        & "end shifts" & LF;
      Facts : constant Landin.Targets.Target_Facts :=
        Landin.Targets.Linux_X86_64;
      Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);

      function At_Level (Name : String) return String;

      function At_Level (Name : String) return String is
         Assembly : US.Unbounded_String;
         Report : Reports.Report;
      begin
         X86.Emit
           (Landin.Stages.Code (Work).all,
            Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all, Facts,
            Opt.Default_Options, Assembly, Report,
            Level => Landin.Targets.Levels.Level_Named (Facts, Name));
         return US.To_String (Assembly);
      end At_Level;
   begin
      Lower (Item, Work, Source);
      declare
         Base : constant String := At_Level ("x86-64-v1");
         Two : constant String := At_Level ("x86-64-v2");
         Three : constant String := At_Level ("x86-64-v3");
         Four : constant String := At_Level ("x86-64-v4");

         function Count (Text, Needle : String) return Natural
           is (Ada.Strings.Fixed.Count (Text, Needle));
      begin
         Check_Assembly
           (Item, Labelled ("x86-64-v1", Base) & Labelled ("x86-64-v2", Two),
            Two = Base,
            "the baseline and x86-64-v2 select what was always selected");
         Check_Assembly
           (Item, Labelled ("x86-64-v3", Three),
            Three = Emitted (Work),
            "the default selects what x86-64-v3 selects (D5154)");
         Check_Assembly
           (Item, Base,
            Count (Base, "%cl, ") = 5
              and then not Contains (Base, "shlx")
              and then not Contains (Base, "sarx")
              and then not Contains (Base, "shrx"),
            "the baseline shifts all five by %cl");
         Check_Assembly
           (Item, Three,
            Contains (Three, "shlx %eax, ")
              and then Contains (Three, "sarx %rax, ")
              and then Contains (Three, "shrx %rax, ")
              and then Count (Three, "%cl, ") = 2
              and then Contains (Three, "shlb %cl, %al")
              and then Contains (Three, "sarw %cl, %ax"),
            "x86-64-v3 shifts 32 and 64 bits by BMI2 and narrow ones by %cl");
         Check_Assembly
           (Item, Labelled ("x86-64-v1", Base) & Labelled ("x86-64-v3", Three),
            Count (Three, "_inrange:") = Count (Base, "_inrange:")
              and then Count (Three, "_trap_range:")
                = Count (Base, "_trap_range:")
              and then Count (Three, "ud2") = Count (Base, "ud2"),
            "every width and sign guard is kept at every level");
         Check_Assembly
           (Item, Labelled ("x86-64-v3", Three) & Labelled ("x86-64-v4", Four),
            Four = Three, "x86-64-v4 shifts as x86-64-v3 does");
      end;
   end Level_Selects_Shifts;

   procedure Small_Array_Bounds (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      --  Two indices, so the load's check is not the address's again,
      --  which simplification would leave out at size.
      Lower
        (Item, Work,
         "public probe: (i: usize, j: usize) -> (r: u32) = "
         & "mut words: [4]u32 = zeroed "
         & "p: ptr mut u32 = addr words[i] "
         & "p.val = 7 r = words[j] end probe");
      for Reference in Boolean loop
         declare
            Text : constant String := Emitted
              (Work, (if Reference then Opt.Reference_Options
                      else Opt.Default_Options));
         begin
            --  Size compares the index where it lives; none loads it
            --  into the accumulator first.  Either compares an immediate.
            Check_Assembly
              (Item, Text,
               Ada.Strings.Fixed.Count
                 (Text, (if Reference then "cmpq $4, %rax"
                         else "cmpq $4, %")) = 2
               and then Ada.Strings.Fixed.Count (Text, "_trap_range:") = 2
               and then Ada.Strings.Fixed.Count (Text, "ud2") = 2
               and then not Contains (Text, "cmpq %rdx, %rax"),
               "element address and load compare small bounds directly"
               & " while retaining both traps");
         end;
      end loop;
   end Small_Array_Bounds;

   --  Speed moves a fixed extent through 64 bytes with plain moves and
   --  keeps the string instructions above it; size and the reference
   --  profile keep their own shape.
   procedure Speed_Unrolls_Transfers (Item : in out Landin.Testing.Context)
   is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower
        (Item, Work,
         "mut pair: [2]usize mut other: [2]usize "
         & "mut wide: [49]usize mut wider: [49]usize "
         & "public move: () -> none = other = pair wider = wide "
         & "pair = zeroed end move");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            Copies : constant Natural :=
              Ada.Strings.Fixed.Count (Text, "rep movsb");
            Clears : constant Natural :=
              Ada.Strings.Fixed.Count (Text, "rep stosb");
         begin
            if Objective = Opt.Speed then
               Check_Assembly
                 (Item, Text,
                  Copies = 1 and then Clears = 0
                  and then Shaped (Text, "movq 8(%rsi), %@")
                  and then Contains (Text, "xorl %eax, %eax")
                  and then Contains (Text, "movq %rax, 8(%rdi)"),
                  "speed moves sixteen bytes as words, 392 as a string");
            else
               Check_Assembly
                 (Item, Text,
                  Copies = 2 and then Clears = 1,
                  "size and none keep one string operation per transfer");
            end if;
         end;
      end loop;
   end Speed_Unrolls_Transfers;

   --  A slice element is the inclusive range from its index to itself:
   --  the upper edge is checked and the lower edge, the index against
   --  itself, cannot fail and is not emitted.  Both edges would share
   --  the operation's one trap, so the guards are counted as the jumps
   --  to it rather than as traps.
   procedure Slice_Elements_Check_Once
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower
        (Item, Work,
         "public probe: (words: []u64, i: usize) -> (r: u64) = "
         & "r = words[i] end probe");
      for Objective in Opt.Objective loop
         declare
            Text   : constant String := Emitted (Work, (Objective, Opt.Off));
            Traps  : constant Natural :=
              Ada.Strings.Fixed.Count (Text, "_trap_range:");
            Guards : constant Natural :=
              Ada.Strings.Fixed.Count (Text, "_trap_range") - Traps;
         begin
            Check_Assembly
              (Item, Text,
               Traps = 1 and then Guards = 1
               and then Ada.Strings.Fixed.Count (Text, "ud2") = 1,
               "a slice element keeps its bound trap and no self-comparison");
         end;
      end loop;
   end Slice_Elements_Check_Once;

   --  D2491 and D2492: an index counted down from a slice's length keeps
   --  no bound trap, and the length the check would have read is not
   --  loaded, so speed's loop is the step, the add and its test.
   procedure Counted_Down_Slices (Item : in out Landin.Testing.Context) is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      HT : constant Character := Character'Val (9);
   begin
      Lower
        (Item, Work,
         "public probe: (words: []u64) -> (r: u64) = r = 0 "
         & "mut at: usize = lenof words "
         & "while at > 0 do dec at r +%= words[at] end while end probe");
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
         begin
            Check_Assembly
              (Item, Text,
               Ada.Strings.Fixed.Count (Text, "_trap_range") = 0,
               "an index counted down from the length keeps no bound trap");
            if Objective = Opt.Speed then
               declare
                  Loop_At : constant Natural :=
                    Ada.Strings.Fixed.Index (Text, ".p2align 5" & [LF]);
                  Back : constant Natural :=
                    (if Loop_At = 0 then 0
                     else Ada.Strings.Fixed.Index
                       (Text (Loop_At .. Text'Last), HT & "ja "));
               begin
                  Check_Assembly
                    (Item, Text,
                     Back /= 0
                     and then Ada.Strings.Fixed.Count
                       (Text (Loop_At .. Back), [LF] & HT) = 4,
                     "the counted-down loop loads no length: a step, an "
                     & "add and a comparison before its branch");
               end;
            end if;
         end;
      end loop;
      --  At size the slice stays whole in the frame, its base word below
      --  its length: the loop reads the base each time and the length,
      --  a field load of the parameter's copy, never.
      declare
         Pressed : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower
           (Item, Pressed,
            "mix: (x: u64, a: u64, b: u64, c: u64, d: u64) -> (r: u64) = "
            & "r = x ^ a ^ b ^ c ^ d end mix "
            & "public probe: (words: []u64, a: u64, b: u64, c: u64, "
            & "d: u64) -> (r: u64) = r = 0 mut at: usize = lenof words "
            & "while at > 0 do dec at r +%= mix(words[at], a, b, c, d) "
            & "end while end probe");
         declare
            Whole : constant String :=
              Emitted (Pressed, (Opt.Size, Opt.Off));
            From : constant Natural :=
              Ada.Strings.Fixed.Index (Whole, [LF] & "probe:");
            Upto : constant Natural :=
              (if From = 0 then 0
               else Ada.Strings.Fixed.Index
                 (Whole (From .. Whole'Last), ".size probe"));
            Text : constant String :=
              (if Upto = 0 then "" else Whole (From .. Upto));
         begin
            --  The base once, in the loop, since nothing before it reads
            --  the base (D5920); the length once, before the loop, as the
            --  count's first value.
            Check_Assembly
              (Item, Whole,
               Ada.Strings.Fixed.Count (Text, "movq -16(%rbp), %rsi") = 1
               and then Ada.Strings.Fixed.Count (Text, "-8(%rbp)") = 1,
               "a length only an unchecked element reads is not loaded");
         end;
      end;
   end Counted_Down_Slices;

   --  D2573: an element address carried to its accesses by temporaries,
   --  each element of a swap read and written, is not formed at size and
   --  speed while the registers its operand names hold: every access
   --  reads through `(%base,%index)`, and no `leaq` is left.  At none
   --  each address is formed in %rcx.
   procedure Addresses_Reach_Accesses
     (Item : in out Landin.Testing.Context)
   is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower
        (Item, Work,
         "public swap: (inout values: [16]u8, i: usize, j: usize) -> none "
         & "= saved: u8 = values[i] values[i] = values[j] "
         & "values[j] = saved end swap");
      for Objective in Opt.Objective loop
         declare
            Whole : constant String := Emitted (Work, (Objective, Opt.Off));
            From : constant Natural :=
              Ada.Strings.Fixed.Index (Whole, [LF] & "swap:");
            Upto : constant Natural :=
              (if From = 0 then 0
               else Ada.Strings.Fixed.Index
                 (Whole (From .. Whole'Last), ".size swap"));
            Text : constant String :=
              (if Upto = 0 then "" else Whole (From .. Upto));
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            if Objective = Opt.None then
               Check_Assembly
                 (Item, Whole,
                  Ada.Strings.Fixed.Count (Text, "addq %rax, %rcx") = 4
                  and then Ada.Strings.Fixed.Count (Text, "(%rdi,%") = 0,
                  "none forms an element's address" & Where);
            else
               Check_Assembly
                 (Item, Whole,
                  Text /= ""
                  and then Ada.Strings.Fixed.Count (Text, "leaq") = 0
                  and then Ada.Strings.Fixed.Count (Text, ", (%rdi,%") = 2
                  and then Ada.Strings.Fixed.Count (Text, "l (%rdi,%") = 2,
                  "a swapped element is read and written through its base "
                  & "and index" & Where);
            end if;
         end;
      end loop;
   end Addresses_Reach_Accesses;

   --  Every reciprocal Landin.Backend.Reciprocals gives, applied exactly as
   --  the backend applies it, against Ada's own division and remainder:
   --  every 8-bit dividend by every 8-bit divisor, and at the wider widths
   --  each divisor up to 1100, those beside every power of two, the
   --  largest and a pseudo-random spread, each over the width's extreme
   --  dividends, those beside the divisor and its largest multiples, and
   --  a pseudo-random spread.  A divisor's sign is a negation after.
   procedure Reciprocals_Divide_Exactly
     (Item : in out Landin.Testing.Context)
   is
      package R renames Landin.Backend.Reciprocals;
      use type R.Word;
      use type Interfaces.Integer_64;
      subtype Word is R.Word;
      subtype Wide is Interfaces.Integer_64;
      function As_Wide is new Ada.Unchecked_Conversion (Word, Wide);
      function As_Word is new Ada.Unchecked_Conversion (Wide, Word);
      type Word_Array is array (Positive range <>) of Word;
      type Wide_Array is array (Positive range <>) of Wide;

      Seed : Word := 16#9E37_79B9_7F4A_7C15#;
      Checked : Natural := 0;
      Failed : Natural := 0;
      First_Failure : US.Unbounded_String;
      Added : array (Boolean) of Natural := [others => 0];

      function High (Left, Right : Word) return Word;
      function Signed_High (Left, Right : Word) return Word;
      function Next return Word;
      procedure Fail (Text : String);
      procedure Unsigned_Divisor (Bits : R.Dividend_Bits; Divisor : Word);
      procedure Signed_Divisor (Bits : R.Dividend_Bits; Magnitude : Word);
      procedure Divisors (Bits : R.Dividend_Bits; Signed : Boolean);

      --  The high half of the 128-bit product, as `mulq` leaves in RDX.
      function High (Left, Right : Word) return Word is
         Mask : constant Word := 16#FFFF_FFFF#;
         Low_Low : constant Word := (Left and Mask) * (Right and Mask);
         Low_High : constant Word := (Left and Mask) * (Right / 2 ** 32);
         High_Low : constant Word := (Left / 2 ** 32) * (Right and Mask);
         Middle : constant Word :=
           Low_Low / 2 ** 32 + (Low_High and Mask) + (High_Low and Mask);
      begin
         return (Left / 2 ** 32) * (Right / 2 ** 32)
           + Low_High / 2 ** 32 + High_Low / 2 ** 32 + Middle / 2 ** 32;
      end High;

      --  The same for two's-complement operands, as one-operand `imulq`.
      function Signed_High (Left, Right : Word) return Word is
        (High (Left, Right)
         - (if Left >= 2 ** 63 then Right else 0)
         - (if Right >= 2 ** 63 then Left else 0));

      function Next return Word is
      begin
         Seed := Seed * 6_364_136_223_846_793_005 + 1_442_695_040_888_963_407;
         return Seed xor Seed / 2 ** 31;
      end Next;

      procedure Fail (Text : String) is
      begin
         if Failed = 0 then
            First_Failure := US.To_Unbounded_String (Text);
         end if;
         Failed := Failed + 1;
      end Fail;

      procedure Unsigned_Divisor (Bits : R.Dividend_Bits; Divisor : Word)
      is
         Largest : constant Word :=
           (if Bits = 64 then Word'Last else 2 ** Bits - 1);
         Inverse : constant R.Reciprocal :=
           R.Unsigned_Reciprocal (Divisor, Bits);
         Top : constant Word := Largest / Divisor * Divisor;

         procedure Try (Dividend : Word);

         procedure Try (Dividend : Word) is
            T : constant Word := High (Dividend, Inverse.Multiplier);
            Quotient : constant Word :=
              (if Inverse.Add then (Dividend - T) / 2 + T else T)
              / 2 ** Inverse.Shift;
         begin
            Checked := Checked + 1;
            if Quotient /= Dividend / Divisor
              or else Dividend - Quotient * Divisor /= Dividend mod Divisor
            then
               Fail ("u" & R.Dividend_Bits'Image (Bits) & ":"
                     & Word'Image (Dividend) & " /" & Word'Image (Divisor));
            end if;
         end Try;
      begin
         if Inverse.Add then
            Added (False) := Added (False) + 1;
         end if;
         if (Inverse.Add or else Inverse.Shift > 0) and then Bits < 64 then
            Fail ("u" & R.Dividend_Bits'Image (Bits)
                  & " needs more than a high multiply by"
                  & Word'Image (Divisor));
         end if;
         if Bits = 8 then
            for Dividend in Word range 0 .. 255 loop
               Try (Dividend);
            end loop;
            return;
         end if;
         for Edge of Word_Array'
           [0, 1, 2, Largest, Largest - 1, Largest / 2, Largest / 2 + 1,
            Divisor - 1, Divisor, Divisor + 1, 2 * Divisor - 1,
            Top - 1, Top, Largest - (Largest - Top) / 2]
         loop
            Try (Edge and Largest);
         end loop;
         for Spread in 1 .. 96 loop
            Try (Next and Largest);
         end loop;
      end Unsigned_Divisor;

      procedure Signed_Divisor (Bits : R.Dividend_Bits; Magnitude : Word)
      is
         Largest : constant Wide := Wide (Word'(2 ** (Bits - 1) - 1));
         Least : constant Wide := -Largest - 1;
         Inverse : constant R.Reciprocal :=
           R.Signed_Reciprocal (Magnitude, Bits);
         Positive_Divisor : constant Wide := Wide (Magnitude);
         Top : constant Wide := Largest / Positive_Divisor * Positive_Divisor;

         procedure Try (Dividend : Wide);

         procedure Try (Dividend : Wide) is
            T : constant Word :=
              Signed_High (As_Word (Dividend), Inverse.Multiplier)
              + (if Inverse.Add then As_Word (Dividend) else 0);
            Floor : constant Wide :=
              (if As_Wide (T) >= 0 then As_Wide (T) / 2 ** Inverse.Shift
               else -((-(As_Wide (T) + 1)) / 2 ** Inverse.Shift) - 1);
            Quotient : constant Wide :=
              Floor + (if Floor < 0 then 1 else 0);
            Remainder : constant Wide :=
              As_Wide (As_Word (Dividend) - As_Word (Quotient) * Magnitude);
         begin
            Checked := Checked + 2;
            if Quotient /= Dividend / Positive_Divisor
              or else -Quotient /= Dividend / (-Positive_Divisor)
              or else Remainder /= Dividend rem Positive_Divisor
              or else Remainder /= Dividend rem (-Positive_Divisor)
            then
               Fail ("i" & R.Dividend_Bits'Image (Bits) & ":"
                     & Wide'Image (Dividend) & " / +-"
                     & Word'Image (Magnitude));
            end if;
         end Try;
      begin
         if Inverse.Add then
            Added (True) := Added (True) + 1;
         end if;
         if (Inverse.Add or else Inverse.Shift > 0) and then Bits < 64 then
            Fail ("i" & R.Dividend_Bits'Image (Bits)
                  & " needs more than a high multiply by"
                  & Word'Image (Magnitude));
         end if;
         if Bits = 8 then
            for Dividend in Wide range -128 .. 127 loop
               Try (Dividend);
            end loop;
            return;
         end if;
         for Edge of Wide_Array'
           [Least, Least + 1, -1, 0, 1, Largest, Largest - 1,
            Positive_Divisor - 1, Positive_Divisor,
            Wide'Min (Positive_Divisor, Largest - 1) + 1,
            -Positive_Divisor + 1, -Positive_Divisor,
            -Positive_Divisor - 1,
            Top, Top - 1, -Top, -Top + 1, -Top - 1]
         loop
            Try (Edge);
         end loop;
         for Spread in 1 .. 96 loop
            Try (As_Wide (Next) / 2 ** (64 - Bits));
         end loop;
      end Signed_Divisor;

      --  Every divisor that is not zero, one or a power of two: all of
      --  them below 1100, those beside each power of two, the largest
      --  three and a spread.
      procedure Divisors (Bits : R.Dividend_Bits; Signed : Boolean) is
         Width : constant Natural := (if Signed then Bits - 1 else Bits);
         Largest : constant Word :=
           (if Width = 64 then Word'Last else 2 ** Width - 1);

         procedure Divisor (Value : Word);

         procedure Divisor (Value : Word) is
         begin
            if Value >= 3 and then Value <= Largest
              and then not R.Is_Power_Of_Two (Value)
            then
               if Signed then
                  Signed_Divisor (Bits, Value);
               else
                  Unsigned_Divisor (Bits, Value);
               end if;
            end if;
         end Divisor;
      begin
         if Bits = 8 then
            for Value in Word range 3 .. Largest loop
               Divisor (Value);
            end loop;
            return;
         end if;
         for Value in Word range 3 .. 1_100 loop
            Divisor (Value);
         end loop;
         for Power in 11 .. Width - 1 loop
            Divisor (2 ** Power - 1);
            Divisor (2 ** Power + 1);
            Divisor (2 ** Power + 3);
            Divisor (2 ** Power + 2 ** (Power - 1));
         end loop;
         Divisor (Largest);
         Divisor (Largest - 1);
         Divisor (Largest - 2);
         for Spread in 1 .. 64 loop
            Divisor (Next and Largest);
         end loop;
      end Divisors;
   begin
      for Bits in R.Dividend_Bits loop
         Divisors (Bits, Signed => False);
         Divisors (Bits, Signed => True);
      end loop;
      Landin.Testing.Check
        (Item, Failed = 0 and then Checked > 1_000_000,
         "every reciprocal quotient and remainder is the division's;"
         & Natural'Image (Failed) & " of" & Natural'Image (Checked)
         & " differ, first " & US.To_String (First_Failure));
      Landin.Testing.Check
        (Item, Added (False) > 0 and then Added (True) > 0,
         "64-bit unsigned and signed divisors reach the 65-bit multiplier");
   end Reciprocals_Divide_Exactly;

   --  Speed multiplies by a known divisor that is not a power of two, at
   --  every width, and so never divides; size and the reference profile
   --  keep the divide instruction.
   procedure Speed_Multiplies_Known_Divisors
     (Item : in out Landin.Testing.Context)
   is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower
        (Item, Work,
         "public a: (n: u8) -> (r: u8) = r = n / 10 end a "
         & "public b: (n: i16) -> (r: i16) = r = n % -7 end b "
         & "public c: (n: u32) -> (r: u32) = r = n % 139968 end c "
         & "public d: (n: i32) -> (r: i32) = r = n / -1000 end d "
         & "public e: (n: u64) -> (r: u64) = r = n / 7 end e "
         & "public f: (n: i64) -> (r: i64) = r = n % 641 end f");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            Divides : constant Natural :=
              Ada.Strings.Fixed.Count (Text, "div")
              - Ada.Strings.Fixed.Count (Text, "_divide");
         begin
            if Objective = Opt.Speed then
               Check_Assembly
                 (Item, Text,
                  Divides = 0
                  and then Ada.Strings.Fixed.Count
                    (Text, ASCII.HT & "mulq %rcx") = 3
                  and then Ada.Strings.Fixed.Count
                    (Text, ASCII.HT & "imulq %rcx") = 3
                  and then not Contains (Text, "ud2"),
                  "speed multiplies by six reciprocals and keeps no trap");
            else
               Check_Assembly
                 (Item, Text,
                  Divides = 6 and then not Contains (Text, "mulq"),
                  "size and none divide by known divisors");
            end if;
         end;
      end loop;
   end Speed_Multiplies_Known_Divisors;

   --  An optimized float comparison that a branch tests is a ucomis and a
   --  jump: ordered ones pick their operand order so that an unordered
   --  NaN falls to false with no parity test, and equality adds one.
   --  The reference profile still makes each verdict a bool.
   procedure Float_Branches_Read_Flags
     (Item : in out Landin.Testing.Context)
   is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      --  Each arm returns, so if-conversion, which turns an arm that only
      --  assigns into a choice at size and speed, leaves every comparison
      --  a branch to read.
      Lower
        (Item, Work,
         "public probe: (a: f64, b: f32, c: f32) -> (r: u32) = r = 0 "
         & "if a < 1.0 then r = 1 return end if "
         & "if a >= 2.0 then r = 2 return end if "
         & "if b <= c then r = 3 return end if "
         & "if b > c then r = 4 return end if "
         & "if a == 3.0 then r = 5 return end if "
         & "if b <> c then r = 6 return end if end probe");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            Parity : constant Natural :=
              Ada.Strings.Fixed.Count (Text, ASCII.HT & "jp ")
              + Ada.Strings.Fixed.Count (Text, ASCII.HT & "jnp ");
         begin
            if Objective = Opt.None then
               Check_Assembly
                 (Item, Text,
                  Ada.Strings.Fixed.Count (Text, "setnp") = 3
                  and then Ada.Strings.Fixed.Count (Text, "cmpb $0") = 6
                  and then Parity = 0,
                  "the reference profile stores each float verdict");
            else
               Check_Assembly
                 (Item, Text,
                  not Contains (Text, ASCII.HT & "set")
                  and then not Contains (Text, "cmpb $0")
                  and then Ada.Strings.Fixed.Count (Text, "ucomisd") = 3
                  and then Ada.Strings.Fixed.Count (Text, "ucomiss") = 3
                  and then Parity = 2,
                  "optimized float branches read the comparison's flags,"
                  & " the parity flag only for equality");
            end if;
         end;
      end loop;
   end Float_Branches_Read_Flags;

   --  An `and` or `or` that a branch tests has no answer slot: each
   --  operand's comparison branches on its own flags.  The same operator
   --  as a value still stores its answer.
   procedure Conditions_Jump (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower
        (Item, Work,
         "public probe: (a: i32, b: i32, c: u8) -> (r: u32) = r = 0 "
         & "while a < b and (b > 7 or c == 3) do r = 1 "
         & "break when r > 3 or a == b end while "
         & "if r == 1 and c <> 2 then r = 2 end if end probe "
         & "public value: (a: i32, b: i32) -> (r: bool) = "
         & "r = a < b and b > 7 end value");
      for Objective in Opt.Objective range Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            Probe : constant String :=
              Text (Text'First .. Ada.Strings.Fixed.Index (Text, "value:"));
         begin
            Check_Assembly
              (Item, Text,
               not Contains (Probe, ASCII.HT & "set")
               and then not Contains (Probe, "cmpb $0")
               and then Contains
                 (Text (Probe'Last .. Text'Last), ASCII.HT & "set"),
               "branch conditions jump and value conditions store");
         end;
      end loop;
   end Conditions_Jump;

   --  Size and speed compute an operation where its result lives, write
   --  a constant that fits as an immediate and never place it, take a
   --  signed product in the two- and three-operand `imul` with its
   --  overflow edge, and load a byte zero-extended.  None keeps the
   --  accumulator, the placed constant and the one-operand multiply.
   procedure Arithmetic_Shapes (Item : in out Landin.Testing.Context) is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      HT : constant Character := Character'Val (9);
   begin
      Lower
        (Item, Work,
         "public sum_bytes: (bytes: [8]u8, n: usize) -> (r: u32) = "
         & "mut total: u32 = 0 mut at: usize = 0 "
         & "while at < n do total = total + u32(bytes[at]) + 3 inc at "
         & "end while r = total end sum_bytes "
         & "public scale: (b: i64, n: usize) -> (r: i64) = "
         & "mut product: i64 = b mut count: usize = 0 "
         & "while count < n do product = product * 5 "
         & "product = product * b inc count end while "
         & "r = product end scale");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
         begin
            if Objective = Opt.None then
               Check_Assembly
                 (Item, Text,
                  Contains (Text, HT & "movabsq $3, %rax" & LF)
                  and then Contains (Text, HT & "imulq -")
                  and then not Contains (Text, "imulq $")
                  and then not Contains (Text, "movzbl"),
                  "none keeps the accumulator, placed constants and the"
                  & " one-operand multiply");
            else
               Check_Assembly
                 (Item, Text,
                  Contains (Text, HT & "addl $3, %")
                  and then not Contains (Text, "$3, %eax")
                  and then not Contains (Text, "movabsq $3,")
                  and then Contains (Text, HT & "imulq $5, %r")
                  and then Contains (Text, HT & "imulq %r")
                  and then not Contains (Text, HT & "imulq -")
                  and then Ada.Strings.Fixed.Count (Text, HT & "jo ") = 2
                  and then Contains (Text, HT & "movzbl -")
                  and then not Contains (Text, HT & "movb -"),
                  "size and speed compute in the result's register with"
                  & " immediates, imul's two- and three-operand forms and"
                  & " zero-extending byte loads");
            end if;
         end;
      end loop;
      --  D2208: an unsigned product D2207 proved is `imul`'s low half.
      declare
         Proved : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower
           (Item, Proved,
            "public gather: (s: [64]u8) -> (r: u32) = r = 0 "
            & "for t in usize(0)..<16 do r +%= u32(s[4 * t]) end for "
            & "end gather");
         for Objective in Opt.Objective loop
            declare
               Text : constant String :=
                 Emitted (Proved, (Objective, Opt.Off));
            begin
               Check_Assembly
                 (Item, Text,
                  (Objective = Opt.None) = Contains (Text, HT & "mulq "),
                  "a proved unsigned product is imul at size and speed,"
                  & " mul at none");
               --  D2251: at speed a proved product by 4 is a scaled
               --  index; D2249: a loaded byte is widened where it was
               --  loaded.
               Check_Assembly
                 (Item, Text,
                  Objective /= Opt.Speed
                  or else not Contains (Text, "imulq $4,"),
                  "a proved product by four is no imul at speed");
               Check_Assembly
                 (Item, Text,
                  Objective = Opt.None
                  or else not Contains (Text, "movzbl %"),
                  "a loaded byte is not widened again");
            end;
         end loop;
      end;
      --  D2252: an index less a constant, proved, has the constant in
      --  the element's displacement at size and speed.
      declare
         Offset : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower
           (Item, Offset,
            "public schedule: () -> (r: u32) = mut w: [64]u32 = zeroed "
            & "for t in usize(16)..<64 do w[t] = w[t - 15] +% 1 end for "
            & "r = w[63] end schedule");
         for Objective in Opt.Objective loop
            declare
               Text : constant String :=
                 Emitted (Offset, (Objective, Opt.Off));
            begin
               Check_Assembly
                 (Item, Text,
                  (Objective = Opt.None) = Contains (Text, "$15"),
                  "an index's constant offset is in the displacement at "
                  & "size and speed");
            end;
         end loop;
      end;
      --  D2654: at speed a loaded byte is made in the register its
      --  variable is kept in, whose interval opens at the store, and
      --  widening the variable reads that register as it is: no byte
      --  is extended from one register into another.
      declare
         Kept : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower
           (Item, Kept,
            "public count: (s: []u8, table: [256]u8) -> (r: u32) = r = 0 "
            & "mut at: usize = lenof s while at > 0 do dec at "
            & "base: u8 = s[at] continue when base == 10 "
            & "r +%= u32(table[usize(base)]) end while end count");
         declare
            Text : constant String :=
              Emitted (Kept, (Opt.Speed, Opt.Off));
         begin
            Check_Assembly
              (Item, Text,
               Contains (Text, "movzbl (")
               and then not Contains (Text, "movzbl %"),
               "a loaded byte is kept and widened in its variable's "
               & "register at speed");
         end;
      end;
      --  D2254: a constant element behind an address slot is read at
      --  its displacement, the slot in a register or its home.
      declare
         Behind : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower
           (Item, Behind,
            "public total: (inout words: [8]u32) -> (r: u32) = "
            & "r = words[1] +% words[2] +% words[3] end total");
         for Objective in Opt.Objective loop
            declare
               Text : constant String :=
                 Emitted (Behind, (Objective, Opt.Off));
            begin
               Check_Assembly
                 (Item, Text,
                  Objective = Opt.None
                  or else (not Contains (Text, "addq $4, %")
                           and then not Contains (Text, "addq $8, %")),
                  "an element behind an address slot is at its "
                  & "displacement at size and speed");
            end;
         end loop;
      end;
      --  D2367, D2369: a masked byte's conversion, proved, narrows in its
      --  register rather than through the accumulator, and checks nothing.
      declare
         Narrowed : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower
           (Item, Narrowed,
            "public put: (inout v: [4]u8, x: usize) -> none = "
            & "v[1] = u8((x *% 131 +% 7) & 0xff) end put");
         for Objective in Opt.Objective loop
            declare
               Text : constant String :=
                 Emitted (Narrowed, (Objective, Opt.Off));
            begin
               Check_Assembly
                 (Item, Text,
                  Objective = Opt.None
                  or else (not Contains (Text, "%al,")
                           and then not Contains (Text, "ja ")),
                  "a masked byte narrows in its register unchecked at "
                  & "size and speed");
            end;
         end loop;
      end;
   end Arithmetic_Shapes;

   --  D1624: two shifts of one unsigned value by constants that sum to its
   --  width, joined by `|`, `^` or `+%`, are one rotate at size and speed;
   --  a pair that does not sum to the width, and a signed value, keep their
   --  shifts, and none forms no rotate at all.
   procedure Shifts_Rotate (Item : in out Landin.Testing.Context) is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      HT : constant Character := Character'Val (9);
   begin
      Lower
        (Item, Work,
         "public turns: (a: u32, b: u64, c: u64) -> (r: u32, s: u64, t: u64) ="
         & " r = (a << 13) | (a >> 19) s = (b >> 51) ^ (b << 13)"
         & " t = (c << 32) +% (c >> 32) end turns "
         & "public misses: (a: u32, b: i32) -> (r: u32, s: i32) ="
         & " r = (a << 5) | (a >> 26) s = (b << 3) | (b >> 29) end misses");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            Turns : constant Natural :=
              Ada.Strings.Fixed.Count (Text, HT & "roll $13, %")
              + Ada.Strings.Fixed.Count (Text, HT & "rolq $13, %")
              + Ada.Strings.Fixed.Count (Text, HT & "rolq $32, %");
         begin
            if Objective = Opt.None then
               Check_Assembly
                 (Item, Text,
                  Turns = 0 and then not Contains (Text, HT & "rol"),
                  "none keeps every shift");
            else
               Check_Assembly
                 (Item, Text,
                  Turns = 3
                  and then Ada.Strings.Fixed.Count (Text, HT & "rol") = 3
                  and then Contains (Text, HT & "shll $5, %")
                  and then Contains (Text, HT & "shrl $26, %")
                  and then Contains (Text, HT & "sarl $29, %"),
                  "size and speed rotate each pair that sums to the width"
                  & " and keep the shifts of the rest");
            end if;
         end;
      end loop;
   end Shifts_Rotate;

   --  D4820: core/bits' high word of a u64 product, four products of
   --  32-bit halves, is one wide multiply at size and speed.
   --  None keeps the four products.
   procedure High_Products (Item : in out Landin.Testing.Context) is
      use type Opt.Objective;
      M : constant String := "0xffffffff";
      Source : constant String :=
        "public high: (x: u64, y: u64) -> (h: u64) = h = "
        & "(x >> 32) * (y >> 32) + (((x >> 32) * (y & " & M & ") + "
        & "(((x & " & M & ") * (y & " & M & ")) >> 32)) >> 32) + "
        & "(((((x >> 32) * (y & " & M & ") + (((x & " & M & ") * (y & "
        & M & ")) >> 32)) & " & M & ") + (x & " & M & ") * (y >> 32)) "
        & ">> 32) end high";
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      HT : constant Character := Character'Val (9);
   begin
      Lower (Item, Work, Source);
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
         begin
            if Objective = Opt.None then
               Check_Assembly
                 (Item, Text,
                  Ada.Strings.Fixed.Count (Text, HT & "mulq ") >= 4,
                  "none keeps every product, each written");
            else
               Check_Assembly
                 (Item, Text,
                  Ada.Strings.Fixed.Count (Text, HT & "mulq ")
                    + Ada.Strings.Fixed.Count (Text, HT & "mulxq ") = 1
                  and then not Contains (Text, HT & "imul")
                  and then not Contains (Text, HT & "shrq"),
                  "size and speed select one multiply and nothing of the"
                  & " products");
            end if;
         end;
      end loop;
   end High_Products;

   --  D5140: at x86-64-v3 a fused multiply-add is one `vfmadd231` where
   --  it is written, at every objective.  D5141: a float's bits read
   --  through its address, and a word read as a float, are one move
   --  between register banks at size and speed, with no address, check
   --  or memory; none reads them through the address.
   procedure Fused_Products_And_Bits
     (Item : in out Landin.Testing.Context)
   is
      use type Opt.Objective;
      Facts : constant Landin.Targets.Target_Facts :=
        Landin.Targets.Linux_X86_64;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create
          (Facts, Landin.Targets.Levels.Level_Named (Facts, "x86-64-v3"));
      HT : constant Character := Character'Val (9);
      Source : constant String :=
        "public fused: (x: f64, y: f64, z: f64) -> (r: f64) = "
        & "r = compiler.fused_multiply_add(x, y, z) end fused "
        & "public single: (x: f32, y: f32, z: f32) -> (r: f32) = "
        & "r = compiler.fused_multiply_add(x, y, z) end single "
        & "public bits: (x: f64) -> (b: u64) = "
        & "view: ptr u64 = ptr(usize(addr x)) b = view.val end bits "
        & "public float: (b: u32) -> (x: f32) = "
        & "view: ptr f32 = ptr(usize(addr b)) x = view.val end float "
        & "public wide_error: (a: f64, b: f64) -> (e: f64) = h := a * b "
        & "e = compiler.fused_multiply_add(a, b, -h) end wide_error "
        & "public narrow_error: (a: f32, b: f32) -> (e: f32) = h := a * b "
        & "e = compiler.fused_multiply_add(a, b, -h) end narrow_error "
        & "public spare_wide: (x: f64, y: f64, z: f64, v: [4]f64) "
        & "-> (r: f64) = w := v * 2.0 "
        & "m := compiler.fused_multiply_add(x, y, z) r = m + w[3] "
        & "end spare_wide "
        & "public lanes_wide: (x: [2]f64, y: [2]f64, z: [2]f64, "
        & "v: [4]f64) -> (r: f64) = w := v * 2.0 "
        & "m := compiler.fused_multiply_add(x, y, z) r = m[1] + w[3] "
        & "end lanes_wide";
   begin
      Lower (Item, Work, Source);
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            Fused : constant String := Routine (Text, "fused");
            Single : constant String := Routine (Text, "single");
            Bits : constant String := Routine (Text, "bits");
            Float : constant String := Routine (Text, "float");
            Wide_Error : constant String := Routine (Text, "wide_error");
            Narrow_Error : constant String :=
              Routine (Text, "narrow_error");
         begin
            Check_Assembly
              (Item, Text,
               Contains (Fused, HT & "vfmadd231sd ")
               and then Contains (Single, HT & "vfmadd231ss ")
               and then not Contains (Fused, HT & "call")
               and then not Contains (Single, HT & "call"),
               "the fused multiply-add is one instruction inline at "
               & Opt.Objective'Image (Objective));
            if Objective = Opt.None then
               Check_Assembly
                 (Item, Text,
                  Contains (Bits, HT & "leaq ")
                  and then Contains (Float, HT & "leaq "),
                  "none reads the bits through the address");
               --  With every operand in memory the multiplicand goes into
               --  a spare XMM register kept on the stack: its XMM half
               --  alone where no YMM register holds anything, and the
               --  whole YMM register in a routine with 32-byte vectors,
               --  one of which it may hold, as a scalar's spare at size
               --  did and lost the vector's upper lanes.
               declare
                  Wide : constant String := Routine (Text, "spare_wide");
                  Lanes : constant String := Routine (Text, "lanes_wide");
               begin
                  Check_Assembly
                    (Item, Text,
                     Contains (Fused, HT & "vmovdqu %xmm1, (%rsp)")
                     and then Contains (Wide, HT & "subq $32, %rsp")
                     and then Contains (Wide, HT & "vmovdqu %ymm1, (%rsp)")
                     and then Contains (Wide, HT & "vmovdqu (%rsp), %ymm1")
                     and then not Contains (Wide, "%xmm1, (%rsp)")
                     and then Contains
                       (Lanes, HT & "vmovdqu %ymm1, (%rsp)")
                     and then Contains
                       (Lanes, HT & "vmovdqu (%rsp), %ymm1")
                     and then not Contains (Lanes, "%xmm1, (%rsp)"),
                     "a fused multiply-add's spare is kept whole where a "
                     & "32-byte vector may hold it");
               end;
            else
               Check_Assembly
                 (Item, Text,
                  Contains (Bits, HT & "vmovq %xmm")
                  and then Contains (Float, HT & "vmovd %")
                  and then not Contains (Bits, HT & "leaq ")
                  and then not Contains (Float, HT & "leaq ")
                  and then not Contains (Bits, "trap")
                  and then not Contains (Float, "trap"),
                  "the bits are one move between banks at "
                  & Opt.Objective'Image (Objective));
               --  D5259: a float negation flips the sign bit in its XMM
               --  register, with no trip through a general one.
               Check_Assembly
                 (Item, Text,
                  Contains
                    (Wide_Error, HT & "vxorpd .Llandin_vector_sign_f64")
                  and then Contains
                    (Narrow_Error, HT & "vxorps .Llandin_vector_sign_f32")
                  and then not Contains (Wide_Error, "btcq")
                  and then not Contains (Narrow_Error, "$2147483648"),
                  "a float negation is one exclusive or in its register at "
                  & Opt.Objective'Image (Objective));
            end if;
         end;
      end loop;
   end Fused_Products_And_Bits;

   --  D2156-D2158: size and speed read an element loaded for the next
   --  operation alone as that operation's memory operand, add two
   --  registers into a third with one `lea`, and compute a value stored
   --  into a slot held in a register in that register when the slot's
   --  old value is dead, so the store moves nothing.  None does neither.
   procedure Operands_In_Place (Item : in out Landin.Testing.Context) is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      HT : constant Character := Character'Val (9);

      --  Whether the line after some `leal` moves its result on.
      function Moved_On (Text : String) return Boolean;

      function Moved_On (Text : String) return Boolean is
         At_Lea : Natural := Ada.Strings.Fixed.Index (Text, HT & "leal (");
      begin
         while At_Lea /= 0 loop
            declare
               Ending : constant Natural :=
                 Ada.Strings.Fixed.Index (Text (At_Lea .. Text'Last), [LF]);
               Comma : constant Natural := Ada.Strings.Fixed.Index
                 (Text (At_Lea .. Ending), ", ", Ada.Strings.Backward);
               Into : constant String := Text (Comma + 2 .. Ending - 1);
               Next : constant String := HT & "movl " & Into & ", ";
            begin
               if Ending + Next'Length <= Text'Last
                 and then Text (Ending + 1 .. Ending + Next'Length) = Next
               then
                  return True;
               end if;
               At_Lea := Ada.Strings.Fixed.Index
                 (Text (Ending .. Text'Last), HT & "leal (");
            end;
         end loop;
         return False;
      end Moved_On;
   begin
      Lower
        (Item, Work,
         "table: [4]u32 = [1, 2, 3, 4] "
         & "public folds: (a: u32, i: usize) -> (r: u32) ="
         & " r = a -% table[i] end folds "
         & "public sums: (a: u32, b: u32) -> (r: u32, s: u32) ="
         & " r = a +% b s = a ^ b end sums "
         & "public carries: (a: u32, b: u32, n: usize) -> (r: u32) ="
         & " mut x: u32 = 0 mut y: u32 = 0 mut t: usize = 0"
         & " while t < n do y = y ^ x x = a +% b inc t end while"
         & " r = x ^ y end carries");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
         begin
            if Objective = Opt.None then
               Check_Assembly
                 (Item, Text,
                  not Contains (Text, HT & "subl (%")
                  and then not Contains (Text, HT & "leal ("),
                  "none loads every element and adds in place");
            else
               Check_Assembly
                 (Item, Text,
                  Contains (Text, HT & "subl (%")
                  and then Contains (Text, HT & "leal (%")
                  and then Contains
                    (Text (Ada.Strings.Fixed.Index (Text, "carries:")
                           .. Text'Last),
                     HT & "leal (%")
                  and then not Moved_On
                    (Text (Ada.Strings.Fixed.Index (Text, "carries:")
                           .. Text'Last)),
                  "size and speed add the element where it lies, sum"
                  & " into a third register with lea, and into the slot's"
                  & " own register");
            end if;
         end;
      end loop;
   end Operands_In_Place;

   --  D2159: size and speed give a float slot XMM1..XMM7 once XMM8..XMM13
   --  are taken, where no call lies in its interval, and none where one
   --  does (size removes the call of an empty routine, speed keeps it).
   --  None keeps every float in the frame.
   procedure Low_Float_Slots (Item : in out Landin.Testing.Context) is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);

      function Sums (Name, Body_Text, Ending : String) return String is
        ("public " & Name & ": (n: u32, a: f64) -> (r: f64) ="
         & " mut x1: f64 = 0.0 mut x2: f64 = 0.0 mut x3: f64 = 0.0"
         & " mut x4: f64 = 0.0 mut x5: f64 = 0.0 mut x6: f64 = 0.0"
         & " mut x7: f64 = 0.0 mut x8: f64 = 0.0 mut i: u32 = 0"
         & " while i < n do x1 = x1 + a x2 = x2 + x1 x3 = x3 + x2"
         & " x4 = x4 + x3 x5 = x5 + x4 x6 = x6 + x5 x7 = x7 + x6"
         & " x8 = x8 + x7 " & Body_Text & " inc i end while"
         & " r = x1 + x2 + x3 + x4 + x5 + x6 + x7 + x8 end " & Ending & " ");
   begin
      Lower
        (Item, Work,
         "noop: () -> none = end noop "
         & Sums ("spread", "", "spread")
         & Sums ("called", "noop()", "called"));
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            --  Each routine's text, from its label to its size.
            function Routine (Name : String) return String is
              (Text (Ada.Strings.Fixed.Index (Text, Name & ":")
                     .. Ada.Strings.Fixed.Index (Text, ".size " & Name)));
         begin
            if Objective = Opt.None then
               Check_Assembly
                 (Item, Text, not Contains (Text, "%xmm2"),
                  "none keeps every float in the frame");
            else
               Check_Assembly
                 (Item, Text,
                  (not Contains
                     (Routine ("called"), Character'Val (9) & "call")
                   or else not Contains (Routine ("called"), "%xmm2"))
                  and then Contains (Routine ("spread"), "%xmm2"),
                  "size and speed give a slot XMM1..XMM7 only where no"
                  & " call lies in its interval");
            end if;
         end;
      end loop;
   end Low_Float_Slots;

   --  D3736-D3738: at size and speed an f64 stored to an element, through
   --  a pointer or to a field is written from its XMM register, with no
   --  frame cell and no general register between.  At speed a variable
   --  stored once and read through its value keeps that value's XMM
   --  register, and a product that outlives eight sums takes XMM1..XMM7
   --  in a loop without a call, so the round of `dot4` touches the frame
   --  not at all.  None keeps every float in the frame.
   procedure Floats_Stored_From_XMM (Item : in out Landin.Testing.Context)
   is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);

      --  Lines of Text that move an XMM register to memory outside the
      --  frame, when Outside, else lines that move a float or %rdx to or
      --  from a frame cell.
      function Lines (Text : String; Outside : Boolean) return Natural;
      function Lines (Text : String; Outside : Boolean) return Natural is
         Count : Natural := 0;
         First : Positive := Text'First;
      begin
         for Index in Text'Range loop
            if Text (Index) = LF then
               declare
                  Line : constant String := Text (First .. Index - 1);
                  Framed : constant Boolean := Contains (Line, "(%rbp)");
               begin
                  if (if Outside
                      then Contains (Line, "movsd %xmm")
                        and then Contains (Line, "(%") and then not Framed
                      else Framed
                        and then (Contains (Line, "sd ")
                                  or else Contains (Line, "%rdx")))
                  then
                     Count := Count + 1;
                  end if;
               end;
               First := Index + 1;
            end if;
         end loop;
         return Count;
      end Lines;
      function Stores_From_XMM (Text : String) return Boolean is
        (Lines (Text, Outside => True) > 0);
      function Frame_Floats (Text : String) return Natural is
        (Lines (Text, Outside => False));
   begin
      Lower
        (Item, Work,
         "public scale: (inout v: [4]f64, k: f64) -> none ="
         & " mut i: usize = 0 while i < 4 do v[i] = v[i] * k inc i"
         & " end while end scale "
         & "public dot4: (v: [16]f64, w: [8]f64) -> (r: f64) ="
         & " mut s0: f64 = 0.0 mut s1: f64 = 0.0 mut s2: f64 = 0.0"
         & " mut s3: f64 = 0.0 mut s4: f64 = 0.0 mut s5: f64 = 0.0"
         & " mut s6: f64 = 0.0 mut s7: f64 = 0.0 mut p: usize = 0"
         & " while p < 4 do b0 := w[p + p] b1 := w[p + p + 1]"
         & " a0 := v[p * 4] s0 = s0 + a0 * b0 s1 = s1 + a0 * b1"
         & " a1 := v[p * 4 + 1] s2 = s2 + a1 * b0 s3 = s3 + a1 * b1"
         & " a2 := v[p * 4 + 2] s4 = s4 + a2 * b0 s5 = s5 + a2 * b1"
         & " a3 := v[p * 4 + 3] s6 = s6 + a3 * b0 s7 = s7 + a3 * b1"
         & " inc p end while"
         & " r = s0 + s1 + s2 + s3 + s4 + s5 + s6 + s7 end dot4");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            function Routine (Name : String) return String is
              (Text (Ada.Strings.Fixed.Index (Text, Name & ":")
                     .. Ada.Strings.Fixed.Index (Text, ".size " & Name)));
            --  The loop body of dot4: from its aligned head to its end.
            Loop_Text : constant String := Routine ("dot4");
            Head : constant Natural :=
              Ada.Strings.Fixed.Index (Loop_Text, ".p2align");
         begin
            if Objective = Opt.None then
               Check_Assembly
                 (Item, Text, not Stores_From_XMM (Routine ("scale")),
                  "none stores a float from the frame");
            else
               Check_Assembly
                 (Item, Text,
                  Stores_From_XMM (Routine ("scale"))
                  and then Frame_Floats (Routine ("scale")) = 0,
                  "size and speed store an element from its XMM register");
               if Objective = Opt.Speed then
                  Check_Assembly
                    (Item, Text,
                     Head > 0
                     and then Frame_Floats
                       (Loop_Text (Head .. Loop_Text'Last)) = 0,
                     "speed keeps dot4's loads and products in registers");
               end if;
            end if;
         end;
      end loop;
   end Floats_Stored_From_XMM;

   --  D5276: at size and speed a float the scan gave a register, live
   --  past the last read of a float that finds none free, gives its
   --  register up to that one and lives in the frame instead.  Sixteen
   --  loaded elements, each read until near the end, outnumber the XMM
   --  registers; without it every product and sum between them went to
   --  the frame and back, 48 stores at speed and 63 at size.  At speed no
   --  float is stored to the frame; at size only the variables are.
   procedure Floats_Give_Back_Registers
     (Item : in out Landin.Testing.Context)
   is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);

      --  Lines of Text that store a float from an XMM register to a
      --  frame cell.
      function Frame_Stores (Text : String) return Natural;
      function Frame_Stores (Text : String) return Natural is
         Count : Natural := 0;
         First : Positive := Text'First;
      begin
         for Index in Text'Range loop
            if Text (Index) = LF then
               declare
                  Line : constant String := Text (First .. Index - 1);
               begin
                  if Contains (Line, "sd %xmm")
                    and then Contains (Line, ", -")
                    and then Contains (Line, "(%rbp)")
                  then
                     Count := Count + 1;
                  end if;
               end;
               First := Index + 1;
            end if;
         end loop;
         return Count;
      end Frame_Stores;
   begin
      Lower
        (Item, Work,
         "public spread: (v: [16]f64, inout w: [8]f64) -> none ="
         & " a0 := v[0] a1 := v[1] a2 := v[2] a3 := v[3] a4 := v[4]"
         & " a5 := v[5] a6 := v[6] a7 := v[7] a8 := v[8] a9 := v[9]"
         & " a10 := v[10] a11 := v[11] a12 := v[12] a13 := v[13]"
         & " a14 := v[14] a15 := v[15]"
         & " w[0] = (a0 * a5 - a5 * a11 + a11 * a0) / a7"
         & " w[1] = (a3 * a8 - a8 * a14 + a14 * a3) / a8"
         & " w[2] = (a6 * a11 - a11 * a1 + a1 * a6) / a9"
         & " w[3] = (a9 * a14 - a14 * a4 + a4 * a9) / a10"
         & " w[4] = (a12 * a1 - a1 * a7 + a7 * a12) / a11"
         & " w[5] = (a15 * a4 - a4 * a10 + a10 * a15) / a12"
         & " w[6] = (a2 * a7 - a7 * a13 + a13 * a2) / a13"
         & " w[7] = (a5 * a10 - a10 * a0 + a0 * a5) / a14"
         & " w[0] = w[0] + a0 + a1 + a2 + a3 + a4 + a5 + a6 + a7"
         & " + a8 + a9 + a10 + a11 + a12 + a13 + a14 + a15 end spread");
      for Objective in Opt.Objective loop
         if Objective /= Opt.None then
            declare
               Text : constant String :=
                 Emitted (Work, (Objective, Opt.Off));
               Spread : constant String := Routine (Text, "spread");
            begin
               Check_Assembly
                 (Item, Text,
                  (if Objective = Opt.Speed then Frame_Stores (Spread) = 0
                   else Frame_Stores (Spread) <= 16),
                  "a long-lived float gives its register to a product at "
                  & Opt.Objective'Image (Objective));
            end;
         end if;
      end loop;
   end Floats_Give_Back_Registers;

   --  D4097: at size and speed a field an element's address reaches,
   --  read and written back by a compound assignment, is read and
   --  written at its displacement from the address's register, which no
   --  `addq` of the offset forms first.
   procedure Fields_At_Their_Offsets
     (Item : in out Landin.Testing.Context)
   is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower
        (Item, Work,
         "body: type = struct x: f64 vx: f64 end body "
         & "public kick: (inout b: [4]body, dt: f64) -> none ="
         & " mut i: usize = 0 while i < 4 do b[i].vx -= dt * b[i].x"
         & " inc i end while end kick");
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            Routine : constant String :=
              Text (Ada.Strings.Fixed.Index (Text, "kick:")
                    .. Ada.Strings.Fixed.Index (Text, ".size kick"));
         begin
            Check_Assembly
              (Item, Text,
               Contains (Routine, "movsd 8(%")
               and then Contains (Routine, ", 8(%")
               and then not Contains (Routine, "addq $8,"),
               "size and speed read and write a field at its displacement");
         end;
      end loop;
   end Fields_At_Their_Offsets;

   --  Size and speed reach an element as one indexed memory operand
   --  after its bounds check: a frame array from %rbp, a slice element
   --  from its base, an element behind an address slot inside the access
   --  that uses it, and an address two accesses share with one `leaq`.
   --  None forms every address with a multiply and adds.  The registers
   --  are the allocator's, so only the operands' shapes are asserted.
   procedure Element_Addressing (Item : in out Landin.Testing.Context) is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Reference_Traps, Reference_Guards : Natural := 0;

      --  Lines of Text whose instruction is Mnemonic over an indexed
      --  memory operand `(%base,%index...)` ending in Tail.
      function Indexed (Text, Mnemonic, Tail : String) return Natural;

      function Indexed (Text, Mnemonic, Tail : String) return Natural is
         Count : Natural := 0;
         First : Positive := Text'First;
      begin
         for Index in Text'Range loop
            if Text (Index) = LF then
               declare
                  Line : constant String := Text (First .. Index - 1);
                  Open : constant Natural :=
                    Ada.Strings.Fixed.Index (Line, "(%");
               begin
                  if Line'Length > Mnemonic'Length + 1
                    and then Line (Line'First + 1
                                   .. Line'First + Mnemonic'Length)
                      = Mnemonic
                    and then Open > 0
                    and then Ada.Strings.Fixed.Index
                      (Line (Open .. Line'Last), ",%") > 0
                    and then Contains (Line (Open .. Line'Last), Tail)
                  then
                     Count := Count + 1;
                  end if;
               end;
               First := Index + 1;
            end if;
         end loop;
         return Count;
      end Indexed;
   begin
      --  Every access has an index of its own, so no check dominates
      --  another and simplification, which removes a dominated one at
      --  size and speed, leaves each access its trap to keep.
      Lower
        (Item, Work,
         "public words_at: (words: []u64, i: usize, j: usize) -> (r: u64) = "
         & "mut local: [4]u64 = zeroed local[i] = words[j] "
         & "r = local[j] + words[i] end words_at "
         & "public pick: (inout values: [16]u8, i: usize) -> (r: u8) = "
         & "r = values[i] end pick "
         & "public flip: (inout values: [16]u8, i: usize, j: usize)"
         & " -> none = values[j] = values[i] end flip");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, (Objective, Opt.Off));
            Traps : constant Natural :=
              Ada.Strings.Fixed.Count (Text, "_trap_range:");
            Guards : constant Natural :=
              Ada.Strings.Fixed.Count (Text, "_trap_range") - Traps;
         begin
            if Objective = Opt.None then
               Reference_Traps := Traps;
               Reference_Guards := Guards;
               Check_Assembly
                 (Item, Text,
                  Contains (Text, "imulq $8, %rax, %rax")
                  and then not Contains (Text, "(%rbp,%")
                  and then Traps > 0,
                  "none scales every index with a multiply");
            else
               Check_Assembly
                 (Item, Text,
                  Traps = Reference_Traps
                  and then Guards = Reference_Guards,
                  "every element keeps its bounds trap");
               Check_Assembly
                 (Item, Text,
                  Indexed (Text, "movq", ",8)") >= 3
                  and then Contains (Text, "(%rbp,%")
                  and then Indexed (Text, "movzbl", ")") >= 1
                  and then Indexed (Text, "movb", ")") >= 1
                  and then Indexed (Text, "leaq", ")") = 0
                  and then not Contains (Text, "imulq $8"),
                  "size and speed address frame, slice and indirect"
                  & " elements with indexed memory operands");
            end if;
         end;
      end loop;
   end Element_Addressing;

   --  A routine too small to repay saving a callee-saved register still
   --  holds its parameter where it arrives and its values in caller-saved
   --  registers, and at speed keeps its named result in one too.
   procedure Small_Routines (Item : in out Landin.Testing.Context) is
      use type Opt.Objective;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower
        (Item, Work,
         "pair: type = struct a: i64 b: i64 end pair" & LF
         & "public area: (p: ptr pair) -> (value: i64) =" & LF
         & "value = p.val.a * p.val.b end area");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Stages.Target (Work);
         Parameter : constant Positive :=
           Positive (IR.Nth_Parameter (Code, 1, 1));
      begin
         for Objective in Opt.Size .. Opt.Speed loop
            declare
               Plan : constant Alloc.Plan :=
                 Alloc.Make (Code, 1, Facts, (Objective, Opt.Off));
               Text : constant String := Emitted (Work, (Objective, Opt.Off));
               Caller_Saved : Boolean := True;
            begin
               for Place of Plan.Value loop
                  Caller_Saved := Caller_Saved
                    and then (Place.Kind = Alloc.Absent
                              or else (Place.Kind = Alloc.GP
                                       and then Place.Register
                                         in Alloc.Caller_Saved));
               end loop;
               Check_Assembly
                 (Item, Text,
                  Plan.Slot (Parameter).Kind = Alloc.GP
                  and then Plan.Slot (Parameter).Register = Alloc.RDI
                  and then Alloc.Save_Count (Plan) = 0
                  and then Caller_Saved
                  and then not Contains (Text, "%rdi, -"),
                  "a small routine reads its parameter where it arrives"
                  & " and saves no register");
               if Objective = Opt.Speed then
                  Check_Assembly
                    (Item, Text,
                     not Contains (Text, "(%rbp)")
                     and then Contains (Text, "(%rdi), %"),
                     "at speed a small routine touches no frame cell");
               end if;
            end;
         end loop;
      end;
   end Small_Routines;

   --  Slots whose intervals hold no call take caller-saved registers.
   --  `inc` and `dec` compute in the counter's own register, a widening
   --  conversion and a comparison work where their operands live, and a
   --  variable stored from a value that outlives it is that value's
   --  register, which a debugger is told until something overwrites it.
   --  Speed aligns the loop's head, which only the jump to its test at the
   --  foot (D2096) reaches.
   procedure Caller_Saved_Slots (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Speed : constant Opt.Options := (Opt.Speed, Opt.Off);
   begin
      Lower
        (Item, Work,
         "public reverse_prefix: (inout values: [16]u8) -> none =" & LF
         & "mut left: usize = 0" & LF
         & "mut right: usize = usize(values[0])" & LF
         & "while left < right do" & LF
         & "saved: u8 = values[left]" & LF
         & "values[left] = values[right]" & LF
         & "values[right] = saved" & LF
         & "inc left dec right end while end reverse_prefix",
         Keep_Locals => True);
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Stages.Target (Work);
         Plan : constant Alloc.Plan := Alloc.Make (Code, 1, Facts, Speed);
         Text : constant String := Emitted (Work, Speed);
         Counters, In_Place, Shared : Natural := 0;
         --  DWARF's operation naming the register `saved` is held in.
         Saved_Register : US.Unbounded_String;
      begin
         for Index in 1 .. IR.Slot_Count (Code, 1) loop
            if IR.Declares (Code, 1, IR.Slot_Id (Index)) /= IR.No_Declaration
              and then IR.Slot_Id (Index) /= IR.Nth_Parameter (Code, 1, 1)
              and then IR.Type_Of (Code, 1, IR.Slot_Id (Index))
                = Landin.Types.Usize
              and then Plan.Slot (Index).Kind = Alloc.GP
              and then Plan.Slot (Index).Register in Alloc.Caller_Saved
            then
               Counters := Counters + 1;
            end if;
         end loop;
         for Index in 1 .. IR.Value_Count (Code, 1) loop
            declare
               Value : constant IR.Value_Id := IR.Value_Id (Index);
            begin
               if IR.Op_Of (Code, 1, Value) in IR.Add | IR.Subtract
                 and then IR.Op_Of
                   (Code, 1, IR.Nth_Operand (Code, 1, Value, 1))
                   = IR.Load
               then
                  declare
                     Slot : constant Positive := Positive
                       (IR.Slot_Of
                          (Code, 1, IR.Nth_Operand (Code, 1, Value, 1)));
                  begin
                     if Plan.Value (Index).Kind = Alloc.GP
                       and then Plan.Slot (Slot).Kind = Alloc.GP
                       and then Plan.Value (Index).Register
                         = Plan.Slot (Slot).Register
                     then
                        In_Place := In_Place + 1;
                     end if;
                  end;
               elsif IR.Op_Of (Code, 1, Value) = IR.Store
                 and then IR.Type_Of (Code, 1, IR.Slot_Of (Code, 1, Value))
                   = Landin.Types.U8
                 and then IR.Declares (Code, 1, IR.Slot_Of (Code, 1, Value))
                   /= IR.No_Declaration
               then
                  declare
                     Slot : Alloc.Location renames Plan.Slot
                       (Positive (IR.Slot_Of (Code, 1, Value)));
                     Stored : Alloc.Location renames Plan.Value
                       (Positive (IR.Nth_Operand (Code, 1, Value, 1)));
                  begin
                     if Slot.Kind = Alloc.GP and then Stored.Kind = Alloc.GP
                       and then Slot.Register = Stored.Register
                     then
                        Shared := Shared + 1;
                        Saved_Register := US.To_Unbounded_String
                          (".byte " & Ada.Strings.Fixed.Trim
                             (Natural'Image
                                (16#50# + X86.Dwarf.Register_Number
                                   (Slot.Register)),
                              Ada.Strings.Both));
                     end if;
                  end;
               end if;
            end;
         end loop;
         Landin.Testing.Check
           (Item, Counters = 2 and then Alloc.Save_Count (Plan) < 4,
            "counters crossing no call hold caller-saved registers");
         Landin.Testing.Check
           (Item, In_Place = 2,
            "inc and dec compute in the counter's own register");
         Check_Assembly
           (Item, Text,
            not Contains (Text, "%rax") and then not Contains
              (Text, "%eax"),
            "widening and comparing need no accumulator");
         Landin.Testing.Check
           (Item, Shared = 1,
            "a variable shares the register of the value stored into it");
         Check_Assembly
           (Item,
            Labelled ("speed", Text)
            & Labelled ("size", Emitted (Work, (Opt.Size, Opt.Off))),
            Contains (Text, ".p2align 5" & LF & ".L1_")
            and then not Contains
              (Emitted (Work, (Opt.Size, Opt.Off)), ".p2align"),
            "speed aligns a loop's head");
         declare
            Info : aliased Landin.Debugging.Information
              (Landin.Stages.Trees (Work), Landin.Stages.Sources (Work));
            Debug_Text : US.Unbounded_String;
            Debug_Report : Reports.Report;
         begin
            Landin.Debugging.Append (Info, Landin.Stages.Source (Work, 1));
            X86.Emit
              (Code, Landin.Stages.Meanings (Work).all,
               Landin.Stages.Identities (Work).all, Facts, Speed,
               Debug_Text, Debug_Report, Debug => Info'Access);
            Check_Assembly
              (Item, US.To_String (Debug_Text),
               Contains (US.To_String (Debug_Text), """saved""")
               and then US.Length (Saved_Register) > 0
               and then Contains
                 (US.To_String (Debug_Text),
                  US.To_String (Saved_Register) & LF),
               "variables in caller-saved registers have DWARF locations");
         end;
      end;
   end Caller_Saved_Slots;

   --  Speed holds a float parameter, a conversion's float and a call's
   --  float result in XMM registers.
   procedure Float_Sources (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Speed : constant Opt.Options := (Opt.Speed, Opt.Off);
   begin
      Lower
        (Item, Work,
         "half: (y: f64) -> (r: f64) = r = y * 0.5 end half" & LF
         & "public mix: (x: f64, n: i64) -> (r: f64) =" & LF
         & "r = f64(n) * 2.0 + half(x) * 3.0 end mix");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Stages.Target (Work);
         Callee : constant Alloc.Plan := Alloc.Make (Code, 1, Facts, Speed);
         Caller : constant Alloc.Plan := Alloc.Make (Code, 2, Facts, Speed);
         Converted, Returned : Boolean := False;
      begin
         for Index in 1 .. IR.Value_Count (Code, 2) loop
            case IR.Op_Of (Code, 2, IR.Value_Id (Index)) is
               when IR.Conversion =>
                  Converted := Caller.Value (Index).Kind = Alloc.SSE;
               when IR.Call =>
                  Returned := Caller.Value (Index).Kind = Alloc.SSE;
               when others => null;
            end case;
         end loop;
         Check_Assembly
           (Item, Emitted (Work, Speed),
            Callee.Slot (Positive (IR.Nth_Parameter (Code, 1, 1))).Kind
              = Alloc.SSE
            and then Contains (Emitted (Work, Speed), "movq %rdi, %xmm"),
            "a float parameter moves into an XMM register");
         Landin.Testing.Check
           (Item, Converted and then Returned,
            "a conversion's and a call's float hold XMM registers");
      end;
   end Float_Sources;

   --  D2092: size and speed read a float constant from the read-only
   --  pool, as the memory operand of the arithmetic and comparisons that
   --  take one, with one entry for each pattern in the object; none still
   --  builds it in a general register.
   procedure Float_Constant_Pool (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Two : constant String := "4611686018427387904";
      Four : constant String := "4616189618054758400";
   begin
      Lower
        (Item, Work,
         "public twice: (x: f64) -> (r: f64) = r = x * 2.0 end twice" & LF
         & "public under: (x: f64) -> (b: bool) =" & LF
         & "b = x + 2.0 <= 4.0 end under");
      declare
         None : constant String := Emitted (Work, (Opt.None, Opt.Off));
         Speed : constant String := Emitted (Work, (Opt.Speed, Opt.Off));
         Size : constant String := Emitted (Work, (Opt.Size, Opt.Off));
         function Pooled (Text : String) return Boolean is
           (Contains (Text, "mulsd .")
            and then Contains (Text, "landin_f64_" & Two & "(%rip)")
            and then Contains (Text, "landin_f64_" & Four & "(%rip)")
            and then Ada.Strings.Fixed.Count (Text, ".quad " & Two) = 1
            and then Ada.Strings.Fixed.Count (Text, ".quad " & Four) = 1
            and then not Contains (Text, "movabsq $" & Two)
            and then not Contains (Text, "movabsq $" & Four));
      begin
         Check_Assembly
           (Item,
            Labelled ("none", None) & Labelled ("speed", Speed)
            & Labelled ("size", Size),
            Pooled (Speed) and then Pooled (Size)
            and then Contains (None, "movabsq $" & Two)
            and then not Contains (None, "landin_f64_"),
            "a float constant is read from the read-only pool");
      end;
   end Float_Constant_Pool;

   --  The code a load of an atom checks cannot be wrong when the store
   --  reaching it in its block wrote an atom of its set.
   procedure Known_Atoms (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower
        (Item, Work,
         "oops: atom" & LF
         & "public pick: (x: u32) -> none ! oops =" & LF
         & "if x > 3 then fail oops end if end pick");
      declare
         None : constant String := Emitted (Work, (Opt.None, Opt.Off));
         Speed : constant String := Emitted (Work, (Opt.Speed, Opt.Off));
         Size : constant String := Emitted (Work, (Opt.Size, Opt.Off));
      begin
         Check_Assembly
           (Item,
            Labelled ("none", None) & Labelled ("speed", Speed)
            & Labelled ("size", Size),
            Contains (None, "_trap_conversion")
            and then not Contains (Speed, "_trap_conversion")
            and then not Contains (Size, "_trap_conversion"),
            "a stored atom is not checked again where it is loaded");
      end;
   end Known_Atoms;

   function Converted
     (Item : in out Landin.Testing.Context;
      Source : String;
      Objective : Opt.Objective) return String
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work, Source);
      return Emitted (Work, (Objective, Opt.Off));
   end Converted;

   function Routine (Text, Name : String) return String is
      First : constant Natural :=
        Ada.Strings.Fixed.Index (Text, LF & Name & ":" & LF);
      Last : constant Natural :=
        (if First = 0 then 0
         else Ada.Strings.Fixed.Index
           (Text (First .. Text'Last), ".size " & Name & ","));
   begin
      if First = 0 or else Last = 0 then
         return "";
      end if;
      return Text (First .. Last);
   end Routine;

   procedure Carry_Flags (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "public carry: (a: u64,b: u64,h: u64) -> (r: u64) = "
        & "s: u64 = a +% b mut k: u64 = h "
        & "if s < a then k = k +% 1 end if r = k end carry "
        & "public borrow: (a: u64,b: u64,h: u64) -> (r: u64) = "
        & "s: u64 = a -% b mut k: u64 = h "
        & "if a < b then k = k -% 1 end if r = k +% s end borrow "
        & "public broken: (a: u64,b: u64,h: u64) -> (r: u64) = "
        & "s: u64 = a +% b mut k: u64 = h *% b "
        & "if s < a then k = k +% 1 end if r = k end broken";
      Text : constant String := Converted (Item, Source, Opt.Speed);
      Sum : constant String := Routine (Text, "carry");
      Difference : constant String := Routine (Text, "borrow");
   begin
      Landin.Testing.Check
        (Item, Contains (Sum, "addq ")
               and then Contains (Sum, "adcq $0")
               and then not Contains (Sum, "cmpq "),
         "a wrapping sum supplies its carry");
      Landin.Testing.Check
        (Item, Contains (Difference, "subq ")
               and then Contains (Difference, "sbbq $0")
               and then not Contains (Difference, "cmpq "),
         "a wrapping difference supplies its borrow");
      Landin.Testing.Check
        (Item, Contains (Routine (Text, "broken"), "cmpq "),
         "an intervening product keeps the comparison");
   end Carry_Flags;

   --  D338: counting the elements a comparison holds for adds the
   --  comparison's own flag, set straight from the comparison and
   --  extended into the register the addition reads.  A `usize` count
   --  never passes its `usize` loop's counter, so its overflow check is
   --  proved and gone (D2817); a `u32` count keeps its own.  D2574: the
   --  float element only the comparison reads is compared where it
   --  lies, with no `movsd`.  D4500: an addition that cannot trap takes
   --  a flag the carry alone holds as one `sbb $-1` or `adc $0`; the
   --  signed count's flag is not the carry and keeps its `setl`.
   procedure Counted_Flag_Adds (Item : in out Landin.Testing.Context) is
      HT : constant Character := Character'Val (9);
      Source : constant String :=
        "public floats: (t: []f64, v: f64) -> (n: usize) = "
        & "mut k: usize = 0 first: usize = 0 "
        & "for i in first..<lenof t do if v >= t[i] then inc k end if "
        & "end for n = k end floats "
        & "public signed: (t: []i32, v: i32) -> (n: u32) = "
        & "mut k: u32 = 0 first: usize = 0 "
        & "for i in first..<lenof t do if t[i] < v then inc k end if "
        & "end for n = k end signed "
        & "public unsigned: (t: []u32, v: u32) -> (n: usize) = "
        & "mut k: usize = 0 first: usize = 0 "
        & "for i in first..<lenof t do if t[i] < v then inc k end if "
        & "end for n = k end unsigned";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
            Floats : constant String := Routine (Text, "floats");
            Signed : constant String := Routine (Text, "signed");
            Unsigned : constant String := Routine (Text, "unsigned");
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            Check_Assembly
              (Item, Floats,
               Contains (Floats, "ucomisd (%")
                     and then not Contains (Floats, "movsd")
                     and then Contains (Floats, LF & HT & "sbbq $-1, %")
                     and then not Contains (Floats, "setae")
                     and then not Contains (Floats, "movzbl")
                     and then not Contains (Floats, "cmpb $0,")
                     and then not Contains (Floats, "jc "),
               "a float count subtracts the carry from one more,"
               & " comparing the element where it lies" & Where);
            Check_Assembly
              (Item, Unsigned,
               Contains (Unsigned, LF & HT & "adcq $0, %")
                     and then not Contains (Unsigned, "setb")
                     and then not Contains (Unsigned, "movzbl")
                     and then not Contains (Unsigned, "jc "),
               "an unsigned count adds the carry" & Where);
            Check_Assembly
              (Item, Signed,
               Contains
                       (Signed, LF & HT & "setl %al" & LF & HT
                                & "movzbl %al, %")
                     and then not Contains (Signed, "movzbl %al, %eax")
                     and then not Contains (Signed, "cmpb $0,")
                     and then Contains (Signed, "jc "),
               "a signed count adds setl's flag and keeps its check"
               & Where);
         end;
      end loop;
      declare
         None_Floats : constant String :=
           Routine (Converted (Item, Source, Opt.None), "floats");
      begin
         Check_Assembly
           (Item, None_Floats,
            not Contains (None_Floats, "movzbl %al, %eax"),
            "none counts with a branch");
      end;
   end Counted_Flag_Adds;

   --  D5340: a wrapping product of the two registers a high product's
   --  multiply used takes the low half from %rax, across the
   --  label of an inlined helper's block, which one jump enters; a
   --  product of other registers, or one after %rax is written, keeps
   --  its own `imul`.
   procedure Low_Half_From_Mul (Item : in out Landin.Testing.Context) is
      High : constant String :=
        "(x >> 32) * (f >> 32) "
        & "+ (((x >> 32) * (f & 0xffffffff) "
        & "+ (((x & 0xffffffff) * (f & 0xffffffff)) >> 32)) >> 32) "
        & "+ (((((x >> 32) * (f & 0xffffffff) "
        & "+ (((x & 0xffffffff) * (f & 0xffffffff)) >> 32)) & 0xffffffff) "
        & "+ (x & 0xffffffff) * (f >> 32)) >> 32)";
      Source : constant String :=
        "high_of: (x: u64, f: u64) -> (h: u64) = h = " & High
        & " end high_of "
        & "public row: (t: []mut u64, f: u64) -> (c: u64) = "
        & "mut k: u64 = 0 first: usize = 0 "
        & "unchecked begin for i in first..<lenof t do x: u64 = t[i] "
        & "mut h: u64 = " & High & " l: u64 = x *% f s: u64 = l +% k "
        & "if s < l then h = h +% 1 end if t[i] = s k = h end for "
        & "end unchecked c = k end row "
        & "public helped: (t: []mut u64, f: u64) -> (c: u64) = "
        & "mut k: u64 = 0 first: usize = 0 "
        & "unchecked begin for i in first..<lenof t do x: u64 = t[i] "
        & "h: u64 = high_of(x, f) l: u64 = x *% f "
        & "t[i] = l k = k +% h end for end unchecked c = k end helped "
        & "public other: (t: []mut u64, f: u64, g: u64) -> (c: u64) = "
        & "mut k: u64 = 0 first: usize = 0 "
        & "unchecked begin for i in first..<lenof t do x: u64 = t[i] "
        & "h: u64 = " & High & " l: u64 = x *% g "
        & "t[i] = l k = k +% h end for end unchecked c = k end other";
      use type Opt.Objective;
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
            Row : constant String := Routine (Text, "row");
            Helped : constant String := Routine (Text, "helped");
            Other : constant String := Routine (Text, "other");
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            Check_Assembly
              (Item, Row,
               Contains (Row, "mulxq ")
                 and then not Contains (Row, "imulq"),
               "a row takes both halves from one mulxq"
               & Where);
            Check_Assembly
              (Item, Other,
               (Contains (Other, "mulq ") or else Contains (Other, "mulxq "))
                 and then Contains (Other, "imulq"),
               "a product of another register keeps its imul" & Where);
            if Objective = Opt.Speed then
               --  The helper's copy is a block of its own, which the
               --  jump that ends the row's block alone enters.
               Check_Assembly
                 (Item, Helped,
                  (Contains (Helped, "mulq ")
                   or else Contains (Helped, "mulxq "))
                    and then not Contains (Helped, "imulq"),
                  "an inlined helper's multiply gives the low half" & Where);
            end if;
         end;
      end loop;
   end Low_Half_From_Mul;

   --  D338: a choice between two values is a cmov on the flags of the
   --  comparison right before it, or on a stored bool, an unordered float
   --  pair choosing the second value as `a < b` does.
   procedure Choices_Move_Conditionally
     (Item : in out Landin.Testing.Context)
   is
      HT : constant Character := Character'Val (9);
      Source : constant String :=
        "public least: (a: i64, b: i64) -> (r: i64) = "
        & "if a < b then r = a else r = b end if end least "
        & "public below: (a: u16, b: u16, x: u16) -> (r: u16) = "
        & "if a < b then r = x else r = 7 end if end below "
        & "public fleast: (a: f64, b: f64) -> (r: f64) = "
        & "if a < b then r = a else r = b end if end fleast "
        & "public pick: (c: bool, a: u32, b: u32) -> (r: u32) = "
        & "if c then r = a else r = b end if end pick";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
            Least : constant String := Routine (Text, "least");
            Below : constant String := Routine (Text, "below");
            Float_Least : constant String := Routine (Text, "fleast");
            Pick : constant String := Routine (Text, "pick");
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            Check_Assembly
              (Item, Least,
               Contains (Least, HT & "cmovl ")
                     and then Contains (Least, "%rax" & LF)
                     and then not Contains (Least, "setl"),
               "a signed minimum moves on the comparison's flags" & Where);
            Check_Assembly
              (Item, Below,
               Contains (Below, HT & "cmovb ")
                     and then Contains (Below, ", %eax" & LF),
               "a narrow choice moves at 32 bits" & Where);
            Check_Assembly
              (Item, Float_Least,
               Contains (Float_Least, "ucomisd ")
                     and then Contains (Float_Least, HT & "cmova ")
                     and then not Contains (Float_Least, "setp"),
               "a float minimum moves its bits on above" & Where);
            Check_Assembly
              (Item, Pick,
               Contains (Pick, "cmpb $0,")
                     and then Contains (Pick, HT & "cmovne "),
               "a stored bool is tested before the move" & Where);
         end;
      end loop;
      declare
         None_Text : constant String := Converted (Item, Source, Opt.None);
      begin
         Check_Assembly
           (Item, None_Text, not Contains (None_Text, "cmov"),
            "none chooses with a branch");
      end;
   end Choices_Move_Conditionally;

   --  Speed starts every routine on a cache line and pads a loop's head to
   --  thirty-two bytes where only a jump reaches it, so that padding never
   --  runs: a loop tested at its foot (D2096) is entered by a jump to its
   --  test.  A head control falls into, a `loop do` that tests where it
   --  branches back, keeps GCC's bounded padding.  Size and none place
   --  nothing.
   procedure Speed_Places_Code (Item : in out Landin.Testing.Context) is
      HT : constant Character := Character'Val (9);
      Source : constant String :=
        "public fill: (inout t: [64]u8) -> none = "
        & "for at in usize(0)..<64 do t[at] = u8(at) end for end fill "
        & "public total: (t: []u8) -> (n: usize) = n = 0 "
        & "mut at: usize = 0 loop do "
        & "n = n + usize(t[at]) inc at if at >= lenof t then break end if "
        & "end loop end total";
      Speed : constant String := Converted (Item, Source, Opt.Speed);
      Fill : constant String := Routine (Speed, "fill");
      Total : constant String := Routine (Speed, "total");
      Sections : constant Natural :=
        Ada.Strings.Fixed.Count (Speed, HT & ".section .text.landin_routine_");
   begin
      Check_Assembly
        (Item, Speed,
         Sections >= 2
         and then Ada.Strings.Fixed.Count
           (Speed, ",""ax"",@progbits" & LF & HT & ".p2align 6" & LF)
           = Sections,
         "speed starts every routine on a cache line");
      Check_Assembly
        (Item, Fill,
         Contains (Fill, LF & HT & "jmp .L")
         and then Ada.Strings.Fixed.Count (Fill, HT & ".p2align 5" & LF) = 1
         and then not Contains (Fill, ".p2align 4"),
         "a loop head only a jump reaches is padded to 32 bytes");
      Check_Assembly
        (Item, Total,
         Contains (Total, HT & ".p2align 4,,10" & LF & HT
                         & ".p2align 3" & LF & ".L")
         and then not Contains (Total, ".p2align 5"),
         "a loop head control falls into keeps bounded padding");
      for Objective in Opt.None .. Opt.Size loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
         begin
            Check_Assembly
              (Item, Text,
               not Contains (Text, ".p2align 6")
               and then not Contains (Text, ".p2align 5"),
               Opt.Objective'Image (Objective) & " places no code");
         end;
      end loop;
   end Speed_Places_Code;

   --  D6060 and D6061: spectral-norm's step.  Its test is entered by a
   --  jump from a block laid after the loop and fallen into from the
   --  step, so padding there would run every iteration; and the u64
   --  conversion's upper half is laid out after the body, so the common
   --  half falls through to the division with no jump.  Size and none
   --  keep the upper half in line, where its branches stay short.
   procedure Straight_Loop_Paths (Item : in out Landin.Testing.Context) is
      HT : constant Character := Character'Val (9);
      Source : constant String :=
        "public scaled: (t: []f64) -> (s: f64) = s = 0.0 "
        & "for at in usize(0)..<lenof t do "
        & "s = s + t[at] * (1.0 / f64(at * (at + 1) / 2 + at + 1)) "
        & "end for end scaled";
      Speed : constant String := Converted (Item, Source, Opt.Speed);
      Scaled : constant String := Routine (Speed, "scaled");
      Size : constant String :=
        Routine (Converted (Item, Source, Opt.Size), "scaled");
      Rare : constant Natural :=
        Ada.Strings.Fixed.Index (Scaled, "_unsigned:");
      Back : constant Natural :=
        Ada.Strings.Fixed.Index (Scaled, "_converted:");
      Test : constant Natural := Ada.Strings.Fixed.Index (Scaled, "js .L");
      Leave : constant Natural :=
        Ada.Strings.Fixed.Index (Scaled, HT & "ret" & LF);
   begin
      Check_Assembly
        (Item, Scaled,
         Contains (Scaled, ".p2align 5")
         and then not Contains (Scaled, ".p2align 4"),
         "a loop's test fallen into from its step is not padded");
      Check_Assembly
        (Item, Scaled,
         Test > 0 and then Back > Test and then Leave > Back
         and then Rare > Leave
         and then not Contains (Scaled (Test .. Back), HT & "jmp ")
         and then Contains (Scaled (Rare .. Scaled'Last), HT & "jmp .L"),
         "the u64 conversion's upper half is laid out after the body");
      Check_Assembly
        (Item, Size,
         Ada.Strings.Fixed.Index (Size, "_unsigned:") > 0
         and then Ada.Strings.Fixed.Index (Size, "_unsigned:")
           < Ada.Strings.Fixed.Index (Size, HT & "ret" & LF),
         "size keeps the upper half in line");
   end Straight_Loop_Paths;

   --  D6160 and D6161: spectral-norm's step at speed divides four steps'
   --  quotients as one vector, multiplies them by four adjacent elements
   --  read as one, and adds the products to the sum one at a time in
   --  their steps' order; each conversion clears its destination first.
   --  Size divides one at a time and clears nothing.
   procedure Steps_Divide_Together (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "public scaled: (t: []f64, i: usize) -> (s: f64) = s = 0.0 "
        & "for at in usize(0)..<lenof t do "
        & "s += 1.0 / f64((i + at) * (i + at + 1) / 2 + i + 1) * t[at] "
        & "end for end scaled";
      Scaled : constant String :=
        Routine (Converted (Item, Source, Opt.Speed), "scaled");
      Singles : constant String := Routine
        (Converted
           (Item, "public singles: (x: []f32, scale: f32) -> (s: f32) = "
            & "s = 0.0 for j in usize(0)..<lenof x do "
            & "s += x[j] / (f32(j) + scale) end for end singles",
            Opt.Speed), "singles");
      Size : constant String :=
        Routine (Converted (Item, Source, Opt.Size), "scaled");
      Divide : constant Natural :=
        Ada.Strings.Fixed.Index (Scaled, "vdivpd %ymm");
      Times : constant Natural :=
        Ada.Strings.Fixed.Index (Scaled, "vmulpd %ymm");
      Size_Convert : constant Natural :=
        Ada.Strings.Fixed.Index (Size, "cvtsi2sdq");
      --  Where the conversion's line starts, and the line before it.
      Size_Line : constant Natural :=
        (if Size_Convert = 0 then 0
         else Ada.Strings.Fixed.Index
                (Size (Size'First .. Size_Convert), "" & LF,
                 Going => Ada.Strings.Backward));
      Before_Size_Convert : constant Natural :=
        (if Size_Line <= Size'First then Size'First
         else Natural'Max
                (Size'First,
                 Ada.Strings.Fixed.Index
                   (Size (Size'First .. Size_Line - 1), "" & LF,
                    Going => Ada.Strings.Backward)));
   begin
      Check_Assembly
        (Item, Scaled,
         Ada.Strings.Fixed.Count (Scaled, "vunpcklpd ") = 2
         and then Ada.Strings.Fixed.Count (Scaled, "vinsertf128 ") = 1
         and then Ada.Strings.Fixed.Count (Scaled, "vextractf128 ") = 1
         and then not Contains (Scaled, "vblendpd "),
         "four doubles packed as two pairs and the high pair read once");
      Check_Assembly
        (Item, Singles,
         Contains (Singles, "vdivps %ymm")
         and then Ada.Strings.Fixed.Count (Singles, "vunpcklps ") = 2
         and then Ada.Strings.Fixed.Count (Singles, "vinsertps ") = 4
         and then Ada.Strings.Fixed.Count (Singles, "vinsertf128 ") = 1
         and then Ada.Strings.Fixed.Count (Singles, "vextractf128 ") = 1
         and then not Contains (Singles, "vblendps "),
         "eight singles packed in halves and the high half read once");
      Check_Assembly
        (Item, Scaled,
         Divide > 0 and then Times > Divide
         and then Ada.Strings.Fixed.Count
           (Scaled (Times .. Scaled'Last), "vaddsd ") >= 4,
         "four steps' divisions are one, their sum still added in order");
      Check_Assembly
        (Item, Scaled,
         Contains (Scaled, "vxorps %xmm")
         and then Ada.Strings.Fixed.Index (Scaled, "vxorps %xmm")
           < Ada.Strings.Fixed.Index (Scaled, "vcvtsi2sdq"),
         "a conversion clears its destination first");
      Check_Assembly
        (Item, Size,
         not Contains (Size, "divpd")
         and then Size_Convert > 0
         and then not Contains (Size (Before_Size_Convert .. Size_Convert),
                                "xorps"),
         "size divides each step's quotient alone and clears nothing");
   end Steps_Divide_Together;

   --  The suite's own judgement helper: a failed judgement carries the
   --  assembly it read, every line of it, and a passing one adds nothing.
   procedure Failures_Show_Assembly (Item : in out Landin.Testing.Context)
   is
      HT : constant Character := Character'Val (9);
      Judged : constant String :=
        "probe:" & LF & HT & "movl $1, %eax" & LF & HT & "ret" & LF;
      Failed, Passed, Missing : Landin.Testing.Context;
   begin
      Check_Assembly
        (Failed, Labelled ("speed", Judged), Contains (Judged, "xorl"),
         "probe clears with xorl");
      Check_Assembly
        (Passed, Judged, Contains (Judged, "ret"), "probe returns");
      Check_Assembly
        (Missing, Routine (Judged, "absent"), False, "absent returns");
      Landin.Testing.Check_Equal
        (Item, Landin.Testing.Failure_Text (Failed),
         "      failed: probe clears with xorl" & LF
         & "        judged assembly:" & LF
         & "        | [speed]" & LF
         & "        | probe:" & LF
         & "        | " & HT & "movl $1, %eax" & LF
         & "        | " & HT & "ret" & LF,
         "a failed judgement shows the assembly it read");
      Landin.Testing.Check
        (Item, Landin.Testing.Failures (Passed) = 0
         and then Landin.Testing.Checks (Passed) = 1
         and then Landin.Testing.Failure_Text (Passed) = "",
         "a passing judgement adds no text");
      Landin.Testing.Check
        (Item, Contains
           (Landin.Testing.Failure_Text (Missing),
            "judged assembly: none; Routine answers nothing"),
         "a judgement of a routine Routine did not find says so");
   end Failures_Show_Assembly;

   --  The matcher the judgements above lean on: `@` is one register or
   --  label number, and nothing else is loosened.
   procedure Shapes_Match (Item : in out Landin.Testing.Context);

   procedure Shapes_Match (Item : in out Landin.Testing.Context) is
      HT : constant Character := Character'Val (9);
      Text : constant String :=
        HT & "movq %r10, %rdi" & LF & HT & "jbe .L1_3" & LF
        & HT & "cmpq %r11, %rsp" & LF;
   begin
      Landin.Testing.Check
        (Item, Shaped (Text, "movq %@, %rdi")
           and then Shaped (Text, "movq %r10, %@" & LF)
           and then Shaped (Text, "jbe .L@_@" & LF)
           and then Shaped (Text, "cmpq %@, %rsp"),
         "a register or a label number may be any");
      Landin.Testing.Check
        (Item, not Shaped (Text, "movq %@, %rsi")
           and then not Shaped (Text, "movl %@, %rdi")
           and then not Shaped (Text, "jb .L@_@")
           and then not Shaped (Text, "jbe .L@" & LF)
           and then not Shaped (Text, "movq @, %rdi")
           and then not Shaped (Text, "cmpq %@, %rsp" & LF & "x"),
         "the instruction, the named operands and the punctuation are"
         & " held exactly");
      Landin.Testing.Check_Equal
        (Item, Operand_Of (Text, "jbe"), ".L1_3",
         "a branch's operand is read to its line's end");
      Landin.Testing.Check_Equal
        (Item, Operand_Of (Text, "jne"), "", "and is nothing when absent");
   end Shapes_Match;

   --  The rules that keep values out of the frame at speed (D4701,
   --  D4704, D4706, D4708, D4710), one source each.
   procedure Values_Out_Of_Frame (Item : in out Landin.Testing.Context) is
      use type IR.Item_Kind;
      use type IR.Item_Id;
      HT : constant Character := Character'Val (9);
      Copies : constant String :=
        "pair: (i: usize, j: usize) -> (v: usize) = v = i * 3 +% j "
        & "end pair "
        & "public walk: (n: usize) -> (s: usize) = mut acc: usize = 0 "
        & "first: usize = 0 for i in first..<n do "
        & "acc = acc +% pair(i, n) end for s = acc end walk";
      Source : constant String :=
        "root: (x: f64) -> (r: f64) = r = compiler.square_root(x) "
        & "end root "
        & "public spread: (t: []f64) -> (s: f64) = mut acc: f64 = 0.0 "
        & "first: usize = 0 for i in first..<lenof t do "
        & "d: f64 = t[i] * t[i] + 1.0 acc = acc + 1.0 / (d * root(d)) "
        & "end for s = acc end spread "
        & "public quarter: (t: []u64) -> (s: u64) = mut acc: u64 = 0 "
        & "first: usize = 0 for i in first..<lenof t do "
        & "acc = acc +% t[i] / 4 end for s = acc end quarter "
        & "public low: (into: []mut u32, x: []u64) -> none = "
        & "first: usize = 0 unchecked begin "
        & "for at in first..<lenof x do "
        & "into[at] = u32(x[at] & 0xffffffff) end for end unchecked "
        & "end low";
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      --  D4701: the copy of `pair` reads `i` and `n` in walk's own slots,
      --  so no copied parameter is stored.
      Lower (Item, Work, Copies, (Opt.Speed, Opt.Auto));
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Walk : IR.Item_Id := IR.No_Item;
         Stored_Copies : Natural := 0;
         Copied : Boolean := False;
      begin
         for Index in 1 .. IR.Item_Count (Code) loop
            if IR.Kind_Of (Code, IR.Item_Id (Index)) = IR.Routine
              and then IR.Inline_Site_Count (Code, IR.Item_Id (Index)) > 0
            then
               Walk := IR.Item_Id (Index);
            end if;
         end loop;
         if Walk /= IR.No_Item then
            for V in 1 .. IR.Value_Count (Code, Walk) loop
               if IR.Op_Of (Code, Walk, IR.Value_Id (V)) = IR.Store
                 and then IR.Inlined_At
                   (Code, Walk, IR.Slot_Of (Code, Walk, IR.Value_Id (V)))
                   /= 0
               then
                  Stored_Copies := Stored_Copies + 1;
               end if;
               if IR.Op_Of (Code, Walk, IR.Value_Id (V)) = IR.Load
                 and then IR.Inlined_At
                   (Code, Walk, IR.Block_Of (Code, Walk, IR.Value_Id (V)))
                   /= 0
               then
                  Copied := True;
               end if;
            end loop;
         end if;
         --  The copy stores its result, and nothing else of its own.
         Landin.Testing.Check
           (Item, Walk /= IR.No_Item and then Copied
                  and then Stored_Copies = 1,
            "a copy reads its scalar arguments in its caller's slots");
      end;
      declare
         Text : constant String := Converted (Item, Source, Opt.Speed);
         Spread : constant String := Routine (Text, "spread");
         Quarter : constant String := Routine (Text, "quarter");
         Low : constant String := Routine (Text, "low");
      begin
         --  D4710: the square root reads its operand in a register.
         Check_Assembly
           (Item, Spread,
            Contains (Spread, "sqrtsd %xmm")
              and then not Contains (Spread, "sqrtsd -"),
            "a square root reads its operand's register");
         --  D4706: the quotient is made in its own register.
         Check_Assembly
           (Item, Spread,
            Contains (Spread, "divsd ")
              and then not Contains (Spread, ", %xmm0" & LF & HT & "divsd"),
            "a float quotient is made in its own register");
         --  D4708: an unsigned division by four is a shift in place.
         Check_Assembly
           (Item, Quarter,
            Contains (Quarter, "shrq $2, %")
              and then not Contains (Quarter, "$4,"),
            "an unsigned division by a power of two shifts in place");
         --  D4704: the low half is stored without its mask.
         Check_Assembly
           (Item, Low,
            not Contains (Low, "4294967295")
              and then Contains (Low, "movl %"),
            "a truncating store needs no mask of what it drops");
      end;
   end Values_Out_Of_Frame;

   procedure Register (Into : in out Landin.Testing.Registry) is
   begin
      Landin.Testing.Register
        (Into, "x86 opt", "values kept out of the frame",
         Values_Out_Of_Frame'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "failed judgements show their assembly",
         Failures_Show_Assembly'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "private naked bodies", Naked_Bodies'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "small array bounds", Small_Array_Bounds'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "selected instructions",
         Selected_Instructions'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "canonical bodies", Canonical_Bodies'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "loop allocation", Loop_Allocation'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "loop nesting", Loop_Nesting'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "single-block spans", Single_Block_Spans'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "slot intervals", Slot_Intervals'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "pressure and C scalars",
         Pressure_And_C_Scalars'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "float registers", Float_Registers'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "bounded probes", Bounded_Probes'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "C entry saves", C_Entry_Saves'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "final folding", Final_Folding'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "a level selects its shifts",
         Level_Selects_Shifts'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "arrays in vector registers",
         Arrays_In_Vector_Registers'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "vector memory sources",
         Vector_Memory_Sources'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "vector copies, VEX forms and broadcasts",
         Vector_Copies_And_VEX_Forms'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "AVX forms write their own destination",
         AVX_Forms_Write_Their_Destination'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "speed unrolls small transfers",
         Speed_Unrolls_Transfers'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "slice elements check once",
         Slice_Elements_Check_Once'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "counted-down slices", Counted_Down_Slices'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "an address reaches every access",
         Addresses_Reach_Accesses'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "reciprocals divide exactly",
         Reciprocals_Divide_Exactly'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "speed multiplies by known divisors",
         Speed_Multiplies_Known_Divisors'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "float branches read the flags",
         Float_Branches_Read_Flags'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "conditions jump", Conditions_Jump'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "arithmetic shapes", Arithmetic_Shapes'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "shifts that rotate", Shifts_Rotate'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "carry flags", Carry_Flags'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "high products", High_Products'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "fused products and bits",
         Fused_Products_And_Bits'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "operands in place", Operands_In_Place'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "float slots below XMM8",
         Low_Float_Slots'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "floats stored from their XMM registers",
         Floats_Stored_From_XMM'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "a long-lived float gives its register back",
         Floats_Give_Back_Registers'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "fields at their offsets",
         Fields_At_Their_Offsets'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "element addressing", Element_Addressing'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "small routines", Small_Routines'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "caller-saved slots", Caller_Saved_Slots'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "float sources", Float_Sources'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "float constants come from a pool",
         Float_Constant_Pool'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "known atoms", Known_Atoms'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "a counted comparison is a flag add",
         Counted_Flag_Adds'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "a low half comes from the high product's mul",
         Low_Half_From_Mul'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "a choice is a conditional move",
         Choices_Move_Conditionally'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "speed places code", Speed_Places_Code'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "straight loop paths",
         Straight_Loop_Paths'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "steps divide together",
         Steps_Divide_Together'Access);
      Landin.Testing.Register
        (Into, "x86 opt", "a shape names what a judgement is about",
         Shapes_Match'Access);
   end Register;

end Landin.Tests.X86_Optimization_Suite;
