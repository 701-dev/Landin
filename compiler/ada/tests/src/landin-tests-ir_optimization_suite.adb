with Landin.Memory;
with Landin.IR.Testing_Support;
with Landin.Targets.Capabilities;
with Ada.Exceptions;
with Ada.Strings.Fixed;
with Ada.Strings.Unbounded;
with Landin.Backend.Arm64;
with Landin.Backend.RiscV;
with Landin.Backend.X86_64;
with Landin.Backend.X86_64.Allocation;
with Landin.Build_Reports;
with Landin.IR.Control_Flow;
with Landin.IR.Dominance;
with Landin.IR.Dump;
with Landin.IR.Hoisting;
with Landin.IR.If_Conversion;
with Landin.IR.In_Place;
with Landin.IR.Inlining;
with Landin.IR.Liveness;
with Landin.IR.Pipeline;
with Landin.IR.Scalar_Replacement;
with Landin.IR.Simplification;
with Landin.IR.Specialization;
with Landin.IR.Specialization_Policy;
with Landin.IR.Vector_Slots;
with Landin.IR.Verifier;
with Landin.Optimization;
with Landin.Provenance;
with Landin.Resolution;
with Landin.Source;
with Landin.Source.Names;
with Landin.Stages.Checking;
with Landin.Stages.Configuration;
with Landin.Stages.Lowering;
with Landin.Stages.Resolution;
with Landin.Stages.Syntax;
with Landin.Targets;
with Landin.Targets.Levels;
with Landin.Types;

package body Landin.Tests.IR_Optimization_Suite is
   package IR renames Landin.IR;
   package Opt renames Landin.Optimization;
   package Reports renames Landin.Build_Reports;
   use type IR.Opcode;
   use type IR.Item_Id;
   use type IR.Item_Kind;
   use type IR.Evidence_Id;
   use type IR.Slot_Id;
   use type IR.Block_Id;
   use type IR.Signature_Id;
   use type Opt.Objective;
   use type Landin.Provenance.Origin;
   use type Landin.Provenance.Declaration_Id;
   use type Reports.Specialization_Action;
   use type Reports.Decision_Reason;
   use type Opt.Specialization_Mode;
   use type Landin.Source.Source_Id;
   use type Landin.Targets.Byte_Count;
   use type Landin.Types.Magnitude;
   use type Landin.Types.Folded;
   use type IR.Verifier.Fault_Kind;

   Frontend : aliased Landin.Stages.Syntax.Instance;
   Configurer : aliased Landin.Stages.Configuration.Instance;
   Resolver : aliased Landin.Stages.Resolution.Instance;
   Checker : aliased Landin.Stages.Checking.Instance;
   Lowerer : aliased Landin.Stages.Lowering.Instance;

   Generic_Source : constant String :=
     "ordered: type = concept (t: type) "
     & "less: (a: t, b: t) -> (r: bool) end ordered "
     & "less: (a: i32, b: i32) -> (r: bool) = a < b end less "
     & "i32 is ordered (less: less) "
     & "choose: (t: type is ordered, a: t, b: t) -> (r: t) = "
     & "if t.less(a,b) then r = a else r = b end if end choose "
     & "public main: () -> (r: i32) = r = choose(42,43) end main";

   procedure Lower
     (Item : in out Landin.Testing.Context;
      Work : in out Landin.Stages.Compilation; Text : String);
   function Text (Work : in out Landin.Stages.Compilation) return String;
   function Count (Code : IR.Unit; Op : IR.Opcode) return Natural;
   procedure Constant_Shifts (Item : in out Landin.Testing.Context);
   procedure Effect_Preservation (Item : in out Landin.Testing.Context);
   procedure Overwritten_Local_Stores (Item : in out Landin.Testing.Context);
   procedure Scalar_Replacement (Item : in out Landin.Testing.Context);
   procedure Forwarding_Through_Writes
     (Item : in out Landin.Testing.Context);
   procedure Block_Value_Numbering (Item : in out Landin.Testing.Context);
   procedure Bitwise_Identities (Item : in out Landin.Testing.Context);
   procedure Memory_Events (Item : in out Landin.Testing.Context);
   procedure Static_Dispatch (Item : in out Landin.Testing.Context);
   procedure Dropped_Table_Return_Source
     (Item : in out Landin.Testing.Context);
   procedure Exposed_Evidence (Item : in out Landin.Testing.Context);
   procedure Raw_Any (Item : in out Landin.Testing.Context);
   procedure Incoming_Evidence (Item : in out Landin.Testing.Context);
   procedure Assembly_Output_Aliases
     (Item : in out Landin.Testing.Context);
   procedure Forwarded_Evidence_Chain
     (Item : in out Landin.Testing.Context);
   procedure Instance_Costs (Item : in out Landin.Testing.Context);
   procedure Sparse_Instance_Items (Item : in out Landin.Testing.Context);
   procedure Large_Graph (Item : in out Landin.Testing.Context);
   procedure Scalar_Boundaries (Item : in out Landin.Testing.Context);
   procedure Policy_Boundaries (Item : in out Landin.Testing.Context);
   procedure Cyclic_Islands (Item : in out Landin.Testing.Context);
   procedure In_Place_Parameters (Item : in out Landin.Testing.Context);
   procedure Read_Where_They_Lie (Item : in out Landin.Testing.Context);
   procedure Module_Constants (Item : in out Landin.Testing.Context);
   procedure Proved_Checks (Item : in out Landin.Testing.Context);
   procedure Ranged_Checks (Item : in out Landin.Testing.Context);
   procedure Contradictory_Bounds (Item : in out Landin.Testing.Context);
   procedure Dominators (Item : in out Landin.Testing.Context);
   procedure Slot_Intervals (Item : in out Landin.Testing.Context);
   procedure Slot_Interval_Fallback (Item : in out Landin.Testing.Context);
   procedure Loop_Depths (Item : in out Landin.Testing.Context);
   function Image (Span : IR.Liveness.Interval) return String;
   procedure Choices_From_Computing_Arms
     (Item : in out Landin.Testing.Context);
   procedure Branches_Around_Observable_Arms
     (Item : in out Landin.Testing.Context);
   procedure Constant_Slots (Item : in out Landin.Testing.Context);
   procedure Loop_Invariants (Item : in out Landin.Testing.Context);
   procedure Counted_Loop_Vectors (Item : in out Landin.Testing.Context);
   procedure Element_Addresses (Item : in out Landin.Testing.Context);
   procedure High_Products (Item : in out Landin.Testing.Context);
   procedure Bit_Casts (Item : in out Landin.Testing.Context);
   procedure Origins_Bound_And_Cyclic_Join
     (Item : in out Landin.Testing.Context);
   procedure Compaction_Removing_Nothing
     (Item : in out Landin.Testing.Context);

   --  Source lowered, simplified and if-converted at Objective: the
   --  branches and choices left, and how many choices take two constants.
   procedure Converted
     (Item : in out Landin.Testing.Context;
      Source : String;
      Objective : Opt.Objective;
      Branches, Choices, Constant_Choices : out Natural);

   type Incoming_Kind is (Literal_Table, Unknown_Table, Wrong_Table);
   type Assembly_Case is
     (No_Assembly, Overwritten, Restored, Unrelated_Output);
   procedure Evidence_Unit
     (Code : in out IR.Unit; Work : in out Landin.Stages.Compilation;
      Incoming : Incoming_Kind; Instances : Positive; Recursive : Boolean;
      Split_Template : Boolean := False;
      Assembly_Output : Assembly_Case := No_Assembly;
      Chain : Boolean := False;
      Aggregate_Represented : Boolean := False);

   procedure Lower
     (Item : in out Landin.Testing.Context;
      Work : in out Landin.Stages.Compilation; Text : String)
   is
      Order : Landin.Stages.Pipeline;
      Written : constant Landin.Source.Source_Id :=
        Landin.Stages.Add_Source (Work, "ir-opt.ldn", Text);
      Ran : Natural;
   begin
      pragma Assert (Written /= Landin.Source.No_Source);
      Landin.Stages.Append (Order, Frontend'Access);
      Landin.Stages.Append (Order, Configurer'Access);
      Landin.Stages.Append (Order, Resolver'Access);
      Landin.Stages.Append (Order, Checker'Access);
      Landin.Stages.Append (Order, Lowerer'Access);
      Ran := Landin.Stages.Run (Order, Work);
      Landin.Testing.Check_Equal
        (Item, Ran, 5, "source reaches verified lowering: "
         & Landin.Stages.Rendered_Report (Work));
   end Lower;

   function Text (Work : in out Landin.Stages.Compilation) return String is
     (IR.Dump.Text (Landin.Stages.Code (Work).all,
                    Landin.Stages.Meanings (Work).all,
                    Landin.Stages.Identities (Work).all));

   function Count (Code : IR.Unit; Op : IR.Opcode) return Natural is
      Total : Natural := 0;
   begin
      for I in 1 .. IR.Item_Count (Code) loop
         for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
            if IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V)) = Op then
               Total := Total + 1;
            end if;
         end loop;
      end loop;
      return Total;
   end Count;

   procedure Constant_Shifts (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work,
        "public f: () -> (r: i32) = r = -1 >> 32 end f");
      declare
         Before : constant String := Text (Work);
      begin
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
            Opt.None);
         Landin.Testing.Check_Equal
           (Item, Text (Work), Before, "none keeps the lowering oracle");
      end;
      IR.Simplification.Run
        (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work), Opt.Size);
      Landin.Testing.Check_Equal
        (Item, Count (Landin.Stages.Code (Work).all, IR.Shift_Right), 0,
         "the constant shift is folded");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Return_Value : constant IR.Value_Id := IR.Nth_Operand
           (Code, 1, IR.Value_Id (IR.Value_Count (Code, 1)), 1);
      begin
         Landin.Testing.Check
           (Item, IR.Op_Of (Code, 1, Return_Value) = IR.Number
            and then IR.Number_Of (Code, 1, Return_Value) = 0
            and then not IR.Is_Negated (Code, 1, Return_Value),
            "every beyond-width shift is zero, including signed right shift");
      end;
   end Constant_Shifts;

   procedure Memory_Events (Item : in out Landin.Testing.Context) is
      use all type Landin.Memory.Operation;
      use all type Landin.Memory.Ordering;
      use type IR.Value_Id;
      use Landin.Targets;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Linux_X86_64);
      Code : constant not null access IR.Unit := Landin.Stages.Code (Work);
      Load : IR.Value_Id := IR.No_Value;
      Report : Reports.Report;
   begin
      Lower (Item, Work,
        "public f: (p: ptr mut u32) -> none = "
        & "_ = compiler.volatile_load(p) "
        & "compiler.compiler_barrier() "
        & "compiler.volatile_store(p, 7) "
        & "_ = compiler.atomic_load(p, compiler.acquire) "
        & "compiler.thread_fence(compiler.seq_cst) end f");
      for Objective in Opt.Objective loop
         for Mode in Opt.Specialization_Mode loop
            IR.Specialization.Run (Code.all, Linux_X86_64,
                                   (Objective, Mode), Report);
            IR.Simplification.Run (Code.all, Linux_X86_64, Objective);
            Landin.Testing.Check_Equal
              (Item, Count (Code.all, IR.Memory_Access), 5,
               "discarded memory events survive every policy");
         end loop;
      end loop;
      for V in 1 .. IR.Value_Count (Code.all, 1) loop
         if IR.Op_Of (Code.all, 1, IR.Value_Id (V)) = IR.Memory_Access
           and then IR.Memory_Operation (Code.all, 1, IR.Value_Id (V))
             = Atomic_Load
         then
            Load := IR.Value_Id (V);
         end if;
      end loop;
      Landin.Testing.Check
        (Item, Load /= IR.No_Value, "atomic event retained");
      for Bad_Order in Landin.Memory.Ordering loop
         IR.Testing_Support.Overwrite_Memory
           (Code.all, 1, Load, Atomic_Load, Landin.Types.U32,
            Bad_Order, No_Ordering);
         Landin.Testing.Check
           (Item, (IR.Verifier.Check (Code.all, Linux_X86_64).Kind
                   = IR.Verifier.Nothing_Wrong)
              = (Bad_Order in Relaxed | Acquire | Seq_Cst),
            "verifier independently refuses invalid load orderings");
      end loop;
      IR.Testing_Support.Overwrite_Memory
        (Code.all, 1, Load, Atomic_Load, Landin.Types.U16,
         Acquire, No_Ordering);
      Landin.Testing.Check
        (Item, IR.Verifier.Check (Code.all).Kind /= IR.Verifier.Nothing_Wrong,
         "corrupted scalar width is refused");
      IR.Testing_Support.Overwrite_Memory
        (Code.all, 1, Load, Atomic_Load, Landin.Types.U32,
         Acquire, No_Ordering);
      Landin.Testing.Check
        (Item, IR.Verifier.Check (Code.all, Synthetic_32).Kind /=
           IR.Verifier.Nothing_Wrong, "unimplemented target refuses events");
      for Width in Scalar_Size loop
         Landin.Testing.Check
           (Item, Capabilities.Memory_Access_At_Some_Level
             (Cortex_M, Atomic_Load, Width) = (Width in Byte_1 .. Byte_4),
            "M0 load boundary is independent of hosted width");
         Landin.Testing.Check
           (Item, not Capabilities.Memory_Access_At_Some_Level
             (Cortex_M, Atomic_Add, Width), "M0 has no hidden RMW fallback");
      end loop;
   end Memory_Events;

   procedure Effect_Preservation (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work,
        "extern(c) link(symbol: ""tick"") tick: () -> (r: i32) "
        & "public f: (x: i32, y: i32) -> (r: i32) = "
        & "_ = tick() unchecked begin r = x / y end unchecked end f");
      IR.Simplification.Run
        (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work), Opt.Size);
      Landin.Testing.Check
        (Item, Count (Landin.Stages.Code (Work).all, IR.Call) = 1
         and then Count (Landin.Stages.Code (Work).all, IR.Divide) = 1,
         "discarded effects and unknown division survive");
      declare
         Before : constant String := Text (Work);
      begin
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
            Opt.Size);
         Landin.Testing.Check_Equal
           (Item, Text (Work), Before, "a settled rewrite is repeatable");
      end;
   end Effect_Preservation;

   procedure Overwritten_Local_Stores
     (Item : in out Landin.Testing.Context)
   is
      procedure Check_Stores
        (Source : String; Removed : Natural; Trap : Boolean := False;
         Unused_Number : Boolean := False);

      procedure Check_Stores
        (Source : String; Removed : Natural; Trap : Boolean := False;
         Unused_Number : Boolean := False)
      is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower (Item, Work, Source);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;
            Before : constant Natural := Count (Code, IR.Store);
            Numbers : constant Natural := Count (Code, IR.Number);
         begin
            --  With debugger homes enabled, a surviving named store
            --  distinguishes an overwrite from an unread slot.
            IR.Simplification.Run_On_Verified
              (Code, Landin.Targets.Linux_X86_64, Opt.Size,
               Keep_Locals => True);
            Landin.Testing.Check_Equal
              (Item, Count (Code, IR.Store) + Removed, Before,
               "only overwritten stores and unread temporaries disappear");
            if Trap then
               Landin.Testing.Check_Equal
                 (Item, Count (Code, IR.Divide), 1,
                  "discarding the store keeps its possible divide trap");
            end if;
            if Unused_Number then
               Landin.Testing.Check_Equal
                 (Item, Count (Code, IR.Number) + 1, Numbers,
                  "discarding the store removes its unused literal");
            end if;
         end;
      end Check_Stores;
   begin
      Check_Stores
        ("public f: () -> (r: i32) = "
         & "mut x: i32 = 1 x = 2 r = x end f", 1,
         Unused_Number => True);
      Check_Stores
        ("public f: () -> (r: f32) = "
         & "mut x: f32 = 1.0 x = 2.0 r = x end f", 1,
         Unused_Number => True);
      --  A binary operation carries its left operand through a compiler
      --  temporary.  Once its load is forwarded, the temporary is unread
      --  and its store disappears too; declared slots keep theirs.
      Check_Stores
        ("public f: (d: i32) -> (r: i32) = "
         & "mut x: i32 = 10 / d x = 2 r = x end f", 2, True);
      Check_Stores
        ("public f: () -> (r: i32) = "
         & "mut x: i32 = 1 y: i32 = x x = 2 r = y + x end f", 1);
      Check_Stores
        ("public f: (a: f64) -> (r: f64) = "
         & "x: f64 = a * 2.0 r = x * x end f", 2);
      Check_Stores
        ("public f: (a: ptr u8, b: ptr u8) -> (r: bool) = "
         & "r = a == b end f", 1);
      Check_Stores
        ("public f: () -> (r: i32) = "
         & "mut x: i32 = 1 p: ptr mut i32 = addr x "
         & "x = 2 r = p.val end f", 0);
      Check_Stores
        ("public f: (flag: bool) -> (r: i32) = "
         & "mut x: i32 = 1 if flag then x = 2 end if r = x end f", 0);
   end Overwritten_Local_Stores;

   procedure Scalar_Replacement (Item : in out Landin.Testing.Context) is
      --  Pieces: scalar slots the pass adds.  Split_Declared: declared
      --  slots it moves into pieces.  Field_Loads: loads that still read a
      --  field, which for a parameter are its copies on entry.
      procedure Check
        (Label, Source : String; Objective : Opt.Objective;
         Pieces, Split_Declared, Field_Loads : Natural;
         Guards : Boolean := False);

      procedure Check
        (Label, Source : String; Objective : Opt.Objective;
         Pieces, Split_Declared, Field_Loads : Natural;
         Guards : Boolean := False)
      is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);

         function Slots (Code : IR.Unit) return Natural;
         function Slots (Code : IR.Unit) return Natural is
            Total : Natural := 0;
         begin
            for I in 1 .. IR.Item_Count (Code) loop
               Total := Total + IR.Slot_Count (Code, IR.Item_Id (I));
            end loop;
            return Total;
         end Slots;
      begin
         Lower (Item, Work, Source);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;
            Before : constant Natural := Slots (Code);
            Split : Natural := 0;
         begin
            IR.Scalar_Replacement.Run
              (Code, Landin.Stages.Target (Work), Objective);
            for I in 1 .. IR.Item_Count (Code) loop
               for S in 1 .. IR.Slot_Count (Code, IR.Item_Id (I)) loop
                  if IR.First_Piece (Code, IR.Item_Id (I), IR.Slot_Id (S))
                       /= IR.No_Slot
                    and then IR.Declares
                      (Code, IR.Item_Id (I), IR.Slot_Id (S))
                      /= Landin.Provenance.No_Declaration
                  then
                     Split := Split + 1;
                  end if;
               end loop;
            end loop;
            if Guards then
               --  Zero trips skip both the first read and the flush.
               --  The early exit precedes the first read too. Each fill
               --  is reached on a false flag, each flush on a true one.
               Landin.Testing.Check_Equal
                 (Item, Count (Code, IR.Load_Indirect), 2, "one fill");
               Landin.Testing.Check_Equal
                 (Item, Count (Code, IR.Store_Indirect), 2, "two flushes");
               for V in 1 .. IR.Value_Count (Code, 1) loop
                  declare
                     Op : constant IR.Opcode :=
                       IR.Op_Of (Code, 1, IR.Value_Id (V));
                     B : constant IR.Block_Id :=
                       IR.Block_Of (Code, 1, IR.Value_Id (V));
                  begin
                     if Op in IR.Load_Indirect | IR.Store_Indirect then
                        Landin.Testing.Check
                          (Item, B /= IR.First_Block
                           and then (for some J in 1 .. IR.Value_Count
                             (Code, 1) =>
                               IR.Op_Of (Code, 1, IR.Value_Id (J)) = IR.Branch
                               and then (if Op = IR.Load_Indirect
                                 then IR.Alternative_Of
                                   (Code, 1, IR.Value_Id (J))
                                 else IR.Target_Of
                                   (Code, 1, IR.Value_Id (J))) = B),
                           Label & ": guarded field access");
                     end if;
                  end;
               end loop;
            end if;
            Landin.Testing.Check_Equal
              (Item, Slots (Code) - Before, Pieces, Label & ": pieces");
            Landin.Testing.Check_Equal
              (Item, Split, Split_Declared, Label & ": declared slots split");
            Landin.Testing.Check_Equal
              (Item, Count (Code, IR.Load_Field), Field_Loads,
               Label & ": field loads");
            Landin.Testing.Check
              (Item, IR.Verifier.Check (Code).Kind = IR.Verifier.Nothing_Wrong,
               Label & ": the result verifies");
         end;
      end Check;

      Loop_Source : constant String :=
        "public f: (s: []u8) -> (r: usize) = r = 0 first: usize = 0 "
        & "for i in first..<lenof s do r += usize(s[i]) end for end f";
      Local_Source : constant String :=
        "public f: (s: []u8) -> (r: usize) = mut t: []u8 = s "
        & "t = t[1..<lenof t] r = lenof t end f";
      Box : constant String :=
        "box: type = struct step: usize work: usize end box ";
      function Scan (Update : String; Extra : String := "") return String
        is (Box & "public scan: (inout c: box, n: usize" & Extra
            & ") -> none = mut i: usize = 0 while i < n do "
            & "return when i == 5 " & Update
            & " i = i +% 1 end while end scan");
      Step : constant String := "c.work = c.work +% c.step";
   begin
      Check ("named results",
             "public f: (x: f64, n: usize) -> (sum: f64, count: usize) = "
             & "sum = 0.0 count = 0 while count < n do sum += x "
             & "count = count +% 1 end while end f",
             Opt.Speed, 2, 0, 0);
      --  Two fields and the flag that guards the store on both exits.
      Check ("two exits", Scan (Step), Opt.Speed, 3, 0, 0, Guards => True);
      Check ("unknown store", Scan (Step & " p.val = i", ", p: ptr mut usize"),
             Opt.Speed, 0, 0, 0);
      Check ("size", Scan (Step), Opt.Size, 0, 0, 0);
      --  A trap leaves the changed field in memory. The disjoint
      --  step is still invariant.
      Check ("trap", Scan ("c.work += c.step"), Opt.Speed, 2, 0, 0);
      Check ("alias", Scan (Step & " other.work = i", ", inout other: box"),
             Opt.Speed, 0, 0, 0);
      Check ("call", Scan (Step & " visit(c)",
                           ", visit: (inout b: box) -> none"),
             Opt.Speed, 0, 0, 0);
      Check ("none", Loop_Source, Opt.None, 0, 0, 4);
      --  The parameter stays whole as it arrived; its two parts are
      --  copied out once and every loop read becomes a scalar load.
      Check ("parameter", Loop_Source, Opt.Speed, 2, 0, 2);
      --  At size no register would hold the copies.
      Check ("parameter at size", Loop_Source, Opt.Size, 0, 0, 4);
      --  The copy into the split local reads the whole parameter's parts.
      Check ("local at speed", Local_Source, Opt.Speed, 2, 1, 2);
      --  Size keeps a declared variable in its frame cell.
      Check ("local at size", Local_Source, Opt.Size, 0, 0, 6);
      Check ("address taken",
             "public f: (s: []u8) -> (r: usize) = mut t: []u8 = s "
             & "p: ptr []u8 = addr t v: []u8 = p.val r = lenof v end f",
             Opt.Speed, 0, 0, 2);
      --  The argument is a snapshot of t that its address carrier keeps
      --  whole, so t is split and copied into the snapshot part by part.
      --  g reads x outside any loop, so x is read where it arrived.
      Check ("passed whole",
             "g: (x: []u8) -> (r: usize) = r = lenof x end g "
             & "public f: (s: []u8) -> (r: usize) = t: []u8 = s "
             & "r = g(t) + lenof t end f",
             Opt.Speed, 2, 1, 4);
   end Scalar_Replacement;

   procedure Forwarding_Through_Writes
     (Item : in out Landin.Testing.Context)
   is
      procedure Check_Loads (Source : String; Loads : Natural; Why : String);

      procedure Check_Loads (Source : String; Loads : Natural; Why : String)
      is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Targets.Linux_X86_64,
            Opt.Size);
         Landin.Testing.Check_Equal
           (Item, Count (Landin.Stages.Code (Work).all, IR.Load), Loads, Why);
      end Check_Loads;
   begin
      --  B is never addressed, so the call cannot write it and its stored
      --  sum reaches the last line.  A is passed inout and is reloaded.
      --  D is loaded at each of its three references, because a load is
      --  never stretched over another; bump reads its address twice.
      Check_Loads
        ("bump: (inout x: i32) -> none = x = x + 1 end bump "
         & "public f: (d: i32) -> (r: i32) = "
         & "mut a: i32 = d mut b: i32 = d + 2 bump(a) r = a + b + d end f",
         6, "only the addressed slot is reloaded after a call");
      --  A store through a pointer cannot reach a slot nobody addressed:
      --  B is not loaded at all.  D is loaded twice, P and its carrier once.
      Check_Loads
        ("public f: (p: ptr mut i32, d: i32) -> (r: i32) = "
         & "b: i32 = d + 1 p.val = 0 r = b + d end f",
         4, "a store through a pointer keeps unaddressed values");
   end Forwarding_Through_Writes;

   procedure Block_Value_Numbering (Item : in out Landin.Testing.Context) is
      procedure Check_Count
        (Source : String; Op : IR.Opcode; Expected : Natural; Why : String);

      procedure Check_Count
        (Source : String; Op : IR.Opcode; Expected : Natural; Why : String)
      is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Targets.Linux_X86_64,
            Opt.Size);
         Landin.Testing.Check_Equal
           (Item, Count (Landin.Stages.Code (Work).all, Op), Expected, Why);
      end Check_Count;
   begin
      --  The second and third products are the first one's value.
      Check_Count
        ("public f: (a: i32, b: i32) -> (r: i32) = "
         & "r = a * b + a * b - a * b end f",
         IR.Multiply, 1, "identical products are computed once");
      --  [1960]: the second indexing of the same element repeats a check
      --  the first already passed, in the same block.
      Check_Count
        ("public f: (inout v: [4]u8, i: usize) -> none = "
         & "saved: u8 = v[i] v[i] = saved + 1 end f",
         IR.Storage_Address, 1, "a passed bounds check is not repeated");
      --  Another block's check proves nothing here.
      Check_Count
        ("public f: (inout v: [4]u8, i: usize, flag: bool) -> none = "
         & "saved: u8 = v[i] if flag then v[i] = saved end if end f",
         IR.Storage_Address, 2, "value numbering stays in its block");
      --  D187: an unchecked sum proves nothing for a later checked one,
      --  so the two are numbered apart.
      Check_Count
        ("public f: (a: i32, b: i32) -> (r: i32) = "
         & "mut x: i32 = 0 unchecked begin x = a + b end unchecked "
         & "r = x + (a + b) end f",
         IR.Add, 3, "an unchecked operation proves no check");
      --  Integer identities, and none for a float.
      Check_Count
        ("public f: (a: i32) -> (r: i32) = r = (a + 0) * 1 end f",
         IR.Add, 0, "adding zero is the operand");
      Check_Count
        ("public f: (a: i32) -> (r: bool) = r = a == a end f",
         IR.Equal_To, 0, "an integer equals itself");
      Check_Count
        ("public f: (a: f64) -> (r: bool) = r = a == a end f",
         IR.Equal_To, 1, "a float NaN does not equal itself");
      Check_Count
        ("public f: (a: f64) -> (r: f64) = r = a + 0.0 end f",
         IR.Add, 1, "a float -0.0 plus 0.0 is not -0.0");
      --  D2247, D2248: equal constants are one class, and a constant
      --  left operand of a commutative integer operation goes right, so
      --  `4 * t` written twice, or once each way round, is one product.
      Check_Count
        ("public f: (a: i32) -> (r: i32) = "
         & "r = a * 4 + a * 4 - 4 * a end f",
         IR.Multiply, 1, "products by one constant are computed once");
      Check_Count
        ("public f: (a: i32) -> (r: i32) = r = (a - 4) * (4 - a) end f",
         IR.Subtract, 2, "a subtraction is not commuted");
      Check_Count
        ("public f: (a: f64) -> (r: f64) = r = 2.0 * a + a * 2.0 end f",
         IR.Multiply, 2, "a float product keeps its order");
   end Block_Value_Numbering;

   --  D2447, D2448: the identities, and what keeps each from applying.
   procedure Bitwise_Identities (Item : in out Landin.Testing.Context) is
      procedure Check_Count
        (Source : String;
         Target : Landin.Targets.Target_Facts;
         Op : IR.Opcode;
         Expected : Natural;
         Why : String);

      procedure Check_Count
        (Source : String;
         Target : Landin.Targets.Target_Facts;
         Op : IR.Opcode;
         Expected : Natural;
         Why : String)
      is
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Target);
      begin
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Target, Opt.Speed);
         Landin.Testing.Check_Equal
           (Item, Count (Landin.Stages.Code (Work).all, Op), Expected, Why);
      end Check_Count;

      --  Rotations whose turned operand is a load: one where the chain
      --  turns a single temporary.
      function Loads_Turned (Code : IR.Unit) return Natural;
      function Loads_Turned (Code : IR.Unit) return Natural is
         Total : Natural := 0;
      begin
         for I in 1 .. IR.Item_Count (Code) loop
            for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
               if IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V))
                    = IR.Rotate_Left
                 and then IR.Op_Of
                   (Code, IR.Item_Id (I),
                    IR.Nth_Operand
                      (Code, IR.Item_Id (I), IR.Value_Id (V), 1)) = IR.Load
               then
                  Total := Total + 1;
               end if;
            end loop;
         end loop;
         return Total;
      end Loads_Turned;

      Three : constant String :=
        "public f: (a: u32, b: u32, c: u32) -> (r: u32) = ";
      X86 : constant Landin.Targets.Target_Facts :=
        Landin.Targets.Linux_X86_64;
      Firmware : constant Landin.Targets.Target_Facts :=
        Landin.Targets.Cortex_M;
   begin
      Check_Count
        (Three & "r = (a & b) ^ (a & c) ^ (b & c) end f",
         X86, IR.Bitwise_And, 2, "the majority takes one AND fewer");
      Check_Count
        (Three & "r = (a & b) ^ (a & c) ^ (b & c) end f",
         Firmware, IR.Bitwise_And, 2, "on a firmware target too");
      Check_Count
        (Three & "r = (a & b) | (c & a) end f",
         X86, IR.Bitwise_And, 1, "an operand two ANDs share is distributed");
      Check_Count
        (Three & "r = (a & b) ^ (~a & c) end f",
         X86, IR.Complement, 0, "the choice needs no complement");
      Check_Count
        (Three & "r = (a & b) ^ (~a & c) end f",
         X86, IR.Bitwise_And, 1, "the choice takes one AND");
      Check_Count
        (Three & "r = (a & b) ^ (~c & a) end f",
         X86, IR.Complement, 1, "a complement of another value stays");
      Check_Count
        (Three & "t: u32 = a & b r = (t ^ (a & c)) +% t end f",
         X86, IR.Bitwise_And, 2, "an AND read twice stays");
      Check_Count
        (Three & "r = (a & b) + (a & c) end f",
         X86, IR.Bitwise_And, 2, "a sum does not distribute");
      Check_Count
        ("public f: (x: u64, y: u64) -> (r: u64) = "
         & "r = ((x << 9) | (x >> 55)) ^ ((y << 9) | (y >> 55)) end f",
         X86, IR.Rotate_Left, 1, "two rotations by one amount are one");
      declare
         Work : Landin.Stages.Compilation := Landin.Stages.Create (X86);
      begin
         Lower
           (Item, Work,
            "public f: (x: u32) -> (r: u32) = "
            & "r = ((x >> 6) | (x << 26)) ^ ((x >> 11) | (x << 21)) "
            & "^ ((x >> 25) | (x << 7)) end f");
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, X86, Opt.Speed);
         Landin.Testing.Check_Equal
           (Item, Count (Landin.Stages.Code (Work).all, IR.Rotate_Left), 3,
            "three rotations stay three");
         Landin.Testing.Check_Equal
           (Item, Loads_Turned (Landin.Stages.Code (Work).all), 1,
            "and turn one chain from a single load");
      end;
   end Bitwise_Identities;

   procedure Static_Dispatch (Item : in out Landin.Testing.Context) is
   begin
      for Mode in Opt.Specialization_Mode loop
         declare
            Work : Landin.Stages.Compilation :=
              Landin.Stages.Create (Landin.Targets.Linux_X86_64);
            Report : Reports.Report;
         begin
            Lower (Item, Work, Generic_Source);
            declare
               Before : constant String := Text (Work);
            begin
               IR.Specialization.Run
                 (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
                  (Opt.None, Mode), Report);
               Landin.Testing.Check_Equal
                 (Item, Reports.Specialization_Count (Report), 1,
                  "one semantic instance gets one decision");
               Landin.Testing.Check
                 (Item, Reports.Nth_Specialization
                    (Report, 1).Retains_Fallback = (Mode = Opt.Off),
                  "fallback reflects the remaining indirect dispatch");
               if Mode = Opt.Off then
                  Landin.Testing.Check_Equal
                    (Item, Text (Work), Before,
                     "off preserves every evidence dispatch instruction");
               else
                  Landin.Testing.Check
                    (Item, Count (Landin.Stages.Code (Work).all,
                                  IR.Indirect_Call) = 0
                     and then Reports.Nth_Specialization
                       (Report, 1).Direct_Calls_Made = 1,
                     "a saved-and-reloaded static callee becomes direct");
               end if;
               --  D6957: once its one dispatch is direct nothing reads the
               --  instance's table, so it and main's argument leave.
               Landin.Testing.Check
                 (Item, Reports.Nth_Specialization
                    (Report, 1).Retains_Evidence_ABI = (Mode = Opt.Off)
                  and then IR.Evidence_Binding_Count
                    (Landin.Stages.Code (Work).all,
                     Reports.Nth_Specialization (Report, 1).Item)
                    = (if Mode = Opt.Off then 1 else 0)
                  and then IR.Parameter_Count
                    (Landin.Stages.Code (Work).all,
                     Reports.Nth_Specialization (Report, 1).Item)
                    = (if Mode = Opt.Off then 3 else 2)
                  and then Count (Landin.Stages.Code (Work).all,
                                  IR.Evidence_Address)
                    = (if Mode = Opt.Off then 1 else 0),
                  "a table nothing reads leaves the instance and its call");
            end;
            IR.Verifier.Verify
              (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work));
         end;
      end loop;
   end Static_Dispatch;

   procedure Dropped_Table_Return_Source
     (Item : in out Landin.Testing.Context)
   is
      --  D6957: the instance returns a struct through a hidden result
      --  address and its result is held by its last parameter, so the
      --  dropped table sits between the hidden address and the source.
      Source : constant String :=
        "ordered: type = concept (t: type) "
        & "less: (a: t, b: t) -> (r: bool) end ordered "
        & "less: (a: i32, b: i32) -> (r: bool) = a < b end less "
        & "i32 is ordered (less: less) "
        & "view: type = struct data: []u8 end view "
        & "pick: (t: type is ordered, x: t, y: t, s: []u8) "
        & "-> (r: view from s) = "
        & "if t.less(x, y) then r = (data: s) "
        & "else r = (data: s[0..<0]) end if end pick "
        & "public main: () -> (r: i32) = "
        & "v := pick(1, 2, ""ab"") r = i32(lenof v.data) end main";
   begin
      for Mode in Opt.Specialization_Mode loop
         declare
            Work : Landin.Stages.Compilation :=
              Landin.Stages.Create (Landin.Targets.Linux_X86_64);
            Report : Reports.Report;
            Kept : constant Positive := (if Mode = Opt.Off then 5 else 4);
         begin
            Lower (Item, Work, Source);
            IR.Specialization.Run
              (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
               (Opt.None, Mode), Report);
            Landin.Testing.Check_Equal
              (Item, Reports.Specialization_Count (Report), 1,
               "one instance gets one decision");
            declare
               Code : IR.Unit renames Landin.Stages.Code (Work).all;
               Instance : constant IR.Item_Id :=
                 Reports.Nth_Specialization (Report, 1).Item;
               Signature : constant IR.Signature_Id :=
                 IR.Signature_Of (Code, Instance);
            begin
               Landin.Testing.Check_Equal
                 (Item, IR.Parameter_Count (Code, Instance), Kept,
                  "the table leaves only when specialized");
               Landin.Testing.Check_Equal
                 (Item, IR.Signature_Parameter_Count (Code, Signature),
                  Kept - 1, "the signature loses the same parameter");
               Landin.Testing.Check_Equal
                 (Item, IR.Signature_Return_Source_Count
                    (Code, Signature, 1), 1,
                  "the result keeps its one source");
               Landin.Testing.Check_Equal
                 (Item, IR.Nth_Signature_Return_Source
                    (Code, Signature, 1, 1), Kept - 1,
                  "the source follows s past the dropped table");
               Landin.Testing.Check_Equal
                 (Item, Count (Code, IR.Evidence_Address),
                  (if Mode = Opt.Off then 1 else 0),
                  "main passes no table once it is dropped");
            end;
            --  A call whose surviving operands shifted to the wrong place
            --  would pass an i32 where the slice is declared.
            IR.Verifier.Verify
              (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work));
         end;
      end loop;
   end Dropped_Table_Return_Source;

   procedure Exposed_Evidence (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Report : Reports.Report;
   begin
      Lower (Item, Work, Generic_Source);
      for I in 1 .. IR.Item_Count (Landin.Stages.Code (Work).all) loop
         if IR.Instance_Position_Of
           (Landin.Stages.Code (Work).all, IR.Item_Id (I)) /= 0
         then
            IR.Mark_Address_Exposed
              (Landin.Stages.Code (Work).all, IR.Item_Id (I));
         end if;
      end loop;
      IR.Specialization.Run
        (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
         (Opt.Speed, Opt.All_Eligible), Report);
      Landin.Testing.Check
        (Item, Count (Landin.Stages.Code (Work).all, IR.Indirect_Call) = 1
         and then Reports.Nth_Specialization (Report, 1).Action
           = Reports.Declined
         and then Reports.Nth_Specialization (Report, 1).Reason
           = Reports.Address_Exposed
         and then Reports.Nth_Specialization (Report, 1).Retains_Evidence_ABI,
         "all never assumes the expected table for an exposed entry");
   end Exposed_Evidence;

   procedure Raw_Any (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Report : Reports.Report;
   begin
      Lower (Item, Work,
        "display: type = concept (t: type) "
        & "code: (self: ptr t) -> (value: i32) end display "
        & "code: (self: ptr u32) -> (value: i32) = 42 end code "
        & "u32 is display (code: code) "
        & "erase_raw: () -> (result: any display) = "
        & "raw: ptr u32 = ptr(0x4002_0000) result = any(raw) end erase_raw "
        & "public main: () -> (code: i32) = _ = erase_raw() code = 42 "
        & "end main");
      IR.Specialization.Run
        (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
         Opt.Default_Options, Report);
      IR.Simplification.Run
        (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work), Opt.Size);
      declare
         Assembly : constant String := Landin.Backend.X86_64.Text
           (Landin.Stages.Code (Work).all, Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all, Landin.Stages.Target (Work),
            Opt.Default_Options);
      begin
         Landin.Testing.Check (Item, Assembly'Length > 0,
                              "raw pointer evidence retains carrier shape");
      end;
      declare
         Dynamic : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         Decisions : Reports.Report;
      begin
         Lower (Item, Dynamic,
           "display: type = concept (t: type) "
           & "code: (self: ptr t) -> (value: i32) end display "
           & "code: (self: ptr i32) -> (value: i32) = self.val end code "
           & "i32 is display (code: code) "
           & "public main: () -> (result: i32) = value: i32 = 42 "
           & "erased: any display = any(addr value) "
           & "result = erased.code() end main");
         IR.Specialization.Run
           (Landin.Stages.Code (Dynamic).all, Landin.Stages.Target (Dynamic),
            (Opt.Speed, Opt.All_Eligible), Decisions);
         IR.Simplification.Run
           (Landin.Stages.Code (Dynamic).all, Landin.Stages.Target (Dynamic),
            Opt.Speed);
         Landin.Testing.Check
           (Item, Count
              (Landin.Stages.Code (Dynamic).all, IR.Evidence_Self) = 1
            and then Count
              (Landin.Stages.Code (Dynamic).all, IR.Indirect_Call) = 1,
            "all retains verified erased projection and self adjacency");
      end;
   exception
      when Problem : others =>
         Landin.Testing.Fail
           (Item, Ada.Exceptions.Exception_Information (Problem)
            & Text (Work));
   end Raw_Any;

   procedure Evidence_Unit
     (Code : in out IR.Unit; Work : in out Landin.Stages.Compilation;
      Incoming : Incoming_Kind; Instances : Positive; Recursive : Boolean;
      Split_Template : Boolean := False;
      Assembly_Output : Assembly_Case := No_Assembly;
      Chain : Boolean := False;
      Aggregate_Represented : Boolean := False)
   is
      Site : constant Landin.Provenance.Origin :=
        IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
      Generic_Items : array (1 .. Instances) of IR.Item_Id;
      Parameters, Locals, Outputs :
        array (Generic_Items'Range) of IR.Slot_Id;
      Root, Provider, Alternate : IR.Item_Id;
      Hidden : IR.Slot_Id := IR.No_Slot;
      Signature, Empty : IR.Signature_Id;
      Expected, Other : IR.Evidence_Id;
      Represented : IR.Field_Shape :=
        (Element => Landin.Types.I32, others => <>);
      Block : IR.Block_Id;
      Table, Projection, Called : IR.Value_Id;
   begin
      IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
      Signature := IR.Add_Signature_With_Results
        (Code, [1 => (Kind => Landin.Types.Usize, others => <>)],
         IR.No_Signature_Parts);
      Empty := IR.Add_Signature_With_Results
        (Code, IR.No_Signature_Parts, IR.No_Signature_Parts);
      Provider := IR.Add_Item
        (Code, IR.Routine, IR.No_Declaration, Landin.Types.No_Value, Site);
      IR.Set_Signature (Code, Provider, Empty);
      Block := IR.Add_Block
        (Code, Provider, Landin.Resolution.Program_Scope, Site);
      IR.Enter (Code, Provider, Block);
      IR.Emit_Leave (Code, Provider, IR.No_Value, Site);
      IR.Leave_Block (Code, Provider);
      if Aggregate_Represented then
         declare
            Nominal : constant IR.Nominal_Type_Id :=
              IR.Add_Nominal_Type (Code, 1);
         begin
            IR.Set_Nominal_Shape
              (Code, Nominal,
               [(Element => Landin.Types.U8, others => <>),
                (Element => Landin.Types.U64, others => <>)]);
            Represented :=
              (Kind => IR.Aggregate_Field_Shape, Nominal => Nominal,
               others => <>);
         end;
      end if;
      if Assembly_Output /= No_Assembly then
         Alternate := IR.Add_Item
           (Code, IR.Routine, IR.No_Declaration,
            Landin.Types.No_Value, Site);
         IR.Set_Signature (Code, Alternate, Empty);
         Block := IR.Add_Block
           (Code, Alternate, Landin.Resolution.Program_Scope, Site);
         IR.Enter (Code, Alternate, Block);
         IR.Emit_Leave (Code, Alternate, IR.No_Value, Site);
         IR.Leave_Block (Code, Alternate);
      end if;
      Expected := IR.Add_Evidence
        (Code, Represented);
      IR.Add_Evidence_Entry (Code, Expected, Provider, Empty);
      Other := IR.Add_Evidence
        (Code, Represented);
      IR.Add_Evidence_Entry
        (Code, Other, (if Assembly_Output /= No_Assembly
                      then Alternate else Provider),
         Empty);
      for I in Generic_Items'Range loop
         Generic_Items (I) := IR.Add_Routine_Instance_Item
           (Code, I, (if Split_Template and then I = Instances then 2 else 1),
            Landin.Types.No_Value, Site);
         IR.Set_Signature (Code, Generic_Items (I), Signature);
         Parameters (I) := IR.Add_Parameter
           (Code, Generic_Items (I), Landin.Types.Usize,
            IR.No_Declaration, Site);
         IR.Bind_Evidence_Parameter (Code, Generic_Items (I), 1, Expected);
         if Assembly_Output /= No_Assembly then
            Locals (I) := IR.Add_Slot
              (Code, Generic_Items (I), Landin.Types.Usize,
               IR.No_Declaration, Site);
            Outputs (I) := Locals (I);
            if Assembly_Output = Unrelated_Output then
               Outputs (I) := IR.Add_Slot
                 (Code, Generic_Items (I), Landin.Types.Usize,
                  IR.No_Declaration, Site);
            end if;
         end if;
      end loop;
      Root := IR.Add_Item
        (Code, IR.Routine, IR.No_Declaration, Landin.Types.No_Value, Site);
      IR.Set_Signature
        (Code, Root, (if Incoming = Unknown_Table then Signature else Empty));
      if Incoming = Unknown_Table then
         Hidden := IR.Add_Parameter
           (Code, Root, Landin.Types.Usize, IR.No_Declaration, Site);
      end if;
      for I in Generic_Items'Range loop
         Block := IR.Add_Block
           (Code, Generic_Items (I), Landin.Resolution.Program_Scope, Site);
         IR.Enter (Code, Generic_Items (I), Block);
         Table := IR.Emit_Load (Code, Generic_Items (I), Parameters (I), Site);
         if Assembly_Output /= No_Assembly then
            declare
               Local : constant IR.Slot_Id := Locals (I);
               Output : constant IR.Slot_Id := Outputs (I);
               Other_Table : IR.Value_Id;
               Ignore : IR.Value_Id;
            begin
               IR.Emit_Store (Code, Generic_Items (I), Local, Table, Site);
               Other_Table := IR.Emit_Evidence_Address
                 (Code, Generic_Items (I), Other, Site);
               Ignore := IR.Emit_Assembly
                 (Code, Generic_Items (I),
                  Landin.Source.Names.Intern
                    (Landin.Stages.Identities (Work).all, "nop"),
                  [1 => IR.Operand_At
                    (IR.Both,
                     Landin.Source.Names.Intern
                       (Landin.Stages.Identities (Work).all, "value"),
                     "rax",
                     Landin.Types.Usize, Output)],
                  [1 => Other_Table], Site);
               if Assembly_Output = Restored then
                  IR.Emit_Store
                    (Code, Generic_Items (I), Local, Table, Site);
               end if;
               Table := IR.Emit_Load
                 (Code, Generic_Items (I), Local, Site);
            end;
         end if;
         Projection := IR.Emit_Evidence_Function
           (Code, Generic_Items (I), Table, Expected, 1, Site);
         IR.Set_Loop_Depth (Code, Generic_Items (I), 1);
         Called := IR.Emit_Indirect_Call
           (Code, Generic_Items (I), Empty, Landin.Types.No_Value, Site);
         IR.Add_Argument (Code, Generic_Items (I), Called, Projection);
         IR.Set_Loop_Depth (Code, Generic_Items (I), 0);
         if Recursive then
            Called := IR.Emit_Call
              (Code, Generic_Items (I), Generic_Items (I),
               Landin.Types.No_Value, Site);
            IR.Add_Argument (Code, Generic_Items (I), Called, Table);
         end if;
         if Chain and then I > 1 then
            Called := IR.Emit_Call
              (Code, Generic_Items (I), Generic_Items (I - 1),
               Landin.Types.No_Value, Site);
            IR.Add_Argument (Code, Generic_Items (I), Called, Table);
         end if;
         IR.Emit_Leave (Code, Generic_Items (I), IR.No_Value, Site);
         IR.Leave_Block (Code, Generic_Items (I));
      end loop;
      Block := IR.Add_Block
        (Code, Root, Landin.Resolution.Program_Scope, Site);
      IR.Enter (Code, Root, Block);
      if Incoming = Unknown_Table then
         Table := IR.Emit_Load (Code, Root, Hidden, Site);
      else
         Table := IR.Emit_Evidence_Address
           (Code, Root, (if Incoming = Wrong_Table then Other else Expected),
            Site);
      end if;
      for Generic_Item of Generic_Items loop
         if not Chain or else Generic_Item = Generic_Items (Instances) then
            Called := IR.Emit_Call
              (Code, Root, Generic_Item, Landin.Types.No_Value, Site);
            IR.Add_Argument (Code, Root, Called, Table);
         end if;
      end loop;
      IR.Emit_Leave (Code, Root, IR.No_Value, Site);
      IR.Leave_Block (Code, Root);
      IR.Verifier.Verify (Code, Landin.Stages.Target (Work));
   end Evidence_Unit;

   procedure Assembly_Output_Aliases
     (Item : in out Landin.Testing.Context)
   is
      use type IR.Value_Id;
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work, "f: () -> none = end f");
      for Scenario in Overwritten .. Unrelated_Output loop
         declare
            Code : IR.Unit;
            Report : Reports.Report;
            Found : Boolean := False;
            Assembly_Slot : IR.Slot_Id := IR.No_Slot;
            Reloads_Output : Boolean := False;
            Input_Is_Other : Boolean := False;
            Other_Address : IR.Value_Id := IR.No_Value;
            Expected, Other : IR.Evidence_Id := IR.No_Evidence;
         begin
            Evidence_Unit
              (Code, Work, Literal_Table, 1, False,
               Assembly_Output => Scenario);
            Landin.Testing.Check_Equal
              (Item, Count (Code, IR.Indirect_Call), 1,
               "verified fixture starts with indirect dispatch");
            --  Check that the two table addresses really name different
            --  providers and that the overwritten case reloads the output.
            for V in 1 .. IR.Value_Count (Code, IR.Item_Id'(3)) loop
               declare
                  Id : constant IR.Value_Id := IR.Value_Id (V);
                  Op : constant IR.Opcode :=
                    IR.Op_Of (Code, IR.Item_Id'(3), Id);
               begin
                  if Op = IR.Evidence_Address then
                     Other := IR.Evidence_Of (Code, IR.Item_Id'(3), Id);
                     Other_Address := Id;
                  elsif Op = IR.Evidence_Function then
                     Expected := IR.Evidence_Of (Code, IR.Item_Id'(3), Id);
                  elsif Op = IR.Assembly then
                     Assembly_Slot := IR.Nth_Assembly_Operand
                       (Code, IR.Item_Id'(3), Id, 1).Output;
                     Input_Is_Other := IR.Nth_Operand
                       (Code, IR.Item_Id'(3), Id, 1) = Other_Address;
                  elsif Op = IR.Load and then
                    Assembly_Slot /= IR.No_Slot and then
                    IR.Slot_Of (Code, IR.Item_Id'(3), Id) = Assembly_Slot
                  then
                     Reloads_Output := True;
                  end if;
               end;
            end loop;
            Landin.Testing.Check
              (Item, Expected /= IR.No_Evidence
               and then Other /= IR.No_Evidence
               and then IR.Evidence_Entry_Target (Code, Expected, 1)
                 = IR.Item_Id'(1)
               and then IR.Evidence_Entry_Target (Code, Other, 1)
                 = IR.Item_Id'(2)
               and then Input_Is_Other
               and then (Scenario /= Overwritten or else Reloads_Output),
               "fixture has distinct table providers and output provenance");
            IR.Specialization.Run
              (Code, Landin.Stages.Target (Work),
               (Opt.Speed, Opt.All_Eligible), Report);
            if Scenario = Overwritten then
               Landin.Testing.Check
                 (Item, Reports.Nth_Specialization (Report, 1).Action
                   = Reports.Declined
                  and then Count (Code, IR.Indirect_Call) = 1,
                  "assembly output keeps dynamic dispatch");
            else
               Landin.Testing.Check
                 (Item, Reports.Nth_Specialization (Report, 1).Action
                   = Reports.Specialized
                  and then Count (Code, IR.Indirect_Call) = 0,
                  "safe store remains eligible for specialization");
               for V in 1 .. IR.Value_Count (Code, IR.Item_Id'(3)) loop
                  if IR.Op_Of (Code, IR.Item_Id'(3), IR.Value_Id (V))
                    = IR.Call
                  then
                     Found := True;
                     Landin.Testing.Check
                       (Item, IR.Callee_Of
                          (Code, IR.Item_Id'(3), IR.Value_Id (V))
                            = IR.Item_Id'(1),
                        "safe dispatch targets expected provider");
                  end if;
               end loop;
               Landin.Testing.Check
                 (Item, Found, "safe fixture contains direct call");
            end if;
         end;
      end loop;
   end Assembly_Output_Aliases;

   procedure Sparse_Instance_Items (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Code, Fresh : IR.Unit;
   begin
      Lower (Item, Work, "f: () -> none = end f");
      declare
         Site : constant Landin.Provenance.Origin :=
           IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
         Ordinary, First, Far, Middle, Later, Reused : IR.Item_Id;
      begin
         IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
         IR.Prepare (Fresh, Landin.Stages.Meanings (Work).all);
         Ordinary := IR.Add_Item
           (Code, IR.Routine, IR.No_Declaration, Landin.Types.No_Value,
            Site);
         First := IR.Add_Routine_Instance_Item
           (Code, 1, 1, Landin.Types.No_Value, Site);
         Far := IR.Add_Routine_Instance_Item
           (Code, 1_000_000, 1, Landin.Types.No_Value, Site);
         Middle := IR.Add_Routine_Instance_Item
           (Code, 17, 1, Landin.Types.No_Value, Site);
         Later := IR.Add_Item
           (Code, IR.Routine, IR.No_Declaration, Landin.Types.No_Value,
            Site);
         Landin.Testing.Check
           (Item,
            Ordinary = 1 and then First = 2 and then Far = 3
              and then Middle = 4 and then Later = 5
              and then IR.Item_For_Instance (Code, 1) = First
              and then IR.Item_For_Instance (Code, 1_000_000) = Far
              and then IR.Item_For_Instance (Code, 17) = Middle
              and then IR.Item_For_Instance (Code, 2) = IR.No_Item
              and then IR.Item_For_Instance (Code, 999_999) = IR.No_Item
              and then IR.Item_For_Instance (Code, 17) = Middle
              and then IR.Instance_Position_Of (Code, Far) = 1_000_000
              and then IR.Generic_Template_Of (Code, Far) = 1,
            "sparse checker positions retain their item identities");

         Landin.Testing.Check
           (Item, IR.Item_For_Instance (Fresh, 1) = IR.No_Item,
            "a fresh unit has no instance mappings");
         Reused := IR.Add_Routine_Instance_Item
           (Fresh, 17, 1, Landin.Types.No_Value, Site);
         Landin.Testing.Check
           (Item, Reused = 1
             and then IR.Item_For_Instance (Fresh, 17) = Reused
             and then IR.Item_For_Instance (Fresh, 1_000_000) = IR.No_Item
             and then IR.Item_For_Instance (Code, 17) = Middle,
            "instance mappings are owned by each unit");
      end;
   end Sparse_Instance_Items;

   procedure Incoming_Evidence (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work, "f: () -> none = end f");
      for Incoming in Incoming_Kind loop
         for Recursive in Boolean loop
            declare
               Code : IR.Unit;
               Report : Reports.Report;
            begin
               Evidence_Unit (Code, Work, Incoming, 1, Recursive);
               IR.Specialization.Run
                 (Code, Landin.Stages.Target (Work),
                  (Opt.Speed, Opt.All_Eligible), Report);
               declare
                  Decision : constant Reports.Specialization_Decision :=
                    Reports.Nth_Specialization (Report, 1);
               begin
                  Landin.Testing.Check
                    (Item, (if Incoming = Literal_Table
                            then Decision.Action = Reports.Specialized
                              and then Count (Code, IR.Indirect_Call) = 0
                            else Decision.Action = Reports.Declined
                              and then Decision.Reason
                                = Reports.Unknown_Evidence
                              and then Count (Code, IR.Indirect_Call) = 1),
                     "incoming proof, including a recursive forwarding edge: "
                     & Incoming'Image & Recursive'Image);
               end;
            end;
         end loop;
      end loop;
      declare
         Code : IR.Unit;
         Report : Reports.Report;
         Callable : IR.Evidence_Id;
      begin
         Evidence_Unit (Code, Work, Literal_Table, 1, True);
         Callable := IR.Add_Evidence
           (Code, (Element => Landin.Types.I32, others => <>));
         IR.Add_Evidence_Entry
           (Code, Callable, 2, IR.Signature_Of (Code, IR.Item_Id'(2)));
         IR.Specialization.Run
           (Code, Landin.Stages.Target (Work),
            (Opt.Speed, Opt.All_Eligible), Report);
         Landin.Testing.Check
           (Item, Reports.Nth_Specialization (Report, 1).Reason
              = Reports.Address_Exposed
            and then Count (Code, IR.Indirect_Call) = 1,
            "table-callable recursion keeps an unknown-evidence fallback");
      end;
   end Incoming_Evidence;

   procedure Forwarded_Evidence_Chain
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Chain_Length : constant Positive := 20;
   begin
      Lower (Item, Work, "f: () -> none = end f");
      for Incoming in Incoming_Kind loop
         declare
            Code : IR.Unit;
            Report : Reports.Report;
            Expected : constant Boolean := Incoming = Literal_Table;
         begin
            Evidence_Unit
              (Code, Work, Incoming, Chain_Length, False, Chain => True);
            IR.Specialization.Run
              (Code, Landin.Stages.Target (Work),
               (Opt.Speed, Opt.All_Eligible), Report);
            Landin.Testing.Check_Equal
              (Item, Reports.Specialization_Count (Report), Chain_Length,
               "every forwarded instance has a decision");
            for I in 1 .. Chain_Length loop
               declare
                  Decision : constant Reports.Specialization_Decision :=
                    Reports.Nth_Specialization (Report, I);
               begin
                  Landin.Testing.Check
                    (Item, Decision.Action =
                       (if Expected then Reports.Specialized
                        else Reports.Declined)
                     and then Decision.Reason =
                       (if Expected then Reports.Forced
                        else Reports.Unknown_Evidence),
                     "forwarded evidence follows the late root: "
                     & Incoming'Image & Positive'Image (I));
                  --  D6957: each instance read its table only to dispatch
                  --  and to pass it on, so the whole chain drops it.
                  Landin.Testing.Check
                    (Item, Decision.Retains_Evidence_ABI = not Expected,
                     "a forwarded table leaves the chain when proven: "
                     & Incoming'Image & Positive'Image (I));
               end;
            end loop;
            Landin.Testing.Check_Equal
              (Item, Count (Code, IR.Indirect_Call),
               (if Expected then 0 else Chain_Length),
               "forwarded dispatch follows the late root");
         end;
      end loop;
      --  The dependency graph must use the same post-assembly aliases as
      --  direct dispatch, including a restoring store and unrelated outputs.
      for Scenario in Overwritten .. Unrelated_Output loop
         declare
            Code : IR.Unit;
            Report : Reports.Report;
         begin
            Evidence_Unit
              (Code, Work, Literal_Table, Chain_Length, False,
               Assembly_Output => Scenario, Chain => True);
            IR.Specialization.Run
              (Code, Landin.Stages.Target (Work),
               (Opt.Speed, Opt.All_Eligible), Report);
            Landin.Testing.Check_Equal
              (Item, Count (Code, IR.Indirect_Call),
               (if Scenario = Overwritten then Chain_Length else 0),
               "forwarded dispatch respects assembly writes and restores");
            for I in 1 .. Chain_Length loop
               Landin.Testing.Check
                 (Item, Reports.Nth_Specialization (Report, I).Action =
                    (if Scenario = Overwritten then Reports.Declined
                     else Reports.Specialized),
                  "forwarded assembly evidence retains its decision");
               if Scenario = Overwritten then
                  Landin.Testing.Check
                    (Item, Reports.Nth_Specialization (Report, I)
                       .Retains_Evidence_ABI,
                     "a table assembly may overwrite stays a parameter");
               end if;
            end loop;
         end;
      end loop;
   end Forwarded_Evidence_Chain;

   procedure Instance_Costs (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work, "f: () -> none = end f");
      for Objective in Opt.Objective loop
         for Mode in Opt.Specialization_Mode loop
            declare
               Code : IR.Unit;
               Report : Reports.Report;
               Selected : constant Boolean := Mode = Opt.All_Eligible
                 or else (Mode = Opt.Auto and then Objective = Opt.Speed);
            begin
               Evidence_Unit (Code, Work, Literal_Table, 2, False);
               IR.Specialization.Run
                 (Code, Landin.Stages.Target (Work),
                  (Objective, Mode), Report);
               Landin.Testing.Check_Equal
                 (Item, Count (Code, IR.Indirect_Call),
                  (if Selected then 0 else 2),
                  "two instances use independent objective and mode");
               for I in 1 .. 2 loop
                  declare
                     Decision : constant Reports.Specialization_Decision :=
                       Reports.Nth_Specialization (Report, I);
                  begin
                     Landin.Testing.Check
                       (Item, Decision.Benefit = 17
                        --  D211: at speed a rewrite inside an existing
                        --  instance grows nothing; elsewhere it may split
                        --  a shared body, so the body is charged.
                        and then Decision.Estimated_Growth =
                          (if Objective = Opt.Speed then 0 else 12)
                        and then Decision.Reason =
                          (if Mode = Opt.Off then Reports.Disabled
                           elsif Mode = Opt.All_Eligible then Reports.Forced
                           elsif Selected then Reports.Profitable
                           else Reports.Cost_Threshold),
                        "measured IR cost uses the documented threshold");
                     Landin.Testing.Check
                       (Item, Decision.Retains_Evidence_ABI = not Selected,
                        "only a specialized instance drops its table");
                  end;
               end loop;
            end;
         end loop;
      end loop;
      declare
         Code : IR.Unit;
         Report : Reports.Report;
      begin
         Evidence_Unit
           (Code, Work, Literal_Table, 2, False,
            Aggregate_Represented => True);
         IR.Specialization.Run
           (Code, Landin.Stages.Target (Work),
            (Opt.Speed, Opt.Off), Report);
         for I in 1 .. 2 loop
            Landin.Testing.Check
              (Item, Reports.Nth_Specialization (Report, I)
                 .Represented_Bytes = 16,
               "repeated aggregate evidence keeps its represented cost");
         end loop;
      end;
   end Instance_Costs;

   procedure Template_Counts_Are_Independent
     (Item : in out Landin.Testing.Context);

   procedure Template_Counts_Are_Independent
     (Item : in out Landin.Testing.Context)
   is
   begin
      for Wide in Boolean loop
         declare
            Facts : constant Landin.Targets.Target_Facts :=
              (if Wide then Landin.Targets.Linux_X86_64
               else Landin.Targets.Synthetic_32);
            Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
         begin
            Lower (Item, Work,
                   "f: () -> none = end f g: () -> none = end g");
            for Objective in Opt.Objective range Opt.Size .. Opt.Speed loop
               for Expose in Boolean loop
                  declare
                     Code : IR.Unit;
                     Report : Reports.Report;
                  begin
                     Evidence_Unit
                       (Code, Work, Literal_Table, 3, False,
                        Split_Template => True);
                     if Expose then
                        --  Item 1 is the provider; item 3 is the second
                        --  instance of f.  A retained table exposes its
                        --  address.
                        declare
                           Table : constant IR.Evidence_Id :=
                             IR.Add_Evidence
                               (Code,
                                (Element => Landin.Types.I32, others => <>));
                        begin
                           IR.Add_Evidence_Entry
                             (Code, Table, 3,
                              IR.Signature_Of (Code, IR.Item_Id'(3)));
                        end;
                     end if;
                     IR.Specialization.Run
                       (Code, Facts, (Objective, Opt.Auto), Report);
                     Landin.Testing.Check_Equal
                       (Item, Reports.Specialization_Count (Report), 3,
                        "two templates retain three normalized decisions");
                     for I in 1 .. 3 loop
                        declare
                           Decision : constant
                             Reports.Specialization_Decision :=
                               Reports.Nth_Specialization (Report, I);
                           Single : constant Boolean :=
                             I = 3 or else (Expose and then I = 1);
                        begin
                           Landin.Testing.Check
                             (Item, Decision.Reason =
                                (if Single then Reports.Single_Instance
                                 elsif Expose then Reports.Address_Exposed
                                 elsif Objective = Opt.Speed
                                 then Reports.Profitable
                                 else Reports.Cost_Threshold),
                              "counts exclude other templates and exposed "
                              & "roots");
                           Landin.Testing.Check
                             (Item, Decision.Action =
                                (if Single or else (Objective = Opt.Speed
                                                     and then not Expose)
                                 then Reports.Specialized
                                 else Reports.Declined),
                              "counting does not override evidence or cost");
                        end;
                     end loop;
                     Landin.Testing.Check_Equal
                       (Item, Count (Code, IR.Indirect_Call),
                        (if Expose then 1
                         elsif Objective = Opt.Speed then 0 else 2),
                        "unselected instances retain their dispatch fallback");
                  end;
               end loop;
            end loop;
         end;
      end loop;
   end Template_Counts_Are_Independent;

   procedure Exposure_Traversal_Keeps_References
     (Item : in out Landin.Testing.Context);

   procedure Exposure_Traversal_Keeps_References
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "callback: type = () -> none "
        & "link(symbol: ""exported"") exported: () -> none = end exported "
        & "plain: () -> none = end plain "
        & "static_target: () -> none = end static_target "
        & "aggregate_target: () -> none = end aggregate_target "
        & "addressed: () -> none = end addressed "
        & "current: callback = static_target "
        & "holder: type = struct cb: callback end holder "
        & "image: holder = (cb: aggregate_target) "
        & "public run: () -> none = "
        & "a := addressed b := addressed a() b() end run";
   begin
      for Wide in Boolean loop
         declare
            Facts : constant Landin.Targets.Target_Facts :=
              (if Wide then Landin.Targets.Linux_X86_64
               else Landin.Targets.Synthetic_32);
            Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
            Evidence_Work : Landin.Stages.Compilation :=
              Landin.Stages.Create (Facts);
         begin
            Lower (Item, Work, Source
                   & (if Wide then " extern(c) imported: () -> none"
                      else ""));
            declare
               Code : IR.Unit renames Landin.Stages.Code (Work).all;
               Visits : array (1 .. IR.Item_Count (Code)) of Natural :=
                 [others => 0];
               Total : Natural := 0;
               procedure Note (Target : IR.Item_Id);

               procedure Note (Target : IR.Item_Id) is
               begin
                  Visits (Positive (Target)) := Visits (Positive (Target)) + 1;
                  Total := Total + 1;
               end Note;
            begin
               IR.Visit_Address_Exposures (Code, Note'Access);
               Landin.Testing.Check_Equal
                 (Item, Total, (if Wide then 7 else 6),
                  "one callback per retained reference or explicit marker");
               for Index in Visits'Range loop
                  declare
                     Target : constant IR.Item_Id := IR.Item_Id (Index);
                  begin
                     if IR.Kind_Of (Code, Target) = IR.Routine then
                        declare
                           Name : constant String :=
                             Landin.Source.Names.Spelling
                               (Landin.Stages.Identities (Work).all,
                                Landin.Resolution.Name_Of
                                  (Landin.Stages.Meanings (Work).all,
                                   IR.Declares (Code, Target)));
                           Expected : constant Natural :=
                             --  D415: `run` is public and no export.
                             (if Name in "plain" | "run" then 0
                              elsif Name in "addressed" | "static_target"
                              then 2 else 1);
                        begin
                           Landin.Testing.Check_Equal
                             (Item, Visits (Index), Expected,
                              "retained exposure source: " & Name);
                           Landin.Testing.Check
                             (Item, IR.Has_Address_Exposure (Code, Target)
                                = (Expected > 0),
                              "single queries share the traversal policy");
                        end;
                     end if;
                  end;
               end loop;
            end;
            Lower (Item, Evidence_Work, "f: () -> none = end f");
            declare
               Code : IR.Unit;
               Visits : array (1 .. 3) of Natural := [others => 0];
               procedure Note (Target : IR.Item_Id);

               procedure Note (Target : IR.Item_Id) is
               begin
                  Visits (Positive (Target)) := Visits (Positive (Target)) + 1;
               end Note;
            begin
               Evidence_Unit (Code, Evidence_Work, Literal_Table, 1, False);
               IR.Visit_Address_Exposures (Code, Note'Access);
               Landin.Testing.Check
                 (Item, Visits = [2, 0, 0],
                  "two retained evidence entries expose the provider only");
               IR.Mark_Address_Exposed (Code, 2);
               Visits := [others => 0];
               IR.Visit_Address_Exposures (Code, Note'Access);
               Landin.Testing.Check
                 (Item, Visits = [2, 1, 0],
                  "a fresh traversal sees a later explicit exposure marker");
            end;
         end;
      end loop;
   end Exposure_Traversal_Keeps_References;

   procedure Large_Graph (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Code : IR.Unit;
      Routine : IR.Item_Id;
      Blocks : array (1 .. 2048) of IR.Block_Id;
      Condition : IR.Value_Id;
   begin
      Lower (Item, Work, "f: () -> none = end f");
      IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
      declare
         Site : constant Landin.Provenance.Origin :=
           IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
      begin
         Routine := IR.Add_Item
           (Code, IR.Routine, 1, Landin.Types.No_Value, Site);
         for B in Blocks'Range loop
            Blocks (B) := IR.Add_Block
              (Code, Routine, Landin.Resolution.Program_Scope, Site);
         end loop;
         for B in Blocks'Range loop
            IR.Enter (Code, Routine, Blocks (B));
            if B <= 1023 then
               Condition := IR.Emit_Truth (Code, Routine, True, Site);
               IR.Emit_Branch
                 (Code, Routine, Condition, Blocks (B + 1),
                  Blocks (B + 1024), Site);
            elsif B = 1024 then
               IR.Emit_Jump (Code, Routine, Blocks (2048), Site);
            else
               IR.Emit_Leave (Code, Routine, IR.No_Value, Site);
            end if;
            IR.Leave_Block (Code, Routine);
         end loop;
         IR.Verifier.Verify (Code, Landin.Stages.Target (Work));
         declare
            Graph : constant IR.Control_Flow.Graph :=
              IR.Control_Flow.Make (Code, Routine);
         begin
            Landin.Testing.Check
              (Item, IR.Control_Flow.Node_Visits (Graph) = 2048
               and then IR.Control_Flow.Edge_Visits (Graph) = 2047,
               "large sparse CFG traversal visits each node and edge once");
         end;
         IR.Simplification.Run
           (Code, Landin.Stages.Target (Work), Opt.Size);
         Landin.Testing.Check
           (Item, IR.Block_Count (Code, Routine) = 1025
            and then Count (Code, IR.Branch) = 0
            and then IR.Target_Of
              (Code, Routine, IR.Nth_Value (Code, Routine, 1024, 1)) = 1025
            and then IR.Origin_Of (Code, Routine, IR.Value_Id'(1)) = Site,
            "compaction removes islands and remaps jumps, keeping sites");
         Blocks (1) := IR.Add_Block
           (Code, Routine, Landin.Resolution.Program_Scope, Site);
         declare
            Before : constant String := IR.Dump.Text
              (Code, Landin.Stages.Meanings (Work).all,
               Landin.Stages.Identities (Work).all);
            Report : Reports.Report;
         begin
            begin
               IR.Specialization.Run
                 (Code, Landin.Stages.Target (Work),
                  (Opt.None, Opt.Off), Report);
               Landin.Testing.Fail
                 (Item, "disabled specialization accepted malformed input");
            exception
               when Landin.Compiler_Defect =>
                  Landin.Testing.Check_Equal
                    (Item, Reports.Specialization_Count (Report), 0,
                     "malformed input is refused before decisions");
            end;
            begin
               IR.Simplification.Run
                 (Code, Landin.Stages.Target (Work), Opt.None);
               Landin.Testing.Fail
                 (Item, "disabled simplification accepted malformed input");
            exception
               when Landin.Compiler_Defect =>
                  null;
            end;
            begin
               IR.Simplification.Run
                 (Code, Landin.Stages.Target (Work), Opt.Size);
               Landin.Testing.Fail (Item, "malformed input accepted");
            exception
               when Landin.Compiler_Defect =>
                  Landin.Testing.Check_Equal
                    (Item, IR.Dump.Text
                       (Code, Landin.Stages.Meanings (Work).all,
                        Landin.Stages.Identities (Work).all), Before,
                     "invalid input is refused before any rewrite");
            end;
         end;
      end;
   end Large_Graph;

   procedure Scalar_Boundaries (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      type Example is record
         Kind : Landin.Types.Integer_Name;
         Op : IR.Binary_Kind;
         Left, Right, Answer : Landin.Types.Folded;
         Folds, Unchecked : Boolean;
      end record;
      Examples : constant array (Positive range <>) of Example :=
        [(Landin.Types.U64, IR.Wrapping_Add, 2 ** 64 - 1, 1, 0, True, False),
         (Landin.Types.U64, IR.Add, 2 ** 64 - 1, 1, 0, False, False),
         (Landin.Types.U64, IR.Multiply, 2 ** 64 - 1,
          2 ** 64 - 1, 0, False, False),
         (Landin.Types.U64, IR.Wrapping_Multiply, 2 ** 64 - 1,
          2 ** 64 - 1, 1, True, False),
         (Landin.Types.I64, IR.Divide, -(2 ** 63), -1, 0, False, False),
         (Landin.Types.I64, IR.Remainder, -(2 ** 63), -1, 0, True, False),
         (Landin.Types.I32, IR.Divide, 3, 0, 0, False, True),
         (Landin.Types.I32, IR.Shift_Left, 1, -1, 0, False, True),
         (Landin.Types.I32, IR.Shift_Right, -16, 2, -4, True, False),
         (Landin.Types.I8, IR.Add, 127, 1, -128, True, True),
         (Landin.Types.I8, IR.Subtract, -128, 1, 0, False, False),
         (Landin.Types.I8, IR.Wrapping_Subtract, -128, 1, 127, True, False)];
   begin
      Lower (Item, Work, "f: () -> none = end f");
      for Example of Examples loop
         for Discard in Boolean loop
            declare
               Code : IR.Unit;
               Site : constant Landin.Provenance.Origin :=
                 IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
               Routine : IR.Item_Id;
               Block : IR.Block_Id;
               Left, Right, Answer : IR.Value_Id;
            begin
               IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
               Routine := IR.Add_Item
                 (Code, IR.Routine, 1,
                  (if Discard then Landin.Types.No_Value else Example.Kind),
                  Site);
               Block := IR.Add_Block
                 (Code, Routine, Landin.Resolution.Program_Scope, Site);
               IR.Enter (Code, Routine, Block);
               Left := IR.Emit_Number
                 (Code, Routine, Example.Kind,
                  Landin.Types.Magnitude (abs Example.Left),
                  Example.Left < 0, Site);
               Right := IR.Emit_Number
                 (Code, Routine, Example.Kind,
                  Landin.Types.Magnitude (abs Example.Right),
                  Example.Right < 0, Site);
               if Example.Unchecked then
                  IR.Begin_Unchecked (Code, Routine);
               end if;
               Answer := IR.Emit_Binary
                 (Code, Routine, Example.Op, Left, Right, Example.Kind, Site);
               if Example.Unchecked then
                  IR.End_Unchecked (Code, Routine);
               end if;
               IR.Emit_Leave
                 (Code, Routine, (if Discard then IR.No_Value else Answer),
                  Site);
               IR.Leave_Block (Code, Routine);
               IR.Simplification.Run
                 (Code, Landin.Stages.Target (Work), Opt.Size);
               Landin.Testing.Check_Equal
                 (Item, Count (Code, Example.Op),
                  (if Example.Folds then 0 else 1),
                  "safe folds and discarded mandatory traps: "
                  & Example.Op'Image & Discard'Image);
               if Example.Folds and then not Discard then
                  Answer := IR.Nth_Operand
                    (Code, Routine,
                     IR.Value_Id (IR.Value_Count (Code, Routine)), 1);
                  Landin.Testing.Check
                    (Item, IR.Op_Of (Code, Routine, Answer) = IR.Number
                     and then IR.Number_Of (Code, Routine, Answer)
                       = Landin.Types.Magnitude (abs Example.Answer)
                     and then IR.Is_Negated (Code, Routine, Answer)
                       = (Example.Answer < 0),
                     "folded result retains exact target integer bits");
               end if;
            end;
         end loop;
      end loop;
      for Synthetic in Boolean loop
         declare
            Code : IR.Unit;
            Facts : constant Landin.Targets.Target_Facts :=
              (if Synthetic then Landin.Targets.Synthetic_32
               else Landin.Targets.Linux_X86_64);
            Site : constant Landin.Provenance.Origin :=
              IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
            Routine : IR.Item_Id;
            Block : IR.Block_Id;
            Left, Right, Answer : IR.Value_Id;
         begin
            IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
            Routine := IR.Add_Item
              (Code, IR.Routine, 1, Landin.Types.Usize, Site);
            Block := IR.Add_Block
              (Code, Routine, Landin.Resolution.Program_Scope, Site);
            IR.Enter (Code, Routine, Block);
            Left := IR.Emit_Number
              (Code, Routine, Landin.Types.Usize, 2 ** 32 - 1, False, Site);
            Right := IR.Emit_Number
              (Code, Routine, Landin.Types.Usize, 1, False, Site);
            Answer := IR.Emit_Binary
              (Code, Routine, IR.Wrapping_Add, Left, Right,
               Landin.Types.Usize, Site);
            IR.Emit_Leave (Code, Routine, Answer, Site);
            IR.Leave_Block (Code, Routine);
            IR.Simplification.Run (Code, Facts, Opt.Size);
            Answer := IR.Nth_Operand
              (Code, Routine, IR.Value_Id (IR.Value_Count (Code, Routine)), 1);
            Landin.Testing.Check
              (Item, IR.Op_Of (Code, Routine, Answer) = IR.Number
               and then IR.Number_Of (Code, Routine, Answer)
                 = (if Synthetic then 0 else 2 ** 32),
               "usize folding uses the selected target, not the host");
         end;
      end loop;
   end Scalar_Boundaries;

   procedure Policy_Boundaries (Item : in out Landin.Testing.Context) is
      package Policy renames IR.Specialization_Policy;
   begin
      Landin.Testing.Check
        (Item, Policy.Benefit (0, 0, 0) = 0
         and then Policy.Benefit (1, 0, 1) = 9
         and then Policy.Benefit (32, 4, 16) = 1296
         and then Policy.Benefit
           (Natural'Last, Natural'Last, Natural'Last) = 1296,
         "entry, loop and size caps bound cost arithmetic");
      Landin.Testing.Check
        (Item, not Policy.Profitable (39, 10, Opt.Size)
         and then Policy.Profitable (40, 10, Opt.Size)
         and then not Policy.Profitable (9, 10, Opt.Speed)
         and then Policy.Profitable (10, 10, Opt.Speed)
         and then not Policy.Profitable (39, 10, Opt.None)
         and then not Policy.Profitable
           (Natural'Last, Natural'Last, Opt.Size),
         "inclusive size/speed thresholds do not overflow growth times four");
   end Policy_Boundaries;

   procedure Cyclic_Islands (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Sizes : constant array (1 .. 2) of Positive := [1000, 10000];
   begin
      Lower (Item, Work, "f: () -> none = end f");
      for Size of Sizes loop
         for Island in Boolean loop
            declare
               Code : IR.Unit;
               Site : constant Landin.Provenance.Origin :=
                 IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
               Routine : IR.Item_Id;
               Blocks : array (1 .. Size) of IR.Block_Id;
            begin
               IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
               Routine := IR.Add_Item
                 (Code, IR.Routine, 1, Landin.Types.No_Value, Site);
               for B in Blocks'Range loop
                  Blocks (B) := IR.Add_Block
                    (Code, Routine, Landin.Resolution.Program_Scope, Site);
               end loop;
               for B in Blocks'Range loop
                  IR.Enter (Code, Routine, Blocks (B));
                  if Island and then B = Size - 2 then
                     IR.Emit_Leave (Code, Routine, IR.No_Value, Site);
                  else
                     IR.Emit_Jump
                       (Code, Routine,
                        (if B = Size then Blocks (Size - 1)
                         else Blocks (B + 1)), Site);
                  end if;
                  IR.Leave_Block (Code, Routine);
               end loop;
               declare
                  Graph : constant IR.Control_Flow.Graph :=
                    IR.Control_Flow.Make (Code, Routine);
                  Fault : constant IR.Verifier.Fault := IR.Verifier.Check
                    (Code, Landin.Stages.Target (Work));
                  Edges : Natural := 0;
               begin
                  for B in Blocks'Range loop
                     declare
                        Edge : Natural := IR.Control_Flow.First_Predecessor
                          (Graph, Blocks (B));
                     begin
                        while Edge /= 0 loop
                           Edges := Edges + 1;
                           Edge := IR.Control_Flow.Next_Predecessor
                             (Graph, Edge);
                        end loop;
                     end;
                  end loop;
                  Landin.Testing.Check
                    (Item, Edges = Size - (if Island then 1 else 0)
                     and then IR.Control_Flow.Node_Visits (Graph)
                       = Size - (if Island then 2 else 0)
                     and then IR.Control_Flow.Edge_Visits (Graph)
                       = Size - (if Island then 3 else 0),
                     "successor and predecessor work scales with edges: "
                     & Size'Image & Island'Image);
                  Landin.Testing.Check
                    (Item, (if Island then Fault.Kind
                              = IR.Verifier.Block_Unreachable
                            and then Fault.Block = IR.Block_Id (Size - 1)
                            else Fault.Kind = IR.Verifier.Nothing_Wrong),
                     "incoming edges do not prove a cyclic island reachable");
               end;
            end;
         end loop;
      end loop;
   end Cyclic_Islands;

   procedure Partial_Dispatch_Reports_Remaining_Calls
     (Item : in out Landin.Testing.Context);

   procedure Partial_Dispatch_Reports_Remaining_Calls
     (Item : in out Landin.Testing.Context)
   is
      Common : constant String :=
        "ordered: type = concept (t: type) "
        & "less: (a: t, b: t) -> (r: bool) end ordered "
        & "less: (a: i32, b: i32) -> (r: bool) = a < b end less "
        & "i32 is ordered (less: less) ";

      procedure Check_Source (Label, Source : String);

      procedure Check_Source (Label, Source : String) is
         procedure Check_Target (Facts : Landin.Targets.Target_Facts);

         procedure Check_Target (Facts : Landin.Targets.Target_Facts) is
            Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
            Report : Reports.Report;
         begin
            Lower (Item, Work, Common & Source);
            IR.Specialization.Run
              (Landin.Stages.Code (Work).all, Facts,
               (Opt.Speed, Opt.All_Eligible), Report);
            Landin.Testing.Check_Equal
              (Item, Reports.Specialization_Count (Report), 1,
               Label & " reports the single generic instance");
            if Reports.Specialization_Count (Report) /= 1 then
               return;
            end if;
            declare
               Decision : constant Reports.Specialization_Decision :=
                 Reports.Nth_Specialization (Report, 1);
               Unit : IR.Unit renames Landin.Stages.Code (Work).all;
               Remaining : Natural := 0;
            begin
               for V in 1 .. IR.Value_Count (Unit, Decision.Item) loop
                  if IR.Op_Of (Unit, Decision.Item, IR.Value_Id (V))
                    = IR.Indirect_Call
                  then
                     Remaining := Remaining + 1;
                  end if;
               end loop;
               Landin.Testing.Check
                 (Item, Decision.Action = Reports.Specialized
                  and then Decision.Direct_Calls_Made = 1,
                  Label & " specializes the proven evidence call");
               Landin.Testing.Check_Equal
                 (Item, Remaining, 1,
                  Label & " preserves the independent indirect call");
               Landin.Testing.Check
                 (Item, Decision.Retains_Fallback,
                  Label & " reports the surviving indirect dispatch");
            end;
         end Check_Target;
      begin
         Check_Target (Landin.Targets.Linux_X86_64);
         Check_Target (Landin.Targets.Synthetic_32);
      end Check_Source;
   begin
      Check_Source
        ("function value",
         "ready: () -> (r: bool) = true end ready "
         & "choose: (t: type is ordered, a: t, b: t, callback: () -> "
         & "(r: bool)) -> (r: t) = if callback() then if t.less(a,b) "
         & "then a else b end if else a end if end choose "
         & "main: () -> (r: i32) = choose(1, 2, ready) end main");
      Check_Source
        ("erased evidence",
         "display: type = concept (t: type) "
         & "ready: (self: ptr t) -> (r: bool) end display "
         & "ready: (self: ptr i32) -> (r: bool) = true end ready "
         & "i32 is display (ready: ready) "
         & "choose: (t: type is ordered, a: t, b: t, view: any display) "
         & "-> (r: t) = if view.ready() then if t.less(a,b) then a else "
         & "b end if else a end if end choose "
         & "main: () -> (r: i32) = item: i32 = 1 view: any display = "
         & "any(addr item) choose(1, 2, view) end main");
   end Partial_Dispatch_Reports_Remaining_Calls;

   procedure Measurement_Dumps_Name_Their_Types
     (Item : in out Landin.Testing.Context);

   procedure Measurement_Dumps_Name_Their_Types
     (Item : in out Landin.Testing.Context)
   is
      procedure Check_Target (Facts : Landin.Targets.Target_Facts);

      procedure Check_Target (Facts : Landin.Targets.Target_Facts) is
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
      begin
         Lower
           (Item, Work,
            "small: () -> (r: usize) = sizeof u8 end small "
            & "large: () -> (r: usize) = sizeof u64 end large "
            & "aligned: () -> (r: usize) = alignof u32 end aligned "
            & "pair: type = struct a: u8 b: u64 end pair "
            & "aggregate: () -> (r: usize) = sizeof pair end aggregate");
         declare
            Dump : constant String := Text (Work);
         begin
            Landin.Testing.Check
              (Item, Ada.Strings.Fixed.Index
                 (Dump, "MEASURE_SIZE usize measured u8") > 0,
               "a byte measurement names its measured type");
            Landin.Testing.Check
              (Item, Ada.Strings.Fixed.Index
                 (Dump, "MEASURE_SIZE usize measured u64") > 0,
               "a wide measurement differs despite the same result type");
            Landin.Testing.Check
              (Item, Ada.Strings.Fixed.Index
                 (Dump, "MEASURE_ALIGN usize measured u32") > 0,
               "alignment names its measured type too");
            Landin.Testing.Check
              (Item, Ada.Strings.Fixed.Index
                 (Dump, "MEASURE_SIZE usize fields u8 u64") > 0,
               "aggregate measurements retain their field sequence");
         end;
      end Check_Target;
   begin
      Check_Target (Landin.Targets.Linux_X86_64);
      Check_Target (Landin.Targets.Synthetic_32);
   end Measurement_Dumps_Name_Their_Types;

   procedure Dead_Function_Addresses
     (Item : in out Landin.Testing.Context);

   procedure Dead_Function_Addresses
     (Item : in out Landin.Testing.Context)
   is
      procedure Check_Target (Facts : Landin.Targets.Target_Facts);

      procedure Check_Target (Facts : Landin.Targets.Target_Facts) is
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
         Code : IR.Unit;
         Report : Reports.Report;
      begin
         Lower (Item, Work, "f: () -> none = end f");
         Evidence_Unit (Code, Work, Literal_Table, 1, False);
         IR.Specialization.Run
           (Code, Facts, (Opt.Speed, Opt.All_Eligible), Report);
         Landin.Testing.Check_Equal
           (Item, Count (Code, IR.Function_Address), 1,
            "specialization leaves one typed address after its direct call");
         IR.Simplification.Run (Code, Facts, Opt.None);
         Landin.Testing.Check_Equal
           (Item, Count (Code, IR.Function_Address), 1,
            "none retains the reference instruction stream");
         IR.Simplification.Run (Code, Facts, Opt.Speed);
         Landin.Testing.Check_Equal
           (Item, Count (Code, IR.Function_Address), 0,
            "the unused function address has no observable effect");
         Landin.Testing.Check_Equal
           (Item, Count (Code, IR.Call), 2,
            "both the instance call and the provider call remain");
         declare
            Live : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
         begin
            Lower
              (Item, Live,
               "invoke: (callback: () -> none) -> none = callback() "
               & "end invoke noop: () -> none = end noop "
               & "run: () -> none = invoke(noop) end run");
            declare
               Unit : IR.Unit renames Landin.Stages.Code (Live).all;
               Typed : Natural := 0;
            begin
               IR.Simplification.Run (Unit, Facts, Opt.Speed);
               for I in 1 .. IR.Item_Count (Unit) loop
                  for V in 1 .. IR.Value_Count (Unit, IR.Item_Id (I)) loop
                     if IR.Op_Of (Unit, IR.Item_Id (I), IR.Value_Id (V))
                       = IR.Function_Address
                       and then IR.Signature_Of
                         (Unit, IR.Item_Id (I), IR.Value_Id (V))
                           /= IR.No_Signature
                     then
                        Typed := Typed + 1;
                     end if;
                  end loop;
               end loop;
               Landin.Testing.Check_Equal
                 (Item, Typed, 1,
                  "a passed function value retains its signature");
               Landin.Testing.Check_Equal
                 (Item, Count (Unit, IR.Indirect_Call), 1,
                  "the callback still has its verified indirect use");
            end;
         end;
      end Check_Target;
   begin
      Check_Target (Landin.Targets.Linux_X86_64);
      Check_Target (Landin.Targets.Synthetic_32);
   end Dead_Function_Addresses;

   --  D94's callee copy goes only where nothing could tell: each routine
   --  below either reads its `in` aggregate where the caller keeps it or
   --  keeps the copy, and a slice argument loses its caller temporary.
   procedure In_Place_Parameters (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "pair: type = struct left: u64 right: u64 rows: [6]u64 end pair "
        & "mut global: pair = zeroed "
        --  Only reads.
        & "total: (value: pair) -> (sum: u64) = "
        & "sum = value.left + value.rows[5] end total "
        --  Its address is taken.
        & "apart: (value: pair) -> (at: usize) = "
        & "at = usize(addr value) end apart "
        --  The original is written through an inout place before a read.
        & "inout_first: (value: pair, inout original: pair) -> (seen: u64) = "
        & "original.left = 1 seen = value.left end inout_first "
        --  A call that writes the original falls between two reads.
        & "set_right: (inout original: pair) -> none = "
        & "original.right = 2 end set_right "
        & "across_call: (value: pair, inout original: pair) -> (seen: u64) = "
        & "seen = value.right set_right(original) "
        & "seen = seen + value.right end across_call "
        --  A call rewrites a module binding the original may be.
        & "clobber: () -> none = global.left = 9 end clobber "
        & "across_global: (value: pair) -> (seen: u64) = "
        & "clobber() seen = value.left end across_global "
        --  The write comes after the last read.
        & "read_then_write: (value: pair, original: ptr mut pair) "
        & "-> (seen: u64) = seen = value.left original.val.left = 5 "
        & "end read_then_write "
        --  Passed on with a later argument, through a saved carrier.
        & "pick: (value: pair, extra: u64) -> (sum: u64) = "
        & "sum = value.right + extra end pick "
        & "relay: (value: pair, extra: u64) -> (sum: u64) = "
        & "sum = pick(value, extra + 1) end relay "
        & "length_of: (bytes: []u8) -> (count: u64) = "
        & "count = u64(lenof bytes) end length_of "
        --  A scalar arriving in the register a zero carrier's clear uses.
        & "after_scalar: (a: u64, value: pair) -> (sum: u64) = "
        & "sum = a + value.left end after_scalar "
        & "public main: () -> (code: i32) = text: []u8 = ""abcd"" "
        & "mut p: pair = zeroed "
        & "code = i32(length_of(text)) + i32(total(zeroed)) "
        & "+ i32(relay(p, 1)) + i32(after_scalar(1, zeroed)) end main";

      procedure One (Objective : Opt.Objective);

      procedure One (Objective : Opt.Objective) is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         Name : constant String := Opt.Objective'Image (Objective);
      begin
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
            Objective);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;

            function Named (Spelling : String) return IR.Item_Id;
            function Named (Spelling : String) return IR.Item_Id is
            begin
               for Which in 1 .. IR.Item_Count (Code) loop
                  declare
                     Id : constant IR.Item_Id := IR.Item_Id (Which);
                  begin
                     if IR.Declares (Code, Id) /= IR.No_Declaration
                       and then Landin.Source.Names.Spelling
                         (Landin.Stages.Identities (Work).all,
                          Landin.Resolution.Name_Of
                            (Landin.Stages.Meanings (Work).all,
                             IR.Declares (Code, Id))) = Spelling
                     then
                        return Id;
                     end if;
                  end;
               end loop;
               raise Landin.Compiler_Defect with "missing item " & Spelling;
            end Named;

            function In_Place (Spelling : String) return Boolean
              is (IR.In_Place_Home
                    (Code, Named (Spelling),
                     IR.Nth_Parameter (Code, Named (Spelling), 1))
                  /= IR.No_Slot);

            function Copies (Spelling : String) return Natural;
            function Copies (Spelling : String) return Natural is
               Total : Natural := 0;
            begin
               for V in 1 .. IR.Value_Count (Code, Named (Spelling)) loop
                  if IR.Op_Of (Code, Named (Spelling), IR.Value_Id (V))
                    = IR.Copy_Array
                  then
                     Total := Total + 1;
                  end if;
               end loop;
               return Total;
            end Copies;

            Main_Copies : constant Natural := Copies ("main");
            Read_Only : constant Boolean := Objective /= Opt.None;
         begin
            IR.In_Place.Run (Code, Landin.Stages.Target (Work), Objective);
            Landin.Testing.Check
              (Item, In_Place ("total") = Read_Only,
               Name & ": a parameter only read is read in place");
            Landin.Testing.Check
              (Item, In_Place ("read_then_write") = Read_Only,
               Name & ": a write after the last read keeps it in place");
            Landin.Testing.Check
              (Item, (In_Place ("relay") and then In_Place ("pick"))
                       = Read_Only,
               Name & ": a saved carrier passed on is read in place");
            Landin.Testing.Check
              (Item, In_Place ("length_of") = Read_Only,
               Name & ": a slice parameter is read in place");
            Landin.Testing.Check
              (Item,
               not In_Place ("apart") and then not In_Place ("inout_first")
               and then not In_Place ("across_call")
               and then not In_Place ("across_global"),
               Name & ": an address, an inout write and a writing call keep"
               & " the copy");
            --  At speed scalar replacement has already split `text`, whose
            --  copy into the temporary is then one store per part.
            Landin.Testing.Check_Equal
              (Item,
               Copies ("main") + (if Objective = Opt.Size then 1 else 0),
               Main_Copies,
               Name & ": only an optimizing pass drops the slice temporary");

            --  The verifier holds the parameter to its home.
            if Read_Only then
               declare
                  Routine : constant IR.Item_Id := Named ("total");
                  Slot : constant IR.Slot_Id :=
                    IR.Nth_Parameter (Code, Routine, 1);
                  Home : constant IR.Slot_Id :=
                    IR.In_Place_Home (Code, Routine, Slot);
               begin
                  IR.Testing_Support.Overwrite_In_Place_Home
                    (Code, Routine, Slot, Slot);
                  Landin.Testing.Check
                    (Item,
                     IR.Verifier.Check (Code).Kind
                       = IR.Verifier.Runtime_Address_Is_Not_Valid,
                     Name & ": a parameter cannot be its own home");
                  IR.Testing_Support.Overwrite_In_Place_Home
                    (Code, Routine, Slot, IR.No_Slot);
                  Landin.Testing.Check
                    (Item,
                     IR.Verifier.Check (Code).Kind
                       = IR.Verifier.Routine_Signature_Disagrees,
                     Name & ": an address for a value parameter needs a"
                     & " home");
                  IR.Testing_Support.Overwrite_In_Place_Home
                    (Code, Routine, Slot, Home);
                  Landin.Testing.Check
                    (Item,
                     IR.Verifier.Check (Code).Kind
                       = IR.Verifier.Nothing_Wrong,
                     Name & ": the home restored verifies");
               end;
            end if;

            --  A zero carrier's clear writes %rdi, where a first scalar
            --  parameter arrives: that parameter may not stay there.
            declare
               use type Landin.Backend.X86_64.Allocation.Location_Kind;
               use type Landin.Backend.X86_64.Allocation.Register_Id;
               Routine : constant IR.Item_Id := Named ("after_scalar");
               Plan : constant Landin.Backend.X86_64.Allocation.Plan :=
                 Landin.Backend.X86_64.Allocation.Make
                   (Code, Routine, Landin.Stages.Target (Work),
                    (Optimize => Objective, Specialize => Opt.Off));
               Scalar : constant Positive :=
                 Positive (IR.Nth_Parameter (Code, Routine, 1));
            begin
               Landin.Testing.Check
                 (Item,
                  not (Plan.Slot (Scalar).Kind
                         = Landin.Backend.X86_64.Allocation.GP
                       and then Plan.Slot (Scalar).Register
                         = Landin.Backend.X86_64.Allocation.RDI),
                  Name & ": a zero carrier's clear moves a scalar out of"
                  & " the register it arrived in");
            end;

            declare
               Assembly : Ada.Strings.Unbounded.Unbounded_String;
               Report : Reports.Report;
            begin
               Landin.Backend.X86_64.Emit
                 (Code, Landin.Stages.Meanings (Work).all,
                  Landin.Stages.Identities (Work).all,
                  Landin.Stages.Target (Work),
                  (Optimize => Objective, Specialize => Opt.Off),
                  Assembly, Report);
               declare
                  Text : constant String :=
                    Ada.Strings.Unbounded.To_String (Assembly);

                  function Entry_Of (Spelling : String) return String;
                  function Entry_Of (Spelling : String) return String is
                     First : constant Natural := Ada.Strings.Fixed.Index
                       (Text, ASCII.LF & Spelling & ":" & ASCII.LF);
                     Last : constant Natural :=
                       (if First = 0 then 0
                        else Ada.Strings.Fixed.Index
                          (Text, "_done:", First));
                  begin
                     return (if First = 0 or else Last = 0 then ""
                             else Text (First .. Last));
                  end Entry_Of;

                  Kept : constant String := Entry_Of ("inout_first");
                  Read : constant String := Entry_Of ("total");
               begin
                  Landin.Testing.Check
                    (Item,
                     Ada.Strings.Fixed.Index (Kept, "_zero_arg_1:") /= 0,
                     Name & ": x86-64 copies a parameter that must stay");
                  Landin.Testing.Check
                    (Item,
                     (Ada.Strings.Fixed.Index (Read, "_zero_arg_1:") = 0
                      and then Ada.Strings.Fixed.Index (Read, "(%rsi)") = 0
                      and then Ada.Strings.Fixed.Index (Read, "jnz ") /= 0)
                     = Read_Only,
                     Name & ": x86-64 reads in place, clearing its home only"
                     & " for a zero carrier");
               end;
            end;
         end;
      end One;
      --  arm64 keeps a parameter in the register it arrives in, where
      --  its carrier is still found: the zero test reads that register,
      --  and x10 only once the entry has loaded the carrier into it.
      procedure Arm64 (Objective : Opt.Objective);

      procedure Arm64 (Objective : Opt.Objective) is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_Arm64);
         Name : constant String := "arm64 " & Opt.Objective'Image (Objective);
         Assembly : Ada.Strings.Unbounded.Unbounded_String;
         Report : Reports.Report;
      begin
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
            Objective);
         IR.In_Place.Run
           (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
            Objective);
         Landin.Backend.Arm64.Emit
           (Landin.Stages.Code (Work).all,
            Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all,
            Landin.Stages.Target (Work),
            (Optimize => Objective, Specialize => Opt.Off),
            Assembly, Report);
         declare
            Text : constant String :=
              Ada.Strings.Unbounded.To_String (Assembly);
            First : constant Natural := Ada.Strings.Fixed.Index
              (Text, ASCII.LF & "total:" & ASCII.LF);
            Test : constant Natural :=
              (if First = 0 then 0
               else Ada.Strings.Fixed.Index (Text, "cbnz ", First));
            Register_Last : constant Natural :=
              (if Test = 0 then 0
               else Ada.Strings.Fixed.Index (Text, ",", Test));
            Register : constant String :=
              (if Register_Last = 0 then ""
               else Text (Test + 5 .. Register_Last - 1));
         begin
            Landin.Testing.Check
              (Item,
               Register /= ""
               and then
                 (Register in "x0" | "x1" | "x2" | "x3" | "x4" | "x5"
                              | "x6" | "x7"
                  or else Ada.Strings.Fixed.Index
                    (Text (First .. Test), "mov " & Register & ",") /= 0),
               Name & ": the zero test reads the register holding the"
               & " carrier, here " & Register);
         end;
      end Arm64;
   begin
      One (Opt.None);
      One (Opt.Size);
      One (Opt.Speed);
      Arm64 (Opt.Size);
      Arm64 (Opt.Speed);
   end In_Place_Parameters;

   --  D4760: a local filled by a whole copy and then only read is read
   --  where the copy read from, unless a write that may reach that storage
   --  comes between.  D4761: a by-value parameter its routine writes
   --  beside is read in place when no inout argument of any call of it
   --  may lie in the same private slot as its argument.
   procedure Read_Where_They_Lie (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "pair: type = struct left: u64 right: u64 rows: [6]u64 end pair "
        --  Writes beside its parameter; its one call gives it apart
        --  storage.
        & "beside: (value: pair, inout other: pair) -> (seen: u64) = "
        & "seen = value.left other.left = 1 seen = seen + value.left "
        & "end beside "
        --  The same, called once with the place it writes.
        & "onto: (value: pair, inout other: pair) -> (seen: u64) = "
        & "seen = value.left other.left = 1 seen = seen + value.left "
        & "end onto "
        --  A local copied out of what a pointer reaches, only read.
        & "first_of: (rows: ptr [4]pair) -> (sum: u64) = "
        & "held: pair = rows.val[1] sum = held.left + held.right "
        & "end first_of "
        --  The same with a store through the pointer between.
        & "written: (rows: ptr mut [4]pair) -> (sum: u64) = "
        & "held: pair = rows.val[1] rows.val[1].left = 3 "
        & "sum = held.left end written "
        --  `acc += p` copies a vector into a temporary that is then loaded
        --  whole as one value: such a slot is never read through an
        --  address.
        & "lanes_kept: (index: usize) -> (x: f64) = "
        & "p: [2]f64 = [1.5, -2.25] mut acc: [2]f64 = [0.25, 0.25] "
        & "acc += p x = acc[index] end lanes_kept "
        & "public main: () -> (code: i32) = "
        & "mut a: pair = (left: 1, right: 2, rows: [0, 0, 0, 0, 0, 0]) "
        & "mut b: pair = a "
        & "mut table: [4]pair = [a, a, a, a] "
        & "code = i32(beside(a, b)) + i32(onto(a, a)) "
        & "+ i32(first_of(addr table)) + i32(written(addr table)) "
        & "+ i32(lanes_kept(1)) end main";

      procedure One (Objective : Opt.Objective);

      procedure One (Objective : Opt.Objective) is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         Name : constant String := Opt.Objective'Image (Objective);
         Speed : constant Boolean := Objective = Opt.Speed;
      begin
         Lower (Item, Work, Source);
         IR.Vector_Slots.Run_On_Verified
           (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
            Objective);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
            Objective);
         IR.In_Place.Run
           (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
            Objective);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;

            function Spelled
              (Declaration : IR.Declaration_Id) return String
              is (Landin.Source.Names.Spelling
                    (Landin.Stages.Identities (Work).all,
                     Landin.Resolution.Name_Of
                       (Landin.Stages.Meanings (Work).all, Declaration)));

            function Named (Spelling : String) return IR.Item_Id;
            function Named (Spelling : String) return IR.Item_Id is
            begin
               for Which in 1 .. IR.Item_Count (Code) loop
                  declare
                     Id : constant IR.Item_Id := IR.Item_Id (Which);
                  begin
                     if IR.Declares (Code, Id) /= IR.No_Declaration
                       and then Spelled (IR.Declares (Code, Id)) = Spelling
                     then
                        return Id;
                     end if;
                  end;
               end loop;
               raise Landin.Compiler_Defect with "missing item " & Spelling;
            end Named;

            function In_Place (Spelling : String) return Boolean
              is (IR.In_Place_Home
                    (Code, Named (Spelling),
                     IR.Nth_Parameter (Code, Named (Spelling), 1))
                  /= IR.No_Slot);

            --  Whether the local `held` of a routine is an address slot.
            function Held_In_Place (Spelling : String) return Boolean;
            function Held_In_Place (Spelling : String) return Boolean is
               Routine : constant IR.Item_Id := Named (Spelling);
            begin
               for Slot in 1 .. IR.Slot_Count (Code, Routine) loop
                  if IR.Declares (Code, Routine, IR.Slot_Id (Slot))
                       /= IR.No_Declaration
                    and then Spelled
                      (IR.Declares (Code, Routine, IR.Slot_Id (Slot)))
                      = "held"
                  then
                     return IR.Is_Address
                       (Code, Routine, IR.Slot_Id (Slot));
                  end if;
               end loop;
               raise Landin.Compiler_Defect with "missing held";
            end Held_In_Place;
         begin
            Landin.Testing.Check
              (Item, In_Place ("beside") = Speed,
               Name & ": a parameter no write of its call can reach is"
               & " read in place at speed");
            Landin.Testing.Check
              (Item, not In_Place ("onto"),
               Name & ": a parameter whose argument is also the call's"
               & " inout place keeps its copy");
            Landin.Testing.Check
              (Item, Held_In_Place ("first_of") = Speed,
               Name & ": a local only read after its copy is read where"
               & " the copy read from at speed");
            Landin.Testing.Check
              (Item,
               (for all Slot in 1 .. IR.Slot_Count (Code, Named ("lanes_kept"))
                => not (IR.Is_Vector_Slot
                          (Code, Named ("lanes_kept"), IR.Slot_Id (Slot))
                        and then IR.Is_Address
                          (Code, Named ("lanes_kept"), IR.Slot_Id (Slot)))),
               Name & ": a vector slot is never read through an address");
            Landin.Testing.Check
              (Item, not Held_In_Place ("written"),
               Name & ": a store between the copy and a read keeps the"
               & " local's copy");
            Landin.Testing.Check
              (Item, IR.Verifier.Check (Code).Kind = IR.Verifier.Nothing_Wrong,
               Name & ": the rewritten unit verifies");
         end;
      end One;
   begin
      for Objective in Opt.Objective loop
         One (Objective);
      end loop;
   end Read_Where_They_Lie;
   --  A module value that is not `mut` is its target's image wherever it
   --  is read, and what then becomes constant folds with it; a `mut` one,
   --  and every value under the reference profile, is still read.
   procedure Module_Constants (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "word: usize = sizeof usize "
        & "mask: usize = word - 1 "
        & "mut moving: usize = 3 "
        & "public f: (x: usize) -> (r: usize) = "
        & "r = (x & mask) + moving end f";
   begin
      for Wide in Boolean loop
         for Objective in Opt.Objective loop
            declare
               Facts : constant Landin.Targets.Target_Facts :=
                 (if Wide then Landin.Targets.Linux_X86_64
                  else Landin.Targets.Synthetic_32);
               Work : Landin.Stages.Compilation :=
                 Landin.Stages.Create (Facts);
               Folded : Boolean := False;
               Reads : Natural := 0;
            begin
               Lower (Item, Work, Source);
               IR.Simplification.Run
                 (Landin.Stages.Code (Work).all, Facts, Objective);
               declare
                  Code : IR.Unit renames Landin.Stages.Code (Work).all;
               begin
                  for I in 1 .. IR.Item_Count (Code) loop
                     if IR.Kind_Of (Code, IR.Item_Id (I)) = IR.Routine then
                        for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I))
                        loop
                           if IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V))
                             = IR.Load_Datum
                           then
                              Reads := Reads + 1;
                           elsif IR.Op_Of
                             (Code, IR.Item_Id (I), IR.Value_Id (V))
                             = IR.Bitwise_And
                           then
                              declare
                                 Mask : constant IR.Value_Id := IR.Nth_Operand
                                   (Code, IR.Item_Id (I), IR.Value_Id (V), 2);
                              begin
                                 Folded := IR.Op_Of
                                   (Code, IR.Item_Id (I), Mask) = IR.Number
                                   and then IR.Number_Of
                                     (Code, IR.Item_Id (I), Mask)
                                     = (if Wide then 7 else 3);
                              end;
                           end if;
                        end loop;
                     end if;
                  end loop;
                  Landin.Testing.Check
                    (Item, Folded = (Objective /= Opt.None),
                     "an immutable module value is its target's image");
                  Landin.Testing.Check_Equal
                    (Item, Reads, (if Objective = Opt.None then 2 else 1),
                     "a mutable module value is still read");
               end;
            end;
         end loop;
      end loop;
   end Module_Constants;

   --  [1960] and D211: a check whose operands a dominating comparison, a
   --  type's range or a passed check in its block bounds cannot fail, and
   --  loses its edge.  Every case beside one that must keep it.
   procedure Proved_Checks (Item : in out Landin.Testing.Context) is
      type Objectives is array (Positive range <>) of Opt.Objective;
      procedure Check_Proved
        (Source : String; Op : IR.Opcode; Expected : Natural; Why : String;
         Objective : Opt.Objective := Opt.Size);

      procedure Check_Proved
        (Source : String; Op : IR.Opcode; Expected : Natural; Why : String;
         Objective : Opt.Objective := Opt.Size)
      is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         Total : Natural := 0;
      begin
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Targets.Linux_X86_64,
            Objective);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;
         begin
            for I in 1 .. IR.Item_Count (Code) loop
               if IR.Kind_Of (Code, IR.Item_Id (I)) = IR.Routine then
                  for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
                     if IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V)) = Op
                       and then IR.Is_Unchecked
                         (Code, IR.Item_Id (I), IR.Value_Id (V))
                     then
                        Total := Total + 1;
                     end if;
                  end loop;
               end if;
            end loop;
         end;
         Landin.Testing.Check_Equal (Item, Total, Expected, Why);
      end Check_Proved;
   begin
      Check_Proved
        ("public f: (t: [256]u8, b: u8) -> (r: u8) = r = t[usize(b)] end f",
         IR.Load_Element, 1, "a widened u8 indexes [256]u8");
      Check_Proved
        ("public f: (t: [255]u8, b: u8) -> (r: u8) = r = t[usize(b)] end f",
         IR.Load_Element, 0, "a u8 may be 255, past [255]u8");
      Check_Proved
        ("public f: (t: [256]u8, b: u16) -> (r: u8) = r = t[usize(b)] end f",
         IR.Load_Element, 0, "a u16 may be past [256]u8");
      Check_Proved
        ("public f: (n: usize) -> (r: usize) = mut at: usize = n r = 0 "
         & "while at > 0 do dec at r += 1 end while end f",
         IR.Subtract, 1, "a decrement under at > 0");
      Check_Proved
        ("public f: (n: u32) -> (r: u32) = r = 0 "
         & "if n <> 0 then r = n - 1 end if end f",
         IR.Subtract, 1, "an unsigned value other than zero is above it");
      Check_Proved
        ("public f: (x: usize, flag: bool) -> (r: usize) = "
         & "mut y: usize = 0 if x > 0 then y = 1 end if r = x - 1 + y end f",
         IR.Subtract, 0, "a join's other edge proves nothing");
      Check_Proved
        ("public f: (inout v: [16]u8) -> none = mut left: usize = 0 "
         & "mut right: usize = usize(v[0]) while left < right do "
         & "inc left dec right end while end f",
         IR.Add, 1, "left < right leaves room above left");
      Check_Proved
        ("public f: (inout v: [16]u8) -> none = mut left: usize = 0 "
         & "mut right: usize = usize(v[0]) while left < right do "
         & "inc left dec right end while end f",
         IR.Subtract, 1, "left < right puts right above zero");
      Check_Proved
        ("public f: (n: usize) -> (r: usize) = mut i: usize = 0 "
         & "while i <= n do inc i end while r = i end f",
         IR.Add, 0, "i <= n leaves no room when n is the largest");
      Check_Proved
        ("public f: (n: usize, flag: bool) -> (r: usize) = "
         & "mut i: usize = 0 r = 0 while i < n do "
         & "if flag then i = i + 5 end if r = i + 1 end while end f",
         IR.Add, 0, "a store on the way to a use ends the fact");
      Check_Proved
        ("public f: (s: []u8) -> (r: usize) = r = 0 first: usize = 0 "
         & "for i in first..<lenof s do r += usize(s[i]) end for end f",
         IR.Slice_Address, 1, "a loop below a slice's length indexes it");
      Check_Proved
        ("public f: (s: []u8) -> (r: usize) = r = 0 first: usize = 0 "
         & "for i in first..<lenof s do r += usize(s[i + 1]) end for end f",
         IR.Slice_Address, 0, "the next element may be past the end");
      Check_Proved
        ("public f: (s: []u8, t: []u8) -> (r: usize) = r = 0 "
         & "first: usize = 0 "
         & "for i in first..<lenof t do r += usize(s[i]) end for end f",
         IR.Slice_Address, 0, "another slice's length bounds nothing");
      Check_Proved
        ("public f: (s: []u8, t: []u8) -> (r: usize) = r = 0 "
         & "mut u: []u8 = s first: usize = 0 "
         & "for i in first..<lenof u do u = t r += usize(u[i]) end for end f",
         IR.Slice_Address, 0, "a reassigned slice's length bounds nothing");
      Check_Proved
        ("public f: (s: []u8) -> (r: u8) = r = s[lenof s - 1] end f",
         IR.Slice_Address, 1, "a length less one that did not trap");
      Check_Proved
        ("public f: (s: []u8) -> (r: u8) = mut x: usize = 0 "
         & "unchecked begin x = lenof s - 1 end unchecked r = s[x] end f",
         IR.Slice_Address, 0, "an unchecked length less one may wrap");
      --  At speed scalar replacement copies a parameter's length out on
      --  entry and splits a local slice; the proofs see through both.
      Check_Proved
        ("public f: (s: []u8) -> (r: usize) = r = 0 first: usize = 0 "
         & "for i in first..<lenof s do r += usize(s[i]) end for end f",
         IR.Slice_Address, 1, "an entry copy of the length bounds the loop",
         Opt.Speed);
      Check_Proved
        ("public f: (s: []u8) -> (r: usize) = r = 0 first: usize = 0 "
         & "for i in first..<lenof s do r += usize(s[i + 1]) end for end f",
         IR.Slice_Address, 0, "at speed the next element may be past the end",
         Opt.Speed);
      Check_Proved
        ("public f: (s: []u8) -> (r: usize) = r = 0 mut u: []u8 = s "
         & "first: usize = 0 "
         & "for i in first..<lenof u do r += usize(u[i]) end for end f",
         IR.Slice_Address, 1, "a split local's length bounds the loop",
         Opt.Speed);
      Check_Proved
        ("public f: (s: []u8, t: []u8) -> (r: usize) = r = 0 "
         & "mut u: []u8 = s first: usize = 0 "
         & "for i in first..<lenof u do u = t r += usize(u[i]) end for end f",
         IR.Slice_Address, 0, "a split slice reassigned bounds nothing",
         Opt.Speed);
      Check_Proved
        ("public f: (i: usize) -> (r: u8) = mut v: [8]u8 = zeroed "
         & "v[i] = 3 r = v[i] end f",
         IR.Load_Element, 1, "a passed index check is not repeated");
      Check_Proved
        ("public f: (inout v: [8]u8, i: usize) -> (r: u8) = "
         & "unchecked begin v[i] = 1 end unchecked r = v[i] end f",
         IR.Storage_Address, 1, "an unchecked index proves nothing");
      --  D2109: a loop's end that is the length less one, a checked
      --  subtraction stored once before the loop, bounds the index too.
      for Objective of Objectives'[Opt.Size, Opt.Speed] loop
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = r = 0 first: usize = 0 "
            & "for i in first..<lenof s - 1 do r += usize(s[i]) end for "
            & "end f",
            IR.Slice_Address, 1, "a loop below the length less one",
            Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = r = 0 first: usize = 0 "
            & "for i in first..<lenof s - 1 do r += usize(s[i + 1]) end for "
            & "end f",
            IR.Slice_Address, 0, "the next element below the length less "
            & "one is not proved", Objective);
         Check_Proved
           ("public f: (s: []u8, t: []u8) -> (r: usize) = r = 0 "
            & "first: usize = 0 "
            & "for i in first..<lenof t - 1 do r += usize(s[i]) end for "
            & "end f",
            IR.Slice_Address, 0, "another slice's length less one bounds "
            & "nothing", Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = r = 0 mut last: usize = 0 "
            & "unchecked begin last = lenof s - 1 end unchecked "
            & "mut i: usize = 0 while i < last do r += usize(s[i]) "
            & "inc i end while end f",
            IR.Slice_Address, 0, "an unchecked length less one may wrap",
            Objective);
         Check_Proved
           ("public f: (s: []u8, n: usize) -> (r: usize) = r = 0 "
            & "mut last: usize = lenof s - 1 if n > 3 then last = n end if "
            & "mut i: usize = 0 while i < last do r += usize(s[i]) "
            & "inc i end while end f",
            IR.Slice_Address, 0, "a bound stored twice proves nothing",
            Objective);
         --  D2207: a counted index is never below its first value, and
         --  its bounds carry through a constant offset or multiple.
         Check_Proved
           ("public f: () -> (r: u32) = mut w: [64]u32 = zeroed "
            & "for t in usize(16)..<64 do w[t] = w[t - 15] +% 1 end for "
            & "r = w[63] end f",
            IR.Subtract, 1, "an index counted from 16 less 15", Objective);
         Check_Proved
           ("public f: () -> (r: u32) = mut w: [64]u32 = zeroed "
            & "for t in usize(16)..<64 do w[t] = w[t - 15] +% 1 end for "
            & "r = w[63] end f",
            IR.Load_Element, 1, "an index counted below 64 less 15 indexes "
            & "[64]u32", Objective);
         Check_Proved
           ("public f: () -> (r: u32) = mut w: [64]u32 = zeroed "
            & "for t in usize(14)..<64 do w[t] = w[t - 15] +% 1 end for "
            & "r = w[63] end f",
            IR.Subtract, 0, "an index counted from 14 less 15 may trap",
            Objective);
         Check_Proved
           ("public f: () -> (r: usize) = r = 0 mut t: usize = 16 "
            & "while t < 64 do r += t - 15 inc t inc t end while end f",
            IR.Subtract, 0, "a slot stepped twice is not counted",
            Objective);
         Check_Proved
           ("public f: () -> (r: usize) = r = 0 mut t: usize = 16 "
            & "while t > 3 do r +%= t - 15 "
            & "unchecked begin t = t + 1 end unchecked end while end f",
            IR.Subtract, 0, "a step that may wrap counts nothing",
            Objective);
         --  D2491: a slot counted down from a length, its step a
         --  decrement that cannot wrap, indexes below that length.
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = r = 0 "
            & "mut at: usize = lenof s "
            & "while at > 0 do dec at r +%= usize(s[at]) end while end f",
            IR.Slice_Address, 1, "an index counted down from the length",
            Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = r = 0 "
            & "mut at: usize = lenof s "
            & "while at > 0 do r +%= usize(s[at - 1]) dec at end while "
            & "end f",
            IR.Slice_Address, 1, "a counted-down index less one",
            Objective);
         Check_Proved
           ("public f: (s: []u8, t: []u8) -> (r: usize) = r = 0 "
            & "mut at: usize = lenof t "
            & "while at > 0 do dec at r +%= usize(s[at]) end while end f",
            IR.Slice_Address, 0, "counted down from another slice's length",
            Objective);
         Check_Proved
           ("public f: (s: []u8, n: usize) -> (r: usize) = r = 0 "
            & "mut at: usize = n "
            & "while at > 0 do dec at r +%= usize(s[at]) end while end f",
            IR.Slice_Address, 0, "counted down from a parameter", Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = r = 0 "
            & "mut at: usize = lenof s "
            & "while at > 1 do dec at dec at r +%= usize(s[at]) end while "
            & "end f",
            IR.Slice_Address, 0, "a slot stepped down twice is not counted",
            Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = r = 0 "
            & "mut at: usize = lenof s "
            & "while at > 0 do r +%= usize(s[at - 1]) "
            & "unchecked begin at = at - 2 end unchecked end while end f",
            IR.Slice_Address, 0, "a step down that may wrap counts nothing",
            Objective);
         Check_Proved
           ("public f: () -> (r: u32) = r = 0 mut w: [64]u32 = zeroed "
            & "mut t: usize = 63 "
            & "while t > 0 do dec t r +%= w[t - 15] end while end f",
            IR.Subtract, 1, "a slot counted down has no least of its first",
            Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: u32) = r = 0 "
            & "for t in usize(0)..<16 do r +%= u32(s[4 * t + 3]) end for "
            & "end f",
            IR.Multiply, 1, "an index below 16 times 4", Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: u32) = r = 0 "
            & "for t in usize(0)..<16 do r +%= u32(s[4 * t + 3]) end for "
            & "end f",
            IR.Add, 2, "an index below 16 times 4 plus 3, and its step",
            Objective);
         Check_Proved
           ("public f: (s: []u8, n: usize) -> (r: u32) = r = 0 "
            & "for t in usize(0)..<n do r +%= u32(s[4 * t + 3]) end for "
            & "end f",
            IR.Multiply, 0, "an index below a parameter times 4 may "
            & "overflow", Objective);
         --  D2816: an index this block's bounds check passed is below the
         --  length, so its increment cannot carry.  A loop's own step is
         --  the other proved addition.
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = mut line: [61]u8 = zeroed "
            & "mut w: usize = 0 for at in usize(0)..<lenof s do "
            & "line[w] = s[at] inc w if w == 60 then w = 0 end if end for "
            & "r = w end f",
            IR.Add, 2, "an index incremented after its bounds check",
            Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = mut line: [61]u8 = zeroed "
            & "mut w: usize = 0 for at in usize(0)..<lenof s do "
            & "inc w line[w] = s[at] if w == 60 then w = 0 end if end for "
            & "r = w end f",
            IR.Add, 1, "an index incremented before its bounds check",
            Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = mut line: [61]u8 = zeroed "
            & "mut w: usize = 0 for at in usize(0)..<lenof s do "
            & "line[w] = s[at] if s[at] > 3 then inc w end if "
            & "if w == 60 then w = 0 end if end for r = w end f",
            IR.Add, 1, "a bounds check in another block proves nothing",
            Objective);
         Check_Proved
           ("public f: (s: []u8, v: usize) -> (r: usize) = "
            & "mut line: [61]u8 = zeroed "
            & "mut w: usize = 0 for at in usize(0)..<lenof s do "
            & "line[v] = s[at] inc w if w == 60 then w = 0 end if end for "
            & "r = w end f",
            IR.Add, 1, "another index's bounds check proves nothing",
            Objective);
         --  D2817: a count stepped at most once a step of a loop that
         --  counts from no lower never passes the loop's counter.
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = mut index: usize = 0 "
            & "for at in usize(0)..<lenof s do "
            & "if s[at] > 3 then inc index end if end for r = index end f",
            IR.Add, 2, "a count of a condition in a counted loop",
            Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = mut index: usize = 5 "
            & "for at in usize(0)..<lenof s do "
            & "if s[at] > 3 then inc index end if end for r = index end f",
            IR.Add, 1, "a count started above the counter", Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = mut index: usize = 0 "
            & "for at in usize(0)..<lenof s do "
            & "if s[at] > 3 then index += 2 end if end for r = index end f",
            IR.Add, 1, "a count stepped further than the counter",
            Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = mut index: usize = 0 "
            & "if lenof s > 3 then index = 0 end if "
            & "for at in usize(0)..<lenof s do "
            & "if s[at] > 3 then inc index end if end for r = index end f",
            IR.Add, 1, "a count stored twice before the loop", Objective);
         Check_Proved
           ("public f: (s: []u8, n: usize) -> (r: usize) = "
            & "mut index: usize = 0 "
            & "if n > 3 then r = 1 end if "
            & "for k in usize(0)..<lenof s do "
            & "if s[k] > 3 then inc index end if end for "
            & "r = index end f",
            IR.Add, 1, "a counter first stored in another block",
            Objective);
         Check_Proved
           ("public f: (s: []u8) -> (r: usize) = mut index: usize = 0 "
            & "for at in usize(0)..<lenof s do "
            & "while s[at] > 3 do inc index end while end for "
            & "r = index end f",
            IR.Add, 1, "a count stepped again before the counter",
            Objective);
         Check_Proved
           ("public f: (s: []u8, n: usize) -> (r: usize) = "
            & "mut index: usize = 0 mut at: usize = 0 "
            & "while at < n do if s[0] > 3 then inc index end if "
            & "unchecked begin at = at + 2 end unchecked end while "
            & "r = index end f",
            IR.Add, 1, "a counter whose step may wrap bounds nothing",
            Objective);
         --  D2367: a narrowing conversion of a value its bounds hold in
         --  the result's range.
         Check_Proved
           ("public f: (x: usize) -> (r: u8) = r = u8(x & 0xff) end f",
            IR.Conversion, 1, "a value masked to a byte converts to u8",
            Objective);
         Check_Proved
           ("public f: (x: usize) -> (r: u8) = r = u8(x & 0x1ff) end f",
            IR.Conversion, 0, "a value masked to nine bits may not fit u8",
            Objective);
         Check_Proved
           ("public f: (x: i32) -> (r: u8) = r = u8(x & 0x7f) end f",
            IR.Conversion, 0, "a signed value masked may be negative",
            Objective);
         --  D2368: a loop's end copied from a length stored once, in a
         --  block before the copy's, bounds the index into that slice.
         Check_Proved
           ("public f: (s: []u8, n: usize) -> (r: usize) = r = 0 "
            & "u: []u8 = s[n..<lenof s] if n > 3 then r = 1 end if "
            & "for i in usize(0)..<lenof u do r += usize(u[i]) end for "
            & "end f",
            IR.Slice_Address, (if Objective = Opt.Speed then 1 else 0),
            "a copy of a split length stored once bounds the loop",
            Objective);
         --  D5920: a length read through an address and stored is the
         --  same slot's where a block on one way on reads it again, so
         --  the guard on the stored copy bounds the index.
         Check_Proved
           ("holder: type = struct items: []u8 end holder "
            & "public f: (h: holder, i: usize) -> (r: u8) = r = 0 "
            & "n: usize = lenof h.items "
            & "if i < n then r = h.items[i] end if end f",
            IR.Slice_Address, 1,
            "a guard on a stored length bounds the same length read again",
            Objective);
         Check_Proved
           ("holder: type = struct items: []u8 end holder "
            & "touch: () -> none = end touch "
            & "public f: (h: holder, i: usize) -> (r: u8) = r = 0 "
            & "n: usize = lenof h.items "
            & "if i < n then touch() r = h.items[i] end if end f",
            IR.Slice_Address, 0,
            "a call between ends what the slot carries", Objective);
         Check_Proved
           ("holder: type = struct items: []u8 end holder "
            & "public f: (h: holder, i: usize, flag: bool) "
            & "-> (r: u8) = r = 0 n: usize = lenof h.items "
            & "if flag then r = 1 end if "
            & "if i < n then r = h.items[i] end if end f",
            IR.Slice_Address, 0,
            "a block with two ways in carries nothing", Objective);
      end loop;
   end Proved_Checks;

   --  D5920: one demand removes what nothing reads: a sum proved
   --  unchecked, a field read from memory, a function value or an atom
   --  stored in a temporary whose loads went; an atom's own load is
   --  checked against its set and its temporary's load is not.
   procedure Values_Nothing_Reads (Item : in out Landin.Testing.Context);

   procedure Values_Nothing_Reads (Item : in out Landin.Testing.Context) is
      --  The instructions of Op left, only those of an atom set when
      --  Atoms says so.
      procedure Expect
        (Source : String; Op : IR.Opcode; Expected : Natural; Why : String;
         Atoms : Boolean := False);
      procedure Expect
        (Source : String; Op : IR.Opcode; Expected : Natural; Why : String;
         Atoms : Boolean := False)
      is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         Total : Natural := 0;
      begin
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Targets.Linux_X86_64,
            Opt.Speed);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;
         begin
            for I in 1 .. IR.Item_Count (Code) loop
               for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
                  if IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V)) = Op
                    and then
                      (not Atoms
                       or else IR."/="
                         (IR.Atom_Set_Of
                            (Code, IR.Item_Id (I), IR.Value_Id (V)),
                          IR.No_Atom_Set))
                  then
                     Total := Total + 1;
                  end if;
               end loop;
            end loop;
         end;
         Landin.Testing.Check_Equal (Item, Total, Expected, Why);
      end Expect;
   begin
      Expect
        ("public f: (a: u32, b: u32) -> (r: u32) = r = a "
         & "_ = u64(a) + u64(b) end f",
         IR.Add, 0, "a sum proved unchecked that nothing reads goes");
      Expect
        ("public f: (a: u32, b: u32) -> (r: u32) = r = a _ = a + b end f",
         IR.Add, 1, "a sum that may still trap stays");
      Expect
        ("holder: type = struct count: usize end holder "
         & "public f: (inout h: holder) -> (r: usize) = r = 1 "
         & "_ = h.count end f",
         IR.Load_Indirect, 0, "a field read nothing uses goes");
      Expect
        ("free: atom used: atom state: type = free | used "
         & "holder: type = struct s: state end holder "
         & "public f: (inout h: holder) -> (r: usize) = r = 1 "
         & "_ = h.s end f",
         IR.Load_Indirect, 1, "an atom's field read is checked, so it stays");
      Expect
        ("free: atom used: atom dead: atom "
         & "state: type = free | used | dead "
         & "holder: type = struct s: state end holder "
         & "public f: (inout h: holder) -> (r: usize) = r = 0 "
         & "if h.s == free then r = 1 end if end f",
         IR.Load, 0,
         "the atom compared is the value its load checked, not reloaded",
         Atoms => True);
   end Values_Nothing_Reads;

   --  D4740-D4745: checks the operands' bounds prove, each beside a control
   --  one step past the edge, whose check stays.
   procedure Ranged_Checks (Item : in out Landin.Testing.Context) is
      type Objectives is array (Positive range <>) of Opt.Objective;

      --  How many Op instructions the simplification marked: unchecked,
      --  or for a shift, within its width.
      procedure Check_Marked
        (Source : String; Op : IR.Opcode; Expected : Natural; Why : String;
         Objective : Opt.Objective);

      procedure Check_Marked
        (Source : String; Op : IR.Opcode; Expected : Natural; Why : String;
         Objective : Opt.Objective)
      is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         Total : Natural := 0;
      begin
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Landin.Targets.Linux_X86_64,
            Objective);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;
         begin
            for I in 1 .. IR.Item_Count (Code) loop
               if IR.Kind_Of (Code, IR.Item_Id (I)) = IR.Routine then
                  for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
                     if IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V)) = Op
                       and then
                         (if Op in IR.Shift_Left | IR.Shift_Right
                          then IR.Is_Within_Width
                            (Code, IR.Item_Id (I), IR.Value_Id (V))
                          else IR.Is_Unchecked
                            (Code, IR.Item_Id (I), IR.Value_Id (V)))
                     then
                        Total := Total + 1;
                     end if;
                  end loop;
               end if;
            end loop;
         end;
         Landin.Testing.Check_Equal (Item, Total, Expected, Why);
      end Check_Marked;

      Requirement : constant String :=
        "need: (holds: bool) -> none = "
        & "if not holds then compiler.unreachable() end if end need ";
   begin
      for Objective of Objectives'[Opt.Size, Opt.Speed] loop
         --  D4740: a slice's length times its element's size fits a usize.
         Check_Marked
           ("public f: (s: []u64, i: usize, j: usize) -> (r: usize) = "
            & "r = 0 if i < lenof s and j < lenof s then "
            & "r = i + j + usize(s[i] & 1) end if end f",
            IR.Add, 2, "indices of a []u64 add without overflow",
            Objective);
         Check_Marked
           ("public f: (s: []u8, i: usize, j: usize) -> (r: usize) = "
            & "r = 0 if i < lenof s and j < lenof s then "
            & "r = i + j + usize(s[i] & 1) end if end f",
            IR.Add, 0, "indices of a []u8 may not", Objective);
         --  Two varying operands within their bounds.
         Check_Marked
           ("public f: (a: u32, b: u32) -> (r: u32) = "
            & "r = (a & 0xffff) + (b & 0xffff) end f",
            IR.Add, 1, "two masked halves add", Objective);
         Check_Marked
           ("public f: (a: u32, b: u32) -> (r: u32) = "
            & "r = (a & 0xffffffff) + (b & 1) end f",
            IR.Add, 0, "a whole word and one may overflow", Objective);
         --  D4742: a value less its own mask shifted right.
         Check_Marked
           ("public f: (x: u32) -> (r: u32) = "
            & "r = x - ((x >> 1) & 0x55555555) end f",
            IR.Subtract, 1, "x less a part of x shifted right", Objective);
         Check_Marked
           ("public f: (x: u32) -> (r: u32) = "
            & "r = x - ((x << 1) & 0x55555555) end f",
            IR.Subtract, 0, "x less x shifted left may be negative",
            Objective);
         --  D4743: a product of two words widened.
         Check_Marked
           ("public f: (a: i32, b: i32) -> (r: i64) = "
            & "r = -i64(a) * i64(b) end f",
            IR.Multiply, 1, "two words widened multiply", Objective);
         Check_Marked
           ("public f: (a: i32, b: i64) -> (r: i64) = "
            & "r = i64(a) * b end f",
            IR.Multiply, 0, "a word times a double word may not",
            Objective);
         --  D4741: an `if` expression's arms bound what it holds.
         Check_Marked
           ("public f: (a: i32, b: i32, flag: bool) -> (r: i64) = "
            & "w: i64 = if flag then -i64(a) else i64(a) end if "
            & "r = w * i64(b) end f",
            IR.Multiply, 1, "either arm times a word", Objective);
         Check_Marked
           ("public f: (a: i32, b: i32, flag: bool) -> (r: i64) = "
            & "w: i64 = if flag then i64(a) << 1 else i64(a) end if "
            & "r = w * i64(b) end f",
            IR.Multiply, 0, "an arm shifted left bounds nothing",
            Objective);
         --  D4743: a quotient by a constant.
         Check_Marked
           ("public f: (a: u32) -> (r: u32) = r = a / 2 + a / 2 end f",
            IR.Add, 1, "two halves add", Objective);
         Check_Marked
           ("public f: (a: u32) -> (r: u32) = r = a / 2 + a end f",
            IR.Add, 0, "a half and a whole may overflow", Objective);
         --  D4745: a call that returns only when its argument holds.
         Check_Marked
           (Requirement & "public f: (n: u8) -> (r: u8) = "
            & "need(n < 200) r = n + 56 end f",
            IR.Add, 1, "a requirement bounds what follows", Objective);
         Check_Marked
           (Requirement & "public f: (n: u8) -> (r: u8) = "
            & "need(n < 200) r = n + 57 end f",
            IR.Add, 0, "one past the requirement", Objective);
         Check_Marked
           (Requirement & "public f: (n: u8, m: u8) -> (r: u8) = "
            & "need(n < 200 and m > 3) r = n + 55 end f",
            IR.Add, 1, "both sides of a required `and` hold", Objective);
         Check_Marked
           (Requirement & "public f: (n: u8, m: u8) -> (r: u8) = "
            & "need(n < 200 or m > 3) r = n + 55 end f",
            IR.Add, 0, "neither side of a required `or` need hold",
            Objective);
         --  D4744: a shift by an amount below the width.
         Check_Marked
           ("public f: (x: u32, n: u32) -> (r: u32) = r = 0 "
            & "if n < 32 then r = x << n end if end f",
            IR.Shift_Left, 1, "an amount below the width", Objective);
         Check_Marked
           ("public f: (x: u32, n: u32) -> (r: u32) = r = 0 "
            & "if n <= 32 then r = x << n end if end f",
            IR.Shift_Left, 0, "an amount that may be the width", Objective);
         Check_Marked
           ("public f: (x: i32, n: i32) -> (r: i32) = r = 0 "
            & "if n < 32 then r = x >> n end if end f",
            IR.Shift_Right, 0, "a signed amount that may be negative",
            Objective);
      end loop;
   end Ranged_Checks;

   --  D211: impossible comparisons cannot make the proof arithmetic leave
   --  the operand's type, including the Folded boundary at u64'Last.
   --  Neighbouring, reachable comparisons still retain their trap edges.
   procedure Contradictory_Bounds (Item : in out Landin.Testing.Context) is
      Targets : constant array (Positive range <>) of
        Landin.Targets.Target_Facts :=
          [Landin.Targets.Linux_X86_64, Landin.Targets.Cortex_M];
      function Image (Value : Landin.Types.Folded) return String
        is (Ada.Strings.Fixed.Trim
              (Landin.Types.Folded'Image (Value), Ada.Strings.Both));
   begin
      for Target of Targets loop
         for Kind in Landin.Types.Integer_Name loop
            declare
               Name : constant String := Landin.Types.Spelling (Kind);
               --  The two-word bounds exceed the scalar IR fold range.
               Low : constant String :=
                 (case Kind is
                     when Landin.Types.U128 => "0",
                     when Landin.Types.I128 =>
                        "-170141183460469231731687303715884105728",
                     when others =>
                        Image (Landin.Types.Lowest (Kind, Target)));
               High : constant String :=
                 (case Kind is
                     when Landin.Types.U128 =>
                        "340282366920938463463374607431768211455",
                     when Landin.Types.I128 =>
                        "170141183460469231731687303715884105727",
                     when others =>
                        Image (Landin.Types.Highest (Kind, Target)));
               Source : constant String :=
                 "public empty: (a: " & Name & ") -> (r: " & Name & ") = "
                 & "r = 0 if a < " & Low & " then r = a >> 3 end if "
                 & "if a > " & High & " then r = a - 1 end if end empty "
                 & "public low: (a: " & Name & ") -> (r: " & Name & ") = "
                 & "r = 0 if a <= " & Low
                 & " then r = a - 1 end if end low "
                 & "public high: (a: " & Name & ") -> (r: " & Name & ") = "
                 & "r = 0 if a >= " & High
                 & " then r = a + 1 end if end high";
            begin
               for Objective in Opt.Objective loop
                  declare
                     Work : Landin.Stages.Compilation :=
                       Landin.Stages.Create (Target);
                     Checked : Natural := 0;
                  begin
                     Lower (Item, Work, Source);
                     IR.Simplification.Run
                       (Landin.Stages.Code (Work).all, Target, Objective);
                     declare
                        Code : IR.Unit renames
                          Landin.Stages.Code (Work).all;
                     begin
                        IR.Verifier.Verify (Code, Target);
                        --  Only the reachable boundary routines are
                        --  counted; their updates must still trap.
                        for I in 2 .. 3 loop
                           for V in 1 .. IR.Value_Count
                             (Code, IR.Item_Id (I))
                           loop
                              --  Wide updates check the carry or sign
                              --  with a range check after wrapping limb
                              --  arithmetic. Scalar updates trap directly.
                              if (if Landin.Types.Is_Wide (Kind) then
                                     IR.Op_Of
                                       (Code, IR.Item_Id (I), IR.Value_Id (V))
                                       = IR.Range_Check
                                  else IR.Op_Of
                                    (Code, IR.Item_Id (I), IR.Value_Id (V))
                                      in IR.Add | IR.Subtract)
                                and then not IR.Is_Unchecked
                                  (Code, IR.Item_Id (I), IR.Value_Id (V))
                              then
                                 Checked := Checked + 1;
                              end if;
                           end loop;
                        end loop;
                     end;
                     Landin.Testing.Check_Equal
                       (Item, Checked, 2,
                        Name & " retains both reachable boundary traps at "
                        & Opt.Objective'Image (Objective));
                  end;
               end loop;
            end;
         end loop;
      end loop;
   end Contradictory_Bounds;

   --  Lengauer and Tarjan's tree over a hand-made graph with a join, a
   --  loop and an unreached block, then work that stays near-linear over
   --  a ladder whose every rung also jumps to one exit.
   procedure Dominators (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Code : IR.Unit;
      Site : Landin.Provenance.Origin;
   begin
      Lower (Item, Work, "f: () -> none = end f");
      IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
      Site := IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
      declare
         Routine : constant IR.Item_Id := IR.Add_Item
           (Code, IR.Routine, 1, Landin.Types.No_Value, Site);
         Blocks : array (1 .. 7) of IR.Block_Id;
         Condition : IR.Value_Id;
      begin
         for B in Blocks'Range loop
            Blocks (B) := IR.Add_Block
              (Code, Routine, Landin.Resolution.Program_Scope, Site);
         end loop;
         for B in Blocks'Range loop
            IR.Enter (Code, Routine, Blocks (B));
            case B is
               when 1 | 4 =>
                  Condition := IR.Emit_Truth (Code, Routine, True, Site);
                  IR.Emit_Branch
                    (Code, Routine, Condition, Blocks (B + 1),
                     Blocks (B + 2), Site);
               when 2 | 3 | 5 | 7 =>
                  IR.Emit_Jump (Code, Routine, Blocks (4), Site);
               when others =>
                  IR.Emit_Leave (Code, Routine, IR.No_Value, Site);
            end case;
            IR.Leave_Block (Code, Routine);
         end loop;
         declare
            Graph : constant IR.Control_Flow.Graph :=
              IR.Control_Flow.Make (Code, Routine);
            Tree : IR.Dominance.Tree;
            function Up (B : Positive) return IR.Block_Id
              is (IR.Dominance.Immediate (Tree, Blocks (B)));
         begin
            IR.Dominance.Build (Tree, Graph);
            Landin.Testing.Check
              (Item, Up (1) = IR.No_Block and then Up (2) = Blocks (1)
               and then Up (3) = Blocks (1) and then Up (4) = Blocks (1)
               and then Up (5) = Blocks (4) and then Up (6) = Blocks (4)
               and then Up (7) = IR.No_Block
               and then IR.Dominance.Reached (Tree) = 6
               and then IR.Dominance.Position (Tree, Blocks (7)) = 0,
               "each reached block's immediate dominator, none unreached");
            Landin.Testing.Check
              (Item, IR.Dominance.Dominates (Tree, Blocks (4), Blocks (5))
               and then IR.Dominance.Dominates (Tree, Blocks (1), Blocks (1))
               and then not IR.Dominance.Strictly_Dominates
                 (Tree, Blocks (1), Blocks (1))
               and then not IR.Dominance.Dominates
                 (Tree, Blocks (2), Blocks (4))
               and then not IR.Dominance.Dominates
                 (Tree, Blocks (5), Blocks (4))
               and then not IR.Dominance.Dominates
                 (Tree, Blocks (7), Blocks (4)),
               "a join and a loop's back edge dominate nothing past them");
         end;
      end;
      declare
         Rungs : constant := 4096;
         Routine : constant IR.Item_Id := IR.Add_Item
           (Code, IR.Routine, IR.No_Declaration, Landin.Types.No_Value, Site);
         Blocks : array (1 .. Rungs + 1) of IR.Block_Id;
         Condition : IR.Value_Id;
      begin
         for B in Blocks'Range loop
            Blocks (B) := IR.Add_Block
              (Code, Routine, Landin.Resolution.Program_Scope, Site);
         end loop;
         for B in Blocks'Range loop
            IR.Enter (Code, Routine, Blocks (B));
            if B < Rungs then
               Condition := IR.Emit_Truth (Code, Routine, True, Site);
               IR.Emit_Branch
                 (Code, Routine, Condition, Blocks (B + 1),
                  Blocks (Rungs + 1), Site);
            elsif B = Rungs then
               IR.Emit_Jump (Code, Routine, Blocks (1), Site);
            else
               IR.Emit_Leave (Code, Routine, IR.No_Value, Site);
            end if;
            IR.Leave_Block (Code, Routine);
         end loop;
         declare
            Graph : constant IR.Control_Flow.Graph :=
              IR.Control_Flow.Make (Code, Routine);
            Tree : IR.Dominance.Tree;
         begin
            IR.Dominance.Build (Tree, Graph);
            Landin.Testing.Check
              (Item, IR.Dominance.Immediate (Tree, Blocks (Rungs + 1))
                 = Blocks (1)
               and then IR.Dominance.Immediate (Tree, Blocks (Rungs))
                 = Blocks (Rungs - 1)
               and then IR.Dominance.Evaluation_Steps (Tree) <= 4 * Rungs,
               "a long ladder's tree in near-linear evaluation:"
               & Natural'Image (IR.Dominance.Evaluation_Steps (Tree)));
         end;
      end;
   end Dominators;

   function Image (Span : IR.Liveness.Interval) return String is
     (if IR.Liveness.Is_Empty (Span) then "empty"
      else Ada.Strings.Fixed.Trim
             (Natural'Image (Span.First), Ada.Strings.Both)
           & ".." & Ada.Strings.Fixed.Trim
             (Natural'Image (Span.Last), Ada.Strings.Both));

   --  Positions count each block's values in block order from one, the
   --  entry being zero; the comment on each emitted value is its position.
   procedure Slot_Intervals (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Code : IR.Unit;
      Site : Landin.Provenance.Origin;
      Usize : constant Landin.Types.Integer_Name := Landin.Types.Usize;
   begin
      Lower (Item, Work, "f: () -> none = end f");
      IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
      Site := IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
      declare
         --  A parameter, a slot stored and read in one block, one stored
         --  before a branch and read at the join, one never mentioned and
         --  one whose only block writes it before reading it.
         Joined : constant IR.Item_Id := IR.Add_Item
           (Code, IR.Routine, IR.No_Declaration, Landin.Types.No_Value, Site);
         P : constant IR.Slot_Id := IR.Add_Parameter
           (Code, Joined, Usize, IR.No_Declaration, Site);
         S, T, U, W : IR.Slot_Id;
         --  A slot read in a loop's header and written in its body, and one
         --  stored before the loop and read only in its body.
         Looped : constant IR.Item_Id := IR.Add_Item
           (Code, IR.Routine, IR.No_Declaration, Landin.Types.No_Value, Site);
         I, K : IR.Slot_Id;
         Blocks : array (1 .. 4) of IR.Block_Id;
         Number, Condition, Ignore : IR.Value_Id;
      begin
         S := IR.Add_Slot (Code, Joined, Usize, IR.No_Declaration, Site);
         T := IR.Add_Slot (Code, Joined, Usize, IR.No_Declaration, Site);
         U := IR.Add_Slot (Code, Joined, Usize, IR.No_Declaration, Site);
         W := IR.Add_Slot (Code, Joined, Usize, IR.No_Declaration, Site);
         I := IR.Add_Slot (Code, Looped, Usize, IR.No_Declaration, Site);
         K := IR.Add_Slot (Code, Looped, Usize, IR.No_Declaration, Site);

         --  Block 1 branches to the join, block 2, or to block 3, which
         --  jumps back to it; block 3 is laid out after the join, so a
         --  slot live out of it is live past the join's read.
         for B in 1 .. 3 loop
            Blocks (B) := IR.Add_Block
              (Code, Joined, Landin.Resolution.Program_Scope, Site);
         end loop;
         IR.Enter (Code, Joined, Blocks (1));
         Number := IR.Emit_Number (Code, Joined, Usize, 7, False, Site); --  1
         IR.Emit_Store (Code, Joined, S, Number, Site);                --  2
         Number := IR.Emit_Load (Code, Joined, S, Site);               --  3
         IR.Emit_Store (Code, Joined, T, Number, Site);                --  4
         Condition := IR.Emit_Truth (Code, Joined, True, Site);        --  5
         IR.Emit_Branch                                                --  6
           (Code, Joined, Condition, Blocks (2), Blocks (3), Site);
         IR.Leave_Block (Code, Joined);
         IR.Enter (Code, Joined, Blocks (2));
         Ignore := IR.Emit_Load (Code, Joined, T, Site);               --  7
         Ignore := IR.Emit_Load (Code, Joined, P, Site);               --  8
         IR.Emit_Leave (Code, Joined, IR.No_Value, Site);              --  9
         IR.Leave_Block (Code, Joined);
         IR.Enter (Code, Joined, Blocks (3));
         Number := IR.Emit_Number (Code, Joined, Usize, 2, False, Site); --  10
         IR.Emit_Store (Code, Joined, W, Number, Site);                --  11
         Ignore := IR.Emit_Load (Code, Joined, W, Site);               --  12
         IR.Emit_Jump (Code, Joined, Blocks (2), Site);                --  13
         IR.Leave_Block (Code, Joined);

         --  Block 1 enters the loop at its header, block 2, whose body is
         --  block 3 and whose exit is block 4.
         for B in 1 .. 4 loop
            Blocks (B) := IR.Add_Block
              (Code, Looped, Landin.Resolution.Program_Scope, Site);
         end loop;
         IR.Enter (Code, Looped, Blocks (1));
         Number := IR.Emit_Number (Code, Looped, Usize, 0, False, Site); --  1
         IR.Emit_Store (Code, Looped, I, Number, Site);                --  2
         IR.Emit_Store (Code, Looped, K, Number, Site);                --  3
         IR.Emit_Jump (Code, Looped, Blocks (2), Site);                --  4
         IR.Leave_Block (Code, Looped);
         IR.Enter (Code, Looped, Blocks (2));
         Ignore := IR.Emit_Load (Code, Looped, I, Site);               --  5
         Condition := IR.Emit_Truth (Code, Looped, True, Site);        --  6
         IR.Emit_Branch                                                --  7
           (Code, Looped, Condition, Blocks (3), Blocks (4), Site);
         IR.Leave_Block (Code, Looped);
         IR.Enter (Code, Looped, Blocks (3));
         Ignore := IR.Emit_Load (Code, Looped, K, Site);               --  8
         Number := IR.Emit_Number (Code, Looped, Usize, 1, False, Site); --  9
         IR.Emit_Store (Code, Looped, I, Number, Site);                --  10
         IR.Emit_Jump (Code, Looped, Blocks (2), Site);                --  11
         IR.Leave_Block (Code, Looped);
         IR.Enter (Code, Looped, Blocks (4));
         IR.Emit_Leave (Code, Looped, IR.No_Value, Site);              --  12
         IR.Leave_Block (Code, Looped);

         IR.Verifier.Verify (Code, Landin.Stages.Target (Work));
         Landin.Testing.Check_Equal
           (Item, IR.Value_Count (Code, Joined), 13,
            "the joined routine has the positions counted here");
         Landin.Testing.Check_Equal
           (Item, IR.Value_Count (Code, Looped), 12,
            "the looped routine has the positions counted here");
         declare
            Spans : constant IR.Liveness.Interval_Vectors.Vector :=
              IR.Liveness.Slot_Intervals
                (Code, Joined, IR.Control_Flow.Make (Code, Joined));
            function Of_Slot (Slot : IR.Slot_Id) return String
              is (Image (Spans (Positive (Slot))));
         begin
            Landin.Testing.Check_Equal
              (Item, Natural (Spans.Length), 5, "one interval per slot");
            Landin.Testing.Check_Equal
              (Item, Of_Slot (P), "0..13",
               "a parameter is written at entry and stays live through "
               & "the block laid out after its read, which jumps back to it");
            Landin.Testing.Check_Equal
              (Item, Of_Slot (S), "2..3",
               "a slot stored and read in one block lives from the store "
               & "to the load");
            Landin.Testing.Check_Equal
              (Item, Of_Slot (T), "4..13",
               "a slot read at a join covers the end of each predecessor "
               & "it is live out of, past its last reference");
            Landin.Testing.Check_Equal
              (Item, Of_Slot (U), "empty", "an unreferenced slot");
            Landin.Testing.Check_Equal
              (Item, Of_Slot (W), "11..12",
               "a block that writes a slot before reading it does not "
               & "make it live on entry");
         end;
         declare
            Spans : constant IR.Liveness.Interval_Vectors.Vector :=
              IR.Liveness.Slot_Intervals
                (Code, Looped, IR.Control_Flow.Make (Code, Looped));
         begin
            Landin.Testing.Check_Equal
              (Item, Image (Spans (Positive (I))), "2..11",
               "a slot read in a loop's header and written in its body "
               & "is live around the back edge");
            Landin.Testing.Check_Equal
              (Item, Image (Spans (Positive (K))), "3..11",
               "a slot read only in a loop's body is live through the "
               & "rest of the loop");
         end;
      end;
   end Slot_Intervals;

   --  A chain of blocks with every slot stored in the first and loaded in
   --  the last walks back the whole chain for each slot, more edges in
   --  total than the search's budget of 32 per value and block.
   procedure Slot_Interval_Fallback (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Code : IR.Unit;
      Site : Landin.Provenance.Origin;
      Slot_Total : constant := 128;
      Chain : constant := 256;
      --  Block 1 holds a number, a store per slot and a jump; each block
      --  between holds a jump; the last a load per slot and the leave.
      Stored_At : constant := 1;
      Loaded_At : constant := 1 + Slot_Total + 1 + (Chain - 2);
      Value_Total : constant := Loaded_At + Slot_Total + 1;
   begin
      Lower (Item, Work, "f: () -> none = end f");
      IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
      Site := IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
      declare
         Routine : constant IR.Item_Id := IR.Add_Item
           (Code, IR.Routine, IR.No_Declaration, Landin.Types.No_Value, Site);
         Slots : array (1 .. Slot_Total) of IR.Slot_Id;
         Blocks : array (1 .. Chain) of IR.Block_Id;
         Number, Ignore : IR.Value_Id;
         Whole, Precise : Natural := 0;
      begin
         for Slot of Slots loop
            Slot := IR.Add_Slot
              (Code, Routine, Landin.Types.Usize, IR.No_Declaration, Site);
         end loop;
         for B in Blocks'Range loop
            Blocks (B) := IR.Add_Block
              (Code, Routine, Landin.Resolution.Program_Scope, Site);
         end loop;
         for B in Blocks'Range loop
            IR.Enter (Code, Routine, Blocks (B));
            if B = 1 then
               Number := IR.Emit_Number
                 (Code, Routine, Landin.Types.Usize, 1, False, Site);
               for Slot of Slots loop
                  IR.Emit_Store (Code, Routine, Slot, Number, Site);
               end loop;
            end if;
            if B < Chain then
               IR.Emit_Jump (Code, Routine, Blocks (B + 1), Site);
            else
               for Slot of Slots loop
                  Ignore := IR.Emit_Load (Code, Routine, Slot, Site);
               end loop;
               IR.Emit_Leave (Code, Routine, IR.No_Value, Site);
            end if;
            IR.Leave_Block (Code, Routine);
         end loop;
         IR.Verifier.Verify (Code, Landin.Stages.Target (Work));
         Landin.Testing.Check_Equal
           (Item, IR.Value_Count (Code, Routine), Value_Total,
            "the chain has the positions counted here");
         Landin.Testing.Check
           (Item, Slot_Total * (Chain - 1)
                    > 32 * (IR.Value_Count (Code, Routine)
                            + IR.Block_Count (Code, Routine) + 1),
            "the slots' searches together exceed the budget");
         declare
            Spans : constant IR.Liveness.Interval_Vectors.Vector :=
              IR.Liveness.Slot_Intervals
                (Code, Routine, IR.Control_Flow.Make (Code, Routine));
         begin
            for Index in Slots'Range loop
               declare
                  Span : constant IR.Liveness.Interval := Spans (Index);
                  Store : constant Natural := Stored_At + Index;
                  Load : constant Natural := Loaded_At + Index;
               begin
                  Landin.Testing.Check
                    (Item, Span.First <= Store and then Load <= Span.Last,
                     "slot" & Natural'Image (Index) & "'s interval "
                     & Image (Span) & " holds its store at"
                     & Natural'Image (Store) & " and its load at"
                     & Natural'Image (Load));
                  if Span.First = 0 and then Span.Last = Value_Total then
                     Whole := Whole + 1;
                  elsif Span.First = Store and then Span.Last = Load then
                     Precise := Precise + 1;
                  end if;
               end;
            end loop;
            Landin.Testing.Check_Equal
              (Item, Image (Spans (1)),
               Image ((Stored_At + 1, Loaded_At + 1)),
               "the first slot's search finishes within the budget");
            Landin.Testing.Check_Equal
              (Item, Image (Spans (Slot_Total)), Image ((0, Value_Total)),
               "the last slot, past the budget, is given the whole "
               & "routine");
            Landin.Testing.Check_Equal
              (Item, Whole + Precise, Slot_Total,
               "every slot is either exact or given the whole routine:"
               & Natural'Image (Whole) & " whole,"
               & Natural'Image (Precise) & " exact");
         end;
      end;
   end Slot_Interval_Fallback;

   procedure Loop_Depths (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Code : IR.Unit;
      Site : Landin.Provenance.Origin;
   begin
      Lower (Item, Work, "f: () -> none = end f");
      IR.Prepare (Code, Landin.Stages.Meanings (Work).all);
      Site := IR.Origin_Of (Landin.Stages.Code (Work).all, 1);
      declare
         --  Block 2 heads the outer loop, closed by block 5; block 3 heads
         --  the inner one, closed by block 4; block 6 leaves; block 7,
         --  unreachable, jumps into the outer header.
         Routine : constant IR.Item_Id := IR.Add_Item
           (Code, IR.Routine, IR.No_Declaration, Landin.Types.No_Value, Site);
         Blocks : array (1 .. 7) of IR.Block_Id;
         Expected : constant array (Blocks'Range) of Natural :=
           [0, 1, 2, 2, 1, 0, 0];
         Condition : IR.Value_Id;
      begin
         for B in Blocks'Range loop
            Blocks (B) := IR.Add_Block
              (Code, Routine, Landin.Resolution.Program_Scope, Site);
         end loop;
         for B in Blocks'Range loop
            IR.Enter (Code, Routine, Blocks (B));
            case B is
               when 2 | 3 =>
                  Condition := IR.Emit_Truth (Code, Routine, True, Site);
                  IR.Emit_Branch
                    (Code, Routine, Condition, Blocks (B + 1),
                     Blocks (if B = 2 then 6 else 5), Site);
               when 1 | 5 | 7 =>
                  IR.Emit_Jump (Code, Routine, Blocks (2), Site);
               when 4 =>
                  IR.Emit_Jump (Code, Routine, Blocks (3), Site);
               when others =>
                  IR.Emit_Leave (Code, Routine, IR.No_Value, Site);
            end case;
            IR.Leave_Block (Code, Routine);
         end loop;
         declare
            Depths : constant IR.Liveness.Count_Vectors.Vector :=
              IR.Liveness.Loop_Depths (IR.Control_Flow.Make (Code, Routine));
         begin
            Landin.Testing.Check_Equal
              (Item, Natural (Depths.Length), Blocks'Length,
               "one depth per block");
            for B in Blocks'Range loop
               Landin.Testing.Check_Equal
                 (Item, Depths (Positive (Blocks (B))), Expected (B),
                  "block" & Natural'Image (B) & "'s loop depth");
            end loop;
         end;
      end;
   end Loop_Depths;

   procedure Converted
     (Item : in out Landin.Testing.Context;
      Source : String;
      Objective : Opt.Objective;
      Branches, Choices, Constant_Choices : out Natural)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work, Source);
      IR.Simplification.Run
        (Landin.Stages.Code (Work).all, Landin.Targets.Linux_X86_64,
         Objective);
      IR.If_Conversion.Run
        (Landin.Stages.Code (Work).all, Landin.Targets.Linux_X86_64,
         Objective);
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
      begin
         Branches := Count (Code, IR.Branch);
         Choices := Count (Code, IR.Choose);
         Constant_Choices := 0;
         for I in 1 .. IR.Item_Count (Code) loop
            for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
               if IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V))
                    = IR.Choose
                 and then
                   (for all Position in 2 .. 3 =>
                      IR.Op_Of
                        (Code, IR.Item_Id (I),
                         IR.Nth_Operand
                           (Code, IR.Item_Id (I), IR.Value_Id (V), Position))
                      = IR.Number)
               then
                  Constant_Choices := Constant_Choices + 1;
               end if;
            end loop;
         end loop;
      end;
   end Converted;

   --  D338: an `if` whose arms only load, store and compute without a
   --  trap becomes a choice at size and speed, as does a checked count
   --  that only one arm makes; `--optimize none` keeps every branch.
   procedure Choices_From_Computing_Arms
     (Item : in out Landin.Testing.Context)
   is
      procedure Expect
        (Source : String; Choices, Constants : Natural; Why : String);

      procedure Expect
        (Source : String; Choices, Constants : Natural; Why : String)
      is
         Branches, Found, Constant_Found : Natural;
      begin
         for Objective in Opt.Size .. Opt.Speed loop
            Converted
              (Item, Source, Objective, Branches, Found, Constant_Found);
            Landin.Testing.Check
              (Item, Branches = 0 and then Found = Choices
                     and then Constant_Found = Constants,
               Why & " at " & Opt.Objective'Image (Objective)
               & ": branches" & Natural'Image (Branches)
               & ", choices" & Natural'Image (Found)
               & ", of constants" & Natural'Image (Constant_Found));
         end loop;
         Converted
           (Item, Source, Opt.None, Branches, Found, Constant_Found);
         Landin.Testing.Check
           (Item, Branches > 0 and then Found = 0,
            Why & ": none converts nothing");
      end Expect;
   begin
      Expect
        ("public f: (a: i32, b: i32) -> (r: i32) = "
         & "if a < b then r = a else r = b end if end f",
         1, 0, "a minimum chooses between its operands");
      Expect
        ("public f: (a: f64, b: f64) -> (r: u32) = mut n: u32 = 0 "
         & "if a >= b then inc n end if r = n end f",
         1, 1, "a checked count adds a chosen one or zero");
      Expect
        ("public f: (a: f64, b: f64) -> (r: f64) = mut m: f64 = b "
         & "if a < b then m = a * 2.0 - 1.0 end if r = m end f",
         1, 0, "float arithmetic cannot trap");
      Expect
        ("public f: (a: u8, b: u8) -> (r: u8) = mut x: u8 = 0 "
         & "mut y: u8 = 0 if a <> b then x = a +% b y = a ^ b "
         & "else x = 1 end if r = x | y end f",
         2, 0, "each slot an arm stores is chosen");
      Expect
        ("public f: (c: bool, n: usize) -> (r: usize) = mut k: usize = n "
         & "if c then dec k end if r = k end f",
         1, 1, "a checked decrement subtracts a chosen one or zero");
   end Choices_From_Computing_Arms;

   --  D211 lets no trap, call or write move to where its arm did not
   --  run, so an arm with one keeps its branch.  So does an arm whose
   --  condition reads the slot it stores, whose choice would wait on the
   --  value it chose last.
   procedure Branches_Around_Observable_Arms
     (Item : in out Landin.Testing.Context)
   is
      procedure Expect (Source : String; Why : String);

      procedure Expect (Source : String; Why : String) is
         Branches, Choices, Constants : Natural;
      begin
         for Objective in Opt.Size .. Opt.Speed loop
            Converted (Item, Source, Objective, Branches, Choices, Constants);
            Landin.Testing.Check
              (Item, Branches = 1 and then Choices = 0,
               Why & " at " & Opt.Objective'Image (Objective));
         end loop;
      end Expect;
   begin
      Expect
        ("public f: (t: [4]u32, i: usize, c: bool) -> (r: u32) = r = 0 "
         & "if c then r = t[i] end if end f",
         "an index check in an arm");
      Expect
        ("public f: (n: u32, d: u32) -> (r: u32) = r = 0 "
         & "if d > 1 then r = n / d end if end f",
         "a division in an arm");
      Expect
        ("public f: (a: u32, b: u32, c: bool) -> (r: u32) = r = 0 "
         & "if c then r = a + b end if end f",
         "a checked addition that is not the slot's own update");
      Expect
        ("public f: (c: bool, n: u32) -> (r: u32) = mut k: u32 = n "
         & "if c then inc k else k = 0 end if r = k end f",
         "a checked update the other arm also stores");
      Expect
        ("g: () -> (r: u32) = r = 1 end g "
         & "public f: (c: bool) -> (r: u32) = r = 0 "
         & "if c then r = g() end if end f",
         "a call in an arm");
      Expect
        ("public f: (p: ptr mut u32, c: bool) -> none = "
         & "if c then p.val = 1 end if end f",
         "a store through a pointer");
      Expect
        ("public f: (c: bool) -> (r: u32) = mut k: u32 = 0 "
         & "p: ptr mut u32 = addr k if c then k = 1 end if "
         & "r = p.val end f",
         "a store to a slot whose address is taken");
      Expect
        ("public f: (m: u32, s: u32) -> (r: u32) = mut at: u32 = s "
         & "at = at +% 1 if at == m then at = 0 end if r = at end f",
         "a condition read from the slot the arm stores");
   end Branches_Around_Observable_Arms;

   --  D2148: a slot's one constant store reaches the loads its block
   --  strictly dominates, so a `for` loop's constant end is compared as
   --  a constant, and the index the loop bounds is still proved.
   procedure Constant_Slots (Item : in out Landin.Testing.Context) is
   begin
      for Objective in Opt.None .. Opt.Speed loop
         declare
            Work : Landin.Stages.Compilation :=
              Landin.Stages.Create (Landin.Targets.Linux_X86_64);
            Constant_Tests : Natural := 0;
            Proved : Natural := 0;
         begin
            Lower
              (Item, Work,
               "public f: (s: [64]u32) -> (r: u32) = r = 0 "
               & "for i in usize(0)..<64 do r = r +% s[i] end for end f");
            IR.Simplification.Run
              (Landin.Stages.Code (Work).all, Landin.Targets.Linux_X86_64,
               Objective);
            declare
               Code : IR.Unit renames Landin.Stages.Code (Work).all;
            begin
               for I in 1 .. IR.Item_Count (Code) loop
                  for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
                     declare
                        Op : constant IR.Opcode :=
                          IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V));
                     begin
                        if Op = IR.Less_Than
                          and then IR.Op_Of
                            (Code, IR.Item_Id (I),
                             IR.Nth_Operand
                               (Code, IR.Item_Id (I), IR.Value_Id (V), 2))
                            = IR.Number
                        then
                           Constant_Tests := Constant_Tests + 1;
                        elsif Op = IR.Load_Element
                          and then IR.Is_Unchecked
                            (Code, IR.Item_Id (I), IR.Value_Id (V))
                        then
                           Proved := Proved + 1;
                        end if;
                     end;
                  end loop;
               end loop;
            end;
            Landin.Testing.Check_Equal
              (Item, Constant_Tests,
               (if Objective = Opt.None then 0 else 1),
               "the loop's test compares with 64 at "
               & Opt.Objective'Image (Objective));
            Landin.Testing.Check_Equal
              (Item, Proved, (if Objective = Opt.None then 0 else 1),
               "s[i] is still proved at "
               & Opt.Objective'Image (Objective));
         end;
      end loop;
   end Constant_Slots;

   --  D2149: at speed, on a hosted target, a loop's invariant numbers are
   --  made once before it and read from a slot inside it, as far as the
   --  target's registers allow; anything that could trap, or reads a slot
   --  the loop stores, stays.
   procedure Loop_Invariants (Item : in out Landin.Testing.Context) is
      --  Of the first value Op makes in a routine: what makes its operand
      --  at Position, and whether its block is the routine's first.
      procedure Inspect
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Objective : Opt.Objective; Op : IR.Opcode; Position : Positive;
         Operand : out IR.Opcode; In_First : out Boolean);

      procedure Inspect
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Objective : Opt.Objective; Op : IR.Opcode; Position : Positive;
         Operand : out IR.Opcode; In_First : out Boolean)
      is
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
      begin
         Operand := IR.Halt;
         In_First := False;
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Facts, Objective);
         IR.If_Conversion.Run
           (Landin.Stages.Code (Work).all, Facts, Objective);
         IR.Hoisting.Run (Landin.Stages.Code (Work).all, Facts, Objective);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;
         begin
            for I in 1 .. IR.Item_Count (Code) loop
               if IR.Kind_Of (Code, IR.Item_Id (I)) = IR.Routine then
                  for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
                     if IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V)) = Op
                     then
                        if Position <= IR.Operand_Count
                          (Code, IR.Item_Id (I), IR.Value_Id (V))
                        then
                           Operand := IR.Op_Of
                             (Code, IR.Item_Id (I),
                              IR.Nth_Operand
                                (Code, IR.Item_Id (I), IR.Value_Id (V),
                                 Position));
                        end if;
                        In_First := IR.Block_Of
                          (Code, IR.Item_Id (I), IR.Value_Id (V))
                          = IR.First_Block;
                        return;
                     end if;
                  end loop;
               end if;
            end loop;
         end;
      end Inspect;

      procedure Expect_Operand
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Op : IR.Opcode; Position : Positive;
         At_Speed, At_Size : IR.Opcode; Why : String);

      procedure Expect_Operand
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Op : IR.Opcode; Position : Positive;
         At_Speed, At_Size : IR.Opcode; Why : String)
      is
         Found : IR.Opcode;
         In_First : Boolean;
      begin
         Inspect (Facts, Source, Opt.Speed, Op, Position, Found, In_First);
         Landin.Testing.Check
           (Item, Found = At_Speed,
            Why & " at speed: " & IR.Opcode'Image (Found));
         Inspect (Facts, Source, Opt.Size, Op, Position, Found, In_First);
         Landin.Testing.Check
           (Item, Found = At_Size,
            Why & " at size: " & IR.Opcode'Image (Found));
      end Expect_Operand;

      procedure Expect_Moved
        (Source : String; Op : IR.Opcode; Moved : Boolean; Why : String);

      procedure Expect_Moved
        (Source : String; Op : IR.Opcode; Moved : Boolean; Why : String)
      is
         Found : IR.Opcode;
         In_First : Boolean;
      begin
         Inspect
           (Landin.Targets.Linux_Arm64, Source, Opt.Speed, Op, 1, Found,
            In_First);
         Landin.Testing.Check (Item, In_First = Moved, Why);
      end Expect_Moved;

      --  Whether the first Op in a routine reaches its array through an
      --  address slot, at speed for Facts.
      procedure Expect_Address
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Op : IR.Opcode; Expected : Boolean; Why : String);

      procedure Expect_Address
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Op : IR.Opcode; Expected : Boolean; Why : String)
      is
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
         Found : Boolean := False;
         Through : Boolean := False;
      begin
         Lower (Item, Work, Source);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Facts, Opt.Speed);
         IR.Hoisting.Run (Landin.Stages.Code (Work).all, Facts, Opt.Speed);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;
         begin
            for I in 1 .. IR.Item_Count (Code) loop
               if IR.Kind_Of (Code, IR.Item_Id (I)) = IR.Routine then
                  for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
                     if not Found
                       and then IR.Op_Of
                         (Code, IR.Item_Id (I), IR.Value_Id (V)) = Op
                     then
                        Found := True;
                        Through := IR.Reaches_A_Slot
                            (Code, IR.Item_Id (I), IR.Value_Id (V))
                          and then IR.Is_Address
                            (Code, IR.Item_Id (I),
                             IR.Slot_Of
                               (Code, IR.Item_Id (I), IR.Value_Id (V)));
                     end if;
                  end loop;
               end if;
            end loop;
         end;
         Landin.Testing.Check
           (Item, Found and then Through = Expected, Why);
      end Expect_Address;

      --  D6080: how many stores lie outside the routine's first block,
      --  in the loop, at speed for arm64.
      procedure Expect_Loop_Stores
        (Source : String; Expected : Natural; Why : String);

      procedure Expect_Loop_Stores
        (Source : String; Expected : Natural; Why : String)
      is
         Facts : constant Landin.Targets.Target_Facts :=
           Landin.Targets.Linux_Arm64;
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
         Found : Natural := 0;
      begin
         Lower (Item, Work, Source);
         --  Keep the stores whose motion this case isolates.
         IR.Simplification.Run_On_Verified
           (Landin.Stages.Code (Work).all, Facts, Opt.Speed,
            Keep_Locals => True);
         IR.Hoisting.Run (Landin.Stages.Code (Work).all, Facts, Opt.Speed);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;
         begin
            for I in 1 .. IR.Item_Count (Code) loop
               if IR.Kind_Of (Code, IR.Item_Id (I)) = IR.Routine then
                  for V in 1 .. IR.Value_Count (Code, IR.Item_Id (I)) loop
                     if IR.Op_Of (Code, IR.Item_Id (I), IR.Value_Id (V))
                         = IR.Store
                       and then IR.Block_Of
                         (Code, IR.Item_Id (I), IR.Value_Id (V))
                         /= IR.First_Block
                     then
                        Found := Found + 1;
                     end if;
                  end loop;
               end if;
            end loop;
         end;
         Landin.Testing.Check_Equal (Item, Found, Expected, Why);
      end Expect_Loop_Stores;

      Filled : constant String :=
        "public f: (n: u32) -> (r: u32) = mut a: [16]u32 = [of 0] "
        & "for i in usize(0)..<16 do a[i] = n end for r = a[3] end f";
      Summed : constant String :=
        "t: [4]u32 = [1, 2, 3, 4] "
        & "public f: (n: u32) -> (r: u32) = r = n "
        & "for i in usize(0)..<4 do r = r +% t[i] end for end f";
      Scaled : constant String :=
        "public f: (n: u32, x: f64) -> (r: f64) = mut a: f64 = x "
        & "mut i: u32 = 0 while i < n do a = a * 2.0 i = i +% 1 "
        & "end while r = a end f";
      Called : constant String :=
        "g: (x: f64) -> (r: f64) = r = x end g "
        & "public f: (n: u32, x: f64) -> (r: f64) = mut a: f64 = x "
        & "mut i: u32 = 0 while i < n do a = g(a * 2.0) i = i +% 1 "
        & "end while r = a end f";
   begin
      Expect_Operand
        (Landin.Targets.Linux_X86_64, Scaled, IR.Multiply, 2, IR.Load,
         IR.Number, "a float constant is read from a slot in the loop");
      Expect_Operand
        (Landin.Targets.Linux_Arm64, Scaled, IR.Multiply, 2, IR.Load,
         IR.Number, "arm64 moves the float constant too");
      Expect_Operand
        (Landin.Targets.Linux_X86_64, Called, IR.Multiply, 2, IR.Number,
         IR.Number, "x86-64 keeps no float in a register across a call");
      Expect_Operand
        (Landin.Targets.Linux_Arm64, Called, IR.Multiply, 2, IR.Load,
         IR.Number, "arm64 saves d8-d15 across a call");
      Expect_Operand
        (Landin.Targets.Linux_RV64,
         "public f: (n: u32) -> (r: u32) = mut i: u32 = 0 "
         & "while i < 1000 do i = i +% n end while r = i end f",
         IR.Less_Than, 2, IR.Load, IR.Number,
         "RV64 holds a compared constant in a register");
      Expect_Operand
        (Landin.Targets.Linux_X86_64,
         "public f: (n: u32) -> (r: u32) = mut i: u32 = 0 "
         & "while i < 1000 do i = i +% n end while r = i end f",
         IR.Less_Than, 2, IR.Number, IR.Number,
         "x86-64 compares with an immediate");
      Expect_Moved
        ("public f: (n: u32, k: u32) -> (r: u32) = r = 0 mut i: u32 = 0 "
         & "while i < n do r = r +% (k *% 3) i = i +% 1 end while end f",
         IR.Wrapping_Multiply, True,
         "wrapping arithmetic over a slot the loop leaves alone moves");
      Expect_Moved
        ("public f: (n: u32, k: u32) -> (r: u32) = r = 0 mut i: u32 = 0 "
         & "while i < n do r = r +% (k * 3) i = i +% 1 end while end f",
         IR.Multiply, False, "a checked multiplication could trap");
      Expect_Moved
        ("public f: (n: usize, s: []u32) -> (r: usize) = r = 0 "
         & "mut i: usize = 0 while i < n do r = r +% lenof s "
         & "i = i +% 1 end while end f",
         IR.Load_Field, True,
         "a field of a slot the loop does not store moves (D6081)");
      Expect_Loop_Stores
        ("public f: (n: u32, k: u32) -> (r: u32) = r = 0 mut i: u32 = 0 "
         & "while i < n do c: u32 = k if i > 2 then r = r +% c end if "
         & "i = i +% 1 end while end f",
         2, "a store of an invariant before every load moves (D6080)");
      Expect_Loop_Stores
        ("public f: (n: u32, k: u32) -> (r: u32) = r = 0 mut i: u32 = 0 "
         & "while i < n do c: u32 = k *% 3 r = r +% c i = i +% 1 "
         & "end while end f",
         3, "a store of what is computed stays; its value moves (D6080)");
      Expect_Loop_Stores
        ("public f: (n: u32, k: u32) -> (r: u32) = r = 0 mut i: u32 = 0 "
         & "mut c: u32 = 0 while i < n do r = r +% c c = k i = i +% 1 "
         & "end while end f",
         3, "a load before the store reads what the slot held");
      Expect_Loop_Stores
        ("public f: (n: u32, k: u32) -> (r: u32) = r = 0 mut i: u32 = 0 "
         & "mut c: u32 = 0 while i < n do c = k r = r +% c i = i +% 1 "
         & "end while r = r +% c end f",
         4, "a slot read after the loop keeps its store");
      Expect_Moved
        ("public f: (n: u32, k: u32) -> (r: u32) = r = 0 mut i: u32 = 0 "
         & "mut j: u32 = k while i < n do r = r +% (j *% 3) j = j +% 1 "
         & "i = i +% 1 end while end f",
         IR.Wrapping_Multiply, False, "a slot the loop stores varies");
      Expect_Address
        (Landin.Targets.Linux_Arm64, Filled, IR.Store_Element, True,
         "arm64 holds a frame array's address over its loop");
      Expect_Address
        (Landin.Targets.Linux_X86_64, Filled, IR.Store_Element, False,
         "x86-64 indexes a frame array from rbp");
      Expect_Address
        (Landin.Targets.Linux_Arm64, Summed, IR.Load_Element, True,
         "arm64 holds a module array's address over its loop");
      Expect_Address
        (Landin.Targets.Linux_RV64, Summed, IR.Load_Element, False,
         "RV64 measured no better holding an array's address");
   end Loop_Invariants;

   --  D6100: at speed, on a hosted target, an element address whose index
   --  and base an inner loop leaves alone is made once before it, and one
   --  a straight run of blocks made before is read from a slot rather
   --  than formed again; the compiler's address temporaries read the
   --  carrier.  n-body's pair loop: four addresses an iteration become one.
   procedure Element_Addresses (Item : in out Landin.Testing.Context) is
      type Facts_List is array (Positive range <>)
        of Landin.Targets.Target_Facts;

      Pairs : constant String :=
        "p: type = struct a: f64 b: f64 c: f64 end p "
        & "h: (x: f64) -> (r: f64) = r = x * x + 1.0 end h "
        & "public f: (inout s: [4]p, k: f64) -> none = "
        & "first: usize = 0 "
        & "for i in first..<4 do for j in i + 1..<4 do "
        & "d := s[i].a - s[j].a e := h(d) "
        & "s[i].b -= e * s[j].c s[j].b += e * s[i].c "
        & "end for end for end f";

      --  Storage_Address values before and after hoisting, the call to h
      --  inlined first so that the loop's body is three blocks.
      procedure Made
        (Facts : Landin.Targets.Target_Facts; Objective : Opt.Objective;
         Before, After : out Natural);
      procedure Made
        (Facts : Landin.Targets.Target_Facts; Objective : Opt.Objective;
         Before, After : out Natural)
      is
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
         Evidence : Landin.Build_Reports.Report;
      begin
         Lower (Item, Work, Pairs);
         IR.Inlining.Run
           (Landin.Stages.Code (Work).all, Facts, Opt.Speed, Evidence);
         IR.Simplification.Run
           (Landin.Stages.Code (Work).all, Facts, Objective);
         Before := Count (Landin.Stages.Code (Work).all, IR.Storage_Address);
         IR.Hoisting.Run (Landin.Stages.Code (Work).all, Facts, Objective);
         After := Count (Landin.Stages.Code (Work).all, IR.Storage_Address);
      end Made;

      Before, After : Natural;
   begin
      for Facts of Facts_List'
        (Landin.Targets.Linux_X86_64, Landin.Targets.Linux_Arm64,
         Landin.Targets.Linux_RV64)
      loop
         Made (Facts, Opt.Speed, Before, After);
         Landin.Testing.Check_Equal
           (Item, Before, 4,
            "each of the loop's two blocks forms both, on "
            & Landin.Targets.Name (Facts));
         Landin.Testing.Check_Equal
           (Item, After, 2,
            "s[i]'s address made before the inner loop and s[j]'s once in"
            & " it, on " & Landin.Targets.Name (Facts));
         Made (Facts, Opt.Size, Before, After);
         Landin.Testing.Check_Equal
           (Item, After, Before, "at size nothing moves, on "
            & Landin.Targets.Name (Facts));
      end loop;
      declare
         Before_Firmware, After_Firmware : Natural;
      begin
         Made (Landin.Targets.Cortex_M, Opt.Speed, Before_Firmware,
               After_Firmware);
         Landin.Testing.Check_Equal
           (Item, After_Firmware, Before_Firmware,
            "firmware is left alone");
      end;
   end Element_Addresses;

   --  D4780: at speed, on a hosted x86-64 or arm64 target, a counted loop
   --  over slices gets a vector copy in front of it: lanewise operations,
   --  and for a search a test of its lanes.  A reduction, a load an
   --  earlier lane's store could reach, the other objectives and the
   --  other targets keep the scalar loop alone.
   procedure Counted_Loop_Vectors (Item : in out Landin.Testing.Context) is
      function Made
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Objective : Opt.Objective; Op : IR.Opcode) return Natural;

      function Made
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Objective : Opt.Objective; Op : IR.Opcode) return Natural
      is
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
         Evidence : Landin.Build_Reports.Report;
      begin
         Lower (Item, Work, Source);
         IR.Pipeline.Run_On_Verified
           (Landin.Stages.Code (Work).all, Facts,
            (Opt.Default_Options with delta Optimize => Objective),
            Evidence);
         return Count (Landin.Stages.Code (Work).all, Op);
      end Made;

      Axpy : constant String :=
        "public f: (y: []mut f64, a: f64, x: []f64) -> none = "
        & "for i in 0..<lenof y do y[i] = y[i] + a * x[i] end for end f";
      Counted : constant String :=
        "public f: (s: []mut u32) -> none = "
        & "for i in 0..<lenof s do s[i] = s[i] +% 1 end for end f";
      Summed : constant String :=
        "public f: (x: []f64) -> (t: f64) = t = 0.0 "
        & "for i in 0..<lenof x do t = t + x[i] end for end f";
      Search : constant String :=
        "public f: (s: []u8, b: u8) -> (at: usize) = at = 0 "
        & "while at < lenof s do return when s[at] == b inc at end while "
        & "end f";
      Behind : constant String :=
        "public f: (s: []mut u32) -> none = unchecked begin "
        & "for i in usize(1)..<lenof s do s[i] = s[i - 1] end for "
        & "end unchecked end f";
      Ahead : constant String :=
        "public f: (s: []mut u32) -> none = unchecked begin "
        & "for i in usize(1)..<lenof s do s[i - 1] = s[i] end for "
        & "end unchecked end f";
   begin
      Landin.Testing.Check
        (Item, Made (Landin.Targets.Linux_X86_64, Axpy, Opt.Speed,
                     IR.Lanewise) > 0,
         "an axpy runs on lanes at speed on x86-64");
      Landin.Testing.Check
        (Item, Made (Landin.Targets.Linux_Arm64, Axpy, Opt.Speed,
                     IR.Lanewise) > 0,
         "and on arm64");
      Landin.Testing.Check_Equal
        (Item, Made (Landin.Targets.Linux_X86_64, Axpy, Opt.Size,
                     IR.Lanewise), 0, "size keeps the loop scalar");
      Landin.Testing.Check_Equal
        (Item, Made (Landin.Targets.Linux_X86_64, Axpy, Opt.None,
                     IR.Lanewise), 0, "and so does none");
      Landin.Testing.Check_Equal
        (Item, Made (Landin.Targets.Linux_RV64, Counted, Opt.Speed,
                     IR.Lanewise), 0, "RV64 holds no vector");
      Landin.Testing.Check_Equal
        (Item, Made (Landin.Targets.Cortex_M, Counted, Opt.Speed,
                     IR.Lanewise), 0, "nor does Cortex-M");
      Landin.Testing.Check_Equal
        (Item, Made (Landin.Targets.Linux_X86_64, Summed, Opt.Speed,
                     IR.Lanewise), 0,
         "a sum carried from one iteration to the next is not reordered");
      Landin.Testing.Check
        (Item, Made (Landin.Targets.Linux_X86_64, Search, Opt.Speed,
                     IR.Any_Lane) > 0,
         "a search tests its lanes for the first match");
      Landin.Testing.Check_Equal
        (Item, Made (Landin.Targets.Linux_X86_64, Behind, Opt.Speed,
                     IR.Load_Indirect),
         Made (Landin.Targets.Linux_X86_64, Behind, Opt.Size,
               IR.Load_Indirect),
         "a load one element behind the store reads what the lane "
         & "before stored: the loop stays scalar");
      Landin.Testing.Check
        (Item, Made (Landin.Targets.Linux_X86_64, Ahead, Opt.Speed,
                     IR.Load_Indirect)
         > Made (Landin.Targets.Linux_X86_64, Ahead, Opt.Size,
                 IR.Load_Indirect),
         "a load one element ahead of the store reads before any lane "
         & "writes it: the loop has a vector copy");
   end Counted_Loop_Vectors;

   --  D5141: a float's bits read through its own address, and a word read
   --  as a float, are one Bit_Cast at size and speed on x86-64, arm64 and
   --  RV64, no address of the float's slot left; RV64 selects it as one
   --  fmv.  A view read twice, a read of another width, none and the
   --  32-bit targets keep the load through the address.
   procedure Bit_Casts (Item : in out Landin.Testing.Context) is
      function Made
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Objective : Opt.Objective; Op : IR.Opcode) return Natural;

      function Made
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Objective : Opt.Objective; Op : IR.Opcode) return Natural
      is
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
         Evidence : Landin.Build_Reports.Report;
      begin
         Lower (Item, Work, Source);
         IR.Pipeline.Run_On_Verified
           (Landin.Stages.Code (Work).all, Facts,
            (Opt.Default_Options with delta Optimize => Objective),
            Evidence);
         return Count (Landin.Stages.Code (Work).all, Op);
      end Made;

      function Selected (Source : String; Objective : Opt.Objective)
        return String;

      function Selected (Source : String; Objective : Opt.Objective)
        return String
      is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_RV64);
         Evidence : Landin.Build_Reports.Report;
         Assembly : Ada.Strings.Unbounded.Unbounded_String;
         Options : constant Opt.Options :=
           (Optimize => Objective, Specialize => Opt.Off);
      begin
         Lower (Item, Work, Source);
         IR.Pipeline.Run_On_Verified
           (Landin.Stages.Code (Work).all, Landin.Targets.Linux_RV64,
            Options, Evidence);
         Landin.Backend.RiscV.Emit
           (Landin.Stages.Code (Work).all,
            Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all,
            Landin.Stages.Target (Work), Options, Assembly, Evidence);
         return Ada.Strings.Unbounded.To_String (Assembly);
      end Selected;

      HT : constant Character := Character'Val (9);
      type Facts_List is array (1 .. 3) of Landin.Targets.Target_Facts;
      Hosted : constant Facts_List :=
        [Landin.Targets.Linux_X86_64, Landin.Targets.Linux_Arm64,
         Landin.Targets.Linux_RV64];
      Both : constant String :=
        "public bits: (x: f64) -> (b: u64) = "
        & "view: ptr u64 = ptr(usize(addr x)) b = view.val end bits "
        & "public float: (b: u32) -> (x: f32) = "
        & "view: ptr f32 = ptr(usize(addr b)) x = view.val end float";
      Twice : constant String :=
        "public bits: (x: f64) -> (b: u64) = "
        & "view: ptr u64 = ptr(usize(addr x)) b = view.val +% view.val "
        & "end bits";
      Narrow : constant String :=
        "public bits: (x: f64) -> (b: u32) = "
        & "view: ptr u32 = ptr(usize(addr x)) b = view.val end bits";
      Fused : constant String :=
        "public fused: (x: f64, y: f64, z: f64) -> (r: f64) = "
        & "r = compiler.fused_multiply_add(x, y, z) end fused";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            for Facts of Hosted loop
               Landin.Testing.Check_Equal
                 (Item, Made (Facts, Both, Objective, IR.Bit_Cast), 2,
                  "each read is one bit cast on "
                  & Landin.Targets.Name (Facts) & Where);
               Landin.Testing.Check_Equal
                 (Item, Made (Facts, Both, Objective, IR.Place_Address), 0,
                  "and no address of either slot is left on "
                  & Landin.Targets.Name (Facts) & Where);
            end loop;
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Linux_X86_64, Twice, Objective,
                           IR.Bit_Cast), 0,
               "a view read twice keeps its address" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Linux_X86_64, Narrow, Objective,
                           IR.Bit_Cast), 0,
               "a read of another width keeps its address" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Cortex_M, Both, Objective,
                           IR.Bit_Cast), 0,
               "Cortex-M keeps the load through the address" & Where);
            declare
               Text : constant String := Selected (Both, Objective);
               Sum : constant String := Selected (Fused, Objective);
            begin
               Landin.Testing.Check
                 (Item, Ada.Strings.Fixed.Index (Text, HT & "fmv.x.d ") > 0
                        and then Ada.Strings.Fixed.Index
                          (Text, HT & "fmv.w.x ") > 0
                        and then Ada.Strings.Fixed.Index
                          (Sum, HT & "fmadd.d ") > 0,
                  "RV64 moves the bits with fmv and adds with fmadd.d"
                  & Where);
            end;
         end;
      end loop;
      Landin.Testing.Check_Equal
        (Item, Made (Landin.Targets.Linux_X86_64, Both, Opt.None,
                     IR.Bit_Cast), 0,
         "none keeps the load through the address");
   end Bit_Casts;

   --  D4820: the high word of a u64 product written as four products of
   --  32-bit halves is one Multiply_High at size and speed on x86-64,
   --  arm64 and RV64, its sums and products in any order, checked or
   --  wrapping, and none of its steps left behind.  A near miss, the other
   --  objective and the 32-bit targets keep the products.
   procedure High_Products (Item : in out Landin.Testing.Context) is
      function Made
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Objective : Opt.Objective; Op : IR.Opcode) return Natural;

      function Made
        (Facts : Landin.Targets.Target_Facts; Source : String;
         Objective : Opt.Objective; Op : IR.Opcode) return Natural
      is
         Work : Landin.Stages.Compilation := Landin.Stages.Create (Facts);
         Evidence : Landin.Build_Reports.Report;
      begin
         Lower (Item, Work, Source);
         IR.Pipeline.Run_On_Verified
           (Landin.Stages.Code (Work).all, Facts,
            (Opt.Default_Options with delta Optimize => Objective),
            Evidence);
         return Count (Landin.Stages.Code (Work).all, Op);
      end Made;

      --  RV64's, or Facts', assembly for Source at Objective.
      function Selected
        (Source : String; Objective : Opt.Objective;
         Facts : Landin.Targets.Target_Facts := Landin.Targets.Linux_RV64)
         return String;

      function Selected
        (Source : String; Objective : Opt.Objective;
         Facts : Landin.Targets.Target_Facts := Landin.Targets.Linux_RV64)
         return String
      is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Facts);
         Evidence : Landin.Build_Reports.Report;
         Assembly : Ada.Strings.Unbounded.Unbounded_String;
         Options : constant Opt.Options :=
           (Optimize => Objective, Specialize => Opt.Off);
      begin
         Lower (Item, Work, Source);
         IR.Pipeline.Run_On_Verified
           (Landin.Stages.Code (Work).all, Facts, Options, Evidence);
         Landin.Backend.RiscV.Emit
           (Landin.Stages.Code (Work).all,
            Landin.Stages.Meanings (Work).all,
            Landin.Stages.Identities (Work).all,
            Landin.Stages.Target (Work), Options, Assembly, Evidence,
            Level => Landin.Targets.Levels.Default_Level (Facts));
         return Ada.Strings.Unbounded.To_String (Assembly);
      end Selected;

      HT : constant Character := Character'Val (9);
      M : constant String := "0xffffffff";
      --  core/bits' multiply_wide_u64.
      Library : constant String :=
        "public f: (x: u64, y: u64) -> (h: u64) = h = "
        & "(x >> 32) * (y >> 32) + (((x >> 32) * (y & " & M & ") + "
        & "(((x & " & M & ") * (y & " & M & ")) >> 32)) >> 32) + "
        & "(((((x >> 32) * (y & " & M & ") + (((x & " & M & ") * (y & "
        & M & ")) >> 32)) & " & M & ") + (x & " & M & ") * (y >> 32)) "
        & ">> 32) end f";
      --  The same terms the other way round, wrapping.
      T : constant String :=
        "((((x & " & M & ") *% (y & " & M & ")) >> 32) +% (y & " & M
        & ") *% (x >> 32))";
      W : constant String :=
        "((y >> 32) *% (x & " & M & ") +% (" & T & " & " & M & "))";
      Turned : constant String :=
        "public f: (x: u64, y: u64) -> (h: u64) = h = (" & W
        & " >> 32) +% ((" & T & " >> 32) +% (y >> 32) *% (x >> 32)) end f";
      --  A mask one bit short is not a half.
      Short : constant String :=
        "public f: (x: u64, y: u64) -> (h: u64) = h = "
        & "(x >> 32) * (y >> 32) + (((x >> 32) * (y & 0x7fffffff) + "
        & "(((x & 0x7fffffff) * (y & 0x7fffffff)) >> 32)) >> 32) + "
        & "(((((x >> 32) * (y & 0x7fffffff) + (((x & 0x7fffffff) * (y & "
        & "0x7fffffff)) >> 32)) & 0x7fffffff) + (x & 0x7fffffff) * "
        & "(y >> 32)) >> 32) end f";
      --  D7941: the library's formula one width down, u32 operands split
      --  at 16 bits, as core/curve25519's RV32 rows write it.
      N : constant String := "0xffff";
      Narrow : constant String :=
        "public f: (x: u32, y: u32) -> (h: u32) = h = "
        & "(x >> 16) * (y >> 16) + (((x >> 16) * (y & " & N & ") + "
        & "(((x & " & N & ") * (y & " & N & ")) >> 16)) >> 16) + "
        & "(((((x >> 16) * (y & " & N & ") + (((x & " & N & ") * (y & "
        & N & ")) >> 16)) & " & N & ") + (x & " & N & ") * (y >> 16)) "
        & ">> 16) end f";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.RV32, Narrow, Objective,
                           IR.Multiply_High), 1,
               "RV32 forms one from u32 operands" & Where);
            declare
               Text : constant String :=
                 Selected (Narrow, Objective, Landin.Targets.RV32);
            begin
               Landin.Testing.Check
                 (Item, Ada.Strings.Fixed.Count (Text, HT & "mulhu ") = 1
                        and then Ada.Strings.Fixed.Count (Text, HT & "mul ")
                          = 0,
                  "and selects one mulhu from u32 operands" & Where);
            end;
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Cortex_M, Narrow, Objective,
                           IR.Multiply_High), 0,
               "Cortex-M keeps the u32 products" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Linux_X86_64, Narrow, Objective,
                           IR.Multiply_High), 0,
               "and so does x86-64" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Linux_X86_64, Library, Objective,
                           IR.Multiply_High), 1,
               "the library's product is one high product" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Linux_X86_64, Library, Objective,
                           IR.Multiply), 0,
               "and none of its products stays" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Linux_Arm64, Turned, Objective,
                           IR.Multiply_High), 1,
               "its terms in another order and wrapping are one" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Linux_Arm64, Turned, Objective,
                           IR.Wrapping_Multiply), 0,
               "with none of their products left" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Linux_RV64, Library, Objective,
                           IR.Multiply_High), 1,
               "RV64 forms one" & Where);
            declare
               Text : constant String := Selected (Library, Objective);
            begin
               Landin.Testing.Check
                 (Item, Ada.Strings.Fixed.Count (Text, HT & "mulhu ") = 1
                        and then Ada.Strings.Fixed.Count (Text, HT & "mul ")
                          = 0,
                  "and selects one mulhu" & Where);
            end;
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Linux_X86_64, Short, Objective,
                           IR.Multiply_High), 0,
               "a mask one bit short forms none" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Cortex_M, Library, Objective,
                           IR.Multiply_High), 0,
               "Cortex-M keeps the products" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.RV32, Library, Objective,
                           IR.Multiply_High), 0,
               "and so does RV32" & Where);
            Landin.Testing.Check_Equal
              (Item, Made (Landin.Targets.Xtensa, Library, Objective,
                           IR.Multiply_High), 0,
               "and Xtensa" & Where);
         end;
      end loop;
      Landin.Testing.Check_Equal
        (Item, Made (Landin.Targets.Linux_X86_64, Library, Opt.None,
                     IR.Multiply_High), 0, "none keeps the products");
   end High_Products;

   procedure Origins_Bound_And_Cyclic_Join
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "pair: type = struct left: u64 right: u64 end pair "
        & "mut mark: u64 = 0 "
        --  Private recursive relay with no outside seed: Called = True,
        --  so its inout parameter's origin set stays truly empty (not
        --  seeded with Other).  It forwards that empty set to leaf_empty,
        --  which main also calls with a private slot so leaf_empty's
        --  combined Roots are nonempty, isolating line 751's Is_Empty check.
        & "leaf_empty: (value: pair) -> (seen: u64) = "
        & "mark = 1 seen = value.left end leaf_empty "
        & "empty_cycle: (inout p: pair, depth: u64) -> (seen: u64) = "
        & "if depth == 0 then seen = leaf_empty(p) "
        & "else seen = empty_cycle(p, depth - 1) end if "
        & "end empty_cycle "
        & "leaf16: (value: pair) -> (seen: u64) = "
        & "mark = 2 seen = value.left end leaf16 "
        & "relay16: (inout p: pair) -> (seen: u64) = "
        & "seen = leaf16(p) end relay16 "
        & "leaf17: (value: pair) -> (seen: u64) = "
        & "mark = 3 seen = value.left end leaf17 "
        & "relay17: (inout p: pair) -> (seen: u64) = "
        & "seen = leaf17(p) end relay17 "
        & "leaf_cyclic: (value: pair) -> (seen: u64) = "
        & "mark = 4 seen = value.left end leaf_cyclic "
        & "cyclic_a: (inout p: pair, depth: u64) -> (seen: u64) = "
        & "if depth == 0 then seen = leaf_cyclic(p) "
        & "else seen = cyclic_b(p, depth - 1) end if "
        & "end cyclic_a "
        & "cyclic_b: (inout p: pair, depth: u64) -> (seen: u64) = "
        & "if depth == 0 then seen = leaf_cyclic(p) "
        & "else seen = cyclic_a(p, depth - 1) end if "
        & "end cyclic_b "
        & "public main: () -> (code: i32) = "
        & "mut a0: pair = zeroed mut a1: pair = zeroed "
        & "mut a2: pair = zeroed mut a3: pair = zeroed "
        & "mut a4: pair = zeroed mut a5: pair = zeroed "
        & "mut a6: pair = zeroed mut a7: pair = zeroed "
        & "mut a8: pair = zeroed mut a9: pair = zeroed "
        & "mut a10: pair = zeroed mut a11: pair = zeroed "
        & "mut a12: pair = zeroed mut a13: pair = zeroed "
        & "mut a14: pair = zeroed mut a15: pair = zeroed "
        & "mut b0: pair = zeroed mut b1: pair = zeroed "
        & "mut b2: pair = zeroed mut b3: pair = zeroed "
        & "mut b4: pair = zeroed mut b5: pair = zeroed "
        & "mut b6: pair = zeroed mut b7: pair = zeroed "
        & "mut b8: pair = zeroed mut b9: pair = zeroed "
        & "mut b10: pair = zeroed mut b11: pair = zeroed "
        & "mut b12: pair = zeroed mut b13: pair = zeroed "
        & "mut b14: pair = zeroed mut b15: pair = zeroed "
        & "mut b16: pair = zeroed "
        & "mut c0: pair = zeroed "
        & "mut d0: pair = zeroed "
        & "mut total: u64 = 0 "
        & "total = total + leaf_empty(d0) "
        & "total = total + relay16(a0) + relay16(a1) "
        & "+ relay16(a2) + relay16(a3) "
        & "+ relay16(a4) + relay16(a5) "
        & "+ relay16(a6) + relay16(a7) "
        & "+ relay16(a8) + relay16(a9) "
        & "+ relay16(a10) + relay16(a11) "
        & "+ relay16(a12) + relay16(a13) "
        & "+ relay16(a14) + relay16(a15) "
        & "total = total + relay17(b0) + relay17(b1) "
        & "+ relay17(b2) + relay17(b3) "
        & "+ relay17(b4) + relay17(b5) "
        & "+ relay17(b6) + relay17(b7) "
        & "+ relay17(b8) + relay17(b9) "
        & "+ relay17(b10) + relay17(b11) "
        & "+ relay17(b12) + relay17(b13) "
        & "+ relay17(b14) + relay17(b15) "
        & "+ relay17(b16) "
        & "total = total + cyclic_a(c0, 3) "
        & "code = i32(total + mark) end main";
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work, Source);
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;

         function Named (Spelling : String) return IR.Item_Id;
         function Named (Spelling : String) return IR.Item_Id is
         begin
            for Which in 1 .. IR.Item_Count (Code) loop
               declare
                  Id : constant IR.Item_Id := IR.Item_Id (Which);
               begin
                  if IR.Declares (Code, Id) /= IR.No_Declaration
                    and then Landin.Source.Names.Spelling
                      (Landin.Stages.Identities (Work).all,
                       Landin.Resolution.Name_Of
                         (Landin.Stages.Meanings (Work).all,
                          IR.Declares (Code, Id))) = Spelling
                  then
                     return Id;
                  end if;
               end;
            end loop;
            raise Landin.Compiler_Defect with "missing item " & Spelling;
         end Named;

         function Fenced (Spelling : String) return Boolean
           is (IR.Testing_Support.Is_Parameter_Fenced
                 (Code, Named (Spelling),
                  IR.Nth_Parameter (Code, Named (Spelling), 1)));

         function In_Place (Spelling : String) return Boolean
           is (IR.In_Place_Home
                 (Code, Named (Spelling),
                  IR.Nth_Parameter (Code, Named (Spelling), 1))
               /= IR.No_Slot);
      begin
         Landin.Testing.Check
           (Item, not Fenced ("leaf_empty"),
            "empty origin argument from unseeded cycle prevents fencing");
         Landin.Testing.Check
           (Item, Fenced ("leaf16"),
            "16 distinct private origins stay within bound and are fenced");
         Landin.Testing.Check
           (Item, not Fenced ("leaf17"),
            "17 distinct private origins overflow bound and are not fenced");
         Landin.Testing.Check
           (Item, Fenced ("leaf_cyclic"),
            "mutually recursive cyclic join converges and fences");

         IR.In_Place.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
         Landin.Testing.Check
           (Item, IR.Verifier.Check (Code).Kind = IR.Verifier.Nothing_Wrong,
            "origins bound and cyclic join verifies");
         Landin.Testing.Check
           (Item, not In_Place ("leaf_empty"),
            "empty origin argument prevents in-place parameter reading");
         Landin.Testing.Check
           (Item, In_Place ("leaf16"),
            "16 distinct private origins read in place");
         Landin.Testing.Check
           (Item, not In_Place ("leaf17"),
            "17 distinct private origins keep copy");
         Landin.Testing.Check
           (Item, In_Place ("leaf_cyclic"),
            "seeded cyclic join reads in place");
      end;
   end Origins_Bound_And_Cyclic_Join;

   procedure Compaction_Removing_Nothing
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "helper: (x: u64, y: u64) -> (out: u64) = "
        & "if x < y then out = x + y else out = x - y end if end helper "
        & "public main: () -> (code: i32) = "
        & "mut i: u64 = 0 mut sum: u64 = 0 "
        & "loop do if i == 5 then break end if "
        & "sum = sum + helper(i, 3) i = i + 1 end loop "
        & "code = i32(sum) end main";
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work, Source);
      declare
         Before : constant String := Text (Work);
      begin
         IR.Testing_Support.Compact_Keep_All (Landin.Stages.Code (Work).all);
         Landin.Testing.Check
           (Item,
            IR.Verifier.Check (Landin.Stages.Code (Work).all).Kind
              = IR.Verifier.Nothing_Wrong,
            "compaction that removes nothing verifies");
         Landin.Testing.Check_Equal
           (Item, Text (Work), Before,
            "compaction that removes nothing leaves the IR unchanged");
      end;
   end Compaction_Removing_Nothing;

   procedure Register (Into : in out Landin.Testing.Registry) is
   begin
      Landin.Testing.Register
        (Into, "ir opt", "constant slots", Constant_Slots'Access);
      Landin.Testing.Register
        (Into, "ir opt", "loop invariants", Loop_Invariants'Access);
      Landin.Testing.Register
        (Into, "ir opt", "counted loops run on vector lanes",
         Counted_Loop_Vectors'Access);
      Landin.Testing.Register
        (Into, "ir opt", "high products", High_Products'Access);
      Landin.Testing.Register
        (Into, "ir opt", "bit casts", Bit_Casts'Access);
      Landin.Testing.Register
        (Into, "ir opt", "memory events", Memory_Events'Access);
      Landin.Testing.Register
        (Into, "ir opt", "in-place parameters", In_Place_Parameters'Access);
      Landin.Testing.Register
        (Into, "ir opt", "aggregates read where they lie",
         Read_Where_They_Lie'Access);
      Landin.Testing.Register
        (Into, "ir opt", "exposure traversal keeps references",
         Exposure_Traversal_Keeps_References'Access);
      Landin.Testing.Register
        (Into, "ir opt", "template counts are independent",
         Template_Counts_Are_Independent'Access);
      Landin.Testing.Register
        (Into, "ir opt", "dead function addresses",
         Dead_Function_Addresses'Access);
      Landin.Testing.Register
        (Into, "ir opt", "partial dispatch reports remaining calls",
         Partial_Dispatch_Reports_Remaining_Calls'Access);
      Landin.Testing.Register
        (Into, "ir opt", "measurement dumps name their types",
         Measurement_Dumps_Name_Their_Types'Access);
      Landin.Testing.Register
        (Into, "ir opt", "constant shifts", Constant_Shifts'Access);
      Landin.Testing.Register
        (Into, "ir opt", "effect preservation", Effect_Preservation'Access);
      Landin.Testing.Register
        (Into, "ir opt", "block value numbering",
         Block_Value_Numbering'Access);
      Landin.Testing.Register
        (Into, "ir opt", "bitwise identities", Bitwise_Identities'Access);
      Landin.Testing.Register
        (Into, "ir opt", "forwarding through writes",
         Forwarding_Through_Writes'Access);
      Landin.Testing.Register
        (Into, "ir opt", "overwritten local stores",
         Overwritten_Local_Stores'Access);
      Landin.Testing.Register
        (Into, "ir opt", "scalar replacement", Scalar_Replacement'Access);
      Landin.Testing.Register
        (Into, "ir opt", "static dispatch", Static_Dispatch'Access);
      Landin.Testing.Register
        (Into, "ir opt", "dropped table return source",
         Dropped_Table_Return_Source'Access);
      Landin.Testing.Register
        (Into, "ir opt", "exposed evidence", Exposed_Evidence'Access);
      Landin.Testing.Register
        (Into, "ir opt", "raw any", Raw_Any'Access);
      Landin.Testing.Register
        (Into, "ir opt", "incoming evidence", Incoming_Evidence'Access);
      Landin.Testing.Register
        (Into, "ir opt", "assembly output aliases",
         Assembly_Output_Aliases'Access);
      Landin.Testing.Register
        (Into, "ir opt", "forwarded evidence chain",
         Forwarded_Evidence_Chain'Access);
      Landin.Testing.Register
        (Into, "ir opt", "instance costs", Instance_Costs'Access);
      Landin.Testing.Register
        (Into, "ir opt", "sparse instance items",
         Sparse_Instance_Items'Access);
      Landin.Testing.Register
        (Into, "ir opt", "large graph", Large_Graph'Access);
      Landin.Testing.Register
        (Into, "ir opt", "scalar boundaries", Scalar_Boundaries'Access);
      Landin.Testing.Register
        (Into, "ir opt", "policy boundaries", Policy_Boundaries'Access);
      Landin.Testing.Register
        (Into, "ir opt", "cyclic islands", Cyclic_Islands'Access);
      Landin.Testing.Register
        (Into, "ir opt", "module constants", Module_Constants'Access);
      Landin.Testing.Register
        (Into, "ir opt", "proved checks", Proved_Checks'Access);
      Landin.Testing.Register
        (Into, "ir opt", "checks proved by ranges", Ranged_Checks'Access);
      Landin.Testing.Register
        (Into, "ir opt", "values nothing reads", Values_Nothing_Reads'Access);
      Landin.Testing.Register
        (Into, "ir opt", "contradictory bounds", Contradictory_Bounds'Access);
      Landin.Testing.Register
        (Into, "ir opt", "dominators", Dominators'Access);
      Landin.Testing.Register
        (Into, "ir opt", "element addresses made once",
         Element_Addresses'Access);
      Landin.Testing.Register
        (Into, "ir opt", "slot intervals", Slot_Intervals'Access);
      Landin.Testing.Register
        (Into, "ir opt", "slot interval fallback",
         Slot_Interval_Fallback'Access);
      Landin.Testing.Register
        (Into, "ir opt", "loop depths", Loop_Depths'Access);
      Landin.Testing.Register
        (Into, "ir opt",
         "if-conversion chooses between arms that only compute",
         Choices_From_Computing_Arms'Access);
      Landin.Testing.Register
        (Into, "ir opt",
         "if-conversion keeps a branch whose arm could be observed",
         Branches_Around_Observable_Arms'Access);
      Landin.Testing.Register
        (Into, "ir opt", "origins bound and cyclic join",
         Origins_Bound_And_Cyclic_Join'Access);
      Landin.Testing.Register
        (Into, "ir opt", "compaction that removes nothing",
         Compaction_Removing_Nothing'Access);
   end Register;
end Landin.Tests.IR_Optimization_Suite;
