with Ada.Containers.Hashed_Maps;
with Ada.Containers.Ordered_Sets;
with Ada.Containers.Vectors;
with Ada.Finalization;
with Ada.Unchecked_Deallocation;
with Landin.Layouts;
with Landin.Machine;
with Landin.Backend.Placement;
with Landin.IR.Shape_Measurement;
with Landin.Memory;
with Landin.Provenance;
with Landin.Packed;
with Landin.Targets.Packed;
with Ada.Strings.Fixed;

with Landin.Targets.Capabilities;

with Landin.Backend.C_ABI;
with Landin.Backend.COFF;
with Landin.Backend.ELF;
with Landin.Backend.Entry_Point;
with Landin.Backend.Reciprocals;
with Landin.Backend.Trap_Reports;
with Landin.Backend.Work_Arrays;
with Landin.Backend.X86_64.Allocation;
with Landin.Backend.X86_64.Codeview;
with Landin.Backend.X86_64.Dwarf;
with Landin.Backend.X86_64.Machine;
with Landin.Targets.Layouts;
with Landin.Types;

package body Landin.Backend.X86_64 is

   use type Landin.Targets.Target_Facts;
   use type Landin.Machine.Convention;
   use type Landin.Targets.Capabilities.Backend_Kind;
   use type Landin.Targets.Capabilities.Hosted_System;
   use type Landin.Layouts.Policy;

   package Unbounded renames Ada.Strings.Unbounded;

   use type Landin.Optimization.Objective;
   use type Allocation.Location_Kind;
   use type Dwarf.Plan_Access;
   use type Dwarf.Frame_Access;
   use type Landin.Backend.C_ABI.Eightbyte_Class;
   use type Landin.Source.Names.Name_Id;
   use type Landin.Targets.Bit_Width;
   use type Landin.Targets.Byte_Count;
   use type Landin.Targets.Scalar_Size;
   use type Landin.IR.Atom_Set_Id;
   use type Landin.IR.Block_Id;
   use type Landin.IR.Declaration_Id;
   use type Landin.IR.Item_Kind;
   use type Landin.IR.Item_Id;
   use type Landin.IR.Nominal_Type_Id;
   use type Landin.IR.Opcode;
   use type Landin.IR.Parameter_Convention;
   use type Landin.IR.Signature_Id;
   use type Landin.IR.Slot_Id;
   use type Landin.IR.Value_Id;
   use type Landin.Panics.Kind;
   use type Landin.IR.Element_Total;
   use type Landin.IR.Field_Image_Form;
   use type Landin.IR.Field_Shape_Kind;
   use type Landin.Types.Folded;
   use type Landin.Types.Magnitude;
   use type Landin.Types.Type_Kind;

   LF : constant Character := Character'Val (10);

   --  `Image` leads with a blank for a non-negative number and assembly
   --  is bytes, so the blank is a byte.  Landin.IR.Dump's trim, for the
   --  same reason.
   function Trimmed (Value : String) return String
     is (Ada.Strings.Fixed.Trim (Value, Ada.Strings.Both));

   subtype Held_Size is Landin.Targets.Scalar_Size
     range Landin.Targets.Byte_1 .. Landin.Targets.Byte_8;

   --  A datum's value, held as the bit pattern the target will store.  A
   --  module value is folded rather than run [1940].  Checking already
   --  folded with target facts to validate it; this backend folds the
   --  verified scalar datum instructions to make the stored image.
   --
   --  The widest enabled type is 64 bits, so one modular type covers every
   --  fold and narrower ones are masked back to their own width after each
   --  operation.  This asks the host nothing: the modulus is written out,
   --  exactly as `Landin.Types.Folded`'s bound is.
   type Pattern is mod 2 ** 64;

   function Mask
     (Value : Pattern; Bits : Landin.Targets.Bit_Width) return Pattern
     is (if Bits >= 64 then Value
         else Value and (2 ** Natural (Bits) - 1));

   --  Whether a pattern's top bit is set at that width, which for a signed
   --  type is what makes it negative.
   function Is_Negative
     (Value : Pattern; Bits : Landin.Targets.Bit_Width) return Boolean
     is ((Value and 2 ** (Natural (Bits) - 1)) /= 0);

   --  A number read as the pattern the target stores, and back again.  A
   --  fold works in numbers, because a module value has no moment in which
   --  to trap [1460] and so the whole expression is worked out before any
   --  type is asked to hold it; these two are for the operators that are
   --  about a width rather than about a number -- the wrapping forms, the
   --  bitwise set and the shifts.
   function To_Pattern
     (Value : Landin.Types.Folded;
      Bits  : Landin.Targets.Bit_Width) return Pattern
     is (if Value < 0
         then Mask (0 - Pattern (-Value), Bits)
         else Mask (Pattern (Value), Bits));

   function As_Number
     (Value  : Pattern;
      Bits   : Landin.Targets.Bit_Width;
      Signed : Boolean) return Landin.Types.Folded
     is (if Signed and then Is_Negative (Value, Bits)
         then -Landin.Types.Folded (Mask (0 - Value, Bits))
         else Landin.Types.Folded (Value));

   --  How wide a fold works at.  `Landin.Types.Width` answers for the
   --  enabled integers only, and a bool is [1870]'s zero or one in the byte
   --  `Landin.Backend` gives it, so it folds at that byte's width.
   function Fold_Width
     (Kind : Landin.Types.Scalar_Name;
      Facts : Landin.Targets.Target_Facts) return Landin.Targets.Bit_Width
     is (if Kind in Landin.Types.Integer_Name
         then Landin.Types.Width (Landin.Types.Integer_Name (Kind), Facts)
         else 8);

   --  The suffix that makes an instruction operate at one width, and the
   --  accumulator named at that width.  One accumulator is all this shape
   --  needs; see the header.
   function Suffix (Size : Held_Size) return String
     is (case Size is
            when Landin.Targets.Byte_1 => "b",
            when Landin.Targets.Byte_2 => "w",
            when Landin.Targets.Byte_4 => "l",
            when Landin.Targets.Byte_8 => "q");

   function Accumulator (Size : Held_Size) return String
     is (case Size is
            when Landin.Targets.Byte_1 => "%al",
            when Landin.Targets.Byte_2 => "%ax",
            when Landin.Targets.Byte_4 => "%eax",
            when Landin.Targets.Byte_8 => "%rax");

   --  The condition code that holds when Condition does not.
   function Inverse_Condition (Condition : String) return String
     is (if Condition = "e" then "ne"
         elsif Condition = "ne" then "e"
         elsif Condition = "l" then "ge"
         elsif Condition = "le" then "g"
         elsif Condition = "g" then "le"
         elsif Condition = "ge" then "l"
         elsif Condition = "b" then "ae"
         elsif Condition = "be" then "a"
         elsif Condition = "a" then "be"
         elsif Condition = "ae" then "b"
         else raise Landin.Compiler_Defect with "unknown branch condition");

   --  A general register's 32-bit name, or "" for anything else: memory,
   --  an immediate, an XMM register or `%ah`, which has none.
   function Doubleword (Register : String) return String
     is (if Register'Length >= 4
           and then Register (Register'First .. Register'First + 1) = "%r"
           and then Register (Register'First + 2) in '0' .. '9'
         then (if Register (Register'Last) in 'b' | 'w' | 'd'
               then Register (Register'First .. Register'Last - 1) & "d"
               else Register & "d")
         elsif Register in "%al" | "%ax" | "%eax" | "%rax" then "%eax"
         elsif Register in "%bl" | "%bx" | "%ebx" | "%rbx" then "%ebx"
         elsif Register in "%cl" | "%cx" | "%ecx" | "%rcx" then "%ecx"
         elsif Register in "%dl" | "%dx" | "%edx" | "%rdx" then "%edx"
         elsif Register in "%sil" | "%si" | "%esi" | "%rsi" then "%esi"
         elsif Register in "%dil" | "%di" | "%edi" | "%rdi" then "%edi"
         else "");

   --  The internal scalar convention uses the System V integer registers
   --  in their ordinary order, then one eight-byte stack slot per remaining
   --  argument.  C's complete classification is the C boundary's; this is
   --  only the scalar convention the enabled Landin kernel needs.  Naming
   --  the prefix once keeps caller and callee placement in agreement.
   Register_Arguments : constant := 6;

   function Argument_Register
     (Index : Positive; Size : Held_Size) return String
     is (case Index is
            when 1 =>
              (case Size is
                  when Landin.Targets.Byte_1 => "%dil",
                  when Landin.Targets.Byte_2 => "%di",
                  when Landin.Targets.Byte_4 => "%edi",
                  when Landin.Targets.Byte_8 => "%rdi"),
            when 2 =>
              (case Size is
                  when Landin.Targets.Byte_1 => "%sil",
                  when Landin.Targets.Byte_2 => "%si",
                  when Landin.Targets.Byte_4 => "%esi",
                  when Landin.Targets.Byte_8 => "%rsi"),
            when 3 =>
              (case Size is
                  when Landin.Targets.Byte_1 => "%dl",
                  when Landin.Targets.Byte_2 => "%dx",
                  when Landin.Targets.Byte_4 => "%edx",
                  when Landin.Targets.Byte_8 => "%rdx"),
            when 4 =>
              (case Size is
                  when Landin.Targets.Byte_1 => "%cl",
                  when Landin.Targets.Byte_2 => "%cx",
                  when Landin.Targets.Byte_4 => "%ecx",
                  when Landin.Targets.Byte_8 => "%rcx"),
            when 5 =>
              (case Size is
                  when Landin.Targets.Byte_1 => "%r8b",
                  when Landin.Targets.Byte_2 => "%r8w",
                  when Landin.Targets.Byte_4 => "%r8d",
                  when Landin.Targets.Byte_8 => "%r8"),
            when 6 =>
              (case Size is
                  when Landin.Targets.Byte_1 => "%r9b",
                  when Landin.Targets.Byte_2 => "%r9w",
                  when Landin.Targets.Byte_4 => "%r9d",
                  when Landin.Targets.Byte_8 => "%r9"),
            when others =>
              raise Compiler_Defect
                with "an argument register index is outside its ABI run");

   Stack_Argument_Bytes : constant Landin.Targets.Byte_Count := 8;

   function Native_Argument_Bytes
     (Count : Natural;
      Facts : Landin.Targets.Target_Facts;
      Maximum : Landin.Targets.Byte_Count := 16#7fff_ffff#)
      return Landin.Targets.Byte_Count
   is
   begin
      if Count <= Register_Arguments then
         return 0;
      elsif Landin.Targets.Byte_Count (Count - Register_Arguments)
        > Maximum / Stack_Argument_Bytes
      then
         raise Stack_Limit_Exceeded with
           "internal arguments exceed the stack budget";
      end if;
      return Stack_Align
        (Landin.Targets.Byte_Count (Count - Register_Arguments)
         * Stack_Argument_Bytes,
         Landin.Targets.Stack_Alignment (Facts), Maximum);
   end Native_Argument_Bytes;

   ------------------------------------------------------------------
   --  Text
   ------------------------------------------------------------------

   function Frame_Is_Addressable
     (Of_Unit : Landin.IR.Unit;
      Item    : Landin.IR.Item_Id;
      Facts   : Landin.Targets.Target_Facts) return Boolean
   is (Frame_Is_Addressable
         (Of_Unit, Item, Facts, Landin.Optimization.Reference_Options));

   function Frame_Is_Addressable
     (Of_Unit : Landin.IR.Unit;
      Item    : Landin.IR.Item_Id;
      Facts   : Landin.Targets.Target_Facts;
      Options : Landin.Optimization.Options) return Boolean
   is
      Largest_Displacement : constant Landin.Targets.Byte_Count :=
        2 ** 31 - 1;
      Layout : Frame;
   begin
      if Landin.IR.Is_External (Of_Unit, Item) then
         return True;
      end if;
      --  Only emission plans the frame; preflight plans it only when the
      --  reference frame cannot show it addressable.
      if Landin.Backend.Frame_Bound
        (Of_Unit, Item, Facts, Largest_Displacement,
         Allocation.Register_Set'Length) > Largest_Displacement
      then
         Layout := Allocation.Frame_For
           (Of_Unit, Item, Facts,
            Allocation.Make (Of_Unit, Item, Facts, Options), Options,
            Largest_Displacement);
         if Extent (Layout) > Largest_Displacement then
            return False;
         end if;
      end if;
      if Landin.IR.Signature_Of (Of_Unit, Item) /= Landin.IR.No_Signature
        and then Landin.IR.Signature_Uses_C_ABI
          (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item))
      then
         if C_ABI.Signature_Plan
           (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item), Facts,
            Largest_Displacement - 16).Stack_Bytes
             > Largest_Displacement - 16
         then
            return False;
         end if;
      elsif Native_Argument_Bytes
        (Landin.IR.Parameter_Count (Of_Unit, Item), Facts,
         Largest_Displacement - 16) > Largest_Displacement - 16
      then
         return False;
      end if;
      --  C passes MEMORY arguments inline rather than as Landin addresses.
      --  A huge module object can therefore fit this frame while its outgoing
      --  stack area cannot be encoded by the baseline displacement form.
      for Index in 1 .. Landin.IR.Value_Count (Of_Unit, Item) loop
         declare
            Value : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Index);
            Op : constant Landin.IR.Opcode :=
              Landin.IR.Op_Of (Of_Unit, Item, Value);
         begin
            if Op in Landin.IR.Call | Landin.IR.Indirect_Call then
               declare
                  Signature : constant Landin.IR.Signature_Id :=
                    (if Op = Landin.IR.Indirect_Call
                     then Landin.IR.Call_Signature (Of_Unit, Item, Value)
                     else Landin.IR.Signature_Of
                       (Of_Unit, Landin.IR.Callee_Of (Of_Unit, Item, Value)));
               begin
                  if Landin.IR.Signature_Uses_C_ABI (Of_Unit, Signature) then
                     if C_ABI.Call_Plan
                       (Of_Unit, Item, Value, Facts,
                        Largest_Displacement).Stack_Bytes
                          > Largest_Displacement
                     then
                        return False;
                     end if;
                  elsif Native_Argument_Bytes
                    (Landin.IR.Operand_Count (Of_Unit, Item, Value)
                     - (if Op = Landin.IR.Indirect_Call then 1 else 0),
                     Facts, Largest_Displacement) > Largest_Displacement
                  then
                     return False;
                  end if;
               end;
            end if;
         end;
      end loop;
      return True;
   exception
      when Stack_Limit_Exceeded =>
         --  Only expected stack-budget exhaustion is a capability answer.
         --  Allocation, shape and ABI invariant failures must stay visible.
         return False;
   end Frame_Is_Addressable;

   function Text
     (Of_Unit  : Landin.IR.Unit;
      Meanings : Landin.Resolution.Table;
      Names    : Landin.Source.Names.Table;
      Facts    : Landin.Targets.Target_Facts;
      Hosted_Entry : Landin.IR.Item_Id := Landin.IR.No_Item) return String
   is (Text (Of_Unit, Meanings, Names, Facts,
             Landin.Optimization.Reference_Options, Hosted_Entry));

   function Text
     (Of_Unit  : Landin.IR.Unit;
      Meanings : Landin.Resolution.Table;
      Names    : Landin.Source.Names.Table;
      Facts    : Landin.Targets.Target_Facts;
      Options  : Landin.Optimization.Options;
      Hosted_Entry : Landin.IR.Item_Id := Landin.IR.No_Item) return String
   is
      Assembly : Unbounded.Unbounded_String;
      Report : Landin.Build_Reports.Report;
   begin
      Emit (Of_Unit, Meanings, Names, Facts, Options, Assembly, Report,
            Hosted_Entry);
      return Unbounded.To_String (Assembly);
   end Text;

   --  Per-routine scratch of Emit's.  Instantiated here, once, rather than
   --  in each routine's emission: every instance elaborates a controlled
   --  type, and registering a tagged type per routine is not free.
   package Use_Buffers is new Work_Arrays (Natural, Use_Counts, 0);

   --  A failed check's trap is laid out after the routine's body, so a
   --  passing check falls through instead of branching over it.  One trap
   --  serves every guard of one operation and kind: D232 gives those
   --  guards one site.
   type Pending_Trap is record
      Value : Landin.IR.Value_Id;
      Reason : Landin.Panics.Kind;
   end record;
   package Trap_Vectors is new Ada.Containers.Vectors
     (Positive, Pending_Trap);

   --  The memory operands Emit's folded addresses are read through.
   package Operand_Vectors is new Ada.Containers.Vectors
     (Positive, Unbounded.Unbounded_String, Unbounded."=");

   procedure Emit
     (Of_Unit  : Landin.IR.Unit;
      Meanings : Landin.Resolution.Table;
      Names    : Landin.Source.Names.Table;
      Facts    : Landin.Targets.Target_Facts;
      Options  : Landin.Optimization.Options;
      Assembly : out Unbounded.Unbounded_String;
      Report   : in out Landin.Build_Reports.Report;
      Hosted_Entry : Landin.IR.Item_Id := Landin.IR.No_Item;
      Debug : access constant Landin.Debugging.Information := null;
      Panic : access constant Landin.Panics.Plan := null;
      Level : Landin.Targets.Levels.Feature_Level :=
        Landin.Targets.Levels.Default_Level (Landin.Targets.Linux_X86_64))
   is
      --  D255: x86-64-v3's BMI2 shifts by any register, so a variable
      --  shift at 32 or 64 bits needs neither %cl nor its operand loaded.
      Has_BMI2 : constant Boolean :=
        Landin.Targets.Levels.Has (Level, Landin.Targets.Levels.Bmi2);
      --  D4560: x86-64-v3's AVX2 holds a 32-byte array in a YMM register
      --  and writes every vector operation in its three-operand form.
      Has_AVX2 : constant Boolean :=
        Landin.Targets.Levels.Has (Level, Landin.Targets.Levels.Avx2);
      --  Whether the routine being emitted has written a YMM register's
      --  upper half since its entry: a call to code refine did not write,
      --  and a return to it, then clears the upper halves first, so code
      --  that uses the older SSE forms pays no transition for them.  No
      --  YMM value lives across a call, which saves no XMM register.
      Upper_Written : Boolean := False;
      --  D5158: whether the routine being emitted returns to code refine
      --  did not write, C's or an assembly block's: a routine C calls,
      --  the hosted entry, or one whose address is taken.  Every other
      --  routine returns to refine's own code, which at a level with AVX
      --  is VEX forms alone (D4983) and pays no transition, so its return
      --  clears nothing.
      Returns_To_Foreign : Boolean := True;
      --  D5158: the symbols of the routines refine emits a body for here,
      --  none of them naked: a call to one clears nothing, since its code
      --  is VEX forms alone; a call to any other symbol, a C import or an
      --  assembly routine, and an indirect call, clear the upper halves.
      Own_Bodies : Landin.Backend.Spelling_Counts;
      --  D5158: each routine whose address is taken, visited once for the
      --  whole unit, where one visit a routine would make emission grow
      --  with the square of the program.
      type Flag_Texts is array (Positive range <>) of Boolean;
      package Flag_Buffers is new Landin.Backend.Work_Arrays
        (Boolean, Flag_Texts, False);
      Address_Exposed : Flag_Buffers.Buffer
        (Positive'Max (1, Landin.IR.Item_Count (Of_Unit)));
      procedure Note_Exposed (Item : Landin.IR.Item_Id);
      procedure Note_Exposed (Item : Landin.IR.Item_Id) is
      begin
         Address_Exposed.Data (Positive (Item)) := True;
      end Note_Exposed;
      --  Which of D4560's sign masks, f32 and f64, a negation read.
      Sign_Mask_Used : array (Boolean) of Boolean := [others => False];
      --  Synthetic widths remain a Linux assembly-text layout probe.
      Link_Facts : constant Landin.Targets.Target_Facts :=
        (if Facts = Landin.Targets.Synthetic_32
         then Landin.Targets.Linux_X86_64 else Facts);
      Out_Text : Unbounded.Unbounded_String;
      --  A line not yet written, which Put writes before the next
      --  instruction (D2288, D5922).
      Pending_Line : Unbounded.Unbounded_String;
      Defers_Lines : constant Boolean := Debug /= null;
      --  Dense nonzero u32 atom codes, in declaration-identity order; zero
      --  stays available for the successful half of the failing-call
      --  carrier.
      Atoms_Ranked : constant Atom_Codes := Ranked (Of_Unit);
      Optimized : constant Boolean :=
        Options.Optimize /= Landin.Optimization.None;
      --  Everything this keeps for each item is on the heap: a table in
      --  this frame grows with the program, and some twenty thousand
      --  routines' did not fit the eight megabytes a process's stack is
      --  given, which ended the build as the host exhausted.
      type Body_Array is array (Positive range <>) of
        Unbounded.Unbounded_String;
      type Stream_Array is array (Positive range <>) of Machine.Stream;
      type Statistics_Array is array (Positive range <>) of
        Landin.Build_Reports.Routine_Statistics;
      type Plan_Array is array (Positive range <>) of Dwarf.Plan_Access;
      type Frame_Array is array (Positive range <>) of Dwarf.Frame_Access;
      procedure Free_Plan is new Ada.Unchecked_Deallocation
        (Allocation.Plan, Dwarf.Plan_Access);
      procedure Free_Frame is new Ada.Unchecked_Deallocation
        (Frame, Dwarf.Frame_Access);
      --  Which of a routine's values have traps after its body, by value.
      type Trap_Mask is access Home_Mask;
      type Trap_Array is array (Positive range <>) of Trap_Mask;
      procedure Free_Traps is new Ada.Unchecked_Deallocation
        (Home_Mask, Trap_Mask);
      type Item_Tables (Last : Natural) is limited record
         Bodies : Body_Array (1 .. Last);
         Streams : Stream_Array (1 .. Last);
         Statistics : Statistics_Array (1 .. Last);
         Plans : Plan_Array (1 .. Last);
         Frames : Frame_Array (1 .. Last);
         Traps : Trap_Array (1 .. Last);
         Shareable : Home_Mask (1 .. Last);
         Has_Inline_Map_Table : Home_Mask (1 .. Last);
      end record;
      type Tables_Access is access Item_Tables;
      procedure Free_Tables is new Ada.Unchecked_Deallocation
        (Item_Tables, Tables_Access);
      type Retained_Facts is
        new Ada.Finalization.Limited_Controlled with record
         Tables : Tables_Access;
      end record;
      overriding procedure Initialize (Owned : in out Retained_Facts);
      overriding procedure Finalize (Owned : in out Retained_Facts);
      overriding procedure Initialize (Owned : in out Retained_Facts) is
      begin
         Owned.Tables :=
           new Item_Tables (Landin.IR.Item_Count (Of_Unit));
         --  In loops, so that no aggregate the size of a table is built
         --  in this frame on its way to the heap.
         for Index in 1 .. Owned.Tables.Last loop
            Owned.Tables.Plans (Index) := null;
            Owned.Tables.Frames (Index) := null;
            Owned.Tables.Traps (Index) := null;
            Owned.Tables.Shareable (Index) := False;
            Owned.Tables.Has_Inline_Map_Table (Index) := False;
         end loop;
      end Initialize;
      overriding procedure Finalize (Owned : in out Retained_Facts) is
      begin
         if Owned.Tables = null then
            return;
         end if;
         for Index in Owned.Tables.Plans'Range loop
            if Owned.Tables.Traps (Index) /= null then
               Free_Traps (Owned.Tables.Traps (Index));
            end if;
            --  Frame_For can fail after the plan has been retained.
            if Owned.Tables.Frames (Index) /= null then
               Free_Frame (Owned.Tables.Frames (Index));
            end if;
            if Owned.Tables.Plans (Index) /= null then
               Free_Plan (Owned.Tables.Plans (Index));
            end if;
         end loop;
         Free_Tables (Owned.Tables);
      end Finalize;
      Owner : Retained_Facts;
      Saved : Item_Tables renames Owner.Tables.all;
      Bodies : Body_Array renames Saved.Bodies;
      Streams : Stream_Array renames Saved.Streams;
      Statistics : Statistics_Array renames Saved.Statistics;
      Capturing : Landin.IR.Item_Id := Landin.IR.No_Item;
      --  Whether the last instruction emitted is an unconditional transfer,
      --  so that nothing falls through into what follows it until the next
      --  block's label: padding placed there is never executed.  Labels the
      --  debugger alone needs leave it alone, so a debug build pads alike.
      Transferred : Boolean := False;
      --  D5340: after a high product, %rax holds the low
      --  half of the same product, which a wrapping product of the same two
      --  registers takes rather than multiplying again, while nothing
      --  emitted since names %rax, writes either register or is a label
      --  or an instruction other than the plain ones Keeps_Low lists.
      Low_In_Rax : Boolean := False;
      Low_Left, Low_Right : Unbounded.Unbounded_String;
      function "+" (Text : String) return Unbounded.Unbounded_String
        renames Unbounded.To_Unbounded_String;
      Plain_Mnemonics : constant array (Positive range <>)
        of Unbounded.Unbounded_String :=
        [+"mov", +"lea", +"add", +"sub", +"cmp", +"test", +"and", +"or",
         +"xor", +"adc", +"sbb", +"shl", +"shr", +"sar", +"inc", +"dec",
         +"neg", +"not", +"set", +"cmov"];

      --  The emission unit is immutable. One retained-reference traversal
      --  excludes exposed routines before final-body equality comparisons.
      Shareable : Home_Mask renames Saved.Shareable;
      --  Inline mapping words are assembly directives and therefore absent
      --  from Machine's final-instruction comparison.  A routine carrying
      --  them cannot use instruction-only body sharing.
      Has_Inline_Map_Table : Home_Mask renames Saved.Has_Inline_Map_Table;

      procedure Exclude_Exposed (Item : Landin.IR.Item_Id);

      function Cached_Plan (Item : Landin.IR.Item_Id)
        return Dwarf.Plan_Access is (Saved.Plans (Positive (Item)));
      function Cached_Frame (Item : Landin.IR.Item_Id)
        return Dwarf.Frame_Access is (Saved.Frames (Positive (Item)));
      function Trapped
        (Item : Landin.IR.Item_Id; Value : Landin.IR.Value_Id)
         return Boolean
        is (Saved.Traps (Positive (Item)) /= null
            and then Saved.Traps (Positive (Item)) (Positive (Value)));

      procedure Exclude_Exposed (Item : Landin.IR.Item_Id) is
      begin
         Shareable (Positive (Item)) := False;
      end Exclude_Exposed;

      procedure Put (Line : String);

      --  D5397: a copy of one whole XMM register into another at a level
      --  with AVX, held back until the next instruction is known.  When
      --  that instruction merges into the copy's destination, as SSE's
      --  two-operand forms do, its VEX form reads the copy's source in
      --  the copy's place and writes the destination itself: the copy's
      --  128 bits are that operation's first source, so dropping it is
      --  exact.  Anything else written first writes the copy as it was.
      Held_Move : Unbounded.Unbounded_String;
      --  The held copy's source and destination registers, and the body
      --  whose machine evidence it belongs to.
      Held_From, Held_Into : Unbounded.Unbounded_String;
      Held_Body : Landin.IR.Item_Id := Landin.IR.No_Item;

      --  Write the held copy, if there is one, where it was emitted.
      procedure Flush_Held;

      procedure Flush_Held is
         Text : constant String := Unbounded.To_String (Held_Move);
      begin
         if Text'Length = 0 then
            return;
         end if;
         Held_Move := Unbounded.Null_Unbounded_String;
         if Held_Body /= Landin.IR.No_Item then
            Machine.Instruction (Streams (Positive (Held_Body)), Text);
         end if;
         Put (Character'Val (9) & Text);
      end Flush_Held;

      procedure Put (Line : String) is
         function Starts (Prefix : String) return Boolean is
           (Line'Length > Prefix'Length
            and then Line (Line'First .. Line'First + Prefix'Length - 1)
              = Prefix);
         HT : constant Character := Character'Val (9);

         --  The register family a register operand names, `b` for %rbx,
         --  %ebx, %bx and %bl, `r9` for %r9 and its parts; "" otherwise.
         function Family (Operand : String) return String;
         function Family (Operand : String) return String is
            Name : constant String :=
              (if Operand'Length > 1 and then Operand (Operand'First) = '%'
               then Operand (Operand'First + 1 .. Operand'Last) else "");
         begin
            if Name'Length = 0 then
               return "";
            elsif Name (Name'First) = 'r' and then Name'Length > 1
              and then Name (Name'First + 1) in '0' .. '9'
            then
               declare
                  Last : Natural := Name'First + 1;
               begin
                  while Last < Name'Last
                    and then Name (Last + 1) in '0' .. '9'
                  loop
                     Last := Last + 1;
                  end loop;
                  return Name (Name'First .. Last);
               end;
            end if;
            declare
               Base : constant String :=
                 (if Name'Length >= 3
                    and then Name (Name'First) in 'r' | 'e'
                  then Name (Name'First + 1 .. Name'Last) else Name);
               Head : constant String :=
                 (if Base'Length >= 2
                  then Base (Base'First .. Base'First + 1) else Base);
            begin
               if Head in "si" | "di" | "bp" | "sp" then
                  return Head;
               elsif Base'Length = 2
                 and then Base (Base'Last) in 'x' | 'l' | 'h'
               then
                  return Base (Base'First .. Base'First);
               end if;
               return Name;
            end;
         end Family;

         --  Whether the instruction LINE leaves %rax and the two registers
         --  of the last high product as they were.
         function Keeps_Low return Boolean;
         function Keeps_Low return Boolean is
            Text : constant String := Line (Line'First + 1 .. Line'Last);
            Space : constant Natural := Ada.Strings.Fixed.Index (Text, " ");
            Comma : constant Natural :=
              Ada.Strings.Fixed.Index
                (Text, ",", Going => Ada.Strings.Backward);
            Mnemonic : constant String :=
              (if Space = 0 then Text else Text (Text'First .. Space - 1));
            Target : constant String :=
              (if Space = 0 then ""
               elsif Comma = 0 then Ada.Strings.Fixed.Trim
                 (Text (Space + 1 .. Text'Last), Ada.Strings.Both)
               else Ada.Strings.Fixed.Trim
                 (Text (Comma + 1 .. Text'Last), Ada.Strings.Both));
            Written : constant String := Family (Target);
         begin
            if Space = 0
              or else Ada.Strings.Fixed.Index (Text, "%rax") > 0
              or else Ada.Strings.Fixed.Index (Text, "%eax") > 0
              or else Ada.Strings.Fixed.Index (Text, "%ax") > 0
              or else Ada.Strings.Fixed.Index (Text, "%al") > 0
              or else Ada.Strings.Fixed.Index (Text, "%ah") > 0
            then
               return False;
            end if;
            if Written'Length > 0
              and then (Written = Family (Unbounded.To_String (Low_Left))
                        or else Written
                          = Family (Unbounded.To_String (Low_Right)))
            then
               return False;
            end if;
            for Plain of Plain_Mnemonics loop
               if Mnemonic'Length >= Unbounded.Length (Plain)
                 and then Mnemonic
                   (Mnemonic'First
                    .. Mnemonic'First + Unbounded.Length (Plain) - 1)
                   = Unbounded.To_String (Plain)
               then
                  --  A string move names no operand and writes through
                  --  registers it does not name.
                  return Comma > 0
                    or else Unbounded.To_String (Plain) /= "mov";
               end if;
            end loop;
            return False;
         end Keeps_Low;
      begin
         Flush_Held;
         if Low_In_Rax then
            if Line'Length = 0 or else Line (Line'Last) = ':' then
               Low_In_Rax := False;
            elsif Line (Line'First) = HT and then Line'Length > 1
              and then Line (Line'First + 1) /= '.'
              and then not Keeps_Low
            then
               Low_In_Rax := False;
            end if;
         end if;
         --  D2288: CodeView keeps every line its assembly names at an
         --  address, where DWARF keeps the last, and LLDB reads the first;
         --  so a COFF object names the line of the value whose code is
         --  next, and none for a value without code.  D5922: so does a
         --  DWARF line program, where a row covering no instruction is one
         --  LLDB's prologue skip reads as the line after it, as arm64's
         --  rows already are.
         if Defers_Lines then
            if Starts (HT & ".cv_loc ") or else Starts (HT & ".loc ") then
               Pending_Line := Unbounded.To_Unbounded_String (Line);
               return;
            elsif Starts (HT & ".cv_func_id ")
              or else Starts (HT & ".seh_endproc")
              or else Starts (HT & ".cfi_endproc")
            then
               Pending_Line := Unbounded.Null_Unbounded_String;
            elsif Line'Length > 0 and then Line (Line'Last) /= ':'
              and then not Starts (HT & ".seh_")
              and then not Starts (HT & ".cfi_")
              and then Unbounded.Length (Pending_Line) > 0
            then
               Unbounded.Append (Out_Text, Pending_Line);
               Unbounded.Append (Out_Text, LF);
               Pending_Line := Unbounded.Null_Unbounded_String;
            end if;
         end if;
         if Capturing /= Landin.IR.No_Item and then Line'Length > 0
           and then Line (Line'Last) = ':'
         then
            Machine.Define_Label
              (Streams (Positive (Capturing)),
               Line (Line'First .. Line'Last - 1));
         end if;
         Unbounded.Append (Out_Text, Line & LF);
      end Put;

      procedure Emit (Instruction : String);
      procedure Emit_Verbatim (Instruction : String);

      function Is_Transfer (Instruction : String) return Boolean
        is (Instruction = "ret" or else Instruction = "ud2"
            or else (Instruction'Length > 4
                     and then Instruction
                       (Instruction'First .. Instruction'First + 3) = "jmp "));

      --  An instruction no selection may rewrite, which [1630]'s text and
      --  the moves around it are: the assembler reads what was written.
      procedure Emit_Verbatim (Instruction : String) is
      begin
         Flush_Held;
         if Capturing /= Landin.IR.No_Item then
            Machine.Instruction (Streams (Positive (Capturing)), Instruction);
         end if;
         if Instruction'Length > 0
           and then Instruction (Instruction'First) /= '.'
         then
            Transferred := Is_Transfer (Instruction);
         end if;
         Put (Character'Val (9) & Instruction);
      end Emit_Verbatim;

      --  A naked body's text, one instruction per line, as written.
      procedure Emit_Naked_Text (Text : String);

      procedure Emit_Naked_Text (Text : String) is
         First : Positive := Text'First;
      begin
         for Index in Text'Range loop
            if Text (Index) = Character'Val (10) then
               if Index > First then
                  Emit_Verbatim (Text (First .. Index - 1));
               end if;
               First := Index + 1;
            end if;
         end loop;
         if First <= Text'Last then
            Emit_Verbatim (Text (First .. Text'Last));
         end if;
      end Emit_Naked_Text;

      --  The SSE forms that merge into their destination, which is their
      --  first source too, and whose VEX form names that source apart.
      Merging : constant String :=
        " addsd addss subsd subss mulsd mulss divsd divss"
        & " minsd minss maxsd maxss sqrtsd sqrtss"
        & " cvtss2sd cvtsd2ss cvtsi2sd cvtsi2sdl cvtsi2sdq"
        & " cvtsi2ss cvtsi2ssl cvtsi2ssq roundsd roundss"
        & " unpcklpd unpcklps unpckhpd unpckhps"
        & " xorpd xorps andpd andps andnpd andnps orpd orps"
        & " shufps shufpd insertps pxor pand pandn por"
        & " pinsrw pinsrb pinsrd pinsrq ";

      --  D5397: the VEX form of Instruction, one of the Merging forms
      --  into the held copy's destination, that reads the copy's source
      --  as its first source and so writes that destination without the
      --  copy; an operand naming the destination names the source, which
      --  the copy had put there.  Empty when Instruction is no such form.
      function Fused_Form (Instruction : String) return String;

      function Fused_Form (Instruction : String) return String is
         From : constant String := Unbounded.To_String (Held_From);
         Into : constant String := Unbounded.To_String (Held_Into);
         Space : constant Natural :=
           Ada.Strings.Fixed.Index (Instruction, " ");
         Result : Unbounded.Unbounded_String;
         Depth : Natural := 0;
         First : Positive;
         Operands : Natural := 0;
      begin
         if Unbounded.Length (Held_Move) = 0 or else Space = 0
           or else Ada.Strings.Fixed.Index
             (Merging, " " & Instruction (Instruction'First .. Space - 1)
                       & " ") = 0
         then
            return "";
         end if;
         Unbounded.Append
           (Result, "v" & Instruction (Instruction'First .. Space));
         First := Space + 1;
         for Index in Space + 1 .. Instruction'Last + 1 loop
            if Index > Instruction'Last
              or else (Depth = 0 and then Instruction (Index) = ',')
            then
               declare
                  Operand : constant String :=
                    Ada.Strings.Fixed.Trim
                      (Instruction (First .. Index - 1), Ada.Strings.Both);
               begin
                  if Index > Instruction'Last then
                     --  The destination, the last operand.
                     if Operand /= Into or else Operands = 0 then
                        return "";
                     end if;
                     Unbounded.Append
                       (Result, ", " & From & ", " & Into);
                  else
                     Unbounded.Append
                       (Result,
                        (if Operands > 0 then ", " else "")
                        & (if Operand = Into then From else Operand));
                     Operands := Operands + 1;
                  end if;
               end;
               First := Index + 1;
            elsif Instruction (Index) = '(' then
               Depth := Depth + 1;
            elsif Instruction (Index) = ')' then
               Depth := Depth - 1;
            end if;
         end loop;
         return Unbounded.To_String (Result);
      end Fused_Form;

      --  At a level with AVX, Instruction in its VEX form when it is one of
      --  the older SSE forms selection writes for scalars and moves: a
      --  legacy SSE instruction that writes an XMM register while some
      --  YMM register's upper half is in use waits on that register's
      --  whole value, which took a loop mixing a scalar load with YMM sums
      --  about sixty times as long on a Zen 2 core.  A two-operand form
      --  that merges into its destination keeps that destination as its
      --  first source; a load or store, a move between whole registers, a
      --  comparison and a conversion to an integer keep their operands.
      --  Assembly-block text is never rewritten (Emit_Verbatim).
      function VEX_Form (Instruction : String) return String;

      function VEX_Form (Instruction : String) return String is
         Space : Natural := 0;
         Depth : Natural := 0;
         Commas : Natural := 0;
         Last_Comma : Natural := 0;
      begin
         for Index in Instruction'Range loop
            if Instruction (Index) = ' ' then
               Space := Index;
               exit;
            end if;
         end loop;
         if Space = 0
           or else Instruction (Instruction'First) = 'v'
           or else Ada.Strings.Fixed.Index (Instruction, "%xmm") = 0
         then
            return Instruction;
         end if;
         for Index in Space + 1 .. Instruction'Last loop
            case Instruction (Index) is
               when '(' => Depth := Depth + 1;
               when ')' => Depth := Depth - 1;
               when ',' =>
                  if Depth = 0 then
                     Commas := Commas + 1;
                     Last_Comma := Index;
                  end if;
               when others => null;
            end case;
         end loop;
         declare
            Mnemonic : constant String :=
              Instruction (Instruction'First .. Space - 1);
            Operands : constant String :=
              Instruction (Space + 1 .. Instruction'Last);
            --  The destination, the last operand, and whether the source
            --  before it is a register.
            Destination : constant String :=
              (if Last_Comma = 0 then ""
               else Ada.Strings.Fixed.Trim
                 (Instruction (Last_Comma + 1 .. Instruction'Last),
                  Ada.Strings.Both));
            --  The first operand names a register: no memory operand,
            --  which begins with its displacement or its base, or with a
            --  segment register's prefix, `%fs:` for thread storage, which
            --  names a register and then a colon.
            Register_Source : constant Boolean :=
              Last_Comma > 0 and then Space < Instruction'Last
              and then Instruction (Space + 1) = '%'
              and then Ada.Strings.Fixed.Index
                (Instruction (Space + 1 .. Last_Comma), ":") = 0;
            Into_Register : constant Boolean :=
              Destination'Length > 4
              and then Destination
                (Destination'First .. Destination'First + 3) = "%xmm";
            function Is_One_Of (Names : String) return Boolean
              is (Ada.Strings.Fixed.Index (Names, " " & Mnemonic & " ") > 0);
            Plain : constant String :=
              " movapd movaps movupd movups movdqa movdqu movq movd"
              & " ucomisd ucomiss comisd comiss cvttsd2si cvttsd2siq"
              & " cvttsd2sil cvtsd2si cvttss2si cvttss2siq cvttss2sil"
              & " cvtss2si movmskpd movmskps pextrw pextrb pextrd pextrq ";
         begin
            if Commas = 0 then
               return Instruction;
            elsif Is_One_Of (Merging) and then Into_Register then
               return "v" & Mnemonic & " " & Operands & ", " & Destination;
            elsif Is_One_Of (" movsd movss movlpd movhpd ") then
               --  Between two registers the low lanes merge into the
               --  destination, as the arithmetic does; a load of the low
               --  or high half keeps the other half too.
               if Into_Register
                 and then (Register_Source
                           or else Mnemonic in "movlpd" | "movhpd")
               then
                  return "v" & Mnemonic & " " & Operands & ", "
                    & Destination;
               end if;
               return "v" & Instruction;
            elsif Is_One_Of (Plain) then
               return "v" & Instruction;
            end if;
            return Instruction;
         end;
      end VEX_Form;

      procedure Emit (Instruction : String) is
         Chosen : constant String :=
           (if Optimized then Machine.Selected (Instruction) else Instruction);
         Selected : constant String :=
           (if Has_AVX2 and then Chosen'Length > 0
            then VEX_Form (Chosen) else Chosen);
         function Starts_With (Text, Prefix : String) return Boolean
           is (Text'Length > Prefix'Length
               and then Text (Text'First .. Text'First + Prefix'Length - 1)
                 = Prefix);
      begin
         if Selected'Length = 0 then
            return;
         end if;
         if Has_AVX2 and then Unbounded.Length (Held_Move) > 0 then
            declare
               Fused : constant String := Fused_Form (Chosen);
            begin
               if Fused /= "" then
                  Held_Move := Unbounded.Null_Unbounded_String;
                  if Capturing /= Landin.IR.No_Item then
                     Machine.Instruction
                       (Streams (Positive (Capturing)), Fused);
                  end if;
                  Transferred := False;
                  Put (Character'Val (9) & Fused);
                  return;
               end if;
            end;
         end if;
         Flush_Held;
         if Has_AVX2
           and then (Starts_With (Selected, "vmovapd %xmm")
                     or else Starts_With (Selected, "vmovaps %xmm"))
         then
            declare
               Comma : constant Natural :=
                 Ada.Strings.Fixed.Index (Selected, ", ");
               From : constant String :=
                 (if Comma = 0 then ""
                  else Selected (Selected'First + 8 .. Comma - 1));
               Into : constant String :=
                 (if Comma = 0 then ""
                  else Selected (Comma + 2 .. Selected'Last));
            begin
               if Comma > 0 and then From /= Into
                 and then Into'Length > 4
                 and then Into (Into'First .. Into'First + 3) = "%xmm"
                 and then Ada.Strings.Fixed.Index (Into, ",") = 0
               then
                  Held_Move := Unbounded.To_Unbounded_String (Selected);
                  Held_From := Unbounded.To_Unbounded_String (From);
                  Held_Into := Unbounded.To_Unbounded_String (Into);
                  Held_Body := Capturing;
                  Transferred := False;
                  return;
               end if;
            end;
         end if;
         if Upper_Written
           and then ((Selected = "ret" and then Returns_To_Foreign)
                     or else (Selected'Length > 5
                              and then Selected
                                (Selected'First .. Selected'First + 4)
                                = "call "
                              and then Landin.Backend.Count
                                (Own_Bodies,
                                 Selected (Selected'First + 5
                                           .. Selected'Last)) = 0))
         then
            Upper_Written := False;
            Emit ("vzeroupper");
            Upper_Written := True;
         end if;
         if Selected (Selected'First) /= '.' then
            if Capturing /= Landin.IR.No_Item then
               Machine.Instruction (Streams (Positive (Capturing)), Selected);
            end if;
            Transferred := Is_Transfer (Selected);
         end if;
         Put (Character'Val (9) & Selected);
      end Emit;

      --  D5020: a datum within a body, which the body's machine evidence
      --  keeps as it keeps an instruction.
      procedure Emit_Datum (Text : String);

      procedure Emit_Datum (Text : String) is
      begin
         Flush_Held;
         if Capturing /= Landin.IR.No_Item then
            Machine.Datum (Streams (Positive (Capturing)), Text);
         end if;
         Put (Character'Val (9) & Text);
      end Emit_Datum;

      --  A by-value parameter this small moves at routine entry as plain
      --  moves rather than a string instruction, whose startup dominates
      --  a few words.  x86-64 needs no alignment for them.
      Unrolled_Transfer : constant Landin.Targets.Byte_Count := 32;

      --  D6200: speed spends code on the same trade for every fixed extent
      --  through Speed_Transfer bytes, wherever one would take a string
      --  instruction: 384 bytes covers matrices, method records and by-value
      --  parameters up to regex-redux's 336-byte dfa_forward carrier while
      --  keeping larger copies compact.  D6201: the moves stay at most eight
      --  bytes wide and, when copying at speed, at most the copied shape's
      --  alignment (down to four bytes for any extent, two through 64 bytes,
      --  one through eight) so a wider load does not span narrower stores
      --  just made and stall on store-to-load forwarding.
      Speed_Transfer : constant Landin.Targets.Byte_Count := 384;

      function Speed_Unrolled
        (Bytes : Landin.Targets.Byte_Count) return Boolean
        is (Options.Optimize = Landin.Optimization.Speed
            and then Bytes in 1 .. Speed_Transfer);

      function Copy_Max_Width
        (Bytes     : Landin.Targets.Byte_Count;
         Alignment : Landin.Targets.Byte_Alignment)
         return Landin.Targets.Byte_Count;

      function Copy_Max_Width
        (Bytes     : Landin.Targets.Byte_Count;
         Alignment : Landin.Targets.Byte_Alignment)
         return Landin.Targets.Byte_Count
      is
         Align : constant Landin.Targets.Byte_Count :=
           Landin.Targets.Byte_Count (Alignment);
      begin
         if Options.Optimize /= Landin.Optimization.Speed then
            return 8;
         elsif Align >= 8 then
            return 8;
         elsif Align >= 4 then
            return 4;
         elsif Align >= 2 and then Bytes <= 64 then
            return 2;
         elsif Align = 1 and then Bytes <= 8 then
            return 1;
         else
            return 8;
         end if;
      end Copy_Max_Width;

      --  Copy Bytes from (%rsi) to (%rdi) through %rax, or store the zero
      --  already in %rax, widest moves first (bounded by Copy_Max_Width when
      --  copying).  The ranges are disjoint.
      procedure Move_Unrolled
        (Bytes     : Landin.Targets.Byte_Count;
         Copy      : Boolean;
         Alignment : Landin.Targets.Byte_Alignment := 8);

      procedure Move_Unrolled
        (Bytes     : Landin.Targets.Byte_Count;
         Copy      : Boolean;
         Alignment : Landin.Targets.Byte_Alignment := 8)
      is
         At_Offset : Landin.Targets.Byte_Count := 0;
         Max_Width : constant Landin.Targets.Byte_Count :=
           (if Copy then Copy_Max_Width (Bytes, Alignment) else 8);
      begin
         while At_Offset < Bytes loop
            declare
               Left : constant Landin.Targets.Byte_Count :=
                 Bytes - At_Offset;
               Width : constant Landin.Targets.Byte_Count :=
                 (if Left >= 8 and then Max_Width >= 8 then 8
                  elsif Left >= 4 and then Max_Width >= 4 then 4
                  elsif Left >= 2 and then Max_Width >= 2 then 2
                  else 1);
               Suffix : constant String :=
                 (case Width is
                     when 8 => "q", when 4 => "l", when 2 => "w",
                     when others => "b");
               Register : constant String :=
                 (case Width is
                     when 8 => "%rax", when 4 => "%eax", when 2 => "%ax",
                     when others => "%al");
               Where : constant String :=
                 Trimmed (Landin.Targets.Byte_Count'Image (At_Offset));
            begin
               if Copy then
                  Emit ("mov" & Suffix & " " & Where & "(%rsi), "
                        & Register);
               end if;
               Emit ("mov" & Suffix & " " & Register & ", " & Where
                     & "(%rdi)");
               At_Offset := At_Offset + Width;
            end;
         end loop;
      end Move_Unrolled;

      --  Allocate one namespace before emitting anything.  Forced linker
      --  identities are reserved first, including imports whose source names
      --  differ.  Ordinary routines, anonymous items and data then keep their
      --  readable names when free, or else D417's module-qualified name,
      --  `core.arena.reset`, with `.1`, `.2` and so on while another item
      --  holds that.  A candidate must avoid both forced names and other
      --  source names: an explicit C name can hold a qualified spelling too.
      function Symbol (Item : Landin.IR.Item_Id) return String;
      function Evidence_Symbol (Id : Landin.IR.Evidence_Id) return String;
      --  The library's argument initializer the hosted entry calls with
      --  C's argc, argv and envp, when the program defines one.
      Initializer : constant Landin.IR.Item_Id :=
        (if Hosted_Entry = Landin.IR.No_Item then Landin.IR.No_Item
         else Landin.Backend.Entry_Point.Argument_Initializer
           (Of_Unit, Names));
      --  The library's level check the hosted entry calls first (D5155).
      Level_Check : constant Landin.IR.Item_Id :=
        (if Hosted_Entry = Landin.IR.No_Item then Landin.IR.No_Item
         else Landin.Backend.Entry_Point.Level_Check (Of_Unit, Names));
      --  On the heap, as every table with an entry for each item is: in
      --  this frame they grow with the program until its stack is spent,
      --  which ends the build as the host exhausted.
      type Symbol_Texts is array (Positive range <>) of
        Unbounded.Unbounded_String;
      package Symbol_Buffers is new Landin.Backend.Work_Arrays
        (Unbounded.Unbounded_String, Symbol_Texts,
         Unbounded.Null_Unbounded_String);
      Symbol_Data : Symbol_Buffers.Buffer
        (Positive'Max (1, Landin.IR.Item_Count (Of_Unit)));
      Allocated_Symbols : Symbol_Texts renames Symbol_Data.Data.all;

      function Is_C_Item (Item : Landin.IR.Item_Id) return Boolean
        is (Landin.IR.Signature_Of (Of_Unit, Item) /= Landin.IR.No_Signature
            and then Landin.IR.Signature_Uses_C_ABI
              (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item)));

      --  Every routine, datum and evidence table has its own input section,
      --  so the hosted link's --gc-sections keeps exactly what the entry, a
      --  C object or another retained item reaches.  A dead caller, or dead
      --  data holding a routine's address, then keeps no library routine.
      procedure Begin_Item_Section
        (Prefix, Flags : String; Position : Positive);

      --  A COFF object spells what ELF does differently, as
      --  Landin.Backend.COFF says.
      COFF : constant Boolean :=
        Landin.Targets.Capabilities."="
          (Landin.Targets.Capabilities.Object_Format_Of (Facts),
           Landin.Targets.Capabilities.COFF);
      --  Windows x64's C convention, which C_ABI plans.
      Win64 : constant Boolean :=
        Landin.Targets."="
          (Landin.Targets.C_ABI_Of (Facts), Landin.Targets.Win64_LLP64);
      --  RDI and RSI, then XMM6 to XMM15, which a routine C calls keeps.
      Win64_Save_Bytes : constant Landin.Targets.Byte_Count := 176;

      --  Whether ITEM, a routine C calls, keeps those registers for its
      --  caller.  One that never returns has no caller to give them back
      --  to, and keeps none: the process entry is one, and its saves of
      --  XMM6 to XMM15 would run before its level check, in the VEX form
      --  a processor without the level does not have (D5157).
      function Keeps_Win64_Registers (Item : Landin.IR.Item_Id)
        return Boolean
        is (Win64 and then Is_C_Item (Item)
            and then not Landin.IR.Signature_Never_Returns
              (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item)));

      --  D2288: a COFF object carries CodeView, whose lines the
      --  assembler's `.cv_loc` records and whose frames Windows' unwind
      --  tables describe, so it has no DWARF call frame information.
      CFI : constant Boolean := Debug /= null and then not COFF;

      --  The line Site begins, inside Item.
      function Line_Of
        (Item : Landin.IR.Item_Id; Site : Landin.Provenance.Origin)
         return String
      is (if COFF then Codeview.Source_Line (Debug.all, Item, Site)
          else Dwarf.Source_Line (Debug.all, Site));

      --  The line Value's site begins: CodeView names it under the
      --  identity of the copy whose block holds Value (D339), DWARF's
      --  line program by its address alone.
      function Value_Line_Of
        (Item : Landin.IR.Item_Id; Value : Landin.IR.Value_Id)
         return String;
      function Value_Line_Of
        (Item : Landin.IR.Item_Id; Value : Landin.IR.Value_Id)
         return String
      is
         Site : constant Landin.Provenance.Origin :=
           Landin.IR.Origin_Of (Of_Unit, Item, Value);
      begin
         if not COFF then
            return Dwarf.Source_Line (Debug.all, Site);
         end if;
         declare
            Copy : constant Natural := Landin.IR.Inlined_At
              (Of_Unit, Item, Landin.IR.Block_Of (Of_Unit, Item, Value));
         begin
            return Codeview.Source_Line
              (Debug.all, Item, Site,
               (if Copy = 0 then 0
                else Codeview.Copy_Identity (Of_Unit, Item, Copy)));
         end;
      end Value_Line_Of;

      function Function_Type (Symbol : String) return String
        is (if COFF then "" else ELF.Function_Type (Symbol));
      function Object_Type (Symbol : String) return String
        is (if COFF then "" else ELF.Object_Type (Symbol));
      function Size_To_Here (Symbol : String) return String
        is (if COFF then "" else ELF.Size_To_Here (Symbol));
      function Symbol_Size (Symbol, Bytes : String) return String
        is (if COFF then "" else ELF.Size (Symbol, Bytes));

      --  NAME and FLAGS as ELF spells them, `.text.landin_x` and
      --  `"ax",@progbits`, in the object format's spelling.
      function Section_Name (Name : String) return String
        is (if COFF then Landin.Backend.COFF.Section_Name (Name) else Name);
      function Section_Flags (Flags : String) return String
        is (if COFF then Landin.Backend.COFF.Section_Flags (Flags)
            else Flags);

      function Section (Name, Flags : String) return String
        is (".section " & Section_Name (Name) & "," & Section_Flags (Flags));
      function Push_Section (Name, Flags : String) return String
        is (".pushsection " & Section_Name (Name) & ","
            & Section_Flags (Flags));

      --  A directive line, or nothing when the object format has none.
      procedure Put_Directive (Directive : String);
      procedure Put_Directive (Directive : String) is
      begin
         if Directive /= "" then
            Put (Character'Val (9) & Directive);
         end if;
      end Put_Directive;

      procedure Begin_Item_Section
        (Prefix, Flags : String; Position : Positive) is
      begin
         Put (Character'Val (9)
              & Section (Prefix & Trimmed (Positive'Image (Position)),
                         Flags));
      end Begin_Item_Section;

      function Is_Forced (Item : Landin.IR.Item_Id) return Boolean
        is (Landin.IR.Link_Symbol (Of_Unit, Item)
              /= Landin.Source.Names.No_Name
            or else Item = Hosted_Entry
            or else Landin.IR.Is_External (Of_Unit, Item));

      --  Explicit ELF spellings may start with `.L` too.  Pick a disjoint
      --  prefix for every generated local label (blocks, evidence and
      --  anonymous data), rather than reserving a new source-language
      --  namespace.  Most units retain exactly the original `.L` spelling.
      function Unused_Local_Prefix
        (Seed : String := ELF.Local_Prefix) return String;

      function Unused_Local_Prefix
        (Seed : String := ELF.Local_Prefix) return String
      is
         Candidate : Unbounded.Unbounded_String :=
           Unbounded.To_Unbounded_String (Seed);
         Collides : Boolean;
      begin
         loop
            Collides := False;
            for Position in 1 .. Landin.IR.Item_Count (Of_Unit) loop
               declare
                  Link : constant Landin.Source.Names.Name_Id :=
                    Landin.IR.Link_Symbol
                      (Of_Unit, Landin.IR.Item_Id (Position));
               begin
                  if Link /= Landin.Source.Names.No_Name then
                     declare
                        Spelling : constant String :=
                          Landin.Source.Names.Spelling (Names, Link);
                        Prefix : constant String :=
                          Unbounded.To_String (Candidate);
                     begin
                        if Spelling'Length >= Prefix'Length
                          and then Spelling
                            (Spelling'First
                             .. Spelling'First + Prefix'Length - 1) = Prefix
                        then
                           Collides := True;
                           exit;
                        end if;
                     end;
                  end if;
               end;
            end loop;
            exit when not Collides;
            Unbounded.Append (Candidate, "_");
         end loop;
         return Unbounded.To_String (Candidate);
      end Unused_Local_Prefix;

      Local_Prefix : constant String := Unused_Local_Prefix;

      --  D2092: the read-only pool.  Size and speed read a float constant
      --  from it by its bit pattern, one entry per pattern and width in
      --  the whole object, each in a mergeable section of its own so the
      --  link keeps only the entries a retained routine reaches and
      --  merges equal ones.  Ordered sets keep the emitted order
      --  independent of the order routines are selected in.
      package Pattern_Sets is new Ada.Containers.Ordered_Sets
        (Element_Type => Landin.Types.Magnitude,
         "<" => Landin.Types."<", "=" => Landin.Types."=");
      Pool_32, Pool_64 : Pattern_Sets.Set;

      function Pool_Label
        (Single : Boolean; Pattern : Landin.Types.Magnitude) return String
      is (Local_Prefix & "landin_" & (if Single then "f32_" else "f64_")
          & Trimmed (Landin.Types.Magnitude'Image (Pattern)));

      --  The pool entry holding Pattern, as a RIP-relative memory operand.
      function Pool_Operand
        (Single : Boolean; Pattern : Landin.Types.Magnitude) return String;

      function Sign_Mask_Label (Single : Boolean) return String
        is (Local_Prefix & "landin_vector_sign_"
            & (if Single then "f32" else "f64"));

      function Pool_Operand
        (Single : Boolean; Pattern : Landin.Types.Magnitude) return String
      is
      begin
         if Single then
            Pool_32.Include (Pattern);
         else
            Pool_64.Include (Pattern);
         end if;
         return Pool_Label (Single, Pattern) & "(%rip)";
      end Pool_Operand;

      --  D361's report lines and D5020's records of them, the one table
      --  of the strings they name, and the one routine that writes a line
      --  to standard error and ends the process.
      Reports : Landin.Backend.Trap_Reports.Table;
      Reporter : constant String := Local_Prefix & "landin_trap_report";
      Report_Table : constant String := Local_Prefix & "landin_trap_table";
      function Report_Entry (Index : Natural) return String
        is (Local_Prefix & "landin_trap_entry_"
            & Ada.Strings.Fixed.Trim
                (Natural'Image (Index), Ada.Strings.Left));

      --  D5020: a failed check's call of the reporter, the record that
      --  follows it, and the line it reports as a comment before them.
      procedure Emit_Report_Call
        (Origin : Landin.Provenance.Origin; Reason : Landin.Panics.Kind);

      procedure Emit_Report_Call
        (Origin : Landin.Provenance.Origin; Reason : Landin.Panics.Kind)
      is
         Site : constant Landin.Backend.Trap_Reports.Site :=
           Reports.Site_Of (Panic.all, Origin, Reason);
      begin
         Put (Character'Val (9) & "# "
              & Landin.Backend.Trap_Reports.Comment
                  (Landin.Backend.Trap_Reports.Line (Site)));
         Emit ("call " & Reporter);
         Emit_Datum (".4byte " & Landin.Backend.Trap_Reports.Word (Site));
         Emit_Datum (".2byte " & Landin.Backend.Trap_Reports.Half (Site));
         Transferred := True;
      end Emit_Report_Call;

      --  D5020: the line the record at %rdi names, its address left in
      --  %rdi and its length in %rsi; Buffer is where a line is formed,
      --  Buffer_Bytes of stack, its last bytes the digits of a number as
      --  they are formed from the least significant.  A record whose
      --  column is zero names a line held whole in the table.
      procedure Emit_Report_Line (Buffer : String);

      procedure Emit_Report_Line (Buffer : String) is
         Last : constant String := Trimmed (Natural'Image
           (Landin.Backend.Trap_Reports.Buffer_Bytes));

         procedure Copy (Index_Register, Name : String);
         procedure Number (Name : String);

         --  The table entry Index_Register names, appended at %r10.
         procedure Copy (Index_Register, Name : String) is
         begin
            Emit ("movl (%r8," & Index_Register & ",4), %esi");
            Emit ("addq %r8, %rsi");
            Put (Reporter & "_" & Name & ":");
            Emit ("movb (%rsi), %al");
            Emit ("testb %al, %al");
            Emit ("je " & Reporter & "_" & Name & "_done");
            Emit ("movb %al, (%r10)");
            Emit ("incq %rsi");
            Emit ("incq %r10");
            Emit ("jmp " & Reporter & "_" & Name);
            Put (Reporter & "_" & Name & "_done:");
         end Copy;

         --  A colon and %eax in decimal, appended at %r10.
         procedure Number (Name : String) is
         begin
            Emit ("movb $58, (%r10)");
            Emit ("incq %r10");
            Emit ("leaq " & Last & "(%r9), %rsi");
            Emit ("movl $10, %ecx");
            Put (Reporter & "_" & Name & ":");
            Emit ("xorl %edx, %edx");
            Emit ("divl %ecx");
            Emit ("addb $48, %dl");
            Emit ("decq %rsi");
            Emit ("movb %dl, (%rsi)");
            Emit ("testl %eax, %eax");
            Emit ("jnz " & Reporter & "_" & Name);
            Emit ("leaq " & Last & "(%r9), %r11");
            Put (Reporter & "_" & Name & "_copy:");
            Emit ("movb (%rsi), %al");
            Emit ("movb %al, (%r10)");
            Emit ("incq %r10");
            Emit ("incq %rsi");
            Emit ("cmpq %r11, %rsi");
            Emit ("jb " & Reporter & "_" & Name & "_copy");
         end Number;
      begin
         Emit ("leaq " & Report_Table & "(%rip), %r8");
         Emit ("movl (%rdi), %eax");
         Emit ("testl $" & Trimmed (Natural'Image
           (Landin.Backend.Trap_Reports.Column_Limit - 1)) & ", %eax");
         Emit ("jnz " & Reporter & "_formed");
         --  A line held whole: its entry, and its length up to its NUL.
         Emit ("shrl $12, %eax");
         Emit ("movzwl 4(%rdi), %ecx");
         Emit ("shlq $20, %rcx");
         Emit ("orq %rcx, %rax");
         Emit ("movl (%r8,%rax,4), %edi");
         Emit ("addq %r8, %rdi");
         Emit ("movq %rdi, %rsi");
         Put (Reporter & "_measure:");
         Emit ("cmpb $0, (%rsi)");
         Emit ("je " & Reporter & "_measured");
         Emit ("incq %rsi");
         Emit ("jmp " & Reporter & "_measure");
         Put (Reporter & "_measured:");
         Emit ("subq %rdi, %rsi");
         Emit ("jmp " & Reporter & "_line");
         --  FILE:LINE:COLUMN and the kind's ending, formed in Buffer.
         Put (Reporter & "_formed:");
         Emit ("leaq " & Buffer & ", %r9");
         Emit ("movq %r9, %r10");
         Emit ("movzwl 4(%rdi), %ecx");
         Emit ("andl $" & Trimmed (Natural'Image
           (Landin.Backend.Trap_Reports.File_Limit - 1)) & ", %ecx");
         Copy ("%rcx", "file");
         Emit ("movl (%rdi), %eax");
         Emit ("shrl $12, %eax");
         Number ("row");
         Emit ("movl (%rdi), %eax");
         Emit ("andl $" & Trimmed (Natural'Image
           (Landin.Backend.Trap_Reports.Column_Limit - 1)) & ", %eax");
         Number ("column");
         Emit ("movzwl 4(%rdi), %ecx");
         Emit ("shrl $13, %ecx");
         Copy ("%rcx", "kind");
         Emit ("movq %r9, %rdi");
         Emit ("movq %r10, %rsi");
         Emit ("subq %r9, %rsi");
         Put (Reporter & "_line:");
      end Emit_Report_Line;

      Float_Decode_Used : array (Landin.Types.Float_Name) of Boolean :=
        [others => False];

      --  D450: a program that prepares or switches a stack carries one
      --  switch routine and one start routine, emitted after its bodies;
      --  the comment there says what each does.  Both are local function
      --  symbols, `landin.stack_switch` and `landin.stack_start` (D469),
      --  so that a debugger names them in a backtrace: no Landin routine
      --  is spelled with the dot, and an explicit link name that starts
      --  so moves the prefix as it moves a local label's.  A prepared
      --  stack's first frame returns to Stack_Entered, past the start
      --  routine's opening nop, and is Stack_First_Frame bytes below its
      --  aligned top.  Stack_Limit is D471's cell: the current stack's
      --  limit, zero on the stack the process started on.  A program that
      --  prepares a stack checks it in its routines' prologues; one that
      --  uses a builtin keeps it, and its switch saves and restores it.
      Stack_Used : Boolean := False;
      Prepares : constant Boolean := Landin.Backend.Prepares_Stacks (Of_Unit);
      Unchecked_Bytes : constant Landin.Targets.Byte_Count :=
        Landin.Backend.Unchecked_Stack_Bytes (Facts);
      Limit_Margin : constant Landin.Targets.Byte_Count :=
        Landin.Backend.Stack_Limit_Margin (Facts);
      Stack_Limit : constant String := Local_Prefix & "landin_stack_limit";
      --  Windows' thread storage is the image's implicit storage: the
      --  `.tls` template the loader copies for every thread, whose copy
      --  for the running thread is the slot `_tls_index` names in the
      --  array the TEB's ThreadLocalStoragePointer, GS:0x58, points to;
      --  a datum is at its offset in the `.tls` section from there.
      Windows_Threads : constant Boolean :=
        COFF and then Landin.Backend.Has_Threads (Facts);
      --  D497: the cell is the running thread's, a word of ELF thread
      --  storage the image reaches from %fs in the local-exec model, or
      --  on Windows of the image's thread storage, from the base
      --  Thread_Base leaves in %r11; a target with no threads keeps the
      --  one cell in module storage.
      Limit_Cell : constant String :=
        (if Windows_Threads then Stack_Limit & "@SECREL32(%r11)"
         elsif Landin.Backend.Has_Threads (Facts)
         then "%fs:" & Stack_Limit & "@tpoff"
         else Stack_Limit & "(%rip)");

      --  The running thread's block of thread storage, in Register: on
      --  ELF the thread pointer, whose own address is the word there;
      --  on Windows the image's slot of the TEB's array, which takes one
      --  register and changes the flags.
      procedure Thread_Base (Register : String);
      procedure Thread_Base (Register : String) is
      begin
         if Windows_Threads then
            --  %r11 or %rcx, as their 32-bit names.
            Emit ("movl _tls_index(%rip), "
                  & (if Register (Register'Last) in '0' .. '9'
                     then Register & "d"
                     else "%e" & Register (Register'First + 2
                                           .. Register'Last)));
            Emit ("shlq $3, " & Register);
            Emit ("addq %gs:88, " & Register);
            Emit ("movq (" & Register & "), " & Register);
         else
            Emit ("movq %fs:0, " & Register);
         end if;
      end Thread_Base;

      --  A thread datum's offset from Thread_Base's register.
      function Thread_Offset (Datum_Symbol : String) return String
        is (Datum_Symbol & (if Windows_Threads then "@SECREL32"
                            else "@tpoff"));
      --  D491's stack for the default report's C call, and its bytes.
      Report_Stack : constant String := Local_Prefix & "landin_report_stack";
      --  D498's latch, which the report claims before it moves there.
      Report_Latch : constant String := Local_Prefix & "landin_report_latch";
      Report_Stack_Bytes : constant Landin.Targets.Byte_Count :=
        Landin.Backend.Report_Stack_Bytes (Facts);
      Routine_Prefix : constant String := Unused_Local_Prefix ("landin.");
      Stack_Switcher : constant String := Routine_Prefix & "stack_switch";
      Stack_Start : constant String := Routine_Prefix & "stack_start";
      Stack_Entered : constant String :=
        Local_Prefix & "landin_stack_entered";
      --  D2479: on Windows the first frame also holds the stack's bounds
      --  for the thread's TEB, three words after the limit, and above
      --  the start routine's return address a zero word, the return
      --  address of the start routine's own frame, and a word that keeps
      --  the entry's call aligned; elsewhere it is the eight words D450
      --  lays.
      TEB_Words : constant Natural := (if COFF then 3 else 0);
      Stack_First_Frame : constant Natural := (if COFF then 104 else 64);
      --  The offset in the first frame of its word Index after the limit
      --  and the TEB's words: r15, r14, r13, r12, rbx and rbp, the start
      --  routine as the return address and, on Windows, the two words
      --  above it.
      function Frame_Slot (Index : Natural) return String
        is (Trimmed (Natural'Image (8 * (1 + TEB_Words + Index))));

      function Float_Decode_Label
        (From : Landin.Types.Float_Name) return String
      is (Local_Prefix & "landin_float_decode_"
          & (case From is
               when Landin.Types.F32 => "f32",
               when Landin.Types.F64 => "f64"));

      --  Input: IEEE carrier bits in %rax. Output: sign in %r8, truncated
      --  magnitude in %rdx, carry set only for NaN, infinity or exponent
      --  overflow. The caller retains its own destination check and panic
      --  site. Only caller-saved registers are touched.
      procedure Emit_Float_Decode (From : Landin.Types.Float_Name);

      procedure Emit_Float_Decode (From : Landin.Types.Float_Name) is
         Fraction_Bits : constant Natural :=
           (if From = Landin.Types.F32 then 23 else 52);
         Exponent_All : constant Natural :=
           (if From = Landin.Types.F32 then 255 else 2_047);
         Bias : constant Natural :=
           (if From = Landin.Types.F32 then 127 else 1_023);
         Sign_Shift : constant Natural :=
           (if From = Landin.Types.F32 then 31 else 63);
         Fraction_Mask : constant Landin.Types.Magnitude :=
           (if From = Landin.Types.F32 then 8_388_607
            else 4_503_599_627_370_495);
         Hidden : constant Landin.Types.Magnitude := 2 ** Fraction_Bits;
         Decode_Entry : constant String := Float_Decode_Label (From);
         Shift_Right : constant String := Decode_Entry & "_right";
         Ready : constant String := Decode_Entry & "_ready";
         Zero : constant String := Decode_Entry & "_zero";
         Bad : constant String := Decode_Entry & "_bad";
      begin
         Put_Directive (Function_Type (Decode_Entry));
         Put (Decode_Entry & ":");
         if CFI then
            Emit (".cfi_startproc");
            Emit (".cfi_def_cfa %rsp, 8");
         end if;
         Emit ("movq %rax, %r8");
         Emit ("shrq $" & Trimmed (Natural'Image (Sign_Shift)) & ", %r8");
         Emit ("movq %rax, %rcx");
         Emit ("shrq $" & Trimmed (Natural'Image (Fraction_Bits))
               & ", %rcx");
         Emit ("andq $" & Trimmed (Natural'Image (Exponent_All))
               & ", %rcx");
         Emit ("movq %rax, %rdx");
         Emit ("movabsq $"
               & Trimmed (Landin.Types.Magnitude'Image (Fraction_Mask))
               & ", %r9");
         Emit ("andq %r9, %rdx");
         Emit ("cmpq $" & Trimmed (Natural'Image (Exponent_All))
               & ", %rcx");
         Emit ("je " & Bad);
         Emit ("testq %rcx, %rcx");
         Emit ("jz " & Zero);
         Emit ("cmpq $" & Trimmed (Natural'Image (Bias)) & ", %rcx");
         Emit ("jb " & Zero);
         Emit ("subq $" & Trimmed (Natural'Image (Bias)) & ", %rcx");
         Emit ("cmpq $63, %rcx");
         Emit ("ja " & Bad);
         Emit ("movabsq $"
               & Trimmed (Landin.Types.Magnitude'Image (Hidden))
               & ", %r9");
         Emit ("addq %r9, %rdx");
         Emit ("cmpq $" & Trimmed (Natural'Image (Fraction_Bits))
               & ", %rcx");
         Emit ("jb " & Shift_Right);
         Emit ("subq $" & Trimmed (Natural'Image (Fraction_Bits))
               & ", %rcx");
         Emit ("shlq %cl, %rdx");
         Emit ("jmp " & Ready);
         Put (Shift_Right & ":");
         Emit ("movq $" & Trimmed (Natural'Image (Fraction_Bits))
               & ", %r9");
         Emit ("subq %rcx, %r9");
         Emit ("movq %r9, %rcx");
         Emit ("shrq %cl, %rdx");
         Put (Ready & ":");
         Emit ("clc");
         Emit ("ret");
         Put (Zero & ":");
         Emit ("xorq %rdx, %rdx");
         Emit ("clc");
         Emit ("ret");
         Put (Bad & ":");
         Emit ("stc");
         Emit ("ret");
         if CFI then
            Emit (".cfi_endproc");
         end if;
         Put_Directive (Size_To_Here (Decode_Entry));
      end Emit_Float_Decode;

      --  Linker identity, not assembly syntax.  This is also available before
      --  allocation, when discovery decides which runtime names to reserve.
      function Source_Symbol (Item : Landin.IR.Item_Id) return String;

      function Source_Symbol (Item : Landin.IR.Item_Id) return String is
         Declared : constant Landin.IR.Declaration_Id :=
           Landin.Backend.Symbol_Declaration (Of_Unit, Item);
      begin
         if Landin.IR.Link_Symbol (Of_Unit, Item)
           /= Landin.Source.Names.No_Name
         then
            return Landin.Source.Names.Spelling
              (Names, Landin.IR.Link_Symbol (Of_Unit, Item));
         elsif Declared = Landin.IR.No_Declaration then
            return Local_Prefix & "landin_anonymous_"
              & Trimmed (Landin.IR.Item_Id'Image (Item));
         end if;
         return Landin.Source.Names.Spelling
           (Names, Landin.Resolution.Name_Of (Meanings, Declared));
      end Source_Symbol;

      --  This target sees actual linker spellings; the target-neutral
      --  verifier sees only interned name IDs.  Refuse an override of the
      --  hosted entry before returning any assembly, in release too.
      --  Source linkage checking must diagnose these earlier.
      procedure Validate_Linkage;

      procedure Validate_Linkage is
      begin
         for Position in 1 .. Landin.IR.Item_Count (Of_Unit) loop
            declare
               Item : constant Landin.IR.Item_Id :=
                 Landin.IR.Item_Id (Position);
               Spelling : constant String := Source_Symbol (Item);
            begin
               if Item = Hosted_Entry then
                  if Landin.IR.Kind_Of (Of_Unit, Item) /= Landin.IR.Routine
                    or else Is_C_Item (Item)
                    or else Spelling /= "main"
                  then
                     raise Landin.Compiler_Defect with
                       "a hosted entry must retain native main linkage";
                  end if;
               elsif Is_Forced (Item)
                 and then Hosted_Entry /= Landin.IR.No_Item
                 and then Spelling = "main"
                 --  C's view of the entry, which a process entry calls:
                 --  an import of C's (argc, argv, envp) -> int.
                 and then not (Landin.IR.Is_External (Of_Unit, Item)
                               and then Is_C_Item (Item)
                               and then Landin.IR.Signature_Parameter_Count
                                 (Of_Unit, Landin.IR.Signature_Of
                                    (Of_Unit, Item)) = 3
                               and then Landin.IR.Signature_Result_Count
                                 (Of_Unit, Landin.IR.Signature_Of
                                    (Of_Unit, Item)) = 1)
               then
                  raise Landin.Compiler_Defect with
                    "a link symbol overrides the hosted main entry";
               end if;
            end;
         end loop;
      end Validate_Linkage;

      procedure Allocate_Symbols;

      procedure Allocate_Symbols is
         Allocated : Spelling_Counts;
         Sources : Spelling_Counts;
         --  For each base a colliding item probes, how many of its
         --  attempts, the base itself first, an earlier item found taken.
         --  Nothing is freed while names are given and Sources is fixed,
         --  so those stay taken: every instance of a generic routine
         --  shares its routine's spelling (D421), and probing each from
         --  the start made giving them names quadratic.
         Tried : Spelling_Counts;

         function Available
           (Candidate : String; Item : Landin.IR.Item_Id) return Boolean;

         function Available
           (Candidate : String; Item : Landin.IR.Item_Id) return Boolean
         is
         begin
            --  Held by an item other than this one: every holder of the
            --  spelling, less this item's own allocated and source names.
            return Count (Allocated, Candidate)
              - (if Unbounded.To_String
                   (Allocated_Symbols (Positive (Item))) = Candidate
                 then 1 else 0)
              + Count (Sources, Candidate)
              - (if Source_Symbol (Item) = Candidate then 1 else 0) = 0;
         end Available;

         procedure Allocate
           (Position : Positive; Spelling : Unbounded.Unbounded_String);

         procedure Allocate
           (Position : Positive; Spelling : Unbounded.Unbounded_String) is
         begin
            Remove (Allocated, Unbounded.To_String
                      (Allocated_Symbols (Position)));
            Allocated_Symbols (Position) := Spelling;
            Add (Allocated, Unbounded.To_String (Spelling));
         end Allocate;
      begin
         for Position in 1 .. Landin.IR.Item_Count (Of_Unit) loop
            Add (Allocated, Unbounded.To_String
                   (Allocated_Symbols (Position)));
            Add (Sources, Source_Symbol (Landin.IR.Item_Id (Position)));
         end loop;
         for Position in 1 .. Landin.IR.Item_Count (Of_Unit) loop
            declare
               Item : constant Landin.IR.Item_Id :=
                 Landin.IR.Item_Id (Position);
            begin
               if Is_Forced (Item) then
                  Allocate
                    (Position,
                     Unbounded.To_Unbounded_String (Source_Symbol (Item)));
               end if;
            end;
         end loop;
         for Position in 1 .. Landin.IR.Item_Count (Of_Unit) loop
            declare
               Item : constant Landin.IR.Item_Id :=
                 Landin.IR.Item_Id (Position);
               Declared : constant Landin.IR.Declaration_Id :=
                 Landin.Backend.Symbol_Declaration (Of_Unit, Item);
               Spelling : constant String := Source_Symbol (Item);
            begin
               if not Is_Forced (Item) then
                  if Available (Spelling, Item) then
                     Allocate
                       (Position, Unbounded.To_Unbounded_String (Spelling));
                  else
                     declare
                        Base : constant String :=
                          (if Declared = Landin.IR.No_Declaration
                           then Spelling
                           else Landin.Backend.Qualified_Symbol
                             (Meanings, Declared, Spelling));
                        Attempt : Natural := Count (Tried, Base);
                        Candidate : Unbounded.Unbounded_String :=
                          Unbounded.To_Unbounded_String
                            (if Attempt = 0 then Base
                             else Base & "." & Trimmed
                               (Natural'Image (Attempt)));
                     begin
                        while not Available
                          (Unbounded.To_String (Candidate), Item)
                        loop
                           Add (Tried, Base);
                           Attempt := Attempt + 1;
                           Candidate := Unbounded.To_Unbounded_String
                             (Base & "." & Trimmed (Natural'Image (Attempt)));
                        end loop;
                        Allocate (Position, Candidate);
                     end;
                  end if;
               end if;
            end;
         end loop;
      end Allocate_Symbols;

      function Is_Exported_Item (Item : Landin.IR.Item_Id) return Boolean;

      --  `$` is part of the requested ELF identity but starts an AT&T
      --  immediate operand; unquoted `.` names the location counter.  Quote
      --  at the rendering seam, not in the symbol
      --  table: calls, addresses, data relocations and directives all use this
      --  spelling, while namespace comparisons keep the unquoted identity.
      function Symbol (Item : Landin.IR.Item_Id) return String is
         Linked : constant String :=
           Landin.Targets.Capabilities.Link_Symbol
             (Link_Facts, Unbounded.To_String
                (Allocated_Symbols (Positive (Item))));
         --  D2954: an import or export the COFF assembler would take as
         --  its own label is spelled by its substitute.
         Spelling : constant String :=
           (if COFF
              and then Landin.Targets.Capabilities.Is_COFF_Private (Linked)
              and then (Landin.IR.Is_External (Of_Unit, Item)
                        or else Is_Exported_Item (Item))
            then Landin.Targets.Capabilities.COFF_Substitute_Prefix & Linked
            else Linked);
      begin
         if Spelling'Length = 0 then
            raise Landin.Compiler_Defect with
              "an unallocated linker symbol reached assembly rendering";
         elsif Spelling = "." or else Spelling (Spelling'First) = '$' then
            return '"' & Spelling & '"';
         end if;
         return Spelling;
      end Symbol;

      function Evidence_Symbol (Id : Landin.IR.Evidence_Id) return String
        is (Local_Prefix & "landin_evidence_"
            & Trimmed (Landin.IR.Evidence_Id'Image (Id)));

      function Is_Exported_Item (Item : Landin.IR.Item_Id) return Boolean
        is (Landin.Backend.Is_Exported
              (Of_Unit, Meanings, Item, Hosted_Entry, Landin.IR.No_Item));

      --  Labels carry the item, because a Block_Id restarts at 1 in the
      --  next item and two blocks named `.L1` would be one label.
      function Label
        (Item : Landin.IR.Item_Id; Block : Landin.IR.Block_Id)
        return String
        is (Local_Prefix & Trimmed (Landin.IR.Item_Id'Image (Item))
            & "_" & Trimmed (Landin.IR.Block_Id'Image (Block)));

      --  Baseline evidence sharing is representation-class sharing: two
      --  concrete views may use one machine body only when every retained
      --  operation has the same physical meaning.  Evidence identity may
      --  differ, because the hidden table parameter supplies that choice;
      --  signed arithmetic and every operation carrying another concrete
      --  identity remain separate rather than being guessed equivalent.
      type Item_Ids is array (Positive range <>) of Landin.IR.Item_Id;
      package Item_Id_Buffers is new Work_Arrays
        (Landin.IR.Item_Id, Item_Ids, Landin.IR.No_Item);
      Shared_Data : Item_Id_Buffers.Buffer
        (Positive'Max (1, Landin.IR.Item_Count (Of_Unit)));
      Shared_With : Item_Ids renames Shared_Data.Data.all;

      function Carriers_Agree
        (Left, Right : Landin.Types.Type_Kind) return Boolean;
      function Atom_Values_Agree
        (Left, Right : Landin.IR.Atom_Set_Id) return Boolean;
      function Signatures_Have_One_ABI
        (Left, Right : Landin.IR.Signature_Id;
         Limit       : Natural) return Boolean;
      function Routines_Can_Share
        (Left, Right : Landin.IR.Item_Id) return Boolean;
      function Final_Bodies_Can_Share
        (Left, Right : Landin.IR.Item_Id) return Boolean;

      function Final_Bodies_Can_Share
        (Left, Right : Landin.IR.Item_Id) return Boolean
      is
      begin
         if Debug /= null then
            return False;
         elsif not Optimized then
            return Routines_Can_Share (Left, Right);
         end if;
         return Shareable (Positive (Left))
           and then Shareable (Positive (Right))
           and then not Has_Inline_Map_Table (Positive (Left))
           and then not Has_Inline_Map_Table (Positive (Right))
           and then Signatures_Have_One_ABI
             (Landin.IR.Signature_Of (Of_Unit, Left),
              Landin.IR.Signature_Of (Of_Unit, Right),
              Landin.IR.Signature_Count (Of_Unit) + 1)
           and then Machine.Equivalent
             (Streams (Positive (Left)), Streams (Positive (Right)));
      end Final_Bodies_Can_Share;

      function Carriers_Agree
        (Left, Right : Landin.Types.Type_Kind) return Boolean
      is
      begin
         if Left = Right then
            return True;
         elsif Left in Landin.Types.Scalar_Name
           and then Right in Landin.Types.Scalar_Name
         then
            if Left in Landin.Types.Float_Name
              or else Right in Landin.Types.Float_Name
            then
               return False;
            end if;
            return Landin.Types.Storage_Size
              (Landin.Types.Scalar_Name (Left), Facts)
              = Landin.Types.Storage_Size
                  (Landin.Types.Scalar_Name (Right), Facts);
         end if;
         return False;
      end Carriers_Agree;

      function Atom_Values_Agree
        (Left, Right : Landin.IR.Atom_Set_Id) return Boolean
      is (Left = Right or else
          (Left /= Landin.IR.No_Atom_Set
           and then Right /= Landin.IR.No_Atom_Set
           and then Landin.IR.Atom_Sets_Agree (Of_Unit, Left, Right)));

      function Signatures_Have_One_ABI
        (Left, Right : Landin.IR.Signature_Id;
         Limit       : Natural) return Boolean
      is
         function Parts_Agree
           (A, B : Landin.IR.Signature_Part) return Boolean;

         function Parts_Agree
           (A, B : Landin.IR.Signature_Part) return Boolean
         is
         begin
            if A.Convention /= B.Convention
              or else A.Escaping /= B.Escaping
              or else not Carriers_Agree (A.Kind, B.Kind)
            then
               return False;
            elsif A.Kind = Landin.Types.Function_Value then
               return Limit > 0
                 and then Signatures_Have_One_ABI
                   (A.Signature, B.Signature, Limit - 1);
            elsif A.Kind in Landin.Types.Aggregate
                                | Landin.Types.Fixed_Array
            then
               return A.Kind = B.Kind
                 and then A.Length = B.Length
                 and then A.Element = B.Element
                 and then A.Nominal = B.Nominal
                 and then
                   ((A.Element_Shape.Kind = Landin.IR.Scalar_Field_Shape
                     and then B.Element_Shape.Kind
                       = Landin.IR.Scalar_Field_Shape)
                    or else Landin.IR.Same_Shape
                      (Of_Unit, A.Element_Shape, B.Element_Shape));
            end if;
            return True;
         end Parts_Agree;
      begin
         if Left = Right then
            return True;
         elsif Limit = 0
           or else Landin.IR.Signature_Uses_C_ABI (Of_Unit, Left)
             /= Landin.IR.Signature_Uses_C_ABI (Of_Unit, Right)
           or else Landin.IR.Signature_Has_Erased_Self (Of_Unit, Left)
             /= Landin.IR.Signature_Has_Erased_Self (Of_Unit, Right)
           or else Landin.IR.Signature_Never_Returns (Of_Unit, Left)
             /= Landin.IR.Signature_Never_Returns (Of_Unit, Right)
           or else Landin.IR.Signature_Is_Variadic (Of_Unit, Left)
             /= Landin.IR.Signature_Is_Variadic (Of_Unit, Right)
           or else Landin.IR.Signature_Parameter_Count (Of_Unit, Left)
             /= Landin.IR.Signature_Parameter_Count (Of_Unit, Right)
           or else Landin.IR.Signature_Result_Count (Of_Unit, Left)
             /= Landin.IR.Signature_Result_Count (Of_Unit, Right)
           or else
             ((Landin.IR.Signature_Errors (Of_Unit, Left)
                 = Landin.IR.No_Atom_Set)
              /= (Landin.IR.Signature_Errors (Of_Unit, Right)
                    = Landin.IR.No_Atom_Set))
         then
            return False;
         end if;
         if Landin.IR.Signature_Errors (Of_Unit, Left)
              /= Landin.IR.No_Atom_Set
           and then not Landin.IR.Atom_Sets_Agree
             (Of_Unit,
              Landin.IR.Signature_Errors (Of_Unit, Left),
              Landin.IR.Signature_Errors (Of_Unit, Right))
         then
            return False;
         end if;
         for Index in 1 .. Landin.IR.Signature_Parameter_Count
           (Of_Unit, Left)
         loop
            if not Parts_Agree
              (Landin.IR.Nth_Signature_Parameter (Of_Unit, Left, Index),
               Landin.IR.Nth_Signature_Parameter (Of_Unit, Right, Index))
            then
               return False;
            end if;
         end loop;
         for Index in 1 .. Landin.IR.Signature_Result_Count
           (Of_Unit, Left)
         loop
            if not Parts_Agree
              (Landin.IR.Nth_Signature_Result (Of_Unit, Left, Index),
               Landin.IR.Nth_Signature_Result (Of_Unit, Right, Index))
            then
               return False;
            end if;
         end loop;
         return True;
      end Signatures_Have_One_ABI;

      function Routines_Can_Share
        (Left, Right : Landin.IR.Item_Id) return Boolean
      is
      begin
         if Landin.IR.Generic_Template_Of (Of_Unit, Left)
              = Landin.IR.No_Declaration
           or else Landin.IR.Generic_Template_Of (Of_Unit, Left)
             /= Landin.IR.Generic_Template_Of (Of_Unit, Right)
           or else Landin.IR.Slot_Count (Of_Unit, Left)
             /= Landin.IR.Slot_Count (Of_Unit, Right)
           or else Landin.IR.Block_Count (Of_Unit, Left)
             /= Landin.IR.Block_Count (Of_Unit, Right)
           or else not Signatures_Have_One_ABI
             (Landin.IR.Signature_Of (Of_Unit, Left),
              Landin.IR.Signature_Of (Of_Unit, Right),
              Landin.IR.Signature_Count (Of_Unit) + 1)
         then
            return False;
         end if;
         for Slot in 1 .. Landin.IR.Slot_Count (Of_Unit, Left) loop
            if Landin.IR.Is_Aggregate
                 (Of_Unit, Left, Landin.IR.Slot_Id (Slot))
              or else Landin.IR.Is_Array
                (Of_Unit, Left, Landin.IR.Slot_Id (Slot))
              or else Landin.IR.Is_Address
                (Of_Unit, Left, Landin.IR.Slot_Id (Slot))
              or else Landin.IR.Is_Aggregate
                (Of_Unit, Right, Landin.IR.Slot_Id (Slot))
              or else Landin.IR.Is_Array
                (Of_Unit, Right, Landin.IR.Slot_Id (Slot))
              or else Landin.IR.Is_Address
                (Of_Unit, Right, Landin.IR.Slot_Id (Slot))
              or else not Carriers_Agree
                (Landin.IR.Type_Of
                   (Of_Unit, Left, Landin.IR.Slot_Id (Slot)),
                 Landin.IR.Type_Of
                   (Of_Unit, Right, Landin.IR.Slot_Id (Slot)))
              or else not Atom_Values_Agree
                (Landin.IR.Atom_Set_Of
                   (Of_Unit, Left, Landin.IR.Slot_Id (Slot)),
                 Landin.IR.Atom_Set_Of
                   (Of_Unit, Right, Landin.IR.Slot_Id (Slot)))
            then
               return False;
            end if;
         end loop;
         for Block in 1 .. Landin.IR.Block_Count (Of_Unit, Left) loop
            if Landin.IR.Length
                 (Of_Unit, Left, Landin.IR.Block_Id (Block))
              /= Landin.IR.Length
                (Of_Unit, Right, Landin.IR.Block_Id (Block))
            then
               return False;
            end if;
            for Position in 1 .. Landin.IR.Length
              (Of_Unit, Left, Landin.IR.Block_Id (Block))
            loop
               declare
                  A : constant Landin.IR.Value_Id := Landin.IR.Nth_Value
                    (Of_Unit, Left, Landin.IR.Block_Id (Block), Position);
                  B : constant Landin.IR.Value_Id := Landin.IR.Nth_Value
                    (Of_Unit, Right, Landin.IR.Block_Id (Block), Position);
                  Op : constant Landin.IR.Opcode :=
                    Landin.IR.Op_Of (Of_Unit, Left, A);
               begin
                  if Op not in Landin.IR.Number | Landin.IR.Truth
                               | Landin.IR.Load | Landin.IR.Store
                               | Landin.IR.Evidence_Function
                               | Landin.IR.Indirect_Call
                               | Landin.IR.Failure_Test | Landin.IR.Jump
                               | Landin.IR.Branch | Landin.IR.Leave
                    or else Op /= Landin.IR.Op_Of (Of_Unit, Right, B)
                    or else not Carriers_Agree
                      (Landin.IR.Result_Of (Of_Unit, Left, A),
                       Landin.IR.Result_Of (Of_Unit, Right, B))
                    or else not Atom_Values_Agree
                      (Landin.IR.Atom_Set_Of (Of_Unit, Left, A),
                       Landin.IR.Atom_Set_Of (Of_Unit, Right, B))
                    or else Landin.IR.Operand_Count (Of_Unit, Left, A)
                      /= Landin.IR.Operand_Count (Of_Unit, Right, B)
                  then
                     return False;
                  end if;
                  for Operand in 1 .. Landin.IR.Operand_Count
                    (Of_Unit, Left, A)
                  loop
                     if Landin.IR.Nth_Operand
                       (Of_Unit, Left, A, Operand)
                       /= Landin.IR.Nth_Operand
                         (Of_Unit, Right, B, Operand)
                     then
                        return False;
                     end if;
                  end loop;
                  if Op = Landin.IR.Number
                    and then
                      (Landin.IR.Number_Of (Of_Unit, Left, A)
                         /= Landin.IR.Number_Of (Of_Unit, Right, B)
                       or else Landin.IR.Is_Negated (Of_Unit, Left, A)
                         /= Landin.IR.Is_Negated (Of_Unit, Right, B))
                  then
                     return False;
                  elsif Op = Landin.IR.Truth
                    and then Landin.IR.Truth_Of (Of_Unit, Left, A)
                      /= Landin.IR.Truth_Of (Of_Unit, Right, B)
                  then
                     return False;
                  elsif Op in Landin.IR.Load | Landin.IR.Store
                    and then Landin.IR.Slot_Of (Of_Unit, Left, A)
                      /= Landin.IR.Slot_Of (Of_Unit, Right, B)
                  then
                     return False;
                  elsif Op = Landin.IR.Evidence_Function
                    and then
                      (Landin.IR.Evidence_Is_Erased
                         (Of_Unit, Landin.IR.Evidence_Of (Of_Unit, Left, A))
                       or else Landin.IR.Evidence_Is_Erased
                         (Of_Unit, Landin.IR.Evidence_Of (Of_Unit, Right, B))
                       or else Landin.IR.Evidence_Entry_Of
                         (Of_Unit, Left, A)
                           /= Landin.IR.Evidence_Entry_Of (Of_Unit, Right, B))
                  then
                     return False;
                  elsif Op = Landin.IR.Indirect_Call
                    and then
                      (not Signatures_Have_One_ABI
                         (Landin.IR.Call_Signature (Of_Unit, Left, A),
                          Landin.IR.Call_Signature (Of_Unit, Right, B),
                          Landin.IR.Signature_Count (Of_Unit) + 1)
                       or else Landin.IR.Failure_Slot_Of (Of_Unit, Left, A)
                         /= Landin.IR.Failure_Slot_Of (Of_Unit, Right, B))
                  then
                     return False;
                  elsif Op = Landin.IR.Jump
                    and then Landin.IR.Target_Of (Of_Unit, Left, A)
                      /= Landin.IR.Target_Of (Of_Unit, Right, B)
                  then
                     return False;
                  elsif Op = Landin.IR.Branch
                    and then
                      (Landin.IR.Target_Of (Of_Unit, Left, A)
                         /= Landin.IR.Target_Of (Of_Unit, Right, B)
                       or else Landin.IR.Alternative_Of (Of_Unit, Left, A)
                         /= Landin.IR.Alternative_Of (Of_Unit, Right, B))
                  then
                     return False;
                  end if;
               end;
            end loop;
         end loop;
         return True;
      end Routines_Can_Share;

      function Cell (Offset : Landin.Targets.Byte_Count) return String
        is ("-" & Trimmed (Landin.Targets.Byte_Count'Image (Offset))
            & "(%rbp)");

      --  Where a field of [0670]'s state sits, and how much room the
      --  whole of it takes.  Worked out here from the item's own field
      --  types rather than read from a table the IR would have had to
      --  carry, because an offset needs a target: this is
      --  Landin.Targets.Placement over the same run against the same
      --  description the checker used, so the two cannot disagree.
      procedure Place_Fields
        (Item   : Landin.IR.Item_Id;
         Placed : out Landin.Targets.Placement;
         Wanted : Landin.IR.Element_Total;
         Offset : out Landin.Targets.Byte_Count);

      function Has_Wide_Field
        (Item : Landin.IR.Item_Id) return Boolean;

      procedure Place_Fields
        (Item   : Landin.IR.Item_Id;
         Placed : out Landin.Targets.Placement;
         Wanted : Landin.IR.Element_Total;
         Offset : out Landin.Targets.Byte_Count) is
      begin
         Placed := Landin.Targets.Empty_Placement;
         Offset := 0;

         --  [0520]'s array is its element repeated, so where a part sits
         --  is one multiplication rather than a walk: the count reaches
         --  four billion and placing each in turn would take as long.
         if Landin.IR.Result_Of (Of_Unit, Item) = Landin.Types.Fixed_Array
         then
            declare
               --  D122 admits an aggregate element, so the stride is the
               --  element shape's own extent and not a scalar width.
               Size : Landin.Targets.Byte_Count;
               Alignment : Landin.Targets.Byte_Alignment;
            begin
               Landin.Backend.Field_Extent
                 (Of_Unit,
                  Landin.IR.Array_Element_Shape (Of_Unit, Item),
                  Facts, Size, Alignment);
               if Wanted > 0 then
                  Offset :=
                    Landin.Targets.Byte_Count (Wanted - 1) * Size;
               end if;
            end;

            return;
         end if;

         declare
            Plan : constant Landin.Targets.Layouts.Plan :=
              Datum_Layout (Of_Unit, Item, Facts);
            Ignored : Landin.Targets.Byte_Count;
         begin
            Landin.Targets.Place (Placed, Plan.Size, Plan.Alignment, Ignored);
            if Wanted > 0 then
               Offset := Plan.Offsets (Positive (Wanted));
            end if;
         end;
      end Place_Fields;

      --  A compact array or unfolded variant can make a later module field's
      --  target-derived offset exceed a signed relocation displacement.
      function Has_Wide_Field (Item : Landin.IR.Item_Id) return Boolean is
      begin
         if Landin.IR.Result_Of (Of_Unit, Item) /= Landin.Types.Aggregate
         then
            return False;
         end if;

         for Field in 1 .. Landin.IR.Field_Count (Of_Unit, Item) loop
            if Landin.IR.Nth_Field_Shape (Of_Unit, Item, Field).Kind
                 in Landin.IR.Array_Field_Shape
                    | Landin.IR.Aggregate_Field_Shape
                    | Landin.IR.Variant_Field_Shape
            then
               return True;
            end if;
         end loop;
         return False;
      end Has_Wide_Field;

      function Field_Offset
        (Item : Landin.IR.Item_Id; Field : Landin.IR.Part_Position)
        return Landin.Targets.Byte_Count;

      function Field_Offset
        (Item : Landin.IR.Item_Id; Field : Landin.IR.Part_Position)
        return Landin.Targets.Byte_Count
      is
         Placed : Landin.Targets.Placement;
         Offset : Landin.Targets.Byte_Count;
      begin
         Place_Fields
           (Item, Placed, Landin.IR.Element_Total (Field), Offset);
         return Offset;
      end Field_Offset;

      procedure Emit_Routine
        (Item : Landin.IR.Item_Id;
         Allocation_Plan : Allocation.Plan; Layout : Frame);

      --  D4560, D4782: whether Item writes a YMM register's upper half
      --  anywhere: a vector of 32 bytes, which only x86-64-v3 holds.  Its
      --  every call and return then clears the upper halves.  Asked of the
      --  whole routine before any of it is emitted, since blocks are laid
      --  out in an order execution need not follow: a return written
      --  before the first YMM instruction can still run after it, as a
      --  counted loop's vector copy, laid out after the loop it leads
      --  into, shows.
      --  D5158: whether a return from ITEM can reach code refine did not
      --  write: C calls it, it is the hosted entry C's runtime calls, or
      --  its address is taken, which C or an assembly block may call.
      function Returns_Elsewhere (Item : Landin.IR.Item_Id) return Boolean
        is (Is_C_Item (Item) or else Item = Hosted_Entry
            or else Is_Exported_Item (Item) or else Is_Forced (Item)
            or else Address_Exposed.Data (Positive (Item)));

      function Writes_Upper (Item : Landin.IR.Item_Id) return Boolean;
      function Writes_Upper (Item : Landin.IR.Item_Id) return Boolean is
      begin
         if not Has_AVX2 then
            return False;
         end if;
         for V in 1 .. Landin.IR.Value_Count (Of_Unit, Item) loop
            declare
               Value : constant Landin.IR.Value_Id := Landin.IR.Value_Id (V);
               Lanes : constant Natural :=
                 Landin.IR.Lanes_Of (Of_Unit, Item, Value);
            begin
               if Lanes > 0
                 and then Lanes * Landin.Targets.Bytes
                   (Size_Of (Landin.IR.Lane_Type_Of (Of_Unit, Item, Value),
                             Facts)) = 32
               then
                  return True;
               end if;
            end;
         end loop;
         return False;
      end Writes_Upper;

      procedure Emit_Routine
        (Item : Landin.IR.Item_Id;
         Allocation_Plan : Allocation.Plan; Layout : Frame) is
         --  D471's checks, unless the routine runs before its thread has
         --  a thread pointer (D504).
         Checks : constant Boolean := Prepares
           and then not Landin.Backend.Runs_Before_Thread_Pointer
             (Facts, Symbol (Item));
         Path_Layouts : Landin.IR.Shape_Measurement.Layout_Cache;
         Result : constant Landin.Types.Type_Kind :=
           Landin.IR.Result_Of (Of_Unit, Item);
         C_Plan : constant C_ABI.Plan :=
           (if Is_C_Item (Item) then
              C_ABI.Signature_Plan
                (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item), Facts)
            else (Count => 0, others => <>));
         Use_Data : Use_Buffers.Buffer
           (if Optimized then Landin.IR.Value_Count (Of_Unit, Item) else 0);
         Uses : Use_Counts renames Use_Data.Data.all;
         --  How many instructions name each slot, at size and speed.
         Reference_Data : Use_Buffers.Buffer
           (if Optimized then Landin.IR.Slot_Count (Of_Unit, Item) else 0);
         References : Use_Counts renames Reference_Data.Data.all;
         --  At size and speed, one for each load of an atom whose check
         --  cannot fail, which Prove_Atom_Loads finds.
         Proven_Data : Use_Buffers.Buffer
           (if Optimized then Landin.IR.Value_Count (Of_Unit, Item) else 0);
         Proven : Use_Counts renames Proven_Data.Data.all;
         --  At size and speed, how many of each value's uses are the
         --  length of a slice address whose check is removed, which reads
         --  no length: a load read only there is not made.
         Unread_Data : Use_Buffers.Buffer
           (if Optimized then Landin.IR.Value_Count (Of_Unit, Item) else 0);
         Unread : Use_Counts renames Unread_Data.Data.all;
         --  At speed, one for each block a loop begins at.
         Head_Data : Use_Buffers.Buffer
           (if Options.Optimize = Landin.Optimization.Speed
            then Landin.IR.Block_Count (Of_Unit, Item) else 0);
         Loop_Heads : Use_Counts renames Head_Data.Data.all;
         --  D5340: one for each block whose one way in is the jump that
         --  ends the block before it, when optimized.
         Previous_Data : Use_Buffers.Buffer
           (if Optimized then Landin.IR.Block_Count (Of_Unit, Item) else 0);
         Only_From_Previous : Use_Counts renames Previous_Data.Data.all;
         Packed_Until : Natural := 0;
         Current_Position : Natural := 0;
         Current_Block : Landin.IR.Block_Id := Landin.IR.No_Block;
         Next_Instruction : Landin.IR.Value_Id := Landin.IR.No_Value;
         Fused_Branch : Landin.IR.Value_Id := Landin.IR.No_Value;
         --  D338's choice whose condition a comparison left in the flags,
         --  and the condition code that holds it.
         Fused_Choice : Landin.IR.Value_Id := Landin.IR.No_Value;
         Choice_Flags : Unbounded.Unbounded_String;
         --  D4500: an addition that cannot trap whose addend is a choice
         --  of one or zero right before it, on a condition the carry flag
         --  alone holds, which that choice made as one sbb or adc.
         Fused_Increment : Landin.IR.Value_Id := Landin.IR.No_Value;
         --  An element address whose one use is the next instruction's
         --  indirect access is not formed: that access reads through the
         --  memory operand Folded_Address instead.
         Folded_User : Landin.IR.Value_Id := Landin.IR.No_Value;
         Folded_Address : Unbounded.Unbounded_String;
         --  D2156: the load the allocator forwarded to its one use, the
         --  next instruction, and the memory operand that use reads it
         --  through.  Any other forwarded value is in the accumulator.
         Forwarded_Load : Landin.IR.Value_Id := Landin.IR.No_Value;
         Forwarded_Operand : Unbounded.Unbounded_String;
         --  Lowering carries a checked address to its access through an
         --  address slot, the access's type witness.  When that slot is a
         --  compiler temporary named by just the one store and the one
         --  load between, neither moves anything the fold leaves behind.
         Skipped_Store, Skipped_Load : Landin.IR.Value_Id :=
           Landin.IR.No_Value;
         --  D3175: the load of a call's status that is not made, its
         --  failure test reading %r10d, where the call left the status.
         Status_Load : Landin.IR.Value_Id := Landin.IR.No_Value;
         --  An element address carried to several accesses, each through
         --  a temporary of its own or the address itself, as an element
         --  swapped in place is, is not formed either while the registers
         --  its memory operand names hold through the last of them: each
         --  access reads through that operand, Reached naming it in
         --  Reach_Operands, and the temporaries' stores and loads, which
         --  Carrying marks, move nothing.
         Reached_Data : Use_Buffers.Buffer
           (if Optimized then Landin.IR.Value_Count (Of_Unit, Item) else 0);
         Reached : Use_Counts renames Reached_Data.Data.all;
         Carrying_Data : Use_Buffers.Buffer
           (if Optimized then Landin.IR.Value_Count (Of_Unit, Item) else 0);
         Carrying : Use_Counts renames Carrying_Data.Data.all;
         Reach_Operands : Operand_Vectors.Vector;
         Exit_Count : Natural := 0;
         Shared_Epilogue : constant String := Label (Item, 1) & "_epilogue";

         --  Each failed check's trap, laid out after the body.
         Traps : Trap_Vectors.Vector;
         --  D6061: the rare paths a body optimized for speed branches out
         --  to and back from, laid out after it ahead of the traps, so the
         --  common path falls straight through.  A line ending in a colon
         --  is a label, one starting with a tab is written as it is, and
         --  any other is an instruction.
         Rare_Paths : Operand_Vectors.Vector;
         --  D467: the largest area the body reserves or pushes below its
         --  frame, and whether a failed check calls out on this stack.
         Deepest_Area : Landin.Targets.Byte_Count := 0;
         Calls_Panic : Boolean := False;
         Pushed_Arguments : Landin.Targets.Byte_Count := 0;
         --  D471: whether a stack limit check branches to this routine's
         --  own stack_exhausted trap, laid out after the others.
         Limit_Trapped : Boolean := False;
         Limit_Trap : constant String := Label (Item, 1) & "_stack_limit";

         --  D471: branch to the limit trap when the stack pointer less
         --  Bytes is below the current stack's limit, before anything is
         --  written there.  %r11 is scratch wherever a frame or an area is
         --  reserved.
         procedure Check_Limit (Bytes : Landin.Targets.Byte_Count);

         function Size_Of_Value
           (Value : Landin.IR.Value_Id) return Held_Size
           is (Size_Of
                 (Landin.IR.Result_Of (Of_Unit, Item, Value), Facts));

         function Size_Of_Slot (Slot : Landin.IR.Slot_Id) return Held_Size
           is (Size_Of (Landin.IR.Type_Of (Of_Unit, Item, Slot), Facts));

         --  Locations retain their carrier width.  A byte projection is
         --  explicit (not a qword register accidentally used by movb); an
         --  address query is separate and refuses an unhomed register.
         function Value_Operand
           (Value : Landin.IR.Value_Id; Width : Held_Size) return String;
         function Value_Operand (Value : Landin.IR.Value_Id) return String
           is (Value_Operand (Value, Size_Of_Value (Value)));
         function Value_Address (Value : Landin.IR.Value_Id) return String;
         function Slot_Cell (Slot : Landin.IR.Slot_Id) return String;
         function Slot_Address (Slot : Landin.IR.Slot_Id) return String;
         procedure Load_Value (Value : Landin.IR.Value_Id);
         function Value_Label (Value : Landin.IR.Value_Id) return String;
         procedure Store_Value (Value : Landin.IR.Value_Id; From : String);
         function Source_Operand (Value : Landin.IR.Value_Id) return String;

         function Is_XMM (Operand : String) return Boolean is
           (Operand'Length >= 4
            and then Operand (Operand'First .. Operand'First + 3)
              = "%xmm");

         --  Whether an operand is a register's own name.  `%` begins one,
         --  and begins a segment-prefixed memory operand as well: D496's
         --  `%fs:datum@tpoff` is storage, which the colon tells apart.
         function Is_Register (Operand : String) return Boolean is
           (Operand'Length > 1
            and then Operand (Operand'First) = '%'
            and then (for all Letter of Operand => Letter /= ':'));

         --  One float move.  Between two XMM registers it copies the
         --  whole register: movss and movsd merge into the destination's
         --  upper lanes and so wait for whatever wrote it last, which is
         --  a dependence the scalar value never had.  A move with a memory
         --  side stays scalar, the width that place holds.
         function Float_Move
           (Single : Boolean; From, To : String) return String
           is ((if Is_XMM (From) and then Is_XMM (To)
                then (if Single then "movaps " else "movapd ")
                else (if Single then "movss " else "movsd "))
               & From & ", " & To);

         --  An immediate's image as the unsigned pattern of one or two
         --  bytes it stands for, so a 32-bit move of it zero-extends.
         function Unsigned_Image
           (Size : Held_Size; Immediate : String) return String;

         function Unsigned_Image
           (Size : Held_Size; Immediate : String) return String
         is
            Number : constant Landin.Types.Folded := Landin.Types.Folded'Value
              (Immediate (Immediate'First + 1 .. Immediate'Last));
            Modulus : constant Landin.Types.Folded :=
              (if Size = Landin.Targets.Byte_1 then 2 ** 8 else 2 ** 16);
         begin
            return Trimmed (Landin.Types.Folded'Image
              (if Number < 0 then Number + Modulus else Number));
         end Unsigned_Image;

         --  One general move at one width.  Size and speed write a one- or
         --  two-byte value moving into a register to the whole of its
         --  32-bit name, zero-extended: a narrower write merges into the
         --  register and so waits for whatever wrote it last.  Every
         --  reader names that register at the value's own width, and the
         --  accumulator so loaded holds the value zero-extended.
         function Move (Size : Held_Size; From, To : String) return String
           is (if Optimized
                 and then Size in Landin.Targets.Byte_1
                                | Landin.Targets.Byte_2
                 and then Doubleword (To) /= ""
                 and then From /= "%ah"
               then (if From = To then ""
                     elsif From (From'First) = '$'
                     then "movl $" & Unsigned_Image (Size, From)
                       & ", " & Doubleword (To)
                     else (if Size = Landin.Targets.Byte_1 then "movzbl "
                           else "movzwl ")
                       & From & ", " & Doubleword (To))
               else "mov" & Suffix (Size) & " " & From & ", " & To);

         function Value_Operand
           (Value : Landin.IR.Value_Id; Width : Held_Size) return String
         is
            Place : Allocation.Location renames
              Allocation_Plan.Value (Positive (Value));
         begin
            if Optimized and then Place.Forwarded then
               --  D2156: where the next instruction reads it.
               return (if Forwarded_Load = Value
                       then Unbounded.To_String (Forwarded_Operand)
                       else Accumulator (Width));
            elsif Optimized and then Place.Kind = Allocation.Absent
              and then Allocation.Pooled (Of_Unit, Item, Value)
            then
               --  D2092: a float constant every use of which takes a
               --  memory operand is read from the pool.
               return Pool_Operand
                 (Size_Of_Value (Value) = Landin.Targets.Byte_4,
                  Landin.IR.Number_Of (Of_Unit, Item, Value));
            elsif Width > Place.Size or else Place.Kind = Allocation.Absent
            then
               raise Landin.Compiler_Defect with
                 "invalid value location width";
            elsif Place.Kind = Allocation.GP then
               return Allocation.Name (Place.Register, Width);
            elsif Place.Kind = Allocation.SSE then
               return Allocation.Name (Place.Float_Register);
            end if;
            return Cell (Value_Offset (Layout, Value));
         end Value_Operand;

         function Value_Address (Value : Landin.IR.Value_Id) return String is
         begin
            if Allocation_Plan.Value (Positive (Value)).Kind
                 /= Allocation.Stack
              or else not Has_Value_Home (Layout, Value)
            then
               raise Landin.Compiler_Defect with
                 "an unhomed value was addressed";
            end if;
            return Cell (Value_Offset (Layout, Value));
         end Value_Address;

         function Slot_Cell (Slot : Landin.IR.Slot_Id) return String is
            Place : Allocation.Location renames
              Allocation_Plan.Slot (Positive (Slot));
         begin
            if Place.Kind = Allocation.GP then
               return Allocation.Name (Place.Register, Place.Size);
            elsif Place.Kind = Allocation.SSE then
               return Allocation.Name (Place.Float_Register);
            end if;
            return Cell (Slot_Offset (Layout, Slot));
         end Slot_Cell;

         Flag_Reader : Landin.IR.Value_Id := Landin.IR.No_Value;
         Chain_End : Landin.IR.Block_Id := Landin.IR.No_Block;

         procedure Select_Chain (First : Landin.IR.Block_Id);
         procedure Select_Chain (First : Landin.IR.Block_Id) is
            C : constant Product_Chain :=
              Chain_At (Of_Unit, Item, First, Uses, References,
                        Only_From_Previous);
            function GP (S : Landin.IR.Slot_Id) return Boolean is
              (Allocation_Plan.Slot (Positive (S)).Kind = Allocation.GP);
         begin
            if C.Last = Landin.IR.No_Block or else not GP (C.Carry)
              or else not GP (C.Index) or else not GP (C.Destination)
              or else not GP (C.Factor)
              or else Allocation_Plan.Slot (Positive (C.Source)).Kind
                not in Allocation.GP | Allocation.Stack
            then
               return;
            end if;
            declare
               K : constant String := Slot_Cell (C.Carry);
               I : constant String := Slot_Cell (C.Index);
               P : constant String :=
                 (if GP (C.Source) then Slot_Cell (C.Source) else "%rcx");
               Dest : constant String :=
                 "(" & Slot_Cell (C.Destination) & "," & I & ",8)";
               Low : constant String :=
                 (if C.Mode = Minus_Product then "%rdx" else "%rax");
            begin
               if K = I or else K = Slot_Cell (C.Destination)
                 or else K = P or else K = Slot_Cell (C.Factor)
               then
                  return;
               end if;
               --  The three scratch registers have no allocated homes.
               --  mulx reads its address before writing its high result.
               if not GP (C.Source) then
                  Emit ("movq " & Slot_Cell (C.Source) & ", %rcx");
               end if;
               Emit ("movq " & Slot_Cell (C.Factor) & ", %rdx");
               Emit ("mulxq (" & P & "," & I & ",8), %rax, %rcx");
               Emit ("addq " & K & ", %rax");
               Emit ("movq %rcx, " & K);
               Emit ("adcq $0, " & K);
               if C.Mode = Plus_Product then
                  Emit ("addq " & Dest & ", %rax");
               elsif C.Mode = Minus_Product then
                  Emit ("movq " & Dest & ", %rdx");
                  Emit ("subq %rax, %rdx");
               end if;
               if C.Mode /= Product then
                  --  A borrow increases the high word owed.
                  Emit ("adcq $0, " & K);
               end if;
               Emit ("movq " & Low & ", " & Dest);
               Chain_End := C.Last;
            end;
         end Select_Chain;

         function Slot_Address (Slot : Landin.IR.Slot_Id) return String is
         begin
            if not Has_Slot_Home (Layout, Slot) then
               raise Landin.Compiler_Defect with
                 "an unhomed slot was addressed";
            end if;
            return Cell (Slot_Offset (Layout, Slot));
         end Slot_Address;

         --  A value as an instruction's source operand: size and speed
         --  write an integer constant as its immediate where it fits one.
         function Source_Operand (Value : Landin.IR.Value_Id) return String
         is
            Constant_Image : constant String :=
              (if Optimized
               then Allocation.Immediate (Of_Unit, Item, Value, Facts)
               else "");
         begin
            return (if Constant_Image /= "" then Constant_Image
                    else Value_Operand (Value));
         end Source_Operand;

         procedure Load_Value (Value : Landin.IR.Value_Id) is
            Held : constant Held_Size := Size_Of_Value (Value);
         begin
            if Allocation_Plan.Value (Positive (Value)).Kind
              = Allocation.SSE
            then
               Emit ((if Held = Landin.Targets.Byte_4 then "movd "
                      else "movq ") & Value_Operand (Value)
                     & ", " & Accumulator (Held));
            elsif not Optimized
              or else not Allocation_Plan.Value (Positive (Value)).Forwarded
              or else Source_Operand (Value) /= Accumulator (Held)
            then
               Emit (Move (Held, Source_Operand (Value), Accumulator (Held)));
            end if;
         end Load_Value;

         --  %rax compared with Bound at 64 bits.  Size and speed write a
         --  bound that fits a sign-extended imm32 as one, which is the
         --  same 64-bit number at either signedness.
         procedure Compare_Accumulator (Bound : Landin.Types.Folded);

         procedure Compare_Accumulator (Bound : Landin.Types.Folded) is
            Image : constant String :=
              Trimmed (Landin.Types.Folded'Image (Bound));
         begin
            if Optimized and then Bound in -(2 ** 31) .. 2 ** 31 - 1 then
               Emit ("cmpq $" & Image & ", %rax");
            else
               Emit ("movabsq $" & Image & ", %rcx");
               Emit ("cmpq %rcx, %rax");
            end if;
         end Compare_Accumulator;

         --  D6161: an integer converted to a float writes only the low
         --  lane of its register and keeps the rest, so the conversion
         --  waits for whatever wrote that register last, a division the
         --  step before when D6160 packed it.  At speed the register is
         --  cleared first, which waits for nothing.
         procedure Clear_Conversion_Destination
           (Register : String := "%xmm0");
         procedure Clear_Conversion_Destination
           (Register : String := "%xmm0") is
         begin
            if Options.Optimize = Landin.Optimization.Speed then
               Emit ("xorps " & Register & ", " & Register);
            end if;
         end Clear_Conversion_Destination;

         --  Value zero-extended into the whole of %rax from Width.
         procedure Load_Unsigned
           (Value : Landin.IR.Value_Id; Width : Held_Size);

         procedure Load_Unsigned
           (Value : Landin.IR.Value_Id; Width : Held_Size) is
         begin
            if Optimized then
               Emit ((case Width is
                         when Landin.Targets.Byte_1 => "movzbl ",
                         when Landin.Targets.Byte_2 => "movzwl ",
                         when Landin.Targets.Byte_4 => "movl ",
                         when Landin.Targets.Byte_8 => "movq ")
                     & Value_Operand (Value)
                     & (if Width = Landin.Targets.Byte_8 then ", %rax"
                        else ", %eax"));
            else
               Emit ("movq $0, %rax");
               Emit ("mov" & Suffix (Width) & " " & Value_Operand (Value)
                     & ", " & Accumulator (Width));
            end if;
         end Load_Unsigned;

         procedure Store_Value (Value : Landin.IR.Value_Id; From : String) is
            Held : constant Held_Size := Size_Of_Value (Value);
         begin
            --  AH cannot be encoded with any REX prefix.  The allocator's
            --  high registers require one even for a one-byte destination.
            if Allocation_Plan.Value (Positive (Value)).Kind
              = Allocation.SSE
            then
               Emit ((if Held = Landin.Targets.Byte_4 then "movd "
                      else "movq ") & From & ", " & Value_Operand (Value));
            elsif From = "%ah"
              and then Allocation_Plan.Value (Positive (Value)).Kind
                = Allocation.GP
            then
               Emit ("movb %ah, %al");
               Emit ("movb %al, " & Value_Operand (Value));
            elsif not Optimized
              or else not Allocation_Plan.Value (Positive (Value)).Forwarded
              or else From /= Value_Operand (Value)
            then
               Emit (Move (Held, From, Value_Operand (Value)));
            end if;
         end Store_Value;

         --  D32's three compact whole-array operations, a clear, a copy and a
         --  fill, ask for the same target-derived shape and base address,
         --  whether they reach an array or an array field.  A whole
         --  aggregate's [0540] clear reuses the base for the complete padded
         --  extent of its storage.  Keep that replay in one place: a field is
         --  an IR identity, never an offset.
         function Array_Length_Of
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps)
            return Landin.IR.Element_Total;
         function Element_Shape_Of
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps) return Landin.IR.Field_Shape;
         function Array_Element_Of
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps)
            return Landin.Types.Scalar_Name;
         function Element_Bytes_Of
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps) return Landin.Targets.Byte_Count;
         procedure Add_Storage_Offset
           (At_Offset : Landin.Targets.Byte_Count;
            Register  : String);
         procedure Storage_Address
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Register      : String;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps);
         function Whole_Clear_Extent
           (Place  : Landin.IR.Storage;
            Field  : Natural;
            Nested : Landin.IR.Path_Step_Array)
            return Landin.Targets.Byte_Count;
         function Stored_Field_Shape
           (Place : Landin.IR.Storage; Field : Positive)
            return Landin.IR.Field_Shape;
         --  D126: the part a variant operation reaches, which is its base
         --  field and then whatever run [0420] composed below it.
         function Root_Shape_Of
           (Place : Landin.IR.Storage; Field : Natural)
            return Landin.IR.Field_Shape;
         --  D127: the part a base position names.  For storage that is an
         --  array that is [0520]'s element, which is what a known index of
         --  a scalar array has always meant; for a struct it is [0750]'s
         --  field.
         function Part_Shape_Of
           (Place : Landin.IR.Storage; Which : Landin.IR.Part_Position)
            return Landin.IR.Field_Shape;
         function Reached_Shape
           (Place  : Landin.IR.Storage;
            Field  : Natural;
            Nested : Landin.IR.Path_Step_Array)
            return Landin.IR.Field_Shape;

         function Path_Offset
           (Shape : Landin.IR.Field_Shape;
            Path  : Landin.IR.Path_Step_Array)
            return Landin.Targets.Byte_Count;

         function Array_Length_Of
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps) return Landin.IR.Element_Total
         is
         begin
            if Payload_Field > 0 then
               return Landin.IR.Nth_Variant_Case_Field
                 (Of_Unit, Reached_Shape (Place, Field, Nested),
                  Positive (Which), Positive (Payload_Field)).Length;
            end if;
            if Nested'Length > 0 then
               return Reached_Shape (Place, Field, Nested).Length;
            end if;
            return Root_Shape_Of (Place, Field).Length;
         end Array_Length_Of;

         --  D127: where a run starts.  A positive base field is that
         --  field's shape; base zero is storage that is itself an array,
         --  said as one shape so a run may start there too.
         function Root_Shape_Of
           (Place : Landin.IR.Storage; Field : Natural)
            return Landin.IR.Field_Shape
         is (if Field > 0
             then Part_Shape_Of (Place, Landin.IR.Part_Position (Field))
             else (case Place.Kind is
                      when Landin.IR.Module_Datum =>
                        Landin.IR.Whole_Array_Shape (Of_Unit, Place.Datum),
                      when Landin.IR.Frame_Slot =>
                        Landin.IR.Whole_Slot_Array_Shape
                          (Of_Unit, Item, Place.Slot),
                      when Landin.IR.Runtime_Address =>
                        Landin.IR.Address_Shape
                          (Of_Unit, Item, Place.Address)));

         function Part_Shape_Of
           (Place : Landin.IR.Storage; Which : Landin.IR.Part_Position)
            return Landin.IR.Field_Shape
         is (case Place.Kind is
                when Landin.IR.Module_Datum =>
                  (if Landin.IR.Result_Of (Of_Unit, Place.Datum)
                        = Landin.Types.Fixed_Array
                   then Landin.IR.Array_Element_Shape (Of_Unit, Place.Datum)
                   else Landin.IR.Nth_Field_Shape
                     (Of_Unit, Place.Datum, Positive (Which))),
                when Landin.IR.Frame_Slot =>
                  (if Landin.IR.Is_Array (Of_Unit, Item, Place.Slot)
                   then Landin.IR.Slot_Array_Element_Shape
                     (Of_Unit, Item, Place.Slot)
                   else Landin.IR.Nth_Slot_Field_Shape
                     (Of_Unit, Item, Place.Slot, Positive (Which))),
                when Landin.IR.Runtime_Address =>
                  (if Landin.IR.Address_Shape
                        (Of_Unit, Item, Place.Address).Kind
                        = Landin.IR.Array_Field_Shape
                   then Landin.IR.Array_Element_Shape
                     (Of_Unit,
                      Landin.IR.Address_Shape
                        (Of_Unit, Item, Place.Address))
                   else Landin.IR.Nth_Aggregate_Field
                     (Of_Unit,
                      Landin.IR.Address_Shape
                        (Of_Unit, Item, Place.Address),
                      Positive (Which))));

         --  D121: the shape of one element of the array an operation
         --  reaches.  A scalar element answers as itself, so every caller
         --  that only wants a width still gets one.
         function Reached_Shape
           (Place  : Landin.IR.Storage;
            Field  : Natural;
            Nested : Landin.IR.Path_Step_Array)
            return Landin.IR.Field_Shape
         is (Landin.IR.Shape_At
               (Of_Unit, Root_Shape_Of (Place, Field), Nested));

         function Element_Shape_Of
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps) return Landin.IR.Field_Shape
         is
         begin
            if Payload_Field > 0 then
               return Landin.IR.Array_Element_Shape
                 (Of_Unit,
                  Landin.IR.Nth_Variant_Case_Field
                    (Of_Unit,
                     Reached_Shape (Place, Field, Nested),
                     Positive (Which), Positive (Payload_Field)));
            end if;
            if Nested'Length > 0 then
               return Landin.IR.Array_Element_Shape
                 (Of_Unit,
                  Reached_Shape (Place, Field, Nested));
            end if;
            case Place.Kind is
               when Landin.IR.Module_Datum =>
                  if Field = 0 then
                     return Landin.IR.Array_Element_Shape
                       (Of_Unit, Place.Datum);
                  end if;
                  return Landin.IR.Array_Element_Shape
                    (Of_Unit,
                     Landin.IR.Nth_Field_Shape
                       (Of_Unit, Place.Datum, Positive (Field)));
               when Landin.IR.Frame_Slot =>
                  if Field = 0 then
                     return Landin.IR.Slot_Array_Element_Shape
                       (Of_Unit, Item, Place.Slot);
                  end if;
                  return Landin.IR.Array_Element_Shape
                    (Of_Unit,
                     Landin.IR.Nth_Slot_Field_Shape
                       (Of_Unit, Item, Place.Slot, Positive (Field)));
               when Landin.IR.Runtime_Address =>
                  return Landin.IR.Array_Element_Shape
                    (Of_Unit, Root_Shape_Of (Place, Field));
            end case;
         end Element_Shape_Of;

         function Array_Element_Of
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps) return Landin.Types.Scalar_Name
         is (Element_Shape_Of
               (Place, Field, Which, Payload_Field, Nested).Element);

         --  How many target bytes one element takes.
         function Element_Bytes_Of
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps) return Landin.Targets.Byte_Count
         is
            Shape : constant Landin.IR.Field_Shape :=
              Element_Shape_Of (Place, Field, Which, Payload_Field, Nested);
            Size : Landin.Targets.Byte_Count;
            Alignment : Landin.Targets.Byte_Alignment;
         begin
            Landin.Backend.Field_Extent
              (Of_Unit, Shape, Facts, Size, Alignment);
            return Size;
         end Element_Bytes_Of;

         procedure Add_Storage_Offset
           (At_Offset : Landin.Targets.Byte_Count;
            Register  : String) is
         begin
            if At_Offset = 0 then
               return;
            end if;

            if Machine.Fits_Arithmetic_Immediate (At_Offset) then
               Emit
                 ("addq $"
                  & Trimmed (Landin.Targets.Byte_Count'Image (At_Offset))
                  & ", " & Register);
            else
               Emit
                 ("movabsq $"
                  & Trimmed (Landin.Targets.Byte_Count'Image (At_Offset))
                  & ", %rdx");
               Emit ("addq %rdx, " & Register);
            end if;
         end Add_Storage_Offset;

         procedure Storage_Address
           (Place         : Landin.IR.Storage;
            Field         : Natural;
            Register      : String;
            Which         : Natural := 0;
            Payload_Field : Natural := 0;
            Nested        : Landin.IR.Path_Step_Array :=
              Landin.IR.No_Path_Steps) is
         begin
            case Place.Kind is
               when Landin.IR.Module_Datum =>
                  --  D496: a thread's instance is at its offset from the
                  --  thread pointer, whose own address is the word there.
                  if Landin.Backend.In_Thread_Storage
                    (Of_Unit, Facts, Place.Datum)
                  then
                     Thread_Base (Register);
                     Emit ("leaq " & Thread_Offset (Symbol (Place.Datum))
                           & "(" & Register & "), " & Register);
                  else
                     Emit ("leaq " & Symbol (Place.Datum) & "(%rip), "
                           & Register);
                  end if;
                  if Field > 0 then
                     declare
                        At_Offset : constant Landin.Targets.Byte_Count :=
                          Field_Offset
                            (Place.Datum, Landin.IR.Part_Position (Field));
                     begin
                        Add_Storage_Offset (At_Offset, Register);
                     end;
                  end if;
               when Landin.IR.Frame_Slot =>
                  if not Has_Slot_Home (Layout, Place.Slot) then
                     raise Landin.Compiler_Defect with
                       "an unhomed storage slot was addressed";
                  end if;
                  Emit
                    ("leaq "
                     & Cell
                         ((if Field = 0
                           then Landin.Backend.Slot_Offset
                             (Layout, Place.Slot)
                           else Landin.Backend.Field_Offset
                             (Of_Unit, Item, Layout, Place.Slot,
                              Landin.IR.Part_Position (Field), Facts)))
                     & ", " & Register);
               when Landin.IR.Runtime_Address =>
                  Emit ("movq " & Slot_Cell (Place.Address) & ", "
                        & Register);
                  if Field > 0 then
                     declare
                        At_Offset : constant Landin.Targets.Byte_Count :=
                          Path_Offset
                            (Landin.IR.Address_Shape
                               (Of_Unit, Item, Place.Address),
                             [1 =>
                                (Field => Landin.IR.Part_Position (Field),
                                 Case_Index => 0)]);
                     begin
                        Add_Storage_Offset (At_Offset, Register);
                     end;
                  end if;
            end case;

            --  The base field first, then D118's run down to the part the
            --  operation names, and then the case it selected inside that
            --  part.  D126 is what makes the run come before the case: the
            --  variant part may sit below the base field, and its payload
            --  offset is its own shape's and not the base field's.  A run
            --  *below* a selected payload is a Case_Index step of the same
            --  run, so nothing is ever added after the payload.
            if Nested'Length > 0 then
               declare
                  At_Offset : constant Landin.Targets.Byte_Count :=
                    Path_Offset (Root_Shape_Of (Place, Field), Nested);
               begin
                  Add_Storage_Offset (At_Offset, Register);
               end;
            end if;

            if Payload_Field > 0 then
               declare
                  At_Offset : constant Landin.Targets.Byte_Count :=
                    Landin.Backend.Variant_Payload_Field_Offset
                      (Of_Unit, Reached_Shape (Place, Field, Nested),
                       Positive (Which), Positive (Payload_Field), Facts,
                       Path_Layouts);
               begin
                  Add_Storage_Offset (At_Offset, Register);
               end;
            end if;
         end Storage_Address;

         function Whole_Clear_Extent
           (Place  : Landin.IR.Storage;
            Field  : Natural;
            Nested : Landin.IR.Path_Step_Array)
            return Landin.Targets.Byte_Count
         is
            Whole_Aggregate : constant Boolean :=
              Field = 0 and then Nested'Length = 0
              and then
                (case Place.Kind is
                    when Landin.IR.Module_Datum =>
                      Landin.IR.Result_Of (Of_Unit, Place.Datum)
                        = Landin.Types.Aggregate,
                    when Landin.IR.Frame_Slot =>
                      Landin.IR.Is_Aggregate
                        (Of_Unit, Item, Place.Slot),
                    when Landin.IR.Runtime_Address =>
                      Landin.IR.Address_Shape
                        (Of_Unit, Item, Place.Address).Kind
                        = Landin.IR.Aggregate_Field_Shape);
         begin
            --  D120 clears one whole child, however far down D118's path it
            --  went; D127 lets that run start at whole array storage, so an
            --  element is reached the same way.  Either way the extent is the
            --  reached part's own, replayed against this target.
            if (Field > 0 or else Nested'Length > 0)
              and then Reached_Shape (Place, Field, Nested).Kind
                         = Landin.IR.Aggregate_Field_Shape
            then
               declare
                  Size : Landin.Targets.Byte_Count;
                  Alignment : Landin.Targets.Byte_Alignment;
               begin
                  Landin.Backend.Field_Extent
                    (Of_Unit, Reached_Shape (Place, Field, Nested),
                     Facts, Size, Alignment);
                  return Size;
               end;
            end if;

            if not Whole_Aggregate then
               return
                 Landin.Targets.Byte_Count
                   (Array_Length_Of
                      (Place, Field, Nested => Nested))
                 * Element_Bytes_Of (Place, Field, Nested => Nested);
            end if;

            case Place.Kind is
               when Landin.IR.Module_Datum =>
                  declare
                     Placed : Landin.Targets.Placement;
                     Ignored : Landin.Targets.Byte_Count;
                  begin
                     Place_Fields (Place.Datum, Placed, 0, Ignored);
                     return Landin.Targets.Size_Of (Placed);
                  end;

               when Landin.IR.Frame_Slot =>
                  declare
                     Size : Landin.Targets.Byte_Count;
                     Alignment : Landin.Targets.Byte_Alignment;
                  begin
                     Landin.Backend.Aggregate_Extent
                       (Of_Unit, Item, Place.Slot, Facts, Size, Alignment);
                     return Size;
                  end;
               when Landin.IR.Runtime_Address =>
                  declare
                     Size : Landin.Targets.Byte_Count;
                     Alignment : Landin.Targets.Byte_Alignment;
                  begin
                     Landin.Backend.Field_Extent
                       (Of_Unit,
                        Landin.IR.Address_Shape
                          (Of_Unit, Item, Place.Address),
                        Facts, Size, Alignment);
                     return Size;
                  end;
            end case;
         end Whole_Clear_Extent;

         function Part_Alignment
           (Place  : Landin.IR.Storage;
            Field  : Natural;
            Nested : Landin.IR.Path_Step_Array)
            return Landin.Targets.Byte_Alignment;

         function Part_Alignment
           (Place  : Landin.IR.Storage;
            Field  : Natural;
            Nested : Landin.IR.Path_Step_Array)
            return Landin.Targets.Byte_Alignment
         is
            Size : Landin.Targets.Byte_Count;
            Alignment : Landin.Targets.Byte_Alignment;
         begin
            if Field = 0 and then Nested'Length = 0 then
               case Place.Kind is
                  when Landin.IR.Module_Datum =>
                     if Landin.IR.Result_Of (Of_Unit, Place.Datum)
                          = Landin.Types.Aggregate
                     then
                        declare
                           Placed : Landin.Targets.Placement;
                           Ignored : Landin.Targets.Byte_Count;
                        begin
                           Place_Fields (Place.Datum, Placed, 0, Ignored);
                           return Landin.Targets.Alignment_Of (Placed);
                        end;
                     end if;
                  when Landin.IR.Frame_Slot =>
                     if Landin.IR.Is_Aggregate (Of_Unit, Item, Place.Slot)
                     then
                        Landin.Backend.Aggregate_Extent
                          (Of_Unit, Item, Place.Slot, Facts,
                           Size, Alignment);
                        return Alignment;
                     end if;
                  when Landin.IR.Runtime_Address =>
                     if Landin.IR.Address_Shape
                          (Of_Unit, Item, Place.Address).Kind
                        = Landin.IR.Aggregate_Field_Shape
                     then
                        Landin.Backend.Field_Extent
                          (Of_Unit,
                           Landin.IR.Address_Shape
                             (Of_Unit, Item, Place.Address),
                           Facts, Size, Alignment);
                        return Alignment;
                     end if;
               end case;
            end if;
            Landin.Backend.Field_Extent
              (Of_Unit, Reached_Shape (Place, Field, Nested), Facts,
               Size, Alignment);
            return Alignment;
         end Part_Alignment;

         function Stored_Field_Shape
           (Place : Landin.IR.Storage; Field : Positive)
            return Landin.IR.Field_Shape
         is
           (case Place.Kind is
               when Landin.IR.Module_Datum =>
                 Landin.IR.Nth_Field_Shape
                   (Of_Unit, Place.Datum, Field),
               when Landin.IR.Frame_Slot =>
                 Landin.IR.Nth_Slot_Field_Shape
                   (Of_Unit, Item, Place.Slot, Field),
               when Landin.IR.Runtime_Address =>
                 Landin.IR.Nth_Aggregate_Field
                   (Of_Unit,
                    Landin.IR.Address_Shape
                      (Of_Unit, Item, Place.Address),
                    Field));

         --  How far into one field the whole of D118's path reaches.  Each
         --  ordinary step replays [0750]'s placement over the run the step
         --  before it reached; each selected-case step adds the payload
         --  offset the same tag-first rule gives.  The identities come from
         --  the IR and every byte of the answer is derived here.
         function Path_Offset
           (Shape : Landin.IR.Field_Shape;
            Path  : Landin.IR.Path_Step_Array)
            return Landin.Targets.Byte_Count
           is (Landin.Backend.Path_Offset
                 (Of_Unit, Shape, Path, Facts, Path_Layouts));

         --  A Value_Id restarts in each item, just as a Block_Id does.  The
         --  extra `V` keeps a continuation distinct from a block label.
         function Value_Label (Value : Landin.IR.Value_Id) return String
           is (Local_Prefix & Trimmed (Landin.IR.Item_Id'Image (Item))
               & "_V" & Trimmed (Landin.IR.Value_Id'Image (Value)));

         function Trap_Label
           (Value : Landin.IR.Value_Id; Reason : Landin.Panics.Kind)
            return String
           is (Value_Label (Value) & "_trap_"
               & (case Reason is
                     when Landin.Panics.Out_Of_Range => "range",
                     when Landin.Panics.Overflow => "overflow",
                     when Landin.Panics.Bad_Conversion => "conversion",
                     when Landin.Panics.Unreachable => "unreachable",
                     when Landin.Panics.Stack_Exhausted => "stack"));

         --  Value's trap for Reason is queued once, however many of its
         --  guards branch to it.  One instruction's guards are emitted
         --  together, so its traps are the last ones queued.
         procedure Queue_Trap
           (Value : Landin.IR.Value_Id; Reason : Landin.Panics.Kind);

         procedure Queue_Trap
           (Value : Landin.IR.Value_Id; Reason : Landin.Panics.Kind) is
         begin
            for Index in reverse 1 .. Traps.Last_Index loop
               exit when Traps (Index).Value /= Value;
               if Traps (Index).Reason = Reason then
                  return;
               end if;
            end loop;
            Traps.Append (Pending_Trap'(Value => Value, Reason => Reason));
         end Queue_Trap;

         --  A move through the accumulator, at one width.  Every value
         --  that crosses an instruction crosses it this way.  Size and
         --  speed move directly when either side is a register or the
         --  source is an immediate.
         procedure Carry (Size : Held_Size; From, To : String);

         procedure Carry (Size : Held_Size; From, To : String) is
         begin
            if Optimized and then From = To then
               return;
            elsif Is_XMM (From) or else Is_XMM (To) then
               if Size not in Landin.Targets.Byte_4
                            | Landin.Targets.Byte_8
               then
                  raise Landin.Compiler_Defect with
                    "a non-float carrier reached an XMM register";
               end if;
               if (Is_XMM (From) and then not Is_XMM (To)
                    and then Is_Register (To))
                 or else (Is_XMM (To) and then not Is_XMM (From)
                   and then Is_Register (From))
               then
                  Emit ((if Size = Landin.Targets.Byte_4
                         then "movd " else "movq ")
                        & From & ", " & To);
               else
                  Emit (Float_Move (Size = Landin.Targets.Byte_4, From, To));
               end if;
            elsif Optimized
              and then (Is_Register (From) or else From (From'First) = '$'
                        or else Is_Register (To))
            then
               Emit (Move (Size, From, To));
            else
               Emit (Move (Size, From, Accumulator (Size)));
               Emit ("mov" & Suffix (Size) & " " & Accumulator (Size)
                     & ", " & To);
            end if;
         end Carry;

         --  %rdx at one width: the scratch a store stages a value from
         --  memory through when the accumulator is part of its address.
         --  No address an element or indirect store writes through names
         --  it: its base is %rbp, %rcx or an allocated register, and its
         --  index the accumulator or an allocated register.  D2088: it
         --  was %r11, which the allocator now offers.
         function Staging (Size : Held_Size) return String
           is (case Size is
                  when Landin.Targets.Byte_1 => "%dl",
                  when Landin.Targets.Byte_2 => "%dx",
                  when Landin.Targets.Byte_4 => "%edx",
                  when Landin.Targets.Byte_8 => "%rdx");

         --  A store to a memory operand that may name the accumulator,
         --  which size and speed address elements with.
         procedure Store_Through (Size : Held_Size; From, To : String);

         procedure Store_Through (Size : Held_Size; From, To : String) is
         begin
            if not Optimized or else Is_Register (From)
              or else From (From'First) = '$'
            then
               Carry (Size, From, To);
            else
               Carry (Size, From, Staging (Size));
               Carry (Size, Staging (Size), To);
            end if;
         end Store_Through;

         function Displacement
           (Offset : Landin.Targets.Byte_Count; Base : String) return String
           is (Trimmed (Landin.Targets.Byte_Count'Image (Offset))
               & "(" & Base & ")");

         --  Assembly of the seven-byte scalar copy/clear is 18/16 bytes,
         --  versus 13/15 for the string path.  All other extents through
         --  eight bytes save code with scalar chunks.  Keep this path bounded
         --  so large arrays never make emitted code proportional to extent.
         --  Speed's own bound is Speed_Transfer.
         function Use_Scalar_Transfer
           (Bytes : Landin.Targets.Byte_Count) return Boolean
           is (Bytes in 1 .. 6 or else Bytes = 8
               or else Speed_Unrolled (Bytes));

         function Transfer_Chunk
           (Remaining : Landin.Targets.Byte_Count;
            Max_Width : Landin.Targets.Byte_Count := 8) return Held_Size
           is (if Remaining >= 8 and then Max_Width >= 8
               then Landin.Targets.Byte_8
               elsif Remaining >= 4 and then Max_Width >= 4
               then Landin.Targets.Byte_4
               elsif Remaining >= 2 and then Max_Width >= 2
               then Landin.Targets.Byte_2
               else Landin.Targets.Byte_1);

         procedure Emit_Small_Copy
           (Bytes     : Landin.Targets.Byte_Count;
            Alignment : Landin.Targets.Byte_Alignment := 8);
         procedure Emit_Small_Clear (Bytes : Landin.Targets.Byte_Count);

         procedure Emit_Small_Copy
           (Bytes     : Landin.Targets.Byte_Count;
            Alignment : Landin.Targets.Byte_Alignment := 8)
         is
            Offset : Landin.Targets.Byte_Count := 0;
            Max_Width : constant Landin.Targets.Byte_Count :=
              Copy_Max_Width (Bytes, Alignment);
         begin
            while Offset < Bytes loop
               declare
                  Chunk : constant Held_Size :=
                    Transfer_Chunk (Bytes - Offset, Max_Width);
               begin
                  Emit ("mov" & Suffix (Chunk) & " "
                        & Displacement (Offset, "%rsi") & ", "
                        & Accumulator (Chunk));
                  Emit ("mov" & Suffix (Chunk) & " "
                        & Accumulator (Chunk) & ", "
                        & Displacement (Offset, "%rdi"));
                  Offset := Offset + Landin.Targets.Byte_Count
                    (Landin.Targets.Bytes (Chunk));
               end;
            end loop;
         end Emit_Small_Copy;

         --  D4984: a whole copy of a 16- or 32-byte array slot, a slice's
         --  carrier or an array a vector register holds, at `none` and
         --  `size`, where it would be a `rep movsb`: two moves through
         --  %xmm0, which no value is allocated, for each 16 bytes.  The
         --  string instruction's start-up cost more than the copy, and
         --  [0590]'s snapshots of array operands are such copies.
         procedure Emit_Vector_Copy (Bytes : Landin.Targets.Byte_Count);

         procedure Emit_Vector_Copy (Bytes : Landin.Targets.Byte_Count) is
            Offset : Landin.Targets.Byte_Count := 0;
         begin
            while Offset < Bytes loop
               Emit ("movdqu " & Displacement (Offset, "%rsi") & ", %xmm0");
               Emit ("movdqu %xmm0, " & Displacement (Offset, "%rdi"));
               Offset := Offset + 16;
            end loop;
         end Emit_Vector_Copy;

         --  D6202: past eight bytes, zero %rax once and store registers
         --  rather than immediate $0, saving four bytes per 8-byte store.
         procedure Emit_Small_Clear (Bytes : Landin.Targets.Byte_Count) is
            Offset : Landin.Targets.Byte_Count := 0;
            Use_Register : constant Boolean := Bytes > 8;
         begin
            if Use_Register then
               Emit ("xorl %eax, %eax");
            end if;
            while Offset < Bytes loop
               declare
                  Chunk : constant Held_Size :=
                    Transfer_Chunk (Bytes - Offset);
               begin
                  if Use_Register then
                     Emit ("mov" & Suffix (Chunk) & " "
                           & Accumulator (Chunk) & ", "
                           & Displacement (Offset, "%rdi"));
                  else
                     Emit ("mov" & Suffix (Chunk) & " $0, "
                           & Displacement (Offset, "%rdi"));
                  end if;
                  Offset := Offset + Landin.Targets.Byte_Count
                    (Landin.Targets.Bytes (Chunk));
               end;
            end loop;
         end Emit_Small_Clear;

         --  C ABI chunk transport never touches argument or result registers
         --  as scratch.  %r11 is the object base and %r10 holds one eightbyte.
         --  Partial final chunks read/write only bytes inside the object.
         function Chunk_Bytes
           (Shape : C_ABI.Classification; Index : Positive)
            return Landin.Targets.Byte_Count
           is (Landin.Targets.Byte_Count'Min
                 (8, Shape.Size - Landin.Targets.Byte_Count (Index - 1) * 8));

         --  The C convention's Nth integer argument register: System V's
         --  six, which are the native convention's, or Windows x64's four.
         function C_Argument (Index : Positive) return String
           is (if not Win64
               then Argument_Register (Index, Landin.Targets.Byte_8)
               else (case Index is
                        when 1 => "%rcx", when 2 => "%rdx",
                        when 3 => "%r8", when 4 => "%r9",
                        when others => raise Compiler_Defect
                          with "a fifth Windows x64 argument register"));

         function C_Register
           (Place : C_ABI.Location;
            Index : Positive;
            Returning : Boolean := False) return String
           is (if Place.Shape.Classes (Index) = C_ABI.SSE_Class
                 and then not Place.Indirect
               then "%xmm" & Trimmed
                 (Natural'Image (Place.Registers (Index) - 1))
               elsif Returning
               then (if Place.Registers (Index) = 1
                     then "%rax" else "%rdx")
               else C_Argument (Place.Registers (Index)));

         procedure Load_C_Chunk
           (Offset, Bytes : Landin.Targets.Byte_Count);
         procedure Store_C_Chunk
           (Offset, Bytes : Landin.Targets.Byte_Count);
         procedure Extend_C_Integer
           (Kind : Landin.Types.Type_Kind);
         procedure Load_C_Scalar (Value : Landin.IR.Value_Id);
         procedure Reserve_Stack
           (Bytes : Landin.Targets.Byte_Count; Identity : String);
         procedure Emit_C_Entry;
         procedure Emit_C_Call (Value : Landin.IR.Value_Id);
         procedure Emit_C_Result (Value : Landin.IR.Value_Id);

         procedure Load_C_Chunk
           (Offset, Bytes : Landin.Targets.Byte_Count) is
         begin
            if Bytes = 8 then
               Emit ("movq " & Displacement (Offset, "%r11") & ", %r10");
            elsif Bytes = 4 then
               Emit ("movl " & Displacement (Offset, "%r11") & ", %r10d");
            elsif Bytes = 2 then
               Emit ("movzwq " & Displacement (Offset, "%r11") & ", %r10");
            elsif Bytes = 1 then
               Emit ("movzbq " & Displacement (Offset, "%r11") & ", %r10");
            else
               Emit ("xorq %r10, %r10");
               for Byte in reverse 0 .. Bytes - 1 loop
                  Emit ("shlq $8, %r10");
                  Emit ("movb " & Displacement (Offset + Byte, "%r11")
                        & ", %r10b");
               end loop;
            end if;
         end Load_C_Chunk;

         procedure Store_C_Chunk
           (Offset, Bytes : Landin.Targets.Byte_Count) is
         begin
            if Bytes = 8 then
               Emit ("movq %r10, " & Displacement (Offset, "%r11"));
            elsif Bytes = 4 then
               Emit ("movl %r10d, " & Displacement (Offset, "%r11"));
            elsif Bytes = 2 then
               Emit ("movw %r10w, " & Displacement (Offset, "%r11"));
            elsif Bytes = 1 then
               Emit ("movb %r10b, " & Displacement (Offset, "%r11"));
            else
               for Byte in 0 .. Bytes - 1 loop
                  Emit ("movb %r10b, "
                        & Displacement (Offset + Byte, "%r11"));
                  Emit ("shrq $8, %r10");
               end loop;
            end if;
         end Store_C_Chunk;

         procedure Extend_C_Integer
           (Kind : Landin.Types.Type_Kind) is
         begin
            case Kind is
               when Landin.Types.I8 => Emit ("movsbl %r10b, %r10d");
               when Landin.Types.I16 => Emit ("movswl %r10w, %r10d");
               when others => null;
            end case;
         end Extend_C_Integer;

         procedure Load_C_Scalar (Value : Landin.IR.Value_Id) is
            Bytes : constant Held_Size := Size_Of_Value (Value);
            Source : constant String := Value_Operand (Value, Bytes);
         begin
            case Bytes is
               when Landin.Targets.Byte_1 =>
                  Emit ("movzbq " & Source & ", %r10");
               when Landin.Targets.Byte_2 =>
                  Emit ("movzwq " & Source & ", %r10");
               when Landin.Targets.Byte_4 =>
                  Emit ("movl " & Source & ", %r10d");
               when Landin.Targets.Byte_8 =>
                  Emit ("movq " & Source & ", %r10");
            end case;
            Extend_C_Integer
              (Landin.IR.Result_Of (Of_Unit, Item, Value));
         end Load_C_Scalar;

         procedure Emit_C_Entry is
            Plan : C_ABI.Plan renames C_Plan;
            Hidden : constant Natural :=
              (if Plan.Result.Shape.Aggregate then 1 else 0);
            GP_Bytes : constant Landin.Targets.Byte_Count :=
              Landin.Targets.Byte_Count (Plan.GP_Used) * 8;
            SSE_Bytes : constant Landin.Targets.Byte_Count :=
              Landin.Targets.Byte_Count (Plan.SSE_Used) * 8;
            Saved_Bytes : constant Landin.Targets.Byte_Count :=
              Stack_Align (GP_Bytes + SSE_Bytes,
                           Landin.Targets.Stack_Alignment (Facts), 112);
         begin
            --  The plan allocates each bank in order, including the hidden
            --  result pointer.  Save only the used prefixes before a copy or
            --  partial-chunk helper can clobber them.  This temporary area
            --  does not become IR state.
            Reserve_Stack (Saved_Bytes, "c_entry");
            for Index in 1 .. Plan.GP_Used loop
               Emit ("movq " & C_Argument (Index)
                     & ", " & Displacement
                       (Landin.Targets.Byte_Count (Index - 1) * 8, "%rsp"));
            end loop;
            for Index in 1 .. Plan.SSE_Used loop
               Emit ("movq %xmm" & Trimmed (Natural'Image (Index - 1))
                     & ", " & Displacement
                       (GP_Bytes + Landin.Targets.Byte_Count (Index - 1) * 8,
                        "%rsp"));
            end loop;
            if Hidden = 1 then
               if Plan.Result.Shape.Memory then
                  Emit ("movq 0(%rsp), %r10");
               else
                  Emit ("leaq " & Slot_Address
                        (Landin.IR.Result_Slot (Of_Unit, Item))
                        & ", %r10");
               end if;
               Emit ("movq %r10, " & Slot_Cell
                     (Landin.IR.Nth_Parameter (Of_Unit, Item, 1)));
            end if;
            for Index in Plan.Arguments'Range loop
               declare
                  Place : C_ABI.Location renames Plan.Arguments (Index);
                  Slot : constant Landin.IR.Slot_Id :=
                    Landin.IR.Nth_Parameter (Of_Unit, Item, Index + Hidden);
               begin
                  if Place.Indirect then
                     --  Windows x64: the caller's copy is at the address
                     --  the position holds.
                     Emit ("movq " & (if Place.On_Stack
                                      then Displacement
                                        (16 + Place.Stack_At, "%rbp")
                                      else Displacement
                                        (Landin.Targets.Byte_Count
                                           (Place.Registers (1) - 1) * 8,
                                         "%rsp")) & ", %rsi");
                     Emit ("leaq " & Slot_Address (Slot) & ", %rdi");
                     if Speed_Unrolled (Place.Shape.Size) then
                        Emit_Small_Copy
                          (Place.Shape.Size, Place.Shape.Alignment);
                     else
                        Emit ("movabsq $" & Trimmed
                              (Landin.Targets.Byte_Count'Image
                                 (Place.Shape.Size)) & ", %rcx");
                        Emit ("cld");
                        Emit ("rep movsb");
                     end if;
                  elsif Place.On_Stack then
                     Emit ("leaq " & Displacement
                           (16 + Place.Stack_At, "%rbp") & ", %rsi");
                     Emit ("leaq " & Slot_Address (Slot) & ", %rdi");
                     if Speed_Unrolled (Place.Shape.Size) then
                        Emit_Small_Copy
                          (Place.Shape.Size, Place.Shape.Alignment);
                     else
                        Emit ("movabsq $" & Trimmed
                              (Landin.Targets.Byte_Count'Image
                                 (Place.Shape.Size)) & ", %rcx");
                        Emit ("cld");
                        Emit ("rep movsb");
                     end if;
                  else
                     Emit ("leaq " & Slot_Address (Slot) & ", %r11");
                     for Chunk in 1 .. Place.Shape.Count loop
                        if Place.Shape.Classes (Chunk) /= C_ABI.No_Class then
                           Emit ("movq " & Displacement
                                 ((if Place.Shape.Classes (Chunk)
                                       = C_ABI.SSE_Class
                                   then GP_Bytes
                                   else Landin.Targets.Byte_Count'(0))
                                  + Landin.Targets.Byte_Count
                                    (Place.Registers (Chunk) - 1) * 8,
                                  "%rsp") & ", %r10");
                           Store_C_Chunk
                             (Landin.Targets.Byte_Count (Chunk - 1) * 8,
                              Chunk_Bytes (Place.Shape, Chunk));
                        end if;
                     end loop;
                  end if;
               end;
            end loop;
            if Saved_Bytes > 0 then
               Emit ("addq $" & Trimmed
                     (Landin.Targets.Byte_Count'Image (Saved_Bytes))
                     & ", %rsp");
            end if;
         end Emit_C_Entry;

         procedure Emit_C_Call (Value : Landin.IR.Value_Id) is
            Indirect : constant Boolean :=
              Landin.IR.Op_Of (Of_Unit, Item, Value) = Landin.IR.Indirect_Call;
            Signature : constant Landin.IR.Signature_Id :=
              (if Indirect then Landin.IR.Call_Signature (Of_Unit, Item, Value)
               else Landin.IR.Signature_Of
                 (Of_Unit, Landin.IR.Callee_Of (Of_Unit, Item, Value)));
            Plan : constant C_ABI.Plan :=
              C_ABI.Call_Plan (Of_Unit, Item, Value, Facts);
            Hidden : constant Natural :=
              (if Plan.Result.Shape.Aggregate then 1 else 0);
            Offset : constant Natural := (if Indirect then 1 else 0);

            function Argument (Index : Positive) return Landin.IR.Value_Id
              is (Landin.IR.Nth_Operand
                    (Of_Unit, Item, Value, Index + Offset + Hidden));

            --  Windows x64 passes a variadic call's float in the integer
            --  register of its position as well, for a callee that reads it
            --  as an integer (D2190).  The float is in %r10 here; a distinct
            --  float, which Win64 classifies as an aggregate in SSE (D2472),
            --  is copied the same way as a plain one (D5637).
            procedure Duplicate_Float
              (Place : C_ABI.Location; Chunk : Positive);
            procedure Duplicate_Float
              (Place : C_ABI.Location; Chunk : Positive) is
            begin
               if Win64
                 and then Landin.IR.Signature_Is_Variadic (Of_Unit, Signature)
                 and then Place.Shape.Classes (Chunk) = C_ABI.SSE_Class
               then
                  Emit ("movq %r10, " & C_Argument (Place.Registers (Chunk)));
               end if;
            end Duplicate_Float;
         begin
            Reserve_Stack
              (Plan.Stack_Bytes, "call_"
               & Trimmed (Landin.IR.Value_Id'Image (Value)));
            --  Copy stack objects before filling either register bank.
            for Index in Plan.Arguments'Range loop
               declare
                  Place : C_ABI.Location renames Plan.Arguments (Index);
               begin
                  if Place.Indirect then
                     --  Windows x64: the callee may write its argument,
                     --  so it gets a copy, and the copy's address goes
                     --  in a stack slot now or a register below.
                     Emit ("movq " & Value_Operand (Argument (Index))
                           & ", %rsi");
                     Emit ("leaq " & Displacement (Place.Copy_At, "%rsp")
                           & ", %rdi");
                     if Speed_Unrolled (Place.Shape.Size) then
                        Emit_Small_Copy
                          (Place.Shape.Size, Place.Shape.Alignment);
                     else
                        Emit ("movabsq $" & Trimmed
                              (Landin.Targets.Byte_Count'Image
                                 (Place.Shape.Size)) & ", %rcx");
                        Emit ("cld");
                        Emit ("rep movsb");
                     end if;
                     if Place.On_Stack then
                        Emit ("leaq " & Displacement (Place.Copy_At, "%rsp")
                              & ", %r10");
                        Emit ("movq %r10, "
                              & Displacement (Place.Stack_At, "%rsp"));
                     end if;
                  elsif Place.On_Stack then
                     if Place.Shape.Aggregate then
                        Emit ("movq " & Value_Operand (Argument (Index))
                              & ", %rsi");
                        Emit ("leaq " & Displacement
                              (Place.Stack_At, "%rsp") & ", %rdi");
                        if Speed_Unrolled (Place.Shape.Size) then
                           Emit_Small_Copy
                             (Place.Shape.Size, Place.Shape.Alignment);
                        else
                           Emit ("movabsq $" & Trimmed
                                 (Landin.Targets.Byte_Count'Image
                                    (Place.Shape.Size)) & ", %rcx");
                           Emit ("cld");
                           Emit ("rep movsb");
                        end if;
                     else
                        Load_C_Scalar (Argument (Index));
                        Emit ("movq %r10, "
                              & Displacement (Place.Stack_At, "%rsp"));
                     end if;
                  end if;
               end;
            end loop;
            if Plan.Result.Shape.Memory then
               Emit ("movq " & Value_Operand
                     (Landin.IR.Nth_Operand
                        (Of_Unit, Item, Value, Offset + 1)) & ", "
                     & C_Argument (1));
            end if;
            for Index in Plan.Arguments'Range loop
               declare
                  Place : C_ABI.Location renames Plan.Arguments (Index);
               begin
                  if Place.Indirect then
                     if not Place.On_Stack then
                        Emit ("leaq " & Displacement (Place.Copy_At, "%rsp")
                              & ", " & C_Register (Place, 1));
                     end if;
                  elsif not Place.On_Stack then
                     if Place.Shape.Aggregate then
                        Emit ("movq " & Value_Operand (Argument (Index))
                              & ", %r11");
                        for Chunk in 1 .. Place.Shape.Count loop
                           if Place.Shape.Classes (Chunk) /= C_ABI.No_Class
                           then
                              Load_C_Chunk
                                (Landin.Targets.Byte_Count (Chunk - 1) * 8,
                                 Chunk_Bytes (Place.Shape, Chunk));
                              Emit ("movq %r10, "
                                    & C_Register (Place, Chunk));
                              Duplicate_Float (Place, Chunk);
                           end if;
                        end loop;
                     else
                        Load_C_Scalar (Argument (Index));
                        Emit ("movq %r10, " & C_Register (Place, 1));
                        Duplicate_Float (Place, 1);
                     end if;
                  end if;
               end;
            end loop;
            if Landin.IR.Signature_Is_Variadic (Of_Unit, Signature)
              and then not Win64
            then
               Emit ("movb $" & Trimmed (Natural'Image (Plan.SSE_Used))
                     & ", %al");
            end if;
            if Indirect then
               Emit ("call *" & Value_Operand
                     (Landin.IR.Nth_Operand (Of_Unit, Item, Value, 1)));
            else
               Emit ("call " & Symbol
                     (Landin.IR.Callee_Of (Of_Unit, Item, Value)));
            end if;
            if not Plan.Result.Shape.Memory
              and then Plan.Result.Shape.Size > 0
            then
               if Hidden = 1 then
                  Emit ("movq " & Value_Operand
                        (Landin.IR.Nth_Operand
                           (Of_Unit, Item, Value, Offset + 1)) & ", %r11");
               else
                  Emit ("leaq " & Value_Address (Value) & ", %r11");
               end if;
               for Chunk in 1 .. Plan.Result.Shape.Count loop
                  if Plan.Result.Shape.Classes (Chunk) /= C_ABI.No_Class
                  then
                     Emit ("movq " & C_Register
                           (Plan.Result, Chunk, Returning => True)
                           & ", %r10");
                     Store_C_Chunk
                       (Landin.Targets.Byte_Count (Chunk - 1) * 8,
                        Chunk_Bytes (Plan.Result.Shape, Chunk));
                  end if;
               end loop;
            end if;
            if Plan.Stack_Bytes > 0 then
               Emit ("addq $" & Trimmed
                     (Landin.Targets.Byte_Count'Image (Plan.Stack_Bytes))
                     & ", %rsp");
            end if;
         end Emit_C_Call;

         procedure Emit_C_Result (Value : Landin.IR.Value_Id) is
            Place : C_ABI.Location renames C_Plan.Result;
         begin
            if Place.Shape.Size = 0 then
               return;
            elsif Place.Shape.Memory then
               Emit ("movq " & Slot_Cell
                     (Landin.IR.Nth_Parameter (Of_Unit, Item, 1)) & ", %rdi");
               Emit ("leaq " & Slot_Address
                     (Landin.IR.Result_Slot (Of_Unit, Item)) & ", %rsi");
               if Speed_Unrolled (Place.Shape.Size) then
                  Emit_Small_Copy (Place.Shape.Size, Place.Shape.Alignment);
               else
                  Emit ("movabsq $" & Trimmed
                        (Landin.Targets.Byte_Count'Image (Place.Shape.Size))
                        & ", %rcx");
                  Emit ("cld");
                  Emit ("rep movsb");
               end if;
               Emit ("movq " & Slot_Cell
                     (Landin.IR.Nth_Parameter (Of_Unit, Item, 1)) & ", %rax");
               return;
            elsif Place.Shape.Aggregate then
               Emit ("leaq " & Slot_Address
                     (Landin.IR.Result_Slot (Of_Unit, Item)) & ", %r11");
            else
               Emit ("leaq " & Value_Address
                     (Landin.IR.Nth_Operand (Of_Unit, Item, Value, 1))
                     & ", %r11");
            end if;
            for Chunk in 1 .. Place.Shape.Count loop
               if Place.Shape.Classes (Chunk) /= C_ABI.No_Class then
                  Load_C_Chunk
                    (Landin.Targets.Byte_Count (Chunk - 1) * 8,
                     Chunk_Bytes (Place.Shape, Chunk));
                  if not Place.Shape.Aggregate then
                     Extend_C_Integer (Result);
                  end if;
                  Emit ("movq %r10, "
                        & C_Register (Place, Chunk, Returning => True));
               end if;
            end loop;
         end Emit_C_Result;

         --  Linux stack growth touches at most 4096 bytes apart.  R11 is
         --  scratch at each reservation boundary: the frame's, before the
         --  entry moves any parameter, a C entry's and a call's, which
         --  the allocator treats as writing it (D2088).  Argument banks,
         --  R10 failure state and allocated callee-saves remain live and
         --  untouched.
         procedure Check_Limit (Bytes : Landin.Targets.Byte_Count) is
         begin
            if Windows_Threads then
               --  The cell's block takes %r11, so the frame is added to
               --  the limit rather than taken from the stack pointer: a
               --  sum that carries is above every stack pointer, as a
               --  difference that borrows is below every limit.
               Thread_Base ("%r11");
               if Bytes = 0 then
                  Emit ("cmpq " & Limit_Cell & ", %rsp");
               else
                  Emit ("movq " & Limit_Cell & ", %r11");
                  Emit ("addq $" & Trimmed
                        (Landin.Targets.Byte_Count'Image (Bytes)) & ", %r11");
                  Emit ("jc " & Limit_Trap);
                  Emit ("cmpq %r11, %rsp");
               end if;
            elsif Bytes = 0 then
               Emit ("cmpq " & Limit_Cell & ", %rsp");
            else
               --  A frame larger than the stack pointer's own value
               --  borrows, and the difference it leaves is above every
               --  limit; LEA would not say.
               Emit ("movq %rsp, %r11");
               Emit ("subq $" & Trimmed
                     (Landin.Targets.Byte_Count'Image (Bytes)) & ", %r11");
               Emit ("jb " & Limit_Trap);
               Emit ("cmpq " & Limit_Cell & ", %r11");
            end if;
            Emit ("jb " & Limit_Trap);
            Limit_Trapped := True;
         end Check_Limit;

         procedure Reserve_Stack
           (Bytes : Landin.Targets.Byte_Count; Identity : String)
         is
            Pages : constant Landin.Targets.Byte_Count := Bytes / 4096;
            Partial : constant Landin.Targets.Byte_Count := Bytes mod 4096;
            Loop_Label : constant String := Local_Prefix
              & Trimmed (Landin.IR.Item_Id'Image (Item))
              & "_probe_" & Identity;
         begin
            --  A small frame may not have touched its bottom yet.  Anchor
            --  outgoing probing there before two individually small reserves
            --  could combine into an unprobed page.  Stack extents are aligned
            --  to 16, so a remaining sub-page run plus CALL's push stays below
            --  4096.  Tiny leaves retain the reference prologue unchanged.
            if Identity /= "frame" and then Extent (Layout) < 4096
              and then Extent (Layout) + Bytes >= 4096
            then
               Emit ("orq $0, (%rsp)");
            end if;
            if Identity /= "frame" then
               Deepest_Area :=
                 Landin.Targets.Byte_Count'Max (Deepest_Area, Bytes);
               --  D471: an area larger than the margin allows unchecked
               --  is checked before it is reserved, as a frame is.
               if Checks and then Bytes > Unchecked_Bytes then
                  Check_Limit (Bytes);
               end if;
            end if;
            if Bytes = 0 then
               return;
            elsif Pages = 0 then
               Emit ("subq $" & Trimmed
                     (Landin.Targets.Byte_Count'Image (Bytes)) & ", %rsp");
               return;
            end if;
            Emit ("leaq -" & Trimmed
                  (Landin.Targets.Byte_Count'Image (Pages * 4096))
                  & "(%rsp), %r11");
            Put (Loop_Label & ":");
            Emit ("subq $4096, %rsp");
            Emit ("orq $0, (%rsp)");
            Emit ("cmpq %r11, %rsp");
            Emit ("jne " & Loop_Label);
            if Partial > 0 then
               Emit ("subq $" & Trimmed
                     (Landin.Targets.Byte_Count'Image (Partial)) & ", %rsp");
               Emit ("orq $0, (%rsp)");
            end if;
         end Reserve_Stack;

         procedure Emit_Epilogue (Value : Landin.IR.Value_Id);
         procedure Emit_Epilogue_Body;

         procedure Emit_Epilogue (Value : Landin.IR.Value_Id) is
         begin
            if Debug /= null then
               --  Every variable home is still intact through return-value
               --  preparation. End location ranges before the first restore.
               Put (Dwarf.Label_Name
                 (Local_Prefix, "epilogue", Item, Natural (Value)) & ":");
            end if;
            if Exit_Count > 1 then
               --  The final exit can fall through to the shared teardown.
               if Current_Block /= Landin.IR.Block_Id
                    (Landin.IR.Block_Count (Of_Unit, Item))
                 or else Next_Instruction /= Landin.IR.No_Value
               then
                  Emit ("jmp " & Shared_Epilogue);
               end if;
            else
               if CFI then
                  --  A later block may follow this sole exit in assembly.
                  --  Keep its CFI state while emitting that block.
                  Emit (".cfi_remember_state");
               end if;
               Emit_Epilogue_Body;
               if CFI then
                  Emit (".cfi_restore_state");
               end if;
            end if;
         end Emit_Epilogue;

         procedure Emit_Epilogue_Body is
            --  D5702: a return to code refine did not write clears the
            --  upper halves before the teardown, not between its last pop
            --  and `ret`: Windows' unwinder reads an epilogue only as the
            --  stack pointer's restore, the pops and the return, with
            --  nothing between them, and takes an instruction there for
            --  the body, whose frame register the pop has given back.
            Clears : constant Boolean :=
              Upper_Written and then Returns_To_Foreign;
         begin
            if Clears then
               Emit ("vzeroupper");
               Upper_Written := False;
            end if;
            for Register in Allocation.Saved_Register loop
               if Allocation_Plan.Used (Register) then
                  Emit ("movq " & Cell (Save_Offset
                        (Layout, Allocation.Save_Index
                           (Allocation_Plan, Register))) & ", "
                        & Allocation.Name (Register, Landin.Targets.Byte_8));
                  if CFI then
                     Emit (".cfi_restore " & Trimmed (Natural'Image
                       (Dwarf.Register_Number (Register))));
                  end if;
               end if;
            end loop;
            if Keeps_Win64_Registers (Item) then
               declare
                  Base : constant Landin.Targets.Byte_Count :=
                    Extent (Layout) + Win64_Save_Bytes;
               begin
                  Emit ("movq " & Cell (Base) & ", %rdi");
                  Emit ("movq " & Cell (Base - 8) & ", %rsi");
                  for Index in 6 .. 15 loop
                     Emit ("movups "
                           & Cell (Base - Landin.Targets.Byte_Count
                                     (16 * (Index - 5)))
                           & ", %xmm" & Trimmed (Natural'Image (Index)));
                  end loop;
               end;
            end if;
            if Clears_Frame (Of_Unit, Meanings, Names, Item) then
               --  Keep the result across STOS and the error in r10.
               if Result in Landin.Types.Scalar_Name then
                  case Size_Of (Result, Facts) is
                     when Landin.Targets.Byte_1 =>
                        Emit ("movzbl %al, %edx");
                     when Landin.Targets.Byte_2 =>
                        Emit ("movzwl %ax, %edx");
                     when Landin.Targets.Byte_4 =>
                        Emit ("movl %eax, %edx");
                     when others =>
                        Emit ("movq %rax, %rdx");
                  end case;
               end if;
               Emit ("xorl %eax, %eax");
               Emit ("movq %rsp, %rdi");
               Emit ("movq $" & Trimmed
                 (Landin.Targets.Byte_Count'Image (Extent (Layout)))
                 & ", %rcx");
               Emit ("cld");
               Emit ("rep stosb");
               if Result in Landin.Types.Scalar_Name then
                  Emit ("movq %rdx, %rax");
               end if;
               Emit ("xorl %edx, %edx");
               Emit ("xorl %edi, %edi");
               Emit ("xorl %esi, %esi");
               Emit ("xorl %r8d, %r8d");
               Emit ("xorl %r9d, %r9d");
               if Landin.IR.Signature_Errors
                 (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item))
                 = Landin.IR.No_Atom_Set
               then
                  Emit ("xorl %r10d, %r10d");
               end if;
               Emit ("xorl %r11d, %r11d");
               for Index in 0 .. 15 loop
                  declare
                     X : constant String := "%xmm" & Trimmed (Index'Image);
                  begin
                     Emit ("pxor " & X & ", " & X);
                  end;
               end loop;
            end if;
            --  Windows' unwinder reads an epilogue only in the forms it
            --  knows, of which restoring the stack pointer by LEA from the
            --  frame pointer is one and MOV is not.
            Emit (if COFF then "leaq (%rbp), %rsp" else "movq %rbp, %rsp");
            Emit ("popq %rbp");
            if CFI then
               Emit (".cfi_def_cfa %rsp, 8");
               Emit (".cfi_restore %rbp");
            end if;
            Emit ("ret");
            if Clears then
               Upper_Written := True;
            end if;
         end Emit_Epilogue_Body;

         --  D232: a selected handler receives the failed check's kind and
         --  site; the default handler is the trap instruction itself.
         procedure Emit_Panic
           (Value : Landin.IR.Value_Id; Reason : Landin.Panics.Kind);
         procedure Emit_Panic_At
           (Origin : Landin.Provenance.Origin; Reason : Landin.Panics.Kind);
         procedure Emit_Traps;

         procedure Emit_Panic
           (Value : Landin.IR.Value_Id; Reason : Landin.Panics.Kind) is
         begin
            Emit_Panic_At (Landin.IR.Origin_Of (Of_Unit, Item, Value), Reason);
         end Emit_Panic;

         procedure Emit_Panic_At
           (Origin : Landin.Provenance.Origin; Reason : Landin.Panics.Kind) is
         begin
            if Panic /= null and then Landin.Panics.Handler (Panic.all)
              /= Landin.IR.No_Item
            then
               Emit ("movl $" & Trimmed (Positive'Image
                 (Landin.Panics.Code (Panic.all, Reason))) & ", %edi");
               Emit ("movl $" & Trimmed (Landin.Panics.Site_Number'Image
                 (Landin.Panics.Site (Panic.all, Origin, Reason)))
                 & ", %esi");
               Emit ("call " & Symbol (Landin.Panics.Handler (Panic.all)));
               Calls_Panic := True;
            elsif Panic /= null and then Landin.Panics.Reports_Default
              (Panic.all)
            then
               --  D361 and D5020: the reporter, which reads this
               --  operation's line from the record after its call, writes
               --  it and ends the process; it never returns here.
               Emit_Report_Call (Origin, Reason);
               Calls_Panic := True;
               return;
            end if;
            Emit ("ud2");
         end Emit_Panic_At;

         --  The queued traps follow the body with its frame unchanged.
         --  Each keeps its operation's line, and the debug labels around
         --  one operation's traps let its variables and scopes cover them.
         procedure Emit_Traps is
            First : Positive := 1;
         begin
            for Index in 1 .. Traps.Last_Index loop
               declare
                  Trap : constant Pending_Trap := Traps (Index);
               begin
                  if Debug /= null and then Index = First then
                     if Saved.Traps (Positive (Item)) = null then
                        Saved.Traps (Positive (Item)) := new Home_Mask'
                          (1 .. Landin.IR.Value_Count (Of_Unit, Item)
                             => False);
                     end if;
                     Saved.Traps (Positive (Item)) (Positive (Trap.Value))
                       := True;
                     Put (Dwarf.Label_Name
                       (Local_Prefix, "trap", Item, Natural (Trap.Value))
                       & ":");
                     Put (Value_Line_Of (Item, Trap.Value));
                  end if;
                  Put (Trap_Label (Trap.Value, Trap.Reason) & ":");
                  Emit_Panic (Trap.Value, Trap.Reason);
                  if Index = Traps.Last_Index
                    or else Traps (Index + 1).Value /= Trap.Value
                  then
                     if Debug /= null then
                        Put (Dwarf.Label_Name
                          (Local_Prefix, "trapped", Item,
                           Natural (Trap.Value)) & ":");
                     end if;
                     First := Index + 1;
                  end if;
               end;
            end loop;
         end Emit_Traps;

         procedure Conditional_Branch
           (Condition : String; Yes, No : Landin.IR.Block_Id);

         procedure Conditional_Branch
           (Condition : String; Yes, No : Landin.IR.Block_Id)
         is
            Following : constant Landin.IR.Block_Id := Current_Block + 1;
            Inverse : constant String := Inverse_Condition (Condition);
         begin
            if Optimized and then Yes = Following then
               Emit ("j" & Inverse & " " & Label (Item, No));
            else
               Emit ("j" & Condition & " " & Label (Item, Yes));
               if not Optimized or else No /= Following then
                  Emit ("jmp " & Label (Item, No));
               end if;
            end if;
         end Conditional_Branch;

         procedure Find_Loop_Heads;
         procedure Prove_Atom_Loads;

         --  Landin.Backend.Placement finds the loops' heads.  Speed aligns
         --  a loop's head to thirty-two bytes when nothing falls through
         --  into it, since then no padding is executed: a word counter's
         --  loop starting sixteen bytes into a line ran a fifth slower
         --  than at thirty-two.  A head that is fallen into from before
         --  its loop is aligned as GCC's -O2 does, to sixteen bytes when
         --  that pads ten or fewer, else to eight, because its padding runs
         --  on every entry.  A head fallen into from within its loop, as a
         --  loop's test after its step is, is not padded where it is
         --  fallen into, since that padding would run on every iteration
         --  (D6060): Loop_Heads holds 2 for it.
         procedure Find_Loop_Heads is
            Heads, Within :
              Home_Mask (1 .. Landin.IR.Block_Count (Of_Unit, Item));
         begin
            Landin.Backend.Placement.Find_Loop_Heads
              (Of_Unit, Item, Heads, Within);
            for Index in Heads'Range loop
               Loop_Heads (Index) :=
                 (if not Heads (Index) then 0
                  elsif Within (Index) then 2
                  else 1);
            end loop;
         end Find_Loop_Heads;

         --  A load of an atom checks the code it reads against the atom's
         --  set.  The check cannot fail when the store reaching the load
         --  in its block wrote an atom of that set and nothing that may
         --  write the slot otherwise came between: a call, assembly or a
         --  store through an address.  Linear in the routine, each such
         --  load searching its set once.
         procedure Prove_Atom_Loads is
            Known_Data, Stamp_Data : Use_Buffers.Buffer
              (Landin.IR.Slot_Count (Of_Unit, Item));
            Known : Use_Counts renames Known_Data.Data.all;
            Stamp : Use_Counts renames Stamp_Data.Data.all;
            Epoch : Natural := 0;
         begin
            for Index in 1 .. Landin.IR.Block_Count (Of_Unit, Item) loop
               Epoch := Epoch + 1;
               for Position in 1 .. Landin.IR.Length
                 (Of_Unit, Item, Landin.IR.Block_Id (Index))
               loop
                  declare
                     Value : constant Landin.IR.Value_Id :=
                       Landin.IR.Nth_Value
                         (Of_Unit, Item, Landin.IR.Block_Id (Index),
                          Position);
                  begin
                     case Landin.IR.Op_Of (Of_Unit, Item, Value) is
                        when Landin.IR.Store =>
                           declare
                              Slot : constant Positive := Positive
                                (Landin.IR.Slot_Of (Of_Unit, Item, Value));
                              Stored : constant Landin.IR.Value_Id :=
                                Landin.IR.Nth_Operand
                                  (Of_Unit, Item, Value, 1);
                           begin
                              if Landin.IR.Op_Of (Of_Unit, Item, Stored)
                                = Landin.IR.Atom
                              then
                                 Known (Slot) := Positive (Stored);
                                 Stamp (Slot) := Epoch;
                              else
                                 Stamp (Slot) := 0;
                              end if;
                           end;
                        when Landin.IR.Load =>
                           declare
                              Slot : constant Positive := Positive
                                (Landin.IR.Slot_Of (Of_Unit, Item, Value));
                              Set : constant Landin.IR.Atom_Set_Id :=
                                Landin.IR.Atom_Set_Of (Of_Unit, Item, Value);
                           begin
                              if Stamp (Slot) = Epoch
                                and then Set /= Landin.IR.No_Atom_Set
                              then
                                 for Which in 1 .. Landin.IR.Atom_Count
                                   (Of_Unit, Set)
                                 loop
                                    if Landin.IR.Nth_Atom (Of_Unit, Set, Which)
                                      = Landin.IR.Atom_Of
                                        (Of_Unit, Item,
                                         Landin.IR.Value_Id (Known (Slot)))
                                    then
                                       Proven (Positive (Value)) := 1;
                                    end if;
                                 end loop;
                              end if;
                           end;
                        when Landin.IR.Call | Landin.IR.Indirect_Call
                           | Landin.IR.Assembly | Landin.IR.Store_Indirect
                           | Landin.IR.Store_Field | Landin.IR.Store_Element
                           | Landin.IR.Store_Datum | Landin.IR.Copy_Array
                           | Landin.IR.Copy_Variant | Landin.IR.Clear_Array
                           | Landin.IR.Fill_Array | Landin.IR.Select_Variant
                           | Landin.IR.Store_Variant_Field =>
                           Epoch := Epoch + 1;
                        when Landin.IR.Memory_Access =>
                           --  D446: another fibre runs inside a switch.
                           if Allocation.Is_Switch (Of_Unit, Item, Value)
                           then
                              Epoch := Epoch + 1;
                           end if;
                        when others => null;
                     end case;
                  end;
               end loop;
            end loop;
         end Prove_Atom_Loads;

         procedure Emit_Instruction (Value : Landin.IR.Value_Id);

         procedure Emit_Assembly (Value : Landin.IR.Value_Id);

         --  [1630] on x86-64.  No value lives in a register a block
         --  declares or overwrites -- the allocator hands out only the
         --  callee-saved five and keeps a declared one out -- so each input
         --  is loaded straight into its register, extended to the whole
         --  register as its type says, and each output is stored from its
         --  register into its slot, which is always a frame cell.  A float
         --  moves between its cell and its XMM register at its own width
         --  (D630), and a routine with a block keeps no value in an XMM
         --  register.  The text is recorded as written: no selection
         --  rewrites it.
         procedure Emit_Assembly (Value : Landin.IR.Value_Id) is
            package Asm renames Landin.Targets.Assembly;
            Chosen : constant Asm.Operand_Register_Array :=
              Landin.Backend.Assembly_Registers
                (Of_Unit, Item, Value, Names, Facts);
            Text : constant String := Landin.Backend.Assembly_Text
              (Of_Unit, Item, Value, Names, Facts);
            Inputs : Natural := 0;
            Start : Natural := Text'First;

            function Operand (Index : Positive)
              return Landin.IR.Assembly_Operand
              is (Landin.IR.Nth_Assembly_Operand
                    (Of_Unit, Item, Value, Index));

            function Register (Index : Positive; Bits : Positive)
              return String
              is (Asm.Spelled
                    (Facts, Unbounded.To_String (Chosen (Index).Register),
                     Landin.Targets.Bit_Width (Bits)));
         begin
            for Index in Chosen'Range loop
               if Operand (Index).Direction
                 in Landin.IR.Input | Landin.IR.Both
               then
                  Inputs := Inputs + 1;
                  declare
                     Kind : constant Landin.Types.Type_Kind :=
                       Operand (Index).Kind;
                     Held : constant Held_Size := Size_Of (Kind, Facts);
                     From : constant String := Value_Operand
                       (Landin.IR.Nth_Operand (Of_Unit, Item, Value, Inputs));
                  begin
                     if Kind in Landin.Types.Float_Name then
                        Emit_Verbatim
                          (Float_Move
                             (Kind = Landin.Types.F32, From,
                              Register (Index, 64)));
                     else
                        case Held is
                           when Landin.Targets.Byte_8 =>
                              Emit_Verbatim
                                ("movq " & From & ", " & Register (Index, 64));
                           when Landin.Targets.Byte_4 =>
                              Emit_Verbatim
                                ((if Landin.Types.Is_Signed (Kind)
                                  then "movslq " & From & ", "
                                       & Register (Index, 64)
                                  else "movl " & From & ", "
                                       & Register (Index, 32)));
                           when others =>
                              Emit_Verbatim
                                ((if Landin.Types.Is_Signed (Kind)
                                  then "movs" else "movz")
                                 & Suffix (Held) & "q " & From & ", "
                                 & Register (Index, 64));
                        end case;
                     end if;
                  end;
               end if;
            end loop;
            for Index in Text'First .. Text'Last + 1 loop
               if Index > Text'Last or else Text (Index) = LF then
                  declare
                     Line : constant String :=
                       Trimmed (Text (Start .. Index - 1));
                  begin
                     if Line'Length > 0 then
                        Emit_Verbatim (Line);
                     end if;
                  end;
                  Start := Index + 1;
               end if;
            end loop;
            for Index in Chosen'Range loop
               if Operand (Index).Output /= Landin.IR.No_Slot
                 and then Operand (Index).Kind in Landin.Types.Float_Name
               then
                  Emit_Verbatim
                    (Float_Move
                       (Operand (Index).Kind = Landin.Types.F32,
                        Register (Index, 64),
                        Slot_Cell (Operand (Index).Output)));
               elsif Operand (Index).Output /= Landin.IR.No_Slot then
                  declare
                     Held : constant Held_Size :=
                       Size_Of (Operand (Index).Kind, Facts);
                  begin
                     Emit_Verbatim
                       ("mov" & Suffix (Held) & " "
                        & Register
                            (Index, Landin.Targets.Bytes (Held) * 8)
                        & ", " & Slot_Cell (Operand (Index).Output));
                  end;
               end if;
            end loop;
         end Emit_Assembly;

         --  D2252: at size and speed an element index that is a value
         --  plus or minus a constant, proved not to wrap, whose one use is
         --  the unchecked element access right after it, is not made: the
         --  access reads the value's register with the constant, scaled,
         --  in its displacement.  Offset_Folded is that index until the
         --  access has read it.
         Offset_Folded : Landin.IR.Value_Id := Landin.IR.No_Value;

         function Immediate_Of (Index : Landin.IR.Value_Id) return String
           is (Allocation.Immediate
                 (Of_Unit, Item, Landin.IR.Nth_Operand
                    (Of_Unit, Item, Index, 2), Facts));

         --  The immediate is written `$n`.
         function Offset_Of (Index : Landin.IR.Value_Id)
           return Landin.Types.Folded
         is (Landin.Types.Folded'Value
               (Immediate_Of (Index) (Immediate_Of (Index)'First + 1
                                        .. Immediate_Of (Index)'Last))
             * (if Landin.IR.Op_Of (Of_Unit, Item, Index)
                  = Landin.IR.Subtract then -1 else 1));

         function Offset_Folds (Index : Landin.IR.Value_Id) return Boolean;

         function Offset_Folds (Index : Landin.IR.Value_Id) return Boolean
         is
            Access_Value : constant Landin.IR.Value_Id := Next_Instruction;
         begin
            if not Optimized or else Access_Value = Landin.IR.No_Value
              or else Landin.IR.Op_Of (Of_Unit, Item, Index)
                not in Landin.IR.Add | Landin.IR.Subtract
              or else not Landin.IR.Is_Unchecked (Of_Unit, Item, Index)
              or else Uses (Positive (Index)) /= 1
              or else Landin.IR.Op_Of (Of_Unit, Item, Access_Value)
                not in Landin.IR.Load_Element | Landin.IR.Store_Element
              or else not Landin.IR.Is_Unchecked
                (Of_Unit, Item, Access_Value)
              or else Landin.IR.Nth_Operand
                (Of_Unit, Item, Access_Value, 1) /= Index
              or else Allocation.Packed_Part (Of_Unit, Item, Access_Value)
              or else Allocation_Plan.Value (Positive (Landin.IR.Nth_Operand
                (Of_Unit, Item, Index, 1))).Kind /= Allocation.GP
            then
               return False;
            end if;
            return Immediate_Of (Index) /= ""
              and then abs Offset_Of (Index) <= 2 ** 16;
         end Offset_Folds;

         --  D3175: whether the load at the current position reads a status
         --  still in %r10d: Status_Carrier's call, whose result and the
         --  store of it between move nothing into %r10.
         function Status_In_R10 return Boolean;
         function Status_In_R10 return Boolean is
            Call : constant Landin.IR.Value_Id := Status_Carrier
              (Of_Unit, Item, Current_Block, Current_Position);
            function Clear (Place : Allocation.Location) return Boolean is
              (Place.Kind /= Allocation.GP
               or else Allocation."/=" (Place.Register, Allocation.R10));
            Before : Landin.IR.Value_Id;
         begin
            if Call = Landin.IR.No_Value
              or else not Clear (Allocation_Plan.Value (Positive (Call)))
            then
               return False;
            end if;
            Before := Landin.IR.Nth_Value
              (Of_Unit, Item, Current_Block, Current_Position - 1);
            return Before = Call
              or else Clear (Allocation_Plan.Slot
                (Positive (Landin.IR.Slot_Of (Of_Unit, Item, Before))));
         end Status_In_R10;

         procedure Emit_Vector
           (Value : Landin.IR.Value_Id; Through : String := "");

         --  D4560: the instructions a vector is part of.  A 16-byte
         --  array is held in an XMM register at every level and a
         --  32-byte one in a YMM register from x86-64-v3, whose AVX2
         --  forms take three operands and read an unaligned memory
         --  operand; at v3 every vector operation is written in those
         --  forms, so no SSE2 form meets a written upper half.  Below v3
         --  the SSE2 forms are written, and every memory operand their
         --  arithmetic reads is a value's own home, which the frame
         --  aligns to 16 bytes, or a sign mask aligned to 32; a slot's
         --  cell, aligned only as its elements are, is read and written
         --  by moves that need no alignment.  XMM0, which the allocator
         --  never offers, is the scratch register throughout, and each
         --  lane is computed as the scalar operation computes it, so the
         --  result is [0590]'s element loop's to the bit.
         --  D4780: Through is the memory operand a vector Load_Indirect
         --  reads or a vector Store_Indirect writes, which the caller's
         --  address folding forms; a whole vector is moved there with no
         --  alignment.
         procedure Emit_Vector
           (Value : Landin.IR.Value_Id; Through : String := "") is
            Op : constant Landin.IR.Opcode :=
              Landin.IR.Op_Of (Of_Unit, Item, Value);
            Lane : constant Landin.Types.Scalar_Name :=
              Landin.IR.Lane_Type_Of (Of_Unit, Item, Value);
            Lanes : constant Positive :=
              Landin.IR.Lanes_Of (Of_Unit, Item, Value);
            Lane_Bytes : constant Positive :=
              Landin.Targets.Bytes (Size_Of (Lane, Facts));
            Wide : constant Boolean := Lanes * Lane_Bytes = 32;
            Single : constant Boolean := Lane = Landin.Types.F32;
            Float : constant Boolean := Lane in Landin.Types.Float_Name;
            V : constant String := (if Has_AVX2 then "v" else "");
            Scratch : constant String :=
              (if Wide then "%ymm0" else "%xmm0");
            Suffix : constant String :=
              (case Lane_Bytes is
                  when 1 => "b",
                  when 2 => "w",
                  when 4 => "d",
                  when others => "q");
            --  A scalar float's move, at its own width.
            Scalar_Move : constant String :=
              V & (if Single then "movss " else "movsd ");

            function Nth (Index : Positive) return Landin.IR.Value_Id
              is (Landin.IR.Nth_Operand (Of_Unit, Item, Value, Index));

            function Image (Number : Natural) return String
              is (Trimmed (Natural'Image (Number)));

            function Register_Name
              (Place : Allocation.Location; Narrow : Boolean := False)
               return String
              is ((if Wide and then not Narrow then "%ymm" else "%xmm")
                  & Image (Allocation.Number (Place.Float_Register)));

            function In_Register (Text : String) return Boolean
              is (Text'Length > 4
                  and then
                    (Text (Text'First .. Text'First + 3) = "%xmm"
                     or else Text (Text'First .. Text'First + 3) = "%ymm"));

            function Operand (Of_Value : Landin.IR.Value_Id) return String;
            function Slot_Operand (Slot : Landin.IR.Slot_Id) return String;
            procedure Move (From, To : String);
            function Target return String;
            procedure Deliver (Computed : String);

            --  Where a vector value is: its register, or its home.
            function Operand (Of_Value : Landin.IR.Value_Id) return String
            is
               Place : Allocation.Location renames
                 Allocation_Plan.Value (Positive (Of_Value));
            begin
               if Place.Kind = Allocation.SSE then
                  return Register_Name (Place);
               elsif Place.Forwarded and then Forwarded_Load = Of_Value then
                  return Unbounded.To_String (Forwarded_Operand);
               elsif Place.Kind = Allocation.Stack then
                  return Cell (Value_Offset (Layout, Of_Value));
               end if;
               raise Landin.Compiler_Defect with
                 "a vector value has no location";
            end Operand;

            function Slot_Operand (Slot : Landin.IR.Slot_Id) return String
            is
               Place : Allocation.Location renames
                 Allocation_Plan.Slot (Positive (Slot));
            begin
               if Place.Kind = Allocation.SSE then
                  return Register_Name (Place);
               end if;
               return Cell (Slot_Offset (Layout, Slot));
            end Slot_Operand;

            --  A whole vector moved.  Between registers the aligned move
            --  copies the register; a memory side takes the unaligned one.
            procedure Move (From, To : String) is
            begin
               if From = To then
                  return;
               elsif In_Register (From) and then In_Register (To) then
                  Emit (V & "movapd " & From & ", " & To);
               elsif In_Register (From) or else In_Register (To) then
                  Emit (V & "movupd " & From & ", " & To);
               else
                  Emit (V & "movupd " & From & ", " & Scratch);
                  Emit (V & "movupd " & Scratch & ", " & To);
               end if;
            end Move;

            --  The register a defined vector is computed in: its own, or
            --  the scratch when it lives in its home, which Deliver then
            --  writes.
            function Target return String is
               Place : Allocation.Location renames
                 Allocation_Plan.Value (Positive (Value));
            begin
               return (if Place.Kind = Allocation.SSE
                       then Register_Name (Place) else Scratch);
            end Target;

            procedure Deliver (Computed : String) is
            begin
               Move (Computed, Operand (Value));
            end Deliver;

            procedure Broadcast;
            procedure Fused;
            procedure Lanewise;
            procedure Extract;
            procedure Insert;

            --  A broadcast followed immediately by the remaining lanes,
            --  each intermediate used only by the next insertion. The
            --  scalar inputs are all live at the broadcast. Keep the low
            --  half in the chain's own register and build the high half
            --  in the reserved scratch. Never widen a scalar memory read.
            function Pack return Boolean;
            function Pack return Boolean is
               Place : Allocation.Location renames
                 Allocation_Plan.Value (Positive (Value));
               Parts : array (0 .. Lanes - 1) of Landin.IR.Value_Id;
               Previous : Landin.IR.Value_Id := Value;
               Half : constant Positive := 16 / Lane_Bytes;

               procedure Build (First : Natural; Into : String);
               procedure Build (First : Natural; Into : String) is
                  Left : constant String := Value_Operand (Parts (First));
                  Right : constant String :=
                    Value_Operand (Parts (First + 1));
               begin
                  if Has_AVX2 then
                     Emit ((if Single then "vunpcklps " else "vunpcklpd ")
                           & Right & ", " & Left & ", " & Into);
                  else
                     Move (Left, Into);
                     Emit ((if Single then "unpcklps " else "unpcklpd ")
                           & Right & ", " & Into);
                  end if;
                  if Single and then not Has_AVX2 then
                     Move (Value_Operand (Parts (2)), "%xmm0");
                     Emit ("unpcklps " & Value_Operand (Parts (3))
                           & ", %xmm0");
                     Emit ("movlhps %xmm0, " & Into);
                  elsif Single then
                     for K in 2 .. 3 loop
                        Emit ("vinsertps $" & Image (K * 16) & ", "
                              & Value_Operand (Parts (First + K))
                              & ", " & Into & ", " & Into);
                     end loop;
                  end if;
               end Build;
            begin
               if not Optimized or else not Float
                 or else Place.Kind /= Allocation.SSE
                 or else Current_Position + Lanes - 1 >
                   Landin.IR.Length (Of_Unit, Item, Current_Block)
               then
                  return False;
               end if;
               Parts (0) := Nth (1);
               for K in 1 .. Lanes - 1 loop
                  declare
                     Next : constant Landin.IR.Value_Id := Landin.IR.Nth_Value
                       (Of_Unit, Item, Current_Block, Current_Position + K);
                  begin
                     if Uses (Positive (Previous)) /= 1
                       or else Landin.IR.Op_Of (Of_Unit, Item, Next)
                         /= Landin.IR.Insert_Lane
                       or else Landin.IR.Nth_Operand (Of_Unit, Item, Next, 1)
                         /= Previous
                       or else Landin.IR.Lane_Index_Of (Of_Unit, Item, Next)
                         /= K
                       or else Operand (Next) /= Target
                     then
                        return False;
                     end if;
                     Parts (K) := Landin.IR.Nth_Operand
                       (Of_Unit, Item, Next, 2);
                     Previous := Next;
                  end;
               end loop;
               for Part of Parts loop
                  if Allocation_Plan.Value (Positive (Part)).Kind
                    /= Allocation.SSE
                  then
                     return False;
                  end if;
               end loop;
               Build (0, Register_Name (Place, Narrow => True));
               if Wide then
                  Build (Half, "%xmm0");
                  Emit ("vinsertf128 $1, %xmm0, " & Target & ", " & Target);
               end if;
               Packed_Until := Current_Position + Lanes - 1;
               return True;
            end Pack;

            --  A scalar sum in lane order. Its additions still round one
            --  at a time. Use the low lane directly and hold the upper
            --  half in XMM0 across the register-only additions. Each
            --  shuffle writes the allocated register of that extraction.
            function Sum_Lanes return Boolean;
            function Sum_Lanes return Boolean is
               Vector : constant Landin.IR.Value_Id := Nth (1);
               Half : constant Positive := 16 / Lane_Bytes;
               function At_Step (K : Natural) return Landin.IR.Value_Id
                 is (Landin.IR.Nth_Value
                       (Of_Unit, Item, Current_Block, Current_Position + K));
               function In_SSE (V : Landin.IR.Value_Id) return Boolean
                 is (Allocation_Plan.Value (Positive (V)).Kind
                       = Allocation.SSE);
            begin
               if not Optimized or else not Has_AVX2 or else not Float
                 or else not In_SSE (Vector)
                 or else Current_Position + 2 * Lanes - 1 >
                   Landin.IR.Length (Of_Unit, Item, Current_Block)
               then
                  return False;
               end if;
               for K in 0 .. Lanes - 1 loop
                  declare
                     Part : constant Landin.IR.Value_Id := At_Step (2 * K);
                     Sum : constant Landin.IR.Value_Id := At_Step (2 * K + 1);
                  begin
                     if Landin.IR.Op_Of (Of_Unit, Item, Part)
                       /= Landin.IR.Extract_Lane
                       or else Landin.IR.Nth_Operand (Of_Unit, Item, Part, 1)
                         /= Vector
                       or else Landin.IR.Lane_Index_Of (Of_Unit, Item, Part)
                         /= K
                       or else Uses (Positive (Part)) /= 1
                       or else Landin.IR.Op_Of (Of_Unit, Item, Sum)
                         /= Landin.IR.Add
                       or else Landin.IR.Nth_Operand (Of_Unit, Item, Sum, 2)
                         /= Part
                       or else not In_SSE (Part) or else not In_SSE (Sum)
                       or else not In_SSE
                         (Landin.IR.Nth_Operand (Of_Unit, Item, Sum, 1))
                     then
                        return False;
                     end if;
                  end;
               end loop;
               for K in 0 .. Lanes - 1 loop
                  declare
                     Sum : constant Landin.IR.Value_Id := At_Step (2 * K + 1);
                     Within : constant Natural := K mod Half;
                     Source : constant String :=
                       (if K >= Half then "%xmm0"
                        else Register_Name
                          (Allocation_Plan.Value (Positive (Vector)), True));
                     Part : constant String :=
                       (if Within = 0 then Source
                        else Value_Operand (At_Step (2 * K)));
                  begin
                     if K = Half then
                        Emit ("vextractf128 $1, " & Operand (Vector)
                              & ", %xmm0");
                     end if;
                     if Within /= 0 then
                        Emit ("vpshufd $"
                              & (if Single then Image (Within) else "0xee")
                              & ", " & Source & ", " & Part);
                     end if;
                     Emit ((if Single then "vaddss " else "vaddsd ")
                           & Part & ", " & Value_Operand
                             (Landin.IR.Nth_Operand (Of_Unit, Item, Sum, 1))
                           & ", " & Value_Operand (Sum));
                  end;
               end loop;
               Packed_Until := Current_Position + 2 * Lanes - 1;
               return True;
            end Sum_Lanes;

            procedure Broadcast is
               Scalar : constant Landin.IR.Value_Id := Nth (1);
               Into : constant String := Target;
            begin
               if Float then
                  declare
                     --  A register or memory, which every form here
                     --  reads with no alignment.
                     Source : constant String := Value_Operand (Scalar);
                  begin
                     if Has_AVX2 then
                        Emit ((if Single then "vbroadcastss "
                               elsif Wide then "vbroadcastsd "
                               else "vmovddup ")
                              & Source & ", " & Into);
                     elsif not Single
                       and then Landin.Targets.Levels.Has
                         (Level, Landin.Targets.Levels.Sse3)
                     then
                        Emit ("movddup " & Source & ", " & Into);
                     else
                        if not In_Register (Source) then
                           Emit (Scalar_Move & Source & ", " & Into);
                        elsif Source /= Into then
                           Emit ("movapd " & Source & ", " & Into);
                        end if;
                        Emit ((if Single then "shufps $0, " else "unpcklpd ")
                              & Into & ", " & Into);
                     end if;
                  end;
               else
                  Load_Value (Scalar);
                  Emit (V & (if Lane_Bytes = 8 then "movq %rax"
                             else "movd %eax") & ", %xmm0");
                  if Has_AVX2 then
                     Emit ("vpbroadcast" & Suffix & " %xmm0, " & Into);
                  else
                     case Lane_Bytes is
                        when 8 =>
                           Emit ("pshufd $0x44, %xmm0, " & Into);
                        when 4 =>
                           Emit ("pshufd $0, %xmm0, " & Into);
                        when 2 =>
                           Emit ("pshuflw $0, %xmm0, %xmm0");
                           Emit ("pshufd $0, %xmm0, " & Into);
                        when others =>
                           Emit ("punpcklbw %xmm0, %xmm0");
                           Emit ("pshuflw $0, %xmm0, %xmm0");
                           Emit ("pshufd $0, %xmm0, " & Into);
                     end case;
                  end if;
               end if;
               Deliver (Into);
            end Broadcast;

            --  D5174: FMA3's x * y + z in each lane, rounded once, as
            --  the scalar `vfmadd231` of D5140 rounds it; checking admits
            --  it only from x86-64-v3, so the AVX forms are written.  The
            --  form follows where the result is computed: `231` adds the
            --  product to the addend put there first, `213` and `132`
            --  multiply into a multiplicand already there.  Each reads one
            --  operand from memory, and every other is a register: the
            --  scratch where one is free, else a spare one kept on the
            --  stack around the instruction, which the frame's addresses,
            --  off %rbp, do not see.
            procedure Fused is
               Kind : constant String := (if Single then "ps " else "pd ");
               X : constant String := Operand (Nth (1));
               Y : constant String := Operand (Nth (2));
               Z : constant String := Operand (Nth (3));
               Into : constant String := Target;
               Spare : constant String :=
                 (if Wide then "%ymm1" else "%xmm1");
               Other : constant String :=
                 (if Wide then "%ymm2" else "%xmm2");
            begin
               if not Has_AVX2 then
                  raise Landin.Compiler_Defect with
                    "a lanewise fused multiply-add below x86-64-v3";
               end if;
               if Into /= Scratch and then (Into = X or else Into = Y) then
                  declare
                     --  The multiplicand already in the result's register,
                     --  and the other one.
                     There : constant String := Into;
                     Other_Factor : constant String :=
                       (if Into = X then Y else X);
                  begin
                     if In_Register (Other_Factor) then
                        Emit ("vfmadd213" & Kind & Z & ", " & Other_Factor
                              & ", " & There);
                     elsif In_Register (Z) then
                        Emit ("vfmadd132" & Kind & Other_Factor & ", " & Z
                              & ", " & There);
                     else
                        Move (Z, Scratch);
                        Emit ("vfmadd132" & Kind & Other_Factor & ", "
                              & Scratch & ", " & There);
                     end if;
                  end;
                  Deliver (Into);
                  return;
               end if;
               --  The addend first, in the result's register or the
               --  scratch, which holds neither multiplicand.
               Move (Z, Into);
               if In_Register (Y) then
                  Emit ("vfmadd231" & Kind & X & ", " & Y & ", " & Into);
               elsif In_Register (X) then
                  Emit ("vfmadd231" & Kind & Y & ", " & X & ", " & Into);
               elsif Into /= Scratch then
                  Move (Y, Scratch);
                  Emit ("vfmadd231" & Kind & X & ", " & Scratch & ", "
                        & Into);
               else
                  declare
                     Held : constant String :=
                       (if Spare = Into then Other else Spare);
                     --  D5557: kept whole in a routine with 32-byte vectors: a
                     --  16-byte operation's spare may hold one, whose
                     --  upper half the VEX move into its XMM half clears.
                     Whole : constant String :=
                       (if Upper_Written
                        then "%ymm" & Held (Held'First + 4 .. Held'Last)
                        else Held);
                  begin
                     Emit ("subq $32, %rsp");
                     Emit ("vmovdqu " & Whole & ", (%rsp)");
                     Move (Y, Held);
                     Emit ("vfmadd231" & Kind & X & ", " & Held & ", "
                           & Into);
                     Emit ("vmovdqu (%rsp), " & Whole);
                     Emit ("addq $32, %rsp");
                  end;
               end if;
               Deliver (Into);
            end Fused;

            procedure Lanewise is
               Lane_Op : constant Landin.IR.Opcode :=
                 Landin.IR.Lane_Op_Of (Of_Unit, Item, Value);
               Mnemonic : constant String :=
                 (if Float then
                    (case Lane_Op is
                        when Landin.IR.Add => "addp",
                        when Landin.IR.Subtract => "subp",
                        when Landin.IR.Multiply => "mulp",
                        when Landin.IR.Divide => "divp",
                        when Landin.IR.Negation => "xorp",
                        when others => "")
                    & (if Single then "s" else "d")
                  else
                    (case Lane_Op is
                        when Landin.IR.Wrapping_Add => "padd" & Suffix,
                        when Landin.IR.Wrapping_Subtract =>
                          "psub" & Suffix,
                        when Landin.IR.Wrapping_Multiply =>
                          (if Lane_Bytes = 2 then "pmullw" else "pmulld"),
                        --  D4780's bitwise operations and equality masks.
                        when Landin.IR.Bitwise_And => "pand",
                        when Landin.IR.Bitwise_Or => "por",
                        when Landin.IR.Bitwise_Xor => "pxor",
                        when Landin.IR.Equal_To => "pcmpeq" & Suffix,
                        when Landin.IR.Shift_Left => "psll" & Suffix,
                        when Landin.IR.Shift_Right => "psrl" & Suffix,
                        when Landin.IR.Complement => "pxor",
                        when others => ""));
               Left : constant String := Operand (Nth (1));
               --  A negation flips each lane's sign bit, as the scalar
               --  one does.
               Right : constant String :=
                 (if Lane_Op = Landin.IR.Negation
                  then Sign_Mask_Label (Single) & "(%rip)"
                  elsif Lane_Op in Landin.IR.Complement
                    | Landin.IR.Shift_Left | Landin.IR.Shift_Right
                  then ""
                  else Operand (Nth (2)));
            begin
               if Lane_Op = Landin.IR.Fused_Multiply_Add then
                  Fused;
                  return;
               elsif Mnemonic'Length < 3 then
                  raise Landin.Compiler_Defect with
                    "a lanewise operation x86-64 has no instruction for";
               end if;
               if Lane_Op = Landin.IR.Complement then
                  --  D4780: every bit flipped, by an exclusive or with
                  --  all ones, made in the scratch register; Left, a
                  --  register or its home, aligned, is read as the source.
                  Emit (V & "pcmpeqd " & Scratch & ", "
                        & (if Has_AVX2 then Scratch & ", " else "")
                        & Scratch);
                  Emit (V & "pxor " & Left & ", "
                        & (if Has_AVX2 then Scratch & ", " else "")
                        & Scratch);
                  Deliver (Scratch);
                  return;
               elsif Lane_Op in Landin.IR.Shift_Left | Landin.IR.Shift_Right
               then
                  --  D4780: each lane by the one scalar amount, an
                  --  unsigned shift that gives zero at or past the lane's
                  --  width as D13's does.  The amount goes to the low
                  --  quadword of the scratch register, or, where the
                  --  result lives in its home, of that home, which the
                  --  scratch then computes the result in.
                  Load_Value (Nth (2));
                  declare
                     Into : constant String := Target;
                     Count : constant String :=
                       (if Into = Scratch then Operand (Value)
                        else "%xmm0");
                  begin
                     if Into = Scratch then
                        Emit ("movq %rax, " & Count);
                     else
                        Emit (V & "movq %rax, %xmm0");
                     end if;
                     if Has_AVX2 then
                        declare
                           Held_Left : constant String :=
                             (if In_Register (Left) then Left else Into);
                        begin
                           Move (Left, Held_Left);
                           Emit ("v" & Mnemonic & " " & Count & ", "
                                 & Held_Left & ", " & Into);
                        end;
                     else
                        Move (Left, Into);
                        Emit (Mnemonic & " " & Count & ", " & Into);
                     end if;
                     Deliver (Into);
                  end;
                  return;
               end if;
               if Lane_Op = Landin.IR.Negation then
                  Sign_Mask_Used (Single) := True;
               end if;
               if Has_AVX2 then
                  declare
                     Into : constant String := Target;
                     Held_Left : constant String :=
                       (if In_Register (Left) then Left else Scratch);
                  begin
                     Move (Left, Held_Left);
                     Emit ("v" & Mnemonic & " " & Right & ", "
                           & Held_Left & ", " & Into);
                     Deliver (Into);
                  end;
               else
                  declare
                     --  The two-operand form overwrites its destination,
                     --  which must not be the right operand's register.
                     Into : constant String :=
                       (if Target /= Right then Target else Scratch);
                  begin
                     Move (Left, Into);
                     Emit (Mnemonic & " " & Right & ", " & Into);
                     Deliver (Into);
                  end;
               end if;
            end Lanewise;

            procedure Extract is
               Vector : constant Landin.IR.Value_Id := Nth (1);
               Source : constant String := Operand (Vector);
               Index : constant Natural :=
                 Landin.IR.Lane_Index_Of (Of_Unit, Item, Value);
               Per_Half : constant Positive := 16 / Lane_Bytes;
               Within : constant Natural := Index mod Per_Half;
               Held : constant Held_Size := Size_Of_Value (Value);
               Into : constant String := Value_Operand (Value);
            begin
               if not In_Register (Source) then
                  --  The lane read from its home where it sits.
                  declare
                     Element : constant String :=
                       Cell (Value_Offset (Layout, Vector)
                             - Landin.Targets.Byte_Count
                                 (Index * Lane_Bytes));
                  begin
                     if not Float then
                        Emit (Move (Held, Element, Accumulator (Held)));
                        Store_Value (Value, Accumulator (Held));
                     elsif In_Register (Into) then
                        Emit (Scalar_Move & Element & ", " & Into);
                     else
                        Emit (Scalar_Move & Element & ", %xmm0");
                        Emit (Scalar_Move & "%xmm0, " & Into);
                     end if;
                  end;
                  return;
               end if;
               declare
                  Narrow : constant String := Register_Name
                    (Allocation_Plan.Value (Positive (Vector)),
                     Narrow => True);
                  Half : constant String :=
                    (if Index >= Per_Half then "%xmm0" else Narrow);
                  Element : constant String :=
                    (if Within = 0 then Half else "%xmm0");
                  --  The lane's doubleword or quadword moved to the low
                  --  one.
                  Shuffle : constant String :=
                    V & "pshufd $"
                    & (if Lane_Bytes = 8 then "0xee" else Image (Within))
                    & ", " & Half & ", %xmm0";
               begin
                  if Float and then In_Register (Into) then
                     --  D6160: the lane made where it is wanted, which a
                     --  packed operation's steps each read in turn.
                     if Index >= Per_Half then
                        Emit ("vextractf128 $1, " & Source & ", " & Into);
                     end if;
                     if Within /= 0 then
                        Emit (V & "pshufd $"
                              & (if Lane_Bytes = 8 then "0xee"
                                 else Image (Within))
                              & ", "
                              & (if Index >= Per_Half then Into else Narrow)
                              & ", " & Into);
                     elsif Index < Per_Half and then Narrow /= Into then
                        Emit (V & "movapd " & Narrow & ", " & Into);
                     end if;
                     return;
                  end if;
                  if Index >= Per_Half then
                     Emit ("vextractf128 $1, " & Source & ", %xmm0");
                  end if;
                  if Float then
                     if Within /= 0 then
                        Emit (Shuffle);
                     end if;
                     if In_Register (Into) then
                        Emit (V & "movapd " & Element & ", " & Into);
                     else
                        Emit (Scalar_Move & Element & ", " & Into);
                     end if;
                     return;
                  end if;
                  case Lane_Bytes is
                     when 8 | 4 =>
                        if Within /= 0 then
                           Emit (Shuffle);
                        end if;
                        Emit (V & (if Lane_Bytes = 8 then "movq " & Element
                                   & ", %rax"
                                   else "movd " & Element & ", %eax"));
                     when 2 =>
                        Emit (V & "pextrw $" & Image (Within) & ", "
                              & Half & ", %eax");
                     when others =>
                        Emit (V & "pextrw $" & Image (Within / 2) & ", "
                              & Half & ", %eax");
                        if Within mod 2 = 1 then
                           Emit ("shrl $8, %eax");
                        end if;
                  end case;
                  Store_Value (Value, Accumulator (Held));
               end;
            end Extract;
            --  A lane replaced.  Where the result has a register, the
            --  lane is written in it, or at v3 in the half XMM0 holds of
            --  a YMM one; where it lives in its home, the vector is moved
            --  there and the lane written in memory.
            procedure Insert is
               Scalar : constant Landin.IR.Value_Id := Nth (2);
               Index : constant Natural :=
                 Landin.IR.Lane_Index_Of (Of_Unit, Item, Value);
               Per_Half : constant Positive := 16 / Lane_Bytes;
               Within : constant Natural := Index mod Per_Half;
               Place : Allocation.Location renames
                 Allocation_Plan.Value (Positive (Value));
               SSE4 : constant Boolean :=
                 Landin.Targets.Levels.Has
                   (Level, Landin.Targets.Levels.Sse4_1);
               Given : constant String :=
                 (if Float then Value_Operand (Scalar) else "");
               --  The scalar may hold the register the result is made in,
               --  which moving the vector there overwrites: it is read
               --  first, into XMM0, or at v3, where XMM0 holds the half
               --  being written, as its bits into the accumulator.
               Clash : constant Boolean :=
                 Float and then Place.Kind = Allocation.SSE
                 and then Given = Register_Name (Place, Narrow => True);
               Source : constant String :=
                 (if Clash and then not Wide then "%xmm0" else Given);
               Through_Accumulator : Boolean := not Float;
               --  The position, scaled to the lane's place in an
               --  insertps immediate.
               Position : constant String := Image (Within * 16);

               --  The lane written into the register Held, an XMM one,
               --  whose other lanes stay.
               procedure Into_Register (Held : String);
               procedure Into_Register (Held : String) is
                  VEX : constant Boolean := Has_AVX2;
                  function Three (Mnemonic, From : String) return String
                    is (if VEX then "v" & Mnemonic & " " & From & ", "
                                    & Held & ", " & Held
                        else Mnemonic & " " & From & ", " & Held);
               begin
                  if Through_Accumulator then
                     null;
                  elsif not Single then
                     Emit (Three
                       ((if In_Register (Source)
                         then (if Within = 0 then "movsd" else "unpcklpd")
                         else (if Within = 0 then "movlpd" else "movhpd")),
                        Source));
                     return;
                  elsif Within = 0 and then In_Register (Source) then
                     Emit (Three ("movss", Source));
                     return;
                  elsif SSE4 then
                     Emit (V & "insertps $" & Position & ", " & Source
                           & ", " & (if VEX then Held & ", " else "")
                           & Held);
                     return;
                  else
                     --  The lane's bits in the accumulator.
                     Emit ((if In_Register (Source) then "movd "
                            else "movl ") & Source & ", %eax");
                  end if;
                  if Lane_Bytes = 2 then
                     Emit (V & "pinsrw $" & Image (Within) & ", %eax, "
                           & (if VEX then Held & ", " else "") & Held);
                  elsif SSE4 then
                     Emit (V & "pinsr" & Suffix & " $" & Image (Within)
                           & ", " & (if Lane_Bytes = 8 then "%rax"
                                      else "%eax")
                           & ", " & (if VEX then Held & ", " else "")
                           & Held);
                  elsif Lane_Bytes = 1 then
                     --  The byte merged into its word.
                     Emit ("movzbl %al, %eax");
                     Emit ("pextrw $" & Image (Within / 2) & ", " & Held
                           & ", %ecx");
                     if Within mod 2 = 1 then
                        Emit ("shll $8, %eax");
                        Emit ("andl $255, %ecx");
                     else
                        Emit ("andl $65280, %ecx");
                     end if;
                     Emit ("orl %ecx, %eax");
                     Emit ("pinsrw $" & Image (Within / 2) & ", %eax, "
                           & Held);
                  else
                     --  SSE2 has no 32- or 64-bit insertion: the lane
                     --  moved to the low one, replaced and moved back.
                     Emit ((if Lane_Bytes = 8 then "movq %rax"
                            else "movd %eax") & ", %xmm0");
                     if Lane_Bytes = 8 then
                        Emit ((if Within = 0 then "movsd %xmm0, "
                               else "punpcklqdq %xmm0, ") & Held);
                     elsif Within = 0 then
                        Emit ("movss %xmm0, " & Held);
                     else
                        declare
                           Swap : constant String :=
                             (case Within is
                                 when 1 => "$0xe1",
                                 when 2 => "$0xc6",
                                 when others => "$0x27");
                        begin
                           Emit ("pshufd " & Swap & ", " & Held & ", "
                                 & Held);
                           Emit ("movss %xmm0, " & Held);
                           Emit ("pshufd " & Swap & ", " & Held & ", "
                                 & Held);
                        end;
                     end if;
                  end if;
               end Into_Register;
            begin
               if not Float then
                  Load_Value (Scalar);
               elsif Clash and then Wide then
                  Emit ("vmov" & (if Single then "d " else "q ") & Given
                        & (if Single then ", %eax" else ", %rax"));
                  Through_Accumulator := True;
               elsif Clash then
                  Emit (V & "movapd " & Given & ", %xmm0");
               end if;
               if Place.Kind /= Allocation.SSE then
                  --  In the result's home.
                  declare
                     Lane_Cell : constant String :=
                       Cell (Value_Offset (Layout, Value)
                             - Landin.Targets.Byte_Count
                                 (Index * Lane_Bytes));
                  begin
                     Move (Operand (Nth (1)), Operand (Value));
                     if Float and then In_Register (Source) then
                        Emit (Scalar_Move & Source & ", " & Lane_Cell);
                     else
                        if Float then
                           Emit ((if Single then "movl " else "movq ")
                                 & Source & ", "
                                 & (if Single then "%eax" else "%rax"));
                        end if;
                        Emit ((case Lane_Bytes is
                                  when 1 => "movb %al, ",
                                  when 2 => "movw %ax, ",
                                  when 4 => "movl %eax, ",
                                  when others => "movq %rax, ")
                              & Lane_Cell);
                     end if;
                  end;
               elsif Wide and then Float and then not Through_Accumulator
               then
                  --  The scalar in every lane of YMM0, and the one lane
                  --  blended in.
                  declare
                     Held : constant String := Register_Name (Place);
                  begin
                     Move (Operand (Nth (1)), Held);
                     Emit ((if Single then "vbroadcastss "
                            else "vbroadcastsd ")
                           & Source & ", %ymm0");
                     Emit ((if Single then "vblendps $" else "vblendpd $")
                           & Image (2 ** Index) & ", %ymm0, " & Held & ", "
                           & Held);
                  end;
               elsif Wide then
                  declare
                     Held : constant String := Register_Name (Place);
                     Which : constant String :=
                       (if Index >= Per_Half then "$1" else "$0");
                  begin
                     Move (Operand (Nth (1)), Held);
                     Emit ("vextractf128 " & Which & ", " & Held
                           & ", %xmm0");
                     Into_Register ("%xmm0");
                     Emit ("vinsertf128 " & Which & ", %xmm0, " & Held
                           & ", " & Held);
                  end;
               else
                  Move (Operand (Nth (1)), Register_Name (Place));
                  Into_Register (Register_Name (Place));
               end if;
            end Insert;
         begin
            if Wide then
               if not Has_AVX2 then
                  raise Landin.Compiler_Defect with
                    "a 32-byte vector below x86-64-v3";
               end if;
               Upper_Written := True;
            end if;
            case Op is
               when Landin.IR.Load_Indirect =>
                  if Allocation_Plan.Value (Positive (Value)).Forwarded then
                     Forwarded_Load := Value;
                     Forwarded_Operand := Unbounded.To_Unbounded_String
                       (Through);
                  else
                     Move (Through, Operand (Value));
                  end if;
               when Landin.IR.Store_Indirect =>
                  Move (Operand (Nth (2)), Through);
               when Landin.IR.Any_Lane =>
                  --  D4780: whether some lane of a mask is set, as a
                  --  bool: the lanes' sign bits gathered, every byte's.
                  declare
                     Mask : constant String := Operand (Nth (1));
                     Held : constant String :=
                       (if In_Register (Mask) then Mask else Scratch);
                  begin
                     Move (Mask, Held);
                     Emit (V & "pmovmskb " & Held & ", %eax");
                     Emit ("testl %eax, %eax");
                     Emit ("setne %al");
                     Store_Value
                       (Value, Accumulator (Size_Of_Value (Value)));
                  end;
               when Landin.IR.Load =>
                  Move (Slot_Operand
                          (Landin.IR.Slot_Of (Of_Unit, Item, Value)),
                        Operand (Value));
               when Landin.IR.Store =>
                  Move (Operand (Nth (1)),
                        Slot_Operand
                          (Landin.IR.Slot_Of (Of_Unit, Item, Value)));
               when Landin.IR.Broadcast =>
                  if not Pack then
                     Broadcast;
                  end if;
               when Landin.IR.Lanewise =>
                  Lanewise;
               when Landin.IR.Extract_Lane =>
                  if not Sum_Lanes then
                     Extract;
                  end if;
               when Landin.IR.Insert_Lane =>
                  Insert;
               when others =>
                  raise Landin.Compiler_Defect with
                    "a vector operation x86-64 does not select";
            end case;
         end Emit_Vector;


         procedure Emit_Instruction (Value : Landin.IR.Value_Id) is
            Op : constant Landin.IR.Opcode :=
              Landin.IR.Op_Of (Of_Unit, Item, Value);

            --  D187: this instruction is lexically inside [1120]'s region,
            --  so the edges that decision names are not emitted for it.
            --  Every other edge below is emitted whatever this says --
            --  a divisor, a shift count, a float or bool conversion and a
            --  text boundary keep their trap because their behaviour
            --  without one is not one thing on every target Landin
            --  describes.
            Unchecked : constant Boolean :=
              Landin.IR.Is_Unchecked (Of_Unit, Item, Value);

            function Operand (Index : Positive) return Landin.IR.Value_Id
              is (Landin.IR.Nth_Operand (Of_Unit, Item, Value, Index));
            procedure Emit_Panic (Reason : Landin.Panics.Kind);
            procedure Emit_Panic;
            procedure Trap_On (Jump : String; Reason : Landin.Panics.Kind);
            procedure Trap_On (Jump : String);
            function Trap (Reason : Landin.Panics.Kind) return String
              is (Trap_Label (Value, Reason));
            function Trap return String
              is (Trap (Landin.Panics.For_Value (Of_Unit, Item, Value)));
            procedure Emit_Fixed_Bounds_Check
              (Length : Landin.IR.Element_Total;
               Index : String := "%rax");

            --  A panic in line, where no passing path falls into it.
            procedure Emit_Panic (Reason : Landin.Panics.Kind) is
            begin
               Emit_Panic (Value, Reason);
            end Emit_Panic;

            procedure Emit_Panic is
            begin
               Emit_Panic (Landin.Panics.For_Value (Of_Unit, Item, Value));
            end Emit_Panic;

            --  A check's failed edge: Jump branches to this operation's
            --  trap after the body, and the passing path falls through.
            procedure Trap_On (Jump : String; Reason : Landin.Panics.Kind) is
            begin
               Queue_Trap (Value, Reason);
               Emit (Jump & " " & Trap (Reason));
            end Trap_On;

            procedure Trap_On (Jump : String) is
            begin
               Trap_On (Jump, Landin.Panics.For_Value (Of_Unit, Item, Value));
            end Trap_On;

            procedure Emit_Fixed_Bounds_Check
              (Length : Landin.IR.Element_Total;
               Index : String := "%rax") is
            begin
               --  cmpq sign-extends its imm32 operand.  A larger unsigned
               --  length must still be loaded as a full 64-bit value.
               if Machine.Fits_Arithmetic_Immediate
                 (Landin.Targets.Byte_Count (Length))
               then
                  Emit ("cmpq $" & Trimmed
                    (Landin.IR.Element_Total'Image (Length)) & ", "
                    & Index);
               else
                  Emit ("movabsq $" & Trimmed
                    (Landin.IR.Element_Total'Image (Length)) & ", %rdx");
                  Emit ("cmpq %rdx, " & Index);
               end if;
               Trap_On ("jae");
            end Emit_Fixed_Bounds_Check;

            --  Size and speed reach element Index of an array as one
            --  memory operand, `disp(%base,%index,scale)`, rather than
            --  forming its address with a multiply and two adds.  The
            --  bounds check comes first, as [0580] has it, on the index
            --  where it lives when that is a register; a stride that is
            --  no scale is multiplied into %rax after the check.  A frame
            --  array is addressed from %rbp and an array behind an address
            --  slot from that slot's register, when the place needs no
            --  further offset; any other base is formed in %rcx.
            function Indexed_Operand
              (Place : Landin.IR.Storage;
               Field : Natural;
               Which : Natural;
               Payload_Field : Natural;
               Nested : Landin.IR.Path_Step_Array;
               Index : Landin.IR.Value_Id;
               Length : Landin.IR.Element_Total;
               Stride : Landin.Targets.Byte_Count;
               Inside : Landin.Targets.Byte_Count) return String;

            function Indexed_Operand
              (Place : Landin.IR.Storage;
               Field : Natural;
               Which : Natural;
               Payload_Field : Natural;
               Nested : Landin.IR.Path_Step_Array;
               Index : Landin.IR.Value_Id;
               Length : Landin.IR.Element_Total;
               Stride : Landin.Targets.Byte_Count;
               Inside : Landin.Targets.Byte_Count) return String
            is
               use type Landin.IR.Storage_Kind;
               --  D2252: the index's own operand, its constant moved into
               --  the displacement.
               Folds : constant Boolean :=
                 Index /= Landin.IR.No_Value and then Index = Offset_Folded;
               --  A stride so wide that the moved constant would not
               --  fit a displacement adds the constant in the accumulator.
               Wide_Stride : constant Boolean :=
                 Folds and then Stride > 2 ** 12;
               Moved : constant Landin.Types.Folded :=
                 (if Folds and then not Wide_Stride
                  then Offset_Of (Index) * Landin.Types.Folded (Stride)
                  else 0);
               Reads : constant Landin.IR.Value_Id :=
                 (if Folds then Landin.IR.Nth_Operand (Of_Unit, Item, Index, 1)
                  else Index);
               Own : constant Boolean :=
                 not Wide_Stride
                 and then Allocation_Plan.Value (Positive (Reads)).Kind
                   = Allocation.GP;
               Scaled : constant Boolean := Stride in 1 | 2 | 4 | 8;
               Checked : constant String :=
                 (if Own then Value_Operand (Reads) else "%rax");
               Plain : constant Boolean :=
                 Nested'Length = 0 and then Payload_Field = 0
                 and then Machine.Fits_Arithmetic_Immediate (Inside);
               Frame_Base : constant Boolean :=
                 Plain and then Place.Kind = Landin.IR.Frame_Slot;
               Slot_Base : constant Boolean :=
                 Plain and then Place.Kind = Landin.IR.Runtime_Address
                 and then Field = 0
                 and then Allocation_Plan.Slot (Positive (Place.Address)).Kind
                   = Allocation.GP;
               Frame_Offset : constant Landin.Targets.Byte_Count :=
                 (if not Frame_Base then 0
                  elsif Field = 0
                  then Landin.Backend.Slot_Offset (Layout, Place.Slot)
                  else Landin.Backend.Field_Offset
                    (Of_Unit, Item, Layout, Place.Slot,
                     Landin.IR.Part_Position (Field), Facts));
               Displacement : constant Landin.Types.Folded :=
                 (if Plain then Landin.Types.Folded (Inside) else 0)
                 - Landin.Types.Folded (Frame_Offset) + Moved;
               Base : constant String :=
                 (if Frame_Base then "%rbp"
                  elsif Slot_Base then Slot_Cell (Place.Address)
                  else "%rcx");
            begin
               Offset_Folded := Landin.IR.No_Value;
               if not Own then
                  Emit ("movq " & Value_Operand (Reads) & ", %rax");
               end if;
               if Wide_Stride then
                  Emit ("addq $" & Trimmed (Landin.Types.Folded'Image
                          (Offset_Of (Index))) & ", %rax");
               end if;
               if Folds and then not Unchecked then
                  raise Landin.Compiler_Defect with
                    "a checked element access read a folded offset";
               end if;
               if not Unchecked then
                  Emit_Fixed_Bounds_Check (Length, Checked);
               end if;
               if Scaled then
                  null;
               elsif Machine.Fits_Arithmetic_Immediate (Stride) then
                  Emit ("imulq $"
                        & Trimmed (Landin.Targets.Byte_Count'Image (Stride))
                        & ", " & Checked & ", %rax");
               else
                  if Own then
                     Emit ("movq " & Checked & ", %rax");
                  end if;
                  Emit ("movabsq $"
                        & Trimmed (Landin.Targets.Byte_Count'Image (Stride))
                        & ", %rdx");
                  Emit ("imulq %rdx, %rax");
               end if;
               if Frame_Base and then not Has_Slot_Home (Layout, Place.Slot)
               then
                  raise Landin.Compiler_Defect with
                    "an unhomed storage slot was addressed";
               elsif not Frame_Base and then not Slot_Base then
                  Storage_Address
                    (Place, Field, "%rcx", Which, Payload_Field, Nested);
                  if not Plain then
                     Add_Storage_Offset (Inside, "%rcx");
                  end if;
               end if;
               return (if Displacement = 0 then ""
                       else Trimmed (Landin.Types.Folded'Image
                                       (Displacement)))
                 & "(" & Base & ","
                 & (if Scaled and then Own then Checked else "%rax")
                 & (if Scaled and then Stride > 1
                    then "," & Trimmed (Landin.Targets.Byte_Count'Image
                                          (Stride))
                    else "")
                 & ")";
            end Indexed_Operand;

            --  An address this instruction computes, as Address, a memory
            --  operand: handed to the next instruction when that is the
            --  one indirect access through it, else formed with `leaq`.
            procedure Deliver_Address (Address : String);

            --  A load from From into this instruction's value.  D2156: a
            --  load the allocator forwarded hands From, a memory operand,
            --  to its one use, the next instruction, and moves nothing.
            procedure Deliver_Load (Held : Held_Size; From : String);

            procedure Deliver_Load (Held : Held_Size; From : String) is
            begin
               if Optimized
                 and then Allocation_Plan.Value (Positive (Value)).Forwarded
                 and then not Is_Register (From)
               then
                  Forwarded_Load := Value;
                  Forwarded_Operand := Unbounded.To_Unbounded_String (From);
               else
                  Carry (Held, From, Value_Operand (Value));
               end if;
            end Deliver_Load;

            --  The memory operand an indirect access reads or writes
            --  through: the address an earlier instruction folded into it,
            --  or at size and speed the register its address lives in, or
            --  else %rcx loaded with that address.
            function Indirect_Operand return String;

            --  Size and speed form a place's address where its value
            --  lives, or hand it to the one access using it.
            procedure Place_Address
              (Place : Landin.IR.Storage;
               Field : Natural;
               Nested : Landin.IR.Path_Step_Array);

            --  Whether every use of this instruction's address, Address, is
            --  an indirect access later in its block, through the address
            --  itself or a temporary carrying it, while the registers
            --  Address names keep their values; if so, each access is
            --  marked to read through Address, and the temporaries' stores
            --  and loads to move nothing.
            function Reach (Address : String) return Boolean;

            function Reach (Address : String) return Boolean is
               Found : constant Address_Reach :=
                 Reach_Of (Of_Unit, Item, Current_Block, Current_Position,
                           Uses, References);
               --  The registers Address names, %rbp and %rip apart, at
               --  most a base and an index.
               Names : array (1 .. 2) of Unbounded.Unbounded_String;
               Named : Natural := 0;

               function Names_Register (Name : String) return Boolean;

               function Names_Register (Name : String) return Boolean is
                 (for some Index in 1 .. Named =>
                    Unbounded.To_String (Names (Index)) = Name);

               function Carrier (Other : Landin.IR.Value_Id) return Boolean;

               function Carrier (Other : Landin.IR.Value_Id) return Boolean
                 is (Landin.IR.Op_Of (Of_Unit, Item, Other)
                       in Landin.IR.Load | Landin.IR.Store);

               --  Whether selection writes a register Address names in
               --  emitting Other.
               function Clobbers (Other : Landin.IR.Value_Id)
                 return Boolean;

               function Clobbers (Other : Landin.IR.Value_Id)
                 return Boolean
               is
                  Op_Other : constant Landin.IR.Opcode :=
                    Landin.IR.Op_Of (Of_Unit, Item, Other);
                  Place : Allocation.Location renames
                    Allocation_Plan.Value (Positive (Other));
               begin
                  if Op_Other in Landin.IR.Call | Landin.IR.Indirect_Call
                       | Landin.IR.Assembly
                    or else Allocation.Is_Switch (Of_Unit, Item, Other)
                  then
                     return True;
                  elsif Op_Other = Landin.IR.Load
                    and then Place.Kind = Allocation.GP
                    and then Allocation_Plan.Slot (Positive
                      (Landin.IR.Slot_Of (Of_Unit, Item, Other))).Kind
                        = Allocation.GP
                    and then Allocation."="
                      (Allocation_Plan.Slot (Positive
                         (Landin.IR.Slot_Of (Of_Unit, Item, Other))).Register,
                       Place.Register)
                  then
                     --  A load into its slot's own register leaves it as
                     --  it was.
                     return False;
                  elsif Place.Kind = Allocation.GP
                    and then Names_Register
                      (Allocation.Name (Place.Register,
                                        Landin.Targets.Byte_8))
                  then
                     return True;
                  elsif Op_Other = Landin.IR.Store then
                     declare
                        Slot_Place : Allocation.Location renames
                          Allocation_Plan.Slot (Positive
                            (Landin.IR.Slot_Of (Of_Unit, Item, Other)));
                        Stored : Allocation.Location renames
                          Allocation_Plan.Value (Positive
                            (Landin.IR.Nth_Operand (Of_Unit, Item, Other, 1)));
                     begin
                        --  D4097: a store from the register the slot is
                        --  held in leaves it as it was.
                        if Slot_Place.Kind = Allocation.GP
                          and then Names_Register
                            (Allocation.Name (Slot_Place.Register,
                                              Landin.Targets.Byte_8))
                          and then not
                            (Stored.Kind = Allocation.GP
                             and then Allocation."="
                               (Stored.Register, Slot_Place.Register))
                        then
                           return True;
                        end if;
                     end;
                  end if;
                  for Register in Allocation.Caller_Saved loop
                     if Names_Register
                         (Allocation.Name (Register, Landin.Targets.Byte_8))
                       and then Allocation.Touches
                         (Of_Unit, Item, Other, Register)
                     then
                        return True;
                     end if;
                  end loop;
                  return False;
               end Clobbers;
            begin
               if Found.Count = 0 then
                  return False;
               end if;
               declare
                  At_Char : Natural := Address'First;
               begin
                  while At_Char <= Address'Last loop
                     if Address (At_Char) = '%' then
                        declare
                           Stop : Natural := At_Char + 1;
                        begin
                           while Stop <= Address'Last
                             and then Address (Stop) not in ',' | ')'
                           loop
                              Stop := Stop + 1;
                           end loop;
                           declare
                              Name : constant String :=
                                Address (At_Char .. Stop - 1);
                           begin
                              --  Selection's scratch holds nothing long.
                              if Name in "%rax" | "%rcx" | "%rdx" then
                                 return False;
                              elsif Name not in "%rbp" | "%rip" then
                                 if Named = Names'Last then
                                    return False;
                                 end if;
                                 Named := Named + 1;
                                 Names (Named) :=
                                   Unbounded.To_Unbounded_String (Name);
                              end if;
                           end;
                           At_Char := Stop;
                        end;
                     else
                        At_Char := At_Char + 1;
                     end if;
                  end loop;
               end;
               --  An access reads Address before it writes anything, so
               --  only what lies before the last access matters; the
               --  carrying stores and loads are not emitted.  D4097: nor
               --  is a place's address folded into the one access using
               --  it, nor its carrying store and load; forming it writes
               --  %rcx at most.
               declare
                  Other_Fold : Address_Fold;
               begin
                  for Position in Current_Position + 1 .. Found.Last - 1 loop
                     declare
                        Other : constant Landin.IR.Value_Id :=
                          Landin.IR.Nth_Value
                            (Of_Unit, Item, Current_Block, Position);
                        Folded_Here : constant Boolean :=
                          Landin.IR.Op_Of (Of_Unit, Item, Other)
                            = Landin.IR.Place_Address
                          and then Fold_Of
                            (Of_Unit, Item, Current_Block, Position, Uses,
                             References).Access_Value /= Landin.IR.No_Value;
                     begin
                        if Folded_Here then
                           Other_Fold := Fold_Of
                             (Of_Unit, Item, Current_Block, Position, Uses,
                              References);
                        elsif (Carrier (Other)
                               and then
                                 (for some Index in 1 .. Found.Count =>
                                    Found.Values (Index) = Other))
                          or else Other = Other_Fold.Store
                          or else Other = Other_Fold.Load
                        then
                           null;
                        elsif Clobbers (Other) then
                           return False;
                        end if;
                     end;
                  end loop;
               end;
               Reach_Operands.Append
                 (Unbounded.To_Unbounded_String (Address));
               for Index in 1 .. Found.Count loop
                  if Carrier (Found.Values (Index)) then
                     Carrying (Positive (Found.Values (Index))) := 1;
                  else
                     Reached (Positive (Found.Values (Index))) :=
                       Natural (Reach_Operands.Last_Index);
                  end if;
               end loop;
               return True;
            end Reach;

            procedure Deliver_Address (Address : String) is
               Fold : constant Address_Fold :=
                 Fold_Of (Of_Unit, Item, Current_Block, Current_Position,
                          Uses, References);
            begin
               if Fold.Access_Value /= Landin.IR.No_Value then
                  Skipped_Store := Fold.Store;
                  Skipped_Load := Fold.Load;
                  Folded_User := Fold.Access_Value;
                  Folded_Address := Unbounded.To_Unbounded_String (Address);
               elsif Optimized and then Reach (Address) then
                  null;
               elsif Allocation_Plan.Value (Positive (Value)).Kind
                 = Allocation.GP
               then
                  Emit ("leaq " & Address & ", " & Value_Operand (Value));
               else
                  Emit ("leaq " & Address & ", %rax");
                  Carry (Landin.Targets.Byte_8, "%rax", Value_Operand (Value));
               end if;
            end Deliver_Address;

            procedure Place_Address
              (Place : Landin.IR.Storage;
               Field : Natural;
               Nested : Landin.IR.Path_Step_Array)
            is
               use type Landin.IR.Storage_Kind;
               --  What Storage_Address adds to an address slot's address:
               --  the field, then the run below it.
               Offset : constant Landin.Targets.Byte_Count :=
                 (if Place.Kind /= Landin.IR.Runtime_Address then 0
                  else (if Field = 0 then 0
                        else Path_Offset
                          (Landin.IR.Address_Shape
                             (Of_Unit, Item, Place.Address),
                           [1 => (Field => Landin.IR.Part_Position (Field),
                                  Case_Index => 0)]))
                     + (if Nested'Length = 0 then 0
                        else Path_Offset
                          (Root_Shape_Of (Place, Field), Nested)));
            begin
               if Fold_Of (Of_Unit, Item, Current_Block, Current_Position,
                           Uses, References).Access_Value
                 /= Landin.IR.No_Value
               then
                  if Place.Kind = Landin.IR.Runtime_Address
                    and then Allocation_Plan.Slot
                      (Positive (Place.Address)).Kind = Allocation.GP
                    and then Machine.Fits_Arithmetic_Immediate (Offset)
                  then
                     Deliver_Address
                       ((if Offset = 0 then ""
                         else Trimmed
                           (Landin.Targets.Byte_Count'Image (Offset)))
                        & "(" & Slot_Cell (Place.Address) & ")");
                  elsif Place.Kind = Landin.IR.Runtime_Address
                    and then Offset /= 0
                    and then Machine.Fits_Arithmetic_Immediate (Offset)
                  then
                     --  D2254: an address slot in its home is read into
                     --  %rcx, and the offset is the access's displacement.
                     Emit ("movq " & Slot_Cell (Place.Address) & ", %rcx");
                     Deliver_Address
                       (Trimmed (Landin.Targets.Byte_Count'Image (Offset))
                        & "(%rcx)");
                  else
                     Storage_Address (Place, Field, "%rcx", Nested => Nested);
                     Deliver_Address ("(%rcx)");
                  end if;
               elsif Place.Kind = Landin.IR.Runtime_Address
                 and then Allocation_Plan.Slot
                   (Positive (Place.Address)).Kind = Allocation.GP
                 and then Machine.Fits_Arithmetic_Immediate (Offset)
               then
                  --  D4097: several accesses, a load and the store after
                  --  it, read at the offset from the slot's register while
                  --  it holds; else the address is formed in one lea, or
                  --  at no offset copied as before.
                  declare
                     Address : constant String :=
                       (if Offset = 0 then ""
                        else Trimmed
                          (Landin.Targets.Byte_Count'Image (Offset)))
                       & "(" & Slot_Cell (Place.Address) & ")";
                  begin
                     if Offset /= 0 then
                        Deliver_Address (Address);
                     elsif Optimized and then Reach (Address) then
                        null;
                     elsif Allocation_Plan.Value (Positive (Value)).Kind
                       = Allocation.GP
                     then
                        Storage_Address
                          (Place, Field, Value_Operand (Value),
                           Nested => Nested);
                     else
                        Storage_Address
                          (Place, Field, "%rax", Nested => Nested);
                        Carry (Landin.Targets.Byte_8, "%rax",
                               Value_Operand (Value));
                     end if;
                  end;
               elsif Allocation_Plan.Value (Positive (Value)).Kind
                 = Allocation.GP
               then
                  Storage_Address
                    (Place, Field, Value_Operand (Value), Nested => Nested);
               else
                  Storage_Address (Place, Field, "%rax", Nested => Nested);
                  Carry (Landin.Targets.Byte_8, "%rax", Value_Operand (Value));
               end if;
            end Place_Address;

            function Indirect_Operand return String is
            begin
               if Folded_User = Value then
                  Folded_User := Landin.IR.No_Value;
                  return Unbounded.To_String (Folded_Address);
               elsif Optimized and then Reached (Positive (Value)) > 0 then
                  return Unbounded.To_String
                    (Reach_Operands (Reached (Positive (Value))));
               elsif Optimized
                 and then Allocation_Plan.Value (Positive (Operand (1))).Kind
                   = Allocation.GP
               then
                  return "(" & Value_Operand (Operand (1)) & ")";
               end if;
               Emit ("movq " & Value_Operand (Operand (1)) & ", %rcx");
               return "(%rcx)";
            end Indirect_Operand;

            --  Size and speed compute an operation where its result lives
            --  when that is a register: the left operand moves there and
            --  the operation applies the right one to it, so nothing passes
            --  through the accumulator.  That register is never one where
            --  an operand still to be read lives: a result in the right
            --  operand's register applies the left one instead when the
            --  operation commutes, and is otherwise computed in the
            --  accumulator, as a result in memory is.  A product by an
            --  immediate is `imul`'s three-operand form.  Check, when not
            --  empty, branches to this operation's trap straight after the
            --  operation, on the flags it set, wherever it computed.
            procedure Integer_Binary
              (Instruction : String; Commutes : Boolean; Check : String);

            --  The same for one operand, Instruction naming the operation
            --  up to the register it applies to.
            procedure Integer_Unary (Instruction : String; Check : String);

            --  The same for SSE arithmetic, whose operations are not
            --  commuted: with both operands NaN, the first one's payload is
            --  the one that survives.
            procedure Float_Binary (Instruction : String);

            procedure Integer_Binary
              (Instruction : String; Commutes : Boolean; Check : String)
            is
               Held : constant Held_Size := Size_Of_Value (Value);
               Left : constant String := Value_Operand (Operand (1));
               Right : constant String := Source_Operand (Operand (2));
               Into : constant String := Value_Operand (Value);
               In_Place : constant Boolean := Optimized
                 and then Allocation_Plan.Value (Positive (Value)).Kind
                   = Allocation.GP;
               Operation : constant String :=
                 Instruction & Suffix (Held) & " ";
               Immediate_Product : constant Boolean :=
                 Instruction = "imul" and then Right (Right'First) = '$';
               --  D2156: a forwarded right operand is the accumulator or a
               --  memory operand that may name the accumulator, %rcx or
               --  the register the result lives in.
               Forwarded : constant Boolean := Optimized
                 and then Allocation_Plan.Value
                   (Positive (Operand (2))).Forwarded;
               Wide_Into : constant String :=
                 (if In_Place
                  then Allocation.Name
                    (Allocation_Plan.Value (Positive (Value)).Register,
                     Landin.Targets.Byte_8)
                  else "");
               Names_Into : constant Boolean := Forwarded and then In_Place
                 and then not Is_Register (Right)
                 and then
                   (Ada.Strings.Fixed.Index (Right, Wide_Into & ",") > 0
                    or else Ada.Strings.Fixed.Index (Right, Wide_Into & ")")
                      > 0);
               Clear : constant Boolean :=
                 (Right /= Into or else Left = Into)
                 and then (not Names_Into or else Left = Into);
               Direct : constant Boolean :=
                 In_Place and then (Clear or else Commutes);
               Target : constant String :=
                 (if Direct then Into else Accumulator (Held));
               --  D2158: an addition no check reads the flags of, into a
               --  register neither operand is in, of a register and a
               --  register or an immediate, is one `lea`.
               Address_Sum : constant Boolean :=
                 Direct and then Clear and then Instruction = "add"
                 and then Check = "" and then Left /= Into
                 and then Flag_Reader = Landin.IR.No_Value
                 and then Held in Landin.Targets.Byte_4
                                | Landin.Targets.Byte_8
                 and then Allocation_Plan.Value
                   (Positive (Operand (1))).Kind = Allocation.GP
                 and then not Forwarded
                 and then
                   (Right (Right'First) = '$'
                    or else Allocation_Plan.Value
                      (Positive (Operand (2))).Kind = Allocation.GP);

               function Wide (Of_Operand : Positive) return String is
                 (Allocation.Name
                    (Allocation_Plan.Value
                       (Positive (Operand (Of_Operand))).Register,
                     Landin.Targets.Byte_8));
               --  D2251: a product no check reads, by 2, 4 or 8 or by
               --  any power of two in the operand's own register, is a
               --  shift or a scaled index: `shl` in place, and at speed
               --  `lea` into another register, a cycle where `imul`
               --  takes three.
               Power : constant Natural :=
                 (if Immediate_Product and then Check = ""
                    and then Held in Landin.Targets.Byte_4
                                   | Landin.Targets.Byte_8
                    and then Direct
                    and then Allocation_Plan.Value
                      (Positive (Operand (1))).Kind = Allocation.GP
                  then Machine.Power_Of_Two
                    (Right (Right'First + 1 .. Right'Last))
                  else 0);
            begin
               if Power /= 0 and then Left = Into then
                  Emit ("shl" & Suffix (Held) & " $"
                        & Trimmed (Natural'Image (Power)) & ", " & Into);
               elsif Power in 1 .. 3
                 and then Options.Optimize = Landin.Optimization.Speed
               then
                  Emit ("lea" & Suffix (Held) & " 0(,"
                        & Wide (1) & ","
                        & Trimmed (Natural'Image (2 ** Power)) & "), "
                        & Into);
               elsif Immediate_Product then
                  Emit (Operation & Right & ", " & Left & ", " & Target);
               elsif Address_Sum then
                  Emit ("lea" & Suffix (Held) & " "
                        & (if Right (Right'First) = '$'
                           then Right (Right'First + 1 .. Right'Last)
                             & "(" & Wide (1) & ")"
                           else "(" & Wide (1) & "," & Wide (2) & ")")
                        & ", " & Into);
               elsif Direct and then Clear then
                  Carry (Held, Left, Into);
                  Emit (Operation & Right & ", " & Into);
               elsif Direct and then Names_Into then
                  --  Read the operand into the result's register first,
                  --  through the address that names it.
                  Carry (Held, Right, Into);
                  Emit (Operation & Left & ", " & Into);
               elsif Direct then
                  Emit (Operation & Left & ", " & Into);
               elsif Forwarded and then Commutes then
                  --  The accumulator holds the right operand, or takes it
                  --  before anything writes there.
                  Carry (Held, Right, Target);
                  Emit (Operation & Left & ", " & Target);
               elsif Forwarded then
                  Carry (Held, Right, Staging (Held));
                  Load_Value (Operand (1));
                  Emit (Operation & Staging (Held) & ", " & Target);
               else
                  Load_Value (Operand (1));
                  Emit (Operation & Right & ", " & Target);
               end if;
               if Check /= "" then
                  Trap_On (Check);
               end if;
               if not Direct then
                  Store_Value (Value, Target);
               end if;
            end Integer_Binary;

            procedure Integer_Unary (Instruction : String; Check : String)
            is
               Held : constant Held_Size := Size_Of_Value (Value);
               Into : constant String := Value_Operand (Value);
               In_Place : constant Boolean := Optimized
                 and then Allocation_Plan.Value (Positive (Value)).Kind
                   = Allocation.GP;
               Target : constant String :=
                 (if In_Place then Into else Accumulator (Held));
            begin
               if In_Place then
                  Carry (Held, Value_Operand (Operand (1)), Into);
               else
                  Load_Value (Operand (1));
               end if;
               if Instruction /= "" then
                  Emit (Instruction & Target);
               end if;
               if Check /= "" then
                  Trap_On (Check);
               end if;
               if not In_Place then
                  Store_Value (Value, Target);
               end if;
            end Integer_Unary;

            procedure Float_Binary (Instruction : String) is
               Held : constant Held_Size := Size_Of_Value (Value);
               Single : constant Boolean := Held = Landin.Targets.Byte_4;
               Left : constant String := Value_Operand (Operand (1));
               Right : constant String := Value_Operand (Operand (2));
               Into : constant String := Value_Operand (Value);
            begin
               if Optimized
                 and then Allocation_Plan.Value (Positive (Value)).Kind
                   = Allocation.SSE
                 and then (Right /= Into or else Left = Into)
               then
                  Carry (Held, Left, Into);
                  Emit (Instruction & " " & Right & ", " & Into);
               else
                  Emit (Float_Move (Single, Left, "%xmm0"));
                  Emit (Instruction & " " & Right & ", %xmm0");
                  Emit (Float_Move (Single, "%xmm0", Into));
               end if;
            end Float_Binary;

            --  D2088: the allocator offers %r10 and %r11 only where no
            --  packed access, as Allocation.Packed_Part sees one, lies in
            --  a location's interval; one it missed would write over it.
            procedure Check_Packed;

            procedure Check_Packed is
            begin
               if Optimized
                 and then not Allocation.Packed_Part (Of_Unit, Item, Value)
               then
                  raise Landin.Compiler_Defect with
                    "a packed access the allocator did not see";
               end if;
            end Check_Packed;

            procedure Packed_Atom
              (Set_Id : Landin.IR.Atom_Set_Id; Encode : Boolean);

            procedure Packed_Atom
              (Set_Id : Landin.IR.Atom_Set_Id; Encode : Boolean)
            is
               use type Landin.Packed.Image;
               Done : constant String := Value_Label (Value) & "_encoded";
               Table : constant String := Done & "_table";
               Search : constant String := Done & "_search";
               Lower : constant String := Done & "_lower";
               Found : constant String := Done & "_found";
               Count : constant Natural :=
                 (if Set_Id = Landin.IR.No_Atom_Set then 0
                  else Landin.IR.Atom_Count (Of_Unit, Set_Id));
               type Mapping is record
                  From, Into : Landin.Packed.Image;
               end record;
               Mappings : array (1 .. Count) of Mapping;
            begin
               if Set_Id = Landin.IR.No_Atom_Set then
                  return;
               end if;
               for Index in Mappings'Range loop
                  declare
                     Code : constant Landin.Packed.Image := Landin.Packed.Image
                       (Atom_Code (Atoms_Ranked,
                        Landin.IR.Nth_Atom (Of_Unit, Set_Id, Index)));
                     Raw : constant Landin.Packed.Image :=
                       Landin.IR.Nth_Encoding (Of_Unit, Set_Id, Index);
                  begin
                     Mappings (Index) :=
                       (From => (if Encode then Code else Raw),
                        Into => (if Encode then Raw else Code));
                  end;
               end loop;

               --  A few names cost less as direct comparisons than as a
               --  search setup.  This path has a fixed maximum of four.
               if Count <= 4 then
                  for Index in Mappings'Range loop
                     declare
                        Next : constant String := Done & "_"
                          & Trimmed (Natural'Image (Index));
                     begin
                        Emit ("movabsq $" & Trimmed
                          (Landin.Packed.Image'Image (Mappings (Index).From))
                          & ", %r11");
                        Emit ("cmpq %r11, %rax");
                        if Index = Mappings'Last then
                           Trap_On ("jne", Landin.Panics.Bad_Conversion);
                        else
                           Emit ("jne " & Next);
                        end if;
                        Emit ("movabsq $" & Trimmed
                          (Landin.Packed.Image'Image (Mappings (Index).Into))
                          & ", %rax");
                        if Index < Mappings'Last then
                           Emit ("jmp " & Done);
                           Put (Next & ":");
                        end if;
                     end;
                  end loop;
                  if Count = 0 then
                     Emit_Panic (Landin.Panics.Bad_Conversion);
                  end if;
                  Put (Done & ":");
                  return;
               end if;

               --  Sort once at compile time.  The search's instruction
               --  count is independent of the number of atom names; each
               --  entry adds only two 64-bit table words.  Unsigned `jb`
               --  keeps full-width encodings in their bit-pattern order.
               for Index in 2 .. Count loop
                  declare
                     Current : constant Mapping := Mappings (Index);
                     Position : Positive := Index;
                  begin
                     while Position > 1 and then
                       Mappings (Position - 1).From > Current.From
                     loop
                        Mappings (Position) := Mappings (Position - 1);
                        Position := Position - 1;
                     end loop;
                     Mappings (Position) := Current;
                  end;
               end loop;

               Has_Inline_Map_Table (Positive (Item)) := True;
               Emit ("jmp " & Search);
               Emit (".p2align 3");
               Put (Table & ":");
               for Pair of Mappings loop
                  Emit (".quad " & Trimmed
                    (Landin.Packed.Image'Image (Pair.From)) & ", "
                    & Trimmed (Landin.Packed.Image'Image (Pair.Into)));
               end loop;
               Put (Search & ":");
               Emit ("leaq " & Table & "(%rip), %r11");
               Emit ("xorl %r8d, %r8d");
               Emit ("movl $" & Trimmed (Natural'Image (Count))
                 & ", %edx");
               declare
                  Loop_Label : constant String := Done & "_loop";
               begin
                  Put (Loop_Label & ":");
                  Emit ("cmpq %rdx, %r8");
                  Trap_On ("jae", Landin.Panics.Bad_Conversion);
                  Emit ("leaq (%r8,%rdx), %r9");
                  Emit ("shrq $1, %r9");
                  Emit ("shlq $4, %r9");
                  Emit ("cmpq (%r11,%r9), %rax");
                  Emit ("je " & Found);
                  Emit ("jb " & Lower);
                  Emit ("shrq $4, %r9");
                  Emit ("leaq 1(%r9), %r8");
                  Emit ("jmp " & Loop_Label);
                  Put (Lower & ":");
                  Emit ("shrq $4, %r9");
                  Emit ("movq %r9, %rdx");
                  Emit ("jmp " & Loop_Label);
               end;
               Put (Found & ":");
               Emit ("movq 8(%r11,%r9), %rax");
               Put (Done & ":");
            end Packed_Atom;
         begin
            if Current_Position <= Packed_Until then
               return;
            end if;
            if Landin.IR.Is_Vector (Of_Unit, Item, Value)
              and then Op not in Landin.IR.Load_Indirect
                | Landin.IR.Store_Indirect
            then
               Emit_Vector (Value);
               return;
            end if;
            if Value = Skipped_Store or else Value = Skipped_Load
              or else Value = Fused_Increment
              or else (Optimized and then Carrying (Positive (Value)) > 0)
            then
               return;
            end if;
            if Optimized and then Op = Landin.IR.Load and then Status_In_R10
            then
               Status_Load := Value;
               return;
            end if;
            --  D2492: a load whose every use is the length of a slice
            --  address with its check removed is read by none of them.
            --  A slot's load, or its field's, cannot trap, so it need not
            --  be made.
            if Optimized
              and then (Op = Landin.IR.Load
                        or else (Op = Landin.IR.Load_Field
                                 and then Landin.IR.Reaches_A_Slot
                                   (Of_Unit, Item, Value)))
              and then Uses (Positive (Value)) > 0
              and then Unread (Positive (Value)) = Uses (Positive (Value))
            then
               return;
            end if;
            if Offset_Folds (Value) then
               Offset_Folded := Value;
               return;
            end if;
            case Op is
               when Landin.IR.Broadcast | Landin.IR.Lanewise
                  | Landin.IR.Extract_Lane | Landin.IR.Insert_Lane
                  | Landin.IR.Any_Lane =>
                  raise Landin.Compiler_Defect with
                    "a vector reached the x86-64 backend (D4560)";
               when Landin.IR.Assembly =>
                  Emit_Assembly (Value);
               when Landin.IR.Number =>
                  declare
                     Held : constant Held_Size := Size_Of_Value (Value);
                     Size : constant Landin.Types.Scalar_Name :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                     Digits_Of : constant Landin.Types.Magnitude :=
                       Landin.IR.Number_Of (Of_Unit, Item, Value);
                     Width : constant Landin.Targets.Bit_Width :=
                       (if Size in Landin.Types.Float_Name
                        then Landin.Types.Float_Width
                          (Landin.Types.Float_Name (Size))
                        else Landin.Types.Width
                          (Landin.Types.Integer_Name (Size), Facts));
                     Highest : constant Landin.Types.Magnitude :=
                       (if Width = 64
                        then Landin.Types.Magnitude'Last
                        else 2 ** Natural (Width) - 1);
                     --  [1770]'s magnitude and [1880]'s minus are carried
                     --  apart, so the two's complement pattern is formed
                     --  here, where a width finally exists.  The checker
                     --  has already refused a literal the type cannot
                     --  hold, so no masking is needed above the negation.
                     Pattern : constant Landin.Types.Magnitude :=
                       (if Size in Landin.Types.Float_Name
                        then Digits_Of
                        elsif not Landin.IR.Is_Negated (Of_Unit, Item, Value)
                          or else Digits_Of = 0
                        then Digits_Of
                        else Highest - Digits_Of + 1);
                     Place : Allocation.Location renames
                       Allocation_Plan.Value (Positive (Value));
                     Constant_Image : constant String :=
                       Source_Operand (Value);
                  begin
                     --  Size and speed put a constant straight where it
                     --  lives: one used only as an immediate lives nowhere,
                     --  one that fits an immediate is moved as one, and a
                     --  zero float is cleared in its XMM register.
                     if Optimized and then Place.Kind = Allocation.Absent then
                        null;
                     elsif Optimized
                       and then Constant_Image (Constant_Image'First) = '$'
                     then
                        Emit (Move (Held, Constant_Image,
                                    Value_Operand (Value)));
                     elsif Optimized and then Place.Kind = Allocation.GP then
                        Emit ("movabsq $"
                              & Trimmed
                                  (Landin.Types.Magnitude'Image (Pattern))
                              & ", " & Value_Operand (Value));
                     elsif Optimized and then Place.Kind = Allocation.SSE
                       and then Pattern = 0
                     then
                        Emit ("xorps " & Value_Operand (Value) & ", "
                              & Value_Operand (Value));
                     elsif Optimized and then Place.Kind = Allocation.SSE
                     then
                        --  D2092: any other float is loaded from the pool.
                        Emit (Float_Move
                                (Held = Landin.Targets.Byte_4,
                                 Pool_Operand
                                   (Held = Landin.Targets.Byte_4, Pattern),
                                 Value_Operand (Value)));
                     else
                        Emit ("movabsq $"
                              & Trimmed
                                  (Landin.Types.Magnitude'Image (Pattern))
                              & ", %rax");
                        Store_Value (Value, Accumulator (Held));
                     end if;
                  end;

               when Landin.IR.Measurement_Kind =>
                  --  [0370]: the answer is a target fact, and this is the
                  --  first place in the compiler that has one.
                  declare
                     Held : constant Held_Size := Size_Of_Value (Value);
                     Size : Landin.Targets.Byte_Count;
                     Alignment : Landin.Targets.Byte_Alignment;
                  begin
                     Measurement_Extent
                       (Of_Unit, Item, Value, Facts, Size, Alignment);
                     declare
                        Answer : constant String :=
                          (if Op /= Landin.IR.Measure_Align
                           then Landin.Targets.Byte_Count'Image (Size)
                           else Landin.Targets.Byte_Alignment'Image
                                  (Alignment));
                     begin
                        Emit
                          ("movabsq $" & Trimmed (Answer) & ", %rax");
                        Emit
                          ("mov" & Suffix (Held) & " "
                           & Accumulator (Held) & ", "
                           & Value_Operand (Value));
                     end;
                  end;

               when Landin.IR.Truth =>
                  --  [1870]'s two literals, and the one byte
                  --  Landin.Backend gives a bool.
                  Emit ("movb $"
                        & (if Landin.IR.Truth_Of (Of_Unit, Item, Value)
                           then "1" else "0")
                        & ", " & Value_Operand (Value));

               when Landin.IR.Atom =>
                  Emit
                    ("movl $"
                     & Trimmed
                         (Positive'Image
                            (Atom_Code
                               (Atoms_Ranked,
                                Landin.IR.Atom_Of
                                  (Of_Unit, Item, Value))))
                     & ", " & Value_Operand (Value));

               when Landin.IR.Place_Address =>
                  declare
                     Place : constant Landin.IR.Storage :=
                       Landin.IR.Destination_Of (Of_Unit, Item, Value);
                     Field : constant Natural :=
                       Landin.IR.Element_Field_Of (Of_Unit, Item, Value);
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                  begin
                     if Optimized then
                        Place_Address (Place, Field, Nested);
                        return;
                     end if;
                     Storage_Address
                       (Place, Field, "%rax", Nested => Nested);
                     Carry
                       (Landin.Targets.Byte_8, "%rax", Value_Operand (Value));
                  end;

               when Landin.IR.Storage_Address =>
                  declare
                     Place : constant Landin.IR.Storage :=
                       Landin.IR.Destination_Of (Of_Unit, Item, Value);
                     Field : constant Natural :=
                       Landin.IR.Element_Field_Of (Of_Unit, Item, Value);
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                  begin
                     if Optimized and then not
                       Landin.IR.Storage_Address_Has_Index
                         (Of_Unit, Item, Value)
                     then
                        Place_Address (Place, Field, Nested);
                     elsif not Landin.IR.Storage_Address_Has_Index
                       (Of_Unit, Item, Value)
                     then
                        Storage_Address
                          (Place, Field, "%rax", Nested => Nested);
                        Carry
                          (Landin.Targets.Byte_8, "%rax",
                           Value_Operand (Value));
                     elsif Optimized then
                        Deliver_Address
                          (Indexed_Operand
                             (Place, Field, 0, 0, Nested, Operand (1),
                              Array_Length_Of
                                (Place, Field, Nested => Nested),
                              Element_Bytes_Of
                                (Place, Field, Nested => Nested),
                              0));
                     else
                        Storage_Address
                          (Place, Field, "%rcx", Nested => Nested);
                        declare
                           Index : constant Landin.IR.Value_Id :=
                             Operand (1);
                           Length : constant Landin.IR.Element_Total :=
                             Array_Length_Of
                               (Place, Field, Nested => Nested);
                           Stride : constant Landin.Targets.Byte_Count :=
                             Element_Bytes_Of
                               (Place, Field, Nested => Nested);
                        begin
                           Emit ("movq " & Value_Operand (Index) & ", %rax");
                           --  D187 leaves the access at the computed
                           --  address, which is [0430]'s existing pointer
                           --  non-guarantee and nothing worse.
                           if not Unchecked then
                              Emit_Fixed_Bounds_Check (Length);
                           end if;
                           if Stride = 1 then
                              null;
                           elsif Machine.Fits_Arithmetic_Immediate
                             (Stride)
                           then
                              Emit
                                ("imulq $"
                                 & Trimmed
                                     (Landin.Targets.Byte_Count'Image
                                        (Stride))
                                 & ", %rax, %rax");
                           else
                              Emit
                                ("movabsq $"
                                 & Trimmed
                                     (Landin.Targets.Byte_Count'Image
                                        (Stride))
                                 & ", %rdx");
                              Emit ("imulq %rdx, %rax");
                           end if;
                           Emit ("addq %rax, %rcx");
                           Carry
                             (Landin.Targets.Byte_8, "%rcx",
                              Value_Operand (Value));
                        end;
                     end if;
                  end;

               when Landin.IR.Pointer_Address | Landin.IR.Code_Address =>
                  Carry
                    (Landin.Targets.Byte_8,
                     Value_Operand (Operand (1)), Value_Operand (Value));

               when Landin.IR.Conversion =>
                  declare
                     Source : constant Landin.IR.Value_Id := Operand (1);
                     From_Kind : constant Landin.Types.Type_Kind :=
                       Landin.IR.Result_Of (Of_Unit, Item, Source);
                     Into_Kind : constant Landin.Types.Type_Kind :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                  begin
                     if From_Kind in Landin.Types.Float_Name
                       and then Into_Kind in Landin.Types.Float_Name
                     then
                        declare
                           From : constant Landin.Types.Float_Name :=
                             Landin.Types.Float_Name (From_Kind);
                           Into_Type : constant Landin.Types.Float_Name :=
                             Landin.Types.Float_Name (Into_Kind);
                        begin
                           if From = Into_Type then
                              Carry
                                (Size_Of (From, Facts), Value_Operand (Source),
                                 Value_Operand (Value));
                           elsif From = Landin.Types.F32 then
                              Emit
                                (Float_Move
                                   (True, Value_Operand (Source), "%xmm0"));
                              Emit ("cvtss2sd %xmm0, %xmm0");
                              Emit
                                (Float_Move
                                   (False, "%xmm0", Value_Operand (Value)));
                           else
                              declare
                                 Safe : constant String :=
                                   Value_Label (Value) & "_finite";
                              begin
                                 Emit
                                   (Float_Move
                                      (False, Value_Operand (Source),
                                       "%xmm0"));
                                 Emit ("cvtsd2ss %xmm0, %xmm0");
                                 --  Infinity and NaN are values of both
                                 --  widths.  Only a finite source which
                                 --  rounded to infinity must trap [0310].
                                 Emit ("movd %xmm0, %eax");
                                 Emit ("andl $2139095040, %eax");
                                 Emit ("cmpl $2139095040, %eax");
                                 Emit ("jne " & Safe);
                                 Emit
                                   ("movq " & Value_Operand (Source)
                                    & ", %rdx");
                                 Emit
                                   ("movabsq $9218868437227405312, %rax");
                                 Emit ("movq %rdx, %rcx");
                                 Emit ("andq %rax, %rcx");
                                 Emit ("cmpq %rax, %rcx");
                                 Trap_On ("jne");
                                 Put (Safe & ":");
                                 Emit
                                   (Float_Move
                                      (True, "%xmm0", Value_Operand (Value)));
                              end;
                           end if;
                        end;
                     elsif From_Kind = Landin.Types.Bool
                       and then Into_Kind in Landin.Types.Float_Name
                     then
                        declare
                           Into_Type : constant Landin.Types.Float_Name :=
                             Landin.Types.Float_Name (Into_Kind);
                           Convert : constant String :=
                             (if Into_Type = Landin.Types.F32
                              then "cvtsi2ssq" else "cvtsi2sdq");
                        begin
                           Load_Unsigned (Source, Landin.Targets.Byte_1);
                           Clear_Conversion_Destination;
                           Emit (Convert & " %rax, %xmm0");
                           Emit
                             (Float_Move
                                (Into_Type = Landin.Types.F32,
                                 "%xmm0", Value_Operand (Value)));
                        end;
                     elsif Into_Kind in Landin.Types.Float_Name then
                        declare
                           From : constant Landin.Types.Integer_Name :=
                             Landin.Types.Integer_Name (From_Kind);
                           Into_Type : constant Landin.Types.Float_Name :=
                             Landin.Types.Float_Name (Into_Kind);
                           From_Size : constant Held_Size :=
                             Size_Of (From, Facts);
                           High_Unsigned : constant String :=
                             Value_Label (Value) & "_unsigned";
                           Converted : constant String :=
                             Value_Label (Value) & "_converted";
                           Convert : constant String :=
                             (if Into_Type = Landin.Types.F32
                              then "cvtsi2ssq" else "cvtsi2sdq");
                           Add : constant String :=
                             (if Into_Type = Landin.Types.F32
                              then "addss" else "addsd");
                           --  D4707: a quadword held in a general register
                           --  is converted where it is; the unsigned half
                           --  above 2**63 still works in %rax.
                           --  So is a word a 32-bit load wrote, which
                           --  that load zero-extended (D4705).
                           Held_In : constant String :=
                             (if not Optimized
                                or else Allocation_Plan.Value
                                  (Positive (Source)).Kind /= Allocation.GP
                              then ""
                              elsif From_Size = Landin.Targets.Byte_8
                              then Value_Operand (Source)
                              elsif From_Size = Landin.Targets.Byte_4
                                and then not Landin.Types.Is_Signed (From)
                                and then Landin.IR.Op_Of
                                  (Of_Unit, Item, Source)
                                  in Landin.IR.Load_Indirect
                                   | Landin.IR.Load_Element
                                and then not Allocation.Packed_Part
                                  (Of_Unit, Item, Source)
                              then Allocation.Name
                                (Allocation_Plan.Value
                                   (Positive (Source)).Register,
                                 Landin.Targets.Byte_8)
                              else "");
                           Converts : constant String :=
                             (if Held_In /= "" then Held_In else "%rax");
                           --  D6161: at speed, a result held in a register
                           --  is converted there, cleared first, rather
                           --  than in %xmm0 and moved.
                           Result_Place : constant String :=
                             Value_Operand (Value);
                           Direct : constant Boolean :=
                             Options.Optimize = Landin.Optimization.Speed
                             and then Result_Place'Length > 4
                             and then Result_Place
                               (Result_Place'First .. Result_Place'First + 3)
                               = "%xmm";
                           Made_In : constant String :=
                             (if Direct then Result_Place else "%xmm0");
                        begin
                           if Held_In /= "" then
                              null;
                           elsif Landin.Types.Is_Signed (From) then
                              Emit
                                ((case From_Size is
                                    when Landin.Targets.Byte_1 => "movsbq ",
                                    when Landin.Targets.Byte_2 => "movswq ",
                                    when Landin.Targets.Byte_4 => "movslq ",
                                    when Landin.Targets.Byte_8 => "movq ")
                                 & Value_Operand (Source) & ", %rax");
                           else
                              Load_Unsigned (Source, From_Size);
                           end if;

                           if not Landin.Types.Is_Signed (From)
                             and then From_Size = Landin.Targets.Byte_8
                           then
                              --  SSE converts a signed qword.  For the upper
                              --  half of u64, convert the sticky half and
                              --  double it; this is the same nearest-even
                              --  answer as converting the unsigned value.
                              Emit ("testq " & Converts & ", " & Converts);
                              Emit ("js " & High_Unsigned);
                              Clear_Conversion_Destination (Made_In);
                              Emit (Convert & " " & Converts & ", "
                                    & Made_In);
                              if Options.Optimize =
                                Landin.Optimization.Speed
                              then
                                 --  D6061: the upper half is rare, so at
                                 --  speed it is laid out after the body
                                 --  and the common half falls through.
                                 --  Size keeps it here, where both its
                                 --  branches stay short.
                                 declare
                                    procedure Later (Line : String);
                                    procedure Later (Line : String) is
                                    begin
                                       Rare_Paths.Append
                                         (Unbounded.To_Unbounded_String
                                            (Line));
                                    end Later;
                                 begin
                                    Later (High_Unsigned & ":");
                                    if Debug /= null
                                      and then Value_Line_Of (Item, Value)
                                        /= ""
                                    then
                                       Later (Value_Line_Of (Item, Value));
                                    end if;
                                    if Held_In /= "" then
                                       Later ("movq " & Held_In & ", %rax");
                                    end if;
                                    Later ("movq %rax, %rdx");
                                    Later ("shrq $1, %rax");
                                    Later ("andq $1, %rdx");
                                    Later ("orq %rdx, %rax");
                                    Later ("xorps " & Made_In & ", "
                                           & Made_In);
                                    Later (Convert & " %rax, " & Made_In);
                                    Later (Add & " " & Made_In & ", "
                                           & Made_In);
                                    Later ("jmp " & Converted);
                                 end;
                              else
                                 pragma Assert (not Direct);
                                 Emit ("jmp " & Converted);
                                 Put (High_Unsigned & ":");
                                 if Held_In /= "" then
                                    Emit ("movq " & Held_In & ", %rax");
                                 end if;
                                 Emit ("movq %rax, %rdx");
                                 Emit ("shrq $1, %rax");
                                 Emit ("andq $1, %rdx");
                                 Emit ("orq %rdx, %rax");
                                 Clear_Conversion_Destination;
                                 Emit (Convert & " %rax, %xmm0");
                                 Emit (Add & " %xmm0, %xmm0");
                              end if;
                              Put (Converted & ":");
                           else
                              Clear_Conversion_Destination (Made_In);
                              Emit (Convert & " " & Converts & ", "
                                    & Made_In);
                           end if;
                           if not Direct then
                              Emit
                                (Float_Move
                                   (Into_Type = Landin.Types.F32,
                                    "%xmm0", Value_Operand (Value)));
                           end if;
                        end;
                     elsif Into_Kind = Landin.Types.Bool then
                        if From_Kind in Landin.Types.Float_Name then
                           declare
                              From : constant Landin.Types.Float_Name :=
                                Landin.Types.Float_Name (From_Kind);
                              False_Value : constant String :=
                                Value_Label (Value) & "_false";
                              Store : constant String :=
                                Value_Label (Value) & "_bool";
                              Magnitude_Mask : constant
                                Landin.Types.Magnitude :=
                                  (case From is
                                      when Landin.Types.F32 =>
                                        2_147_483_647,
                                      when Landin.Types.F64 =>
                                        9_223_372_036_854_775_807);
                              One : constant Landin.Types.Magnitude :=
                                (case From is
                                    when Landin.Types.F32 =>
                                      1_065_353_216,
                                    when Landin.Types.F64 =>
                                      4_607_182_418_800_017_408);
                           begin
                              Emit
                                ((if From = Landin.Types.F32
                                  then "movl " else "movq ")
                                 & Value_Operand (Source)
                                 & (if From = Landin.Types.F32
                                    then ", %eax" else ", %rax"));
                              Emit ("movq %rax, %rdx");
                              Emit
                                ("movabsq $"
                                 & Trimmed
                                     (Landin.Types.Magnitude'Image
                                        (Magnitude_Mask))
                                 & ", %rcx");
                              Emit ("andq %rcx, %rdx");
                              Emit ("testq %rdx, %rdx");
                              Emit ("jz " & False_Value);
                              Emit
                                ("movabsq $"
                                 & Trimmed
                                     (Landin.Types.Magnitude'Image (One))
                                 & ", %rcx");
                              Emit ("cmpq %rcx, %rax");
                              Trap_On ("jne");
                              Emit ("movq $1, %rax");
                              Emit ("jmp " & Store);
                              Put (False_Value & ":");
                              Emit ("movq $0, %rax");
                              Put (Store & ":");
                              Emit
                                ("movb %al, " & Value_Operand (Value));
                           end;
                        else
                           declare
                              From : constant Landin.Types.Integer_Name :=
                                Landin.Types.Integer_Name (From_Kind);
                              From_Size : constant Held_Size :=
                                Size_Of (From, Facts);
                           begin
                              Load_Unsigned (Source, From_Size);
                              Emit ("cmpq $1, %rax");
                              Trap_On ("ja");
                              Emit
                                ("movb %al, " & Value_Operand (Value));
                           end;
                        end if;
                     elsif From_Kind = Landin.Types.Bool then
                        declare
                           Into_Type : constant Landin.Types.Integer_Name :=
                             Landin.Types.Integer_Name (Into_Kind);
                           Into_Size : constant Held_Size :=
                             Size_Of (Into_Type, Facts);
                        begin
                           Load_Unsigned (Source, Landin.Targets.Byte_1);
                           Emit ("mov" & Suffix (Into_Size) & " "
                                 & Accumulator (Into_Size) & ", "
                                 & Value_Operand (Value));
                        end;
                     elsif From_Kind in Landin.Types.Float_Name then
                        declare
                           From : constant Landin.Types.Float_Name :=
                             Landin.Types.Float_Name (From_Kind);
                           Into_Type : constant Landin.Types.Integer_Name :=
                             Landin.Types.Integer_Name (Into_Kind);
                           Into_Size : constant Held_Size :=
                             Size_Of (Into_Type, Facts);
                           Into_Bits : constant Landin.Targets.Bit_Width :=
                             Landin.Types.Width (Into_Type, Facts);
                           Fraction_Bits : constant Natural :=
                             (case From is
                                 when Landin.Types.F32 => 23,
                                 when Landin.Types.F64 => 52);
                           Exponent_All : constant Natural :=
                             (case From is
                                 when Landin.Types.F32 => 255,
                                 when Landin.Types.F64 => 2_047);
                           Bias : constant Natural :=
                             (case From is
                                 when Landin.Types.F32 => 127,
                                 when Landin.Types.F64 => 1_023);
                           Sign_Shift : constant Natural :=
                             (case From is
                                 when Landin.Types.F32 => 31,
                                 when Landin.Types.F64 => 63);
                           Fraction_Mask : constant
                             Landin.Types.Magnitude :=
                               (case From is
                                   when Landin.Types.F32 => 8_388_607,
                                   when Landin.Types.F64 =>
                                     4_503_599_627_370_495);
                           Hidden : constant Landin.Types.Magnitude :=
                             2 ** Fraction_Bits;
                           Shift_Right : constant String :=
                             Value_Label (Value) & "_right";
                           Magnitude_Ready : constant String :=
                             Value_Label (Value) & "_magnitude";
                           Negative : constant String :=
                             Value_Label (Value) & "_negative";
                           Zero : constant String :=
                             Value_Label (Value) & "_zero";
                           Store : constant String :=
                             Value_Label (Value) & "_store";
                        begin
                           --  Decode the IEEE carrier rather than relying on
                           --  cvttss2si/cvttsd2si: those instructions cannot
                           --  distinguish every valid u64 result from their
                           --  indefinite overflow result.  This is exactly
                           --  the target-neutral truncation and range check.
                           --  Every failed edge below branches to one trap.
                           Queue_Trap
                             (Value,
                              Landin.Panics.For_Value (Of_Unit, Item, Value));
                           Load_Value (Source);
                           if Options.Optimize = Landin.Optimization.Size
                           then
                              Float_Decode_Used (From) := True;
                              --  The helper is a leaf: its return address.
                              Deepest_Area := Landin.Targets.Byte_Count'Max
                                (Deepest_Area, 8);
                              Emit ("call " & Float_Decode_Label (From));
                              Emit ("jc " & Trap);
                           else
                              Emit ("movq %rax, %r8");
                              Emit
                                ("shrq $"
                                 & Trimmed (Natural'Image (Sign_Shift))
                                 & ", %r8");
                              Emit ("movq %rax, %rcx");
                              Emit
                                ("shrq $"
                                 & Trimmed (Natural'Image (Fraction_Bits))
                                 & ", %rcx");
                              Emit
                                ("andq $"
                                 & Trimmed (Natural'Image (Exponent_All))
                                 & ", %rcx");
                              Emit ("movq %rax, %rdx");
                              Emit
                                ("movabsq $"
                                 & Trimmed
                                     (Landin.Types.Magnitude'Image
                                        (Fraction_Mask))
                                 & ", %r9");
                              Emit ("andq %r9, %rdx");

                              Emit
                                ("cmpq $"
                                 & Trimmed (Natural'Image (Exponent_All))
                                 & ", %rcx");
                              Emit ("je " & Trap);
                              Emit ("testq %rcx, %rcx");
                              Emit ("jz " & Zero);
                              Emit
                                ("cmpq $" & Trimmed (Natural'Image (Bias))
                                 & ", %rcx");
                              Emit ("jb " & Zero);
                              Emit
                                ("subq $" & Trimmed (Natural'Image (Bias))
                                 & ", %rcx");
                              Emit ("cmpq $63, %rcx");
                              Emit ("ja " & Trap);
                              Emit
                                ("movabsq $"
                                 & Trimmed
                                     (Landin.Types.Magnitude'Image (Hidden))
                                 & ", %r9");
                              Emit ("addq %r9, %rdx");
                              Emit
                                ("cmpq $"
                                 & Trimmed (Natural'Image (Fraction_Bits))
                                 & ", %rcx");
                              Emit ("jb " & Shift_Right);
                              Emit
                                ("subq $"
                                 & Trimmed (Natural'Image (Fraction_Bits))
                                 & ", %rcx");
                              Emit ("shlq %cl, %rdx");
                              Emit ("jmp " & Magnitude_Ready);
                              Put (Shift_Right & ":");
                              Emit
                                ("movq $"
                                 & Trimmed (Natural'Image (Fraction_Bits))
                                 & ", %r9");
                              Emit ("subq %rcx, %r9");
                              Emit ("movq %r9, %rcx");
                              Emit ("shrq %cl, %rdx");

                              Put (Magnitude_Ready & ":");
                           end if;
                           Emit ("testq %rdx, %rdx");
                           Emit ("jz " & Zero);
                           Emit ("testq %r8, %r8");
                           Emit ("jnz " & Negative);
                           if Landin.Types.Is_Signed (Into_Type)
                             or else Into_Bits < 64
                           then
                              declare
                                 Maximum : constant Landin.Types.Magnitude :=
                                   (if Landin.Types.Is_Signed (Into_Type)
                                    then 2 ** (Natural (Into_Bits) - 1) - 1
                                    else 2 ** Natural (Into_Bits) - 1);
                              begin
                                 Emit
                                   ("movabsq $"
                                    & Trimmed
                                        (Landin.Types.Magnitude'Image
                                           (Maximum))
                                    & ", %r9");
                                 Emit ("cmpq %r9, %rdx");
                                 Emit ("ja " & Trap);
                              end;
                           end if;
                           Emit ("jmp " & Store);

                           Put (Negative & ":");
                           if Landin.Types.Is_Signed (Into_Type) then
                              declare
                                 Maximum : constant Landin.Types.Magnitude :=
                                   2 ** (Natural (Into_Bits) - 1);
                              begin
                                 Emit
                                   ("movabsq $"
                                    & Trimmed
                                        (Landin.Types.Magnitude'Image
                                           (Maximum))
                                    & ", %r9");
                                 Emit ("cmpq %r9, %rdx");
                                 Emit ("ja " & Trap);
                                 Emit ("negq %rdx");
                                 Emit ("jmp " & Store);
                              end;
                           else
                              Emit ("jmp " & Trap);
                           end if;

                           Put (Zero & ":");
                           Emit ("xorq %rdx, %rdx");
                           Put (Store & ":");
                           Emit ("movq %rdx, %rax");
                           Emit ("mov" & Suffix (Into_Size) & " "
                                 & Accumulator (Into_Size) & ", "
                                 & Value_Operand (Value));
                        end;
                     else
                        declare
                           From : constant Landin.Types.Integer_Name :=
                             Landin.Types.Integer_Name (From_Kind);
                           Into_Type : constant Landin.Types.Integer_Name :=
                             Landin.Types.Integer_Name (Into_Kind);
                           From_Size : constant Held_Size :=
                             Size_Of (From, Facts);
                           Into_Size : constant Held_Size :=
                             Size_Of (Into_Type, Facts);
                           Into_Bits : constant Landin.Targets.Bit_Width :=
                             Landin.Types.Width (Into_Type, Facts);
                           From_Bits : constant Natural :=
                             Natural (Landin.Types.Width (From, Facts));
                           --  The source type's own bounds.  Size and speed
                           --  leave out an edge no value of it can take.
                           From_Low : constant Landin.Types.Folded :=
                             (if Landin.Types.Is_Signed (From)
                              then -(2 ** (From_Bits - 1)) else 0);
                           From_High : constant Landin.Types.Folded :=
                             (if Landin.Types.Is_Signed (From)
                              then 2 ** (From_Bits - 1) - 1
                              else (2 ** (From_Bits - 1) - 1) * 2 + 1);
                           --  Size and speed widen straight into a result
                           --  held in a register, and check it there.
                           Direct : constant Boolean :=
                             Optimized and then Into_Size >= From_Size
                             and then Allocation_Plan.Value
                               (Positive (Value)).Kind = Allocation.GP;
                           Work : constant String :=
                             (if Direct
                              then Allocation.Name
                                (Allocation_Plan.Value
                                   (Positive (Value)).Register,
                                 Landin.Targets.Byte_8)
                              else "%rax");

                           --  An unchecked narrowing from a register into a
                           --  register.
                           Narrow : constant Boolean :=
                             Optimized and then Unchecked
                             and then Into_Size < From_Size
                             and then Allocation_Plan.Value
                               (Positive (Value)).Kind = Allocation.GP
                             and then Allocation_Plan.Value
                               (Positive (Source)).Kind = Allocation.GP;

                           --  Whether a source value may lie below Low, or
                           --  above High: always so at none.
                           function Below
                             (Low : Landin.Types.Folded) return Boolean
                           is (not Optimized or else From_Low < Low);
                           function Above
                             (High : Landin.Types.Folded) return Boolean
                           is (not Optimized or else From_High > High);

                           --  Work compared with Bound at 64 bits, as
                           --  Compare_Accumulator does for %rax.
                           procedure Compare_Work
                             (Bound : Landin.Types.Folded);

                           procedure Compare_Work
                             (Bound : Landin.Types.Folded) is
                           begin
                              if Direct and then Bound in -(2 ** 31)
                                                          .. 2 ** 31 - 1
                              then
                                 Emit ("cmpq $" & Trimmed
                                   (Landin.Types.Folded'Image (Bound))
                                   & ", " & Work);
                              elsif Direct then
                                 Emit ("movabsq $" & Trimmed
                                   (Landin.Types.Folded'Image (Bound))
                                   & ", %rcx");
                                 Emit ("cmpq %rcx, " & Work);
                              else
                                 Compare_Accumulator (Bound);
                              end if;
                           end Compare_Work;
                        begin
                           if Narrow then
                              --  D2369: an unchecked narrowing keeps the
                              --  low-order bits its source register holds,
                              --  as the store through the accumulator did.
                              declare
                                 From_Register : constant
                                   Allocation.Register_Id :=
                                     Allocation_Plan.Value
                                       (Positive (Source)).Register;
                                 Into_Register : constant
                                   Allocation.Register_Id :=
                                     Allocation_Plan.Value
                                       (Positive (Value)).Register;
                              begin
                                 if not Allocation."="
                                   (From_Register, Into_Register)
                                 then
                                    Emit ("movl "
                                      & Allocation.Name
                                          (From_Register,
                                           Landin.Targets.Byte_4)
                                      & ", "
                                      & Allocation.Name
                                          (Into_Register,
                                           Landin.Targets.Byte_4));
                                 end if;
                              end;
                           elsif Landin.Types.Is_Signed (From) then
                              Emit
                                ((case From_Size is
                                    when Landin.Targets.Byte_1 => "movsbq ",
                                    when Landin.Targets.Byte_2 => "movswq ",
                                    when Landin.Targets.Byte_4 => "movslq ",
                                    when Landin.Targets.Byte_8 => "movq ")
                                 & Value_Operand (Source) & ", " & Work);
                           elsif Direct
                             and then
                               (From_Size in Landin.Targets.Byte_1
                                  | Landin.Targets.Byte_2
                                or else
                                  (From_Size = Landin.Targets.Byte_4
                                   and then not Allocation.Packed_Part
                                     (Of_Unit, Item, Source)))
                             and then (Landin.IR.Op_Of (Of_Unit, Item, Source)
                                         in Landin.IR.Load_Indirect
                                          | Landin.IR.Load_Element
                                       or else
                                         (Landin.IR.Op_Of
                                            (Of_Unit, Item, Source)
                                            = Landin.IR.Load
                                          and then Allocation_Plan.Slot
                                            (Positive (Landin.IR.Slot_Of
                                               (Of_Unit, Item, Source)))
                                            .Zero_Extended))
                             and then Allocation_Plan.Value
                               (Positive (Source)).Kind = Allocation.GP
                             and then Allocation."="
                               (Allocation_Plan.Value
                                  (Positive (Source)).Register,
                                Allocation_Plan.Value
                                  (Positive (Value)).Register)
                           then
                              --  D2249: a byte or halfword loaded into a
                              --  register was zero-extended to its
                              --  doubleword there, which a 32-bit write
                              --  extends to 64 bits, so widening it in
                              --  the same register moves nothing; so is
                              --  one read from a slot every store of
                              --  which extends it (D2654).  D4705: a word
                              --  loaded with `movl` is extended the same
                              --  way.
                              null;
                           elsif Direct then
                              Emit ((case From_Size is
                                        when Landin.Targets.Byte_1 =>
                                          "movzbl ",
                                        when Landin.Targets.Byte_2 =>
                                          "movzwl ",
                                        when Landin.Targets.Byte_4 =>
                                          "movl ",
                                        when Landin.Targets.Byte_8 =>
                                          "movq ")
                                    & Value_Operand (Source) & ", "
                                    & (if From_Size = Landin.Targets.Byte_8
                                       then Work
                                       else Allocation.Name
                                         (Allocation_Plan.Value
                                            (Positive (Value)).Register,
                                          Landin.Targets.Byte_4)));
                           else
                              Load_Unsigned (Source, From_Size);
                           end if;

                           --  D187 removes the destination-range edge of
                           --  an integer-to-integer conversion only.  The
                           --  narrowing store below already keeps the
                           --  low-order bits of the source, which is the
                           --  one result every target gives.
                           if Unchecked then
                              null;
                           elsif Landin.Types.Is_Signed (Into_Type) then
                              declare
                                 Maximum : constant Landin.Types.Magnitude :=
                                   2 ** (Natural (Into_Bits) - 1) - 1;
                              begin
                                 if Landin.Types.Is_Signed (From)
                                   and then Below
                                     (-Landin.Types.Folded (Maximum + 1))
                                 then
                                    Compare_Work
                                      (-Landin.Types.Folded (Maximum + 1));
                                    Trap_On ("jl");
                                 end if;
                                 if Above (Landin.Types.Folded (Maximum))
                                 then
                                    Compare_Work
                                      (Landin.Types.Folded (Maximum));
                                    Trap_On
                                      (if Landin.Types.Is_Signed (From)
                                       then "jg" else "ja");
                                 end if;
                              end;
                           elsif Landin.Types.Is_Signed (From) then
                              Emit ("testq " & Work & ", " & Work);
                              Trap_On ("js");
                           end if;

                           if not Unchecked
                             and then not Landin.Types.Is_Signed (Into_Type)
                             and then Into_Bits < 64
                           then
                              declare
                                 Maximum : constant Landin.Types.Magnitude :=
                                   2 ** Natural (Into_Bits) - 1;
                              begin
                                 if Above (Landin.Types.Folded (Maximum))
                                 then
                                    Compare_Work
                                      (Landin.Types.Folded (Maximum));
                                    Trap_On ("ja");
                                 end if;
                              end;
                           end if;
                           if not Direct and then not Narrow then
                              Emit ("mov" & Suffix (Into_Size) & " "
                                    & Accumulator (Into_Size) & ", "
                                    & Value_Operand (Value));
                           end if;
                        end;
                     end if;
                  end;

               when Landin.IR.Range_Check =>
                  --  Source and result are one type, so this
                  --  neither widens nor narrows: it widens to the
                  --  accumulator in that type's own signedness, compares
                  --  against the two folded bounds, and passes the value
                  --  through.  [1120]'s region does not reach it: a value
                  --  outside the bounds is not one the destination holds,
                  --  so removing the edge would not leave one meaning.
                  declare
                     Source : constant Landin.IR.Value_Id := Operand (1);
                     Kind : constant Landin.Types.Integer_Name :=
                       Landin.Types.Integer_Name
                         (Landin.IR.Result_Of (Of_Unit, Item, Value));
                     Width : constant Held_Size := Size_Of (Kind, Facts);
                     Lower : constant Landin.Types.Folded :=
                       Landin.IR.Range_Lower (Of_Unit, Item, Value);
                     Upper : constant Landin.Types.Folded :=
                       Landin.IR.Range_Upper (Of_Unit, Item, Value);
                     Signed : constant Boolean :=
                       Landin.Types.Is_Signed (Kind);
                  begin
                     if Signed then
                        Emit
                          ((case Width is
                              when Landin.Targets.Byte_1 => "movsbq ",
                              when Landin.Targets.Byte_2 => "movswq ",
                              when Landin.Targets.Byte_4 => "movslq ",
                              when Landin.Targets.Byte_8 => "movq ")
                           & Value_Operand (Source) & ", %rax");
                     else
                        Load_Unsigned (Source, Width);
                     end if;

                     --  An edge at the type's own extreme passes every
                     --  value, so it is not tested: `ptr(n)`'s upper edge
                     --  is the largest `usize`.
                     if Lower > Landin.Types.Lowest (Kind, Facts) then
                        Compare_Accumulator (Lower);
                        Trap_On (if Signed then "jl" else "jb");
                     end if;

                     if Upper < Landin.Types.Highest (Kind, Facts) then
                        Compare_Accumulator (Upper);
                        Trap_On (if Signed then "jg" else "ja");
                     end if;

                     Emit ("mov" & Suffix (Width) & " "
                           & Accumulator (Width) & ", "
                           & Value_Operand (Value));
                  end;

               when Landin.IR.Slice_Address =>
                  declare
                     Element : constant Landin.IR.Field_Shape :=
                       Landin.IR.Slice_Element_Shape
                         (Of_Unit, Item, Value);
                     Stride : Landin.Targets.Byte_Count;
                     Alignment : Landin.Targets.Byte_Alignment;
                  begin
                     Landin.Backend.Field_Extent
                       (Of_Unit, Element, Facts, Stride, Alignment);
                     pragma Unreferenced (Alignment);
                     --  D187 removes both range edges together.  The
                     --  text boundary traps of D182--D184 are emitted
                     --  through this same operation and are marked
                     --  required where they are lowered, so they arrive
                     --  here checked whatever region they sit in.
                     --  D2250: at size and speed an edge held in a
                     --  register is compared and scaled where it is, not
                     --  copied into the accumulator and %rcx first.
                     declare
                        function In_Register (Edge : Positive) return Boolean
                          is (Optimized
                              and then Allocation_Plan.Value
                                (Positive (Operand (Edge))).Kind
                                = Allocation.GP);
                        Upper : constant String :=
                          (if In_Register (4) then Value_Operand (Operand (4))
                           else "%rax");
                        Lower : constant String :=
                          (if In_Register (3) then Value_Operand (Operand (3))
                           else "%rcx");
                     begin
                        if not Unchecked then
                           if Upper = "%rax" then
                              Emit ("movq " & Value_Operand (Operand (4))
                                    & ", %rax");
                           end if;
                           Emit
                             ("cmpq " & Value_Operand (Operand (2)) & ", "
                              & Upper);
                           Trap_On
                             (if Landin.IR.Slice_Is_Inclusive
                                   (Of_Unit, Item, Value)
                              then "jae" else "ja");
                        end if;
                        if Lower = "%rcx" then
                           Emit ("movq " & Value_Operand (Operand (3))
                                 & ", %rcx");
                        end if;
                        --  Lower and upper read from one place hold one value,
                        --  so the lower edge cannot fail: `a[i..i]`, or two
                        --  values the allocator gave one register.  The upper
                        --  edge above is still checked.
                        if not Unchecked
                          and then Value_Operand (Operand (3))
                            /= Value_Operand (Operand (4))
                        then
                           Emit
                             ("cmpq " & Value_Operand (Operand (4)) & ", "
                              & Lower);
                           Trap_On ("ja");
                        end if;
                        --  Size and speed scale the lower bound in the memory
                        --  operand when the stride is a scale, from the base
                        --  where it lives when that is a register.
                        if Optimized and then Stride in 0 .. 8
                          and then Stride not in 3 | 5 | 6 | 7
                        then
                           declare
                              Base : constant String :=
                                (if Allocation_Plan.Value
                                      (Positive (Operand (1))).Kind
                                    = Allocation.GP
                                 then Value_Operand (Operand (1)) else "%rax");
                           begin
                              if Base = "%rax" then
                                 Emit ("movq " & Value_Operand (Operand (1))
                                       & ", %rax");
                              end if;
                              Deliver_Address
                                ("(" & Base & "," & Lower
                                 & (if Stride > 1
                                    then "," & Trimmed
                                      (Landin.Targets.Byte_Count'Image
                                         (Stride))
                                    else "")
                                 & ")");
                           end;
                           return;
                        end if;
                        --  A whole array of 16 or 32 bytes, a vector's: the
                        --  index shifted in %rcx and scaled by 8 in the
                        --  operand, so no sum is formed.
                        if Optimized and then Stride in 16 | 32 then
                           declare
                              Base : constant String :=
                                (if Allocation_Plan.Value
                                      (Positive (Operand (1))).Kind
                                    = Allocation.GP
                                 then Value_Operand (Operand (1)) else "%rax");
                           begin
                              if Lower /= "%rcx" then
                                 Emit ("movq " & Lower & ", %rcx");
                              end if;
                              Emit ((if Stride = 16 then "addq %rcx, %rcx"
                                     else "shlq $2, %rcx"));
                              if Base = "%rax" then
                                 Emit ("movq " & Value_Operand (Operand (1))
                                       & ", %rax");
                              end if;
                              Deliver_Address ("(" & Base & ",%rcx,8)");
                           end;
                           return;
                        end if;
                        if Lower /= "%rcx" then
                           Emit ("movq " & Lower & ", %rcx");
                        end if;
                        if Stride > 1 then
                           if Machine.Power_Of_Two
                               (Trimmed (Landin.Targets.Byte_Count'Image
                                  (Stride))) /= 0
                           then
                              --  A whole array's stride, 16 or 32 bytes
                              --  for a vector, is a shift.
                              Emit
                                ("shlq $"
                                 & Trimmed (Natural'Image
                                   (Machine.Power_Of_Two
                                      (Trimmed (Landin.Targets.Byte_Count'Image
                                         (Stride)))))
                                 & ", %rcx");
                           elsif Machine.Fits_Arithmetic_Immediate (Stride)
                           then
                              Emit
                                ("imulq $"
                                 & Trimmed
                                     (Landin.Targets.Byte_Count'Image (Stride))
                                 & ", %rcx, %rcx");
                           else
                              Emit
                                ("movabsq $"
                                 & Trimmed
                                     (Landin.Targets.Byte_Count'Image (Stride))
                                 & ", %rdx");
                              Emit ("imulq %rdx, %rcx");
                           end if;
                        end if;
                        Emit ("movq " & Value_Operand (Operand (1))
                              & ", %rax");
                        Emit ("addq %rcx, %rax");
                        Carry
                          (Landin.Targets.Byte_8, "%rax",
                           Value_Operand (Value));
                     end;
                  end;

               when Landin.IR.Empty_Slice_Base =>
                  declare
                     Element : constant Landin.IR.Field_Shape :=
                       Landin.IR.Slice_Element_Shape
                         (Of_Unit, Item, Value);
                     Size : Landin.Targets.Byte_Count;
                     Alignment : Landin.Targets.Byte_Alignment;
                  begin
                     Landin.Backend.Field_Extent
                       (Of_Unit, Element, Facts, Size, Alignment);
                     pragma Unreferenced (Size);
                     Emit
                       ("movq $"
                        & Trimmed
                            (Landin.Targets.Byte_Alignment'Image (Alignment))
                        & ", " & Value_Operand (Value));
                  end;

               when Landin.IR.Memory_Access =>
                  declare
                     use all type Landin.Memory.Operation;
                     use all type Landin.Memory.Ordering;
                     M : constant Landin.Memory.Operation :=
                       Landin.IR.Memory_Operation (Of_Unit, Item, Value);
                     Size : constant Held_Size := Landin.Types.Storage_Size
                       (Landin.IR.Memory_Scalar (Of_Unit, Item, Value), Facts);
                     S : constant String := Suffix (Size);
                     A : constant String := Accumulator (Size);
                     Order : constant Landin.Memory.Ordering :=
                       Landin.IR.Memory_Order (Of_Unit, Item, Value);
                  begin
                     if M = Stack_Prepare then
                        --  D450: the operands are the stack's base and
                        --  length, the entry and its argument.  The top is
                        --  aligned down to sixteen and the first frame laid
                        --  below it as the switch routine's pops read it:
                        --  the stack's limit (D472), on Windows the TEB's
                        --  base, limit and deallocation base for the stack
                        --  (D2479), r15, r14, r13 (the argument), r12 (the
                        --  entry), rbx, rbp (zero), then the start routine
                        --  as the return address, so the entry is called
                        --  with the stack aligned at the top, on Windows
                        --  sixteen bytes below it, past two zero words.
                        --  The limit is the base and the margin.  A slice
                        --  that cannot hold the first frame and the margin
                        --  traps stack_exhausted (D451); the difference is
                        --  signed, since aligning a short slice's top may
                        --  take it below the base.
                        Emit ("movq " & Value_Operand (Operand (1))
                              & ", %rax");
                        Emit ("movq " & Value_Operand (Operand (2))
                              & ", %rcx");
                        Emit ("addq %rax, %rcx");
                        Emit ("andq $-16, %rcx");
                        Emit ("subq %rax, %rcx");
                        Emit ("cmpq $" & Trimmed
                          (Landin.Targets.Byte_Count'Image
                             (Landin.Targets.Byte_Count (Stack_First_Frame)
                              + Limit_Margin))
                          & ", %rcx");
                        Trap_On ("jl");
                        Emit ("leaq " & Trimmed
                          (Landin.Targets.Byte_Count'Image (Limit_Margin))
                          & "(%rax), %r11");
                        Emit ("addq %rcx, %rax");
                        Emit ("subq $" & Trimmed (Natural'Image
                          (Stack_First_Frame)) & ", %rax");
                        if COFF then
                           --  D2479: the TEB's base is the aligned top,
                           --  and its limit and deallocation base the
                           --  slice's base, the limit less its margin.
                           Emit ("leaq " & Trimmed (Natural'Image
                             (Stack_First_Frame)) & "(%rax), %rcx");
                           Emit ("movq %rcx, 8(%rax)");
                           Emit ("leaq -" & Trimmed
                             (Landin.Targets.Byte_Count'Image
                                (Limit_Margin)) & "(%r11), %rcx");
                           Emit ("movq %rcx, 16(%rax)");
                           Emit ("movq %rcx, 24(%rax)");
                        end if;
                        Emit ("movq %r11, (%rax)");
                        Emit ("movq " & Value_Operand (Operand (4))
                              & ", %rdx");
                        Emit ("movq %rdx, " & Frame_Slot (2) & "(%rax)");
                        Emit ("movq " & Value_Operand (Operand (3))
                              & ", %rdx");
                        Emit ("movq %rdx, " & Frame_Slot (3) & "(%rax)");
                        Emit ("xorl %edx, %edx");
                        for Index in 0 .. 5 loop
                           if Index not in 2 | 3 then
                              Emit ("movq %rdx, " & Frame_Slot (Index)
                                    & "(%rax)");
                           end if;
                        end loop;
                        if COFF then
                           Emit ("movq %rdx, " & Frame_Slot (7) & "(%rax)");
                           Emit ("movq %rdx, " & Frame_Slot (8) & "(%rax)");
                        end if;
                        Emit ("leaq " & Stack_Entered & "(%rip), %rdx");
                        Emit ("movq %rdx, " & Frame_Slot (6) & "(%rax)");
                        Stack_Used := True;
                        Store_Value (Value, "%rax");
                     elsif M = Stack_Switch then
                        --  D450/D472: the switch is one call of the
                        --  program's switch routine, which the allocator
                        --  treats as a call (Allocation.Is_Switch); the
                        --  routine making it checked its frame (D471).
                        Emit ("movq " & Value_Operand (Operand (1))
                              & ", %rdi");
                        Emit ("movq " & Value_Operand (Operand (2))
                              & ", %rsi");
                        Emit ("call " & Stack_Switcher);
                        Stack_Used := True;
                     elsif Landin.Memory.Operands (M) = 0 then
                        --  D499, under x86-TSO: an acquire, release or
                        --  acq_rel fence is the compiler boundary alone,
                        --  and a seq_cst fence, a device barrier and a
                        --  completion barrier are MFENCE.
                        if M in Device_Barrier | Completion_Barrier
                          or else (M = Thread_Fence and then Order = Seq_Cst)
                        then
                           Emit ("mfence");
                        end if;
                     else
                        Emit ("movq " & Value_Operand (Operand (1))
                              & ", %rcx");
                        if Size /= Landin.Targets.Byte_1 then
                           Emit ("testq $" & Trimmed (Positive'Image
                             (Landin.Targets.Bytes (Size) - 1)) & ", %rcx");
                           Trap_On ("jnz");
                        end if;
                        --  D499, the x86-TSO mapping: every load is a plain
                        --  MOV, a relaxed or release store too, a seq_cst
                        --  store XCHG, and a read-modify-write its locked
                        --  instruction, which orders as a full fence.  No
                        --  access takes MFENCE.
                        if M in Atomic_Load | Volatile_Load then
                           Emit ("mov" & S & " (%rcx), " & A);
                        else
                           Emit ("mov" & S & " "
                             & Value_Operand (Operand (2)) & ", " & A);
                           case M is
                              when Atomic_Store =>
                                 if Order = Seq_Cst then
                                    Emit ("xchg" & S & " " & A & ", (%rcx)");
                                 else
                                    Emit ("mov" & S & " " & A & ", (%rcx)");
                                 end if;
                              when Atomic_Exchange =>
                                 Emit ("xchg" & S & " " & A & ", (%rcx)");
                              when Volatile_Store =>
                                 Emit ("mov" & S & " " & A & ", (%rcx)");
                              when Atomic_Add =>
                                 Emit ("lock xadd" & S & " " & A
                                       & ", (%rcx)");
                              when Atomic_Compare_Exchange =>
                                 Emit ("mov" & S & " "
                                   & Value_Operand (Operand (3)) & ", "
                                   & (case Size is
                                        when Landin.Targets.Byte_1 => "%dl",
                                        when Landin.Targets.Byte_2 => "%dx",
                                        when Landin.Targets.Byte_4 => "%edx",
                                        when others => "%rdx"));
                                 Emit ("lock cmpxchg" & S & " "
                                   & (case Size is
                                        when Landin.Targets.Byte_1 => "%dl",
                                        when Landin.Targets.Byte_2 => "%dx",
                                        when Landin.Targets.Byte_4 => "%edx",
                                        when others => "%rdx") & ", (%rcx)");
                              when others =>
                                 raise Landin.Compiler_Defect;
                           end case;
                        end if;
                        if Landin.Memory.Returns_Value (M) then
                           Store_Value (Value, A);
                        end if;
                     end if;
                  end;

               when Landin.IR.Load_Indirect =>
                  if Landin.IR.Is_Vector (Of_Unit, Item, Value) then
                     Emit_Vector (Value, Indirect_Operand);
                  else
                     declare
                        Held : constant Held_Size := Size_Of_Value (Value);
                     begin
                        Deliver_Load (Held, Indirect_Operand);
                     end;
                  end if;

               when Landin.IR.Store_Indirect =>
                  if Landin.IR.Is_Vector (Of_Unit, Item, Value) then
                     Emit_Vector (Value, Indirect_Operand);
                  else
                     declare
                        Held : constant Held_Size :=
                          Size_Of_Value (Operand (2));
                     begin
                        Store_Through
                          (Held, Source_Operand (Operand (2)),
                           Indirect_Operand);
                     end;
                  end if;

               when Landin.IR.Load =>
                  declare
                     Slot : constant Landin.IR.Slot_Id :=
                       Landin.IR.Slot_Of (Of_Unit, Item, Value);
                  begin
                     Deliver_Load (Size_Of_Slot (Slot), Slot_Cell (Slot));
                  end;

               when Landin.IR.Store =>
                  declare
                     Slot : constant Landin.IR.Slot_Id :=
                       Landin.IR.Slot_Of (Of_Unit, Item, Value);
                     Pair : constant Address_Fold :=
                       (if Optimized
                        then Carried (Of_Unit, Item, Current_Block,
                                      Current_Position, Uses, References)
                        else (others => <>));
                  begin
                     --  An address another use keeps formed still reaches
                     --  its access through the temporary carrying it, so
                     --  the access reads through it where it lives.
                     if Pair.Access_Value /= Landin.IR.No_Value then
                        Skipped_Load := Pair.Load;
                        Folded_User := Pair.Access_Value;
                        if Allocation_Plan.Value (Positive (Operand (1))).Kind
                          = Allocation.GP
                        then
                           Folded_Address := Unbounded.To_Unbounded_String
                             ("(" & Value_Operand (Operand (1)) & ")");
                        else
                           Emit ("movq " & Source_Operand (Operand (1))
                                 & ", %rcx");
                           Folded_Address :=
                             Unbounded.To_Unbounded_String ("(%rcx)");
                        end if;
                        return;
                     end if;
                     Carry (Size_Of_Slot (Slot),
                            Source_Operand (Operand (1)), Slot_Cell (Slot));
                  end;

               when Landin.IR.Rotate_Left =>
                  --  Simplification formed it from two shifts by constants
                  --  that sum to the width, so the amount is in range.
                  Integer_Unary
                    ("rol" & Suffix (Size_Of_Value (Value)) & " $"
                     & Trimmed (Landin.Types.Magnitude'Image
                         (Landin.IR.Number_Of (Of_Unit, Item, Operand (2))))
                     & ", ",
                     Check => "");
               when Landin.IR.Multiply_High =>
                  declare
                     Left : constant String := Value_Operand (Operand (1));
                     Right : constant String := Value_Operand (Operand (2));
                     Pair : constant Boolean := Optimized
                       and then Left (1) = '%' and then Right (1) = '%';
                     High : constant String := Value_Operand (Value);
                  begin
                     --  Both products leave the low word in %rax. With
                     --  BMI2 the high word can go directly to its home
                     --  without destroying either remembered operand.
                     if Pair and then Has_BMI2 and then Left /= Right
                       and then Allocation_Plan.Value (Positive (Value)).Kind
                         = Allocation.GP
                       and then High /= Left
                       and then High /= Right
                     then
                        Emit ("movq " & Left & ", %rdx");
                        Emit ("mulxq " & Right & ", %rax, " & High);
                        Low_Left := +Left;
                        Low_Right := +Right;
                        Low_In_Rax := True;
                     else
                        Emit ("movq " & Left & ", %rax");
                        Emit ("mulq " & Right);
                        if Pair then
                           Low_Left := +Left;
                           Low_Right := +Right;
                        end if;
                        Low_In_Rax := Pair;
                        Store_Value (Value, "%rdx");
                     end if;
                  end;
               when Landin.IR.Shift_Left | Landin.IR.Shift_Right =>
                  --  Two rules the hardware does not give.  [0320] fills with
                  --  zeros beyond the width for any amount, and x86-64 masks
                  --  the count to five or six bits instead, so the width test
                  --  is emitted here.  And [1950] leaves an amount the
                  --  compiler could not read to the trap; `L0306` has already
                  --  refused the negative ones it knew.  D6 gives the amount
                  --  the left operand's type, so both tests are at that width
                  --  rather than at the count's.
                  declare
                     Kind : constant Landin.Types.Integer_Name :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                     Held : constant Held_Size := Size_Of_Value (Value);
                     Signed : constant Boolean :=
                       Landin.Types.Is_Signed (Kind);
                     Bits : constant Landin.Targets.Bit_Width :=
                       Landin.Types.Width (Kind, Facts);
                     In_Range : constant String :=
                       Value_Label (Value) & "_inrange";
                     Done : constant String :=
                       Value_Label (Value) & "_done";
                     Instruction : constant String :=
                       (if Op = Landin.IR.Shift_Left then "shl"
                        elsif Signed then "sar"
                        else "shr");
                     Within_Width : constant Boolean :=
                       Optimized
                       and then Landin.IR.Is_Within_Width
                         (Of_Unit, Item, Value);
                  begin
                     if Optimized and then Landin.IR.Op_Of
                       (Of_Unit, Item, Operand (2)) = Landin.IR.Number
                       and then not Landin.IR.Is_Negated
                         (Of_Unit, Item, Operand (2))
                     then
                        declare
                           Amount : constant Landin.Types.Magnitude :=
                             Landin.IR.Number_Of (Of_Unit, Item, Operand (2));
                        begin
                           if Amount >= Landin.Types.Magnitude (Bits) then
                              Emit ("mov" & Suffix (Held) & " $0, "
                                    & Value_Operand (Value));
                           else
                              Integer_Unary
                                ((if Amount > 0
                                  then Instruction & Suffix (Held) & " $"
                                    & Trimmed
                                        (Landin.Types.Magnitude'Image
                                           (Amount))
                                    & ", "
                                  else ""),
                                 Check => "");
                           end if;
                           return;
                        end;
                     end if;
                     --  D4744: an amount the simplifier proved at least
                     --  zero and below the width needs neither test, and
                     --  the shift is made where its result lives; %cl is
                     --  no allocated register.
                     if Within_Width
                       and then not (Has_BMI2
                                     and then Held in Landin.Targets.Byte_4
                                                    | Landin.Targets.Byte_8)
                     then
                        Emit ("movb "
                              & Value_Operand
                                  (Operand (2), Landin.Targets.Byte_1)
                              & ", %cl");
                        Integer_Unary
                          (Instruction & Suffix (Held) & " %cl, ",
                           Check => "");
                        return;
                     end if;
                     Emit ("mov" & Suffix (Held) & " "
                           & Value_Operand (Operand (2)) & ", "
                           & Accumulator (Held));

                     if not Within_Width then
                        if Signed then
                           Emit ("cmp" & Suffix (Held) & " $0, "
                                 & Accumulator (Held));
                           Trap_On ("jl");
                        end if;

                        --  Every remaining amount is at or above zero, so
                        --  the width test is an unsigned one on both
                        --  signednesses.
                        Emit ("cmp" & Suffix (Held) & " $"
                              & Trimmed
                                  (Landin.Targets.Bit_Width'Image (Bits))
                              & ", " & Accumulator (Held));
                        Emit ("jb " & In_Range);
                        Emit ("mov" & Suffix (Held) & " $0, "
                              & Value_Operand (Value));
                        Emit ("jmp " & Done);
                        Put (In_Range & ":");
                     end if;

                     --  BMI2 takes the count from any register, here the
                     --  accumulator that already holds it, and the shifted
                     --  operand from where it is; it has no 8- or 16-bit
                     --  form, so a narrow shift keeps the legacy one.
                     if Has_BMI2 and then Held in Landin.Targets.Byte_4
                                                | Landin.Targets.Byte_8
                     then
                        Emit (Instruction & "x " & Accumulator (Held) & ", "
                              & Value_Operand (Operand (1), Held) & ", "
                              & Accumulator (Held));
                        Emit ("mov" & Suffix (Held) & " "
                              & Accumulator (Held) & ", "
                              & Value_Operand (Value));
                        if not Within_Width then
                           Put (Done & ":");
                        end if;
                        return;
                     end if;

                     --  The count is below the width, so its low byte is the
                     --  whole of it and `%cl` is where a variable count goes.
                     Emit ("movb "
                           & Value_Operand (Operand (2), Landin.Targets.Byte_1)
                           & ", %cl");
                     Load_Value (Operand (1));
                     Emit (Instruction & Suffix (Held) & " %cl, "
                           & Accumulator (Held));
                     Emit ("mov" & Suffix (Held) & " "
                           & Accumulator (Held) & ", "
                           & Value_Operand (Value));
                     if not Within_Width then
                        Put (Done & ":");
                     end if;
                  end;

               when Landin.IR.Bitwise_And
                  | Landin.IR.Bitwise_Xor
                  | Landin.IR.Bitwise_Or =>
                  --  [0330] gives each of these its own integer type back, so
                  --  every pattern they produce is one the type holds and
                  --  neither signedness nor a flag has anything to say.
                  Integer_Binary
                    ((case Op is
                         when Landin.IR.Bitwise_And => "and",
                         when Landin.IR.Bitwise_Xor => "xor",
                         when Landin.IR.Bitwise_Or => "or",
                         when others =>
                           raise Landin.Compiler_Defect
                             with "an unreachable operator case"),
                     Commutes => True, Check => "");

               when Landin.IR.Logical_Not =>
                  --  [1870] fixes a bool at zero or one, so the low bit is
                  --  the whole value and `not` over the byte would give 254
                  --  for `not false`.
                  Integer_Unary ("xorb $1, ", Check => "");

               when Landin.IR.Negation =>
                  --  [1890] gives unary minus its own integer type back, so
                  --  the lowest signed value has no negation the type holds
                  --  and no unsigned value but zero has one at all.  `neg`
                  --  reports the first as overflow and the second as carry.
                  declare
                     Kind : constant Landin.Types.Type_Kind :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                     Held : constant Held_Size := Size_Of_Value (Value);
                  begin
                     if Kind in Landin.Types.Float_Name then
                        declare
                           Single : constant Boolean :=
                             Kind = Landin.Types.F32;
                           Source : constant String :=
                             Value_Operand (Operand (1));
                           Into : constant String := Value_Operand (Value);
                        begin
                           if Is_XMM (Into)
                             and then Source (Source'First) /= '$'
                             and then (Is_XMM (Source)
                                       or else not Is_Register (Source))
                           then
                              --  D5257: the sign bit flipped where the
                              --  value lives, by an exclusive or with the
                              --  sign mask D4560's vector negation reads.
                              Sign_Mask_Used (Single) := True;
                              if Source /= Into then
                                 Emit (Float_Move (Single, Source, Into));
                              end if;
                              Emit ((if Single then "xorps " else "xorpd ")
                                    & Sign_Mask_Label (Single) & "(%rip), "
                                    & Into);
                              return;
                           end if;
                           Emit ((if Is_XMM (Source)
                                  then (if Single then "movd " else "movq ")
                                  else "mov" & Suffix (Held) & " ")
                                 & Source & ", " & Accumulator (Held));
                           Emit
                             ((if Single
                               then "xorl $2147483648, %eax"
                               else "btcq $63, %rax"));
                           Emit ("mov" & Suffix (Held) & " "
                                 & Accumulator (Held) & ", " & Into);
                        end;
                        return;
                     end if;

                     Integer_Unary
                       ("neg" & Suffix (Held) & " ",
                        Check =>
                          (if Unchecked then ""
                           elsif Landin.Types.Is_Signed
                             (Landin.Types.Integer_Name (Kind))
                           then "jo" else "jc"));
                  end;

               when Landin.IR.Square_Root =>
                  --  D3195: SSE's square root is IEEE 754's, correctly
                  --  rounded, and reads its source in a register or in
                  --  memory; the result is computed where it lives when
                  --  that is a register.
                  declare
                     Single : constant Boolean :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value)
                         = Landin.Types.F32;
                     Instruction : constant String :=
                       (if Single then "sqrtss " else "sqrtsd ");
                     Source : constant String := Value_Operand (Operand (1));
                     Into : constant String := Value_Operand (Value);
                  begin
                     if Optimized
                       and then Allocation_Plan.Value (Positive (Value)).Kind
                         = Allocation.SSE
                     then
                        Emit (Instruction & Source & ", " & Into);
                     else
                        Emit (Instruction & Source & ", %xmm0");
                        Emit (Float_Move (Single, "%xmm0", Into));
                     end if;
                  end;

               when Landin.IR.Half_Conversion =>
                  --  D7981: F16C's conversions, which take and give the
                  --  binary16 in an XMM register.  Widening zero-extends
                  --  the bits into %eax and moves them across; narrowing
                  --  rounds to nearest even, whatever MXCSR says, and
                  --  moves the bits back through %eax.  Neither reads
                  --  memory: `vcvtph2ps` would read eight bytes of it.
                  declare
                     Source : constant String := Value_Operand (Operand (1));
                     Into : constant String := Value_Operand (Value);
                  begin
                     if Landin.IR.Result_Of (Of_Unit, Item, Value)
                       = Landin.Types.F32
                     then
                        if Source (Source'First) = '$' then
                           Emit ("movl $"
                                 & Unsigned_Image
                                     (Landin.Targets.Byte_2, Source)
                                 & ", %eax");
                        else
                           Emit ("movzwl " & Source & ", %eax");
                        end if;
                        Emit ("movd %eax, %xmm0");
                        if Is_XMM (Into) then
                           Emit ("vcvtph2ps %xmm0, " & Into);
                        else
                           Emit ("vcvtph2ps %xmm0, %xmm0");
                           Emit (Float_Move (True, "%xmm0", Into));
                        end if;
                     else
                        declare
                           Single : constant Boolean :=
                             Size_Of_Value (Operand (1))
                               = Landin.Targets.Byte_4;
                           Held : constant String :=
                             (if Is_XMM (Source) then Source
                              else "%xmm0");
                        begin
                           if not Single then
                              raise Landin.Compiler_Defect with
                                "an f64 narrowed to binary16 on x86-64";
                           end if;
                           if not Is_XMM (Source) then
                              Emit (Float_Move (True, Source, "%xmm0"));
                           end if;
                           Emit ("vcvtps2ph $0, " & Held & ", %xmm0");
                           Emit ("movd %xmm0, %eax");
                           Emit (Move
                             (Landin.Targets.Byte_2, "%ax", Into));
                        end;
                     end if;
                  end;

               when Landin.IR.Bit_Cast =>
                  --  D5141: the same bits in the other bank.  `movd` and
                  --  `movq` move them between an XMM register and a
                  --  general one or memory; between a general register and
                  --  memory, or two places of one bank, a plain move does.
                  declare
                     Held : constant Held_Size := Size_Of_Value (Value);
                     Single : constant Boolean :=
                       Held = Landin.Targets.Byte_4;
                     Across : constant String :=
                       (if Single then "movd " else "movq ");
                     Source : constant String := Value_Operand (Operand (1));
                     Into : constant String := Value_Operand (Value);
                  begin
                     if Source = Into then
                        null;
                     elsif Is_XMM (Source) and then Is_XMM (Into) then
                        Emit (Float_Move (Single, Source, Into));
                     elsif Is_XMM (Source) or else Is_XMM (Into) then
                        if (Is_XMM (Source) and then Is_Register (Into))
                          or else (Is_XMM (Into) and then Is_Register (Source))
                        then
                           Emit (Across & Source & ", " & Into);
                        elsif Source (Source'First) = '$' then
                           Emit (Move (Held, Source, Accumulator (Held)));
                           Emit (Across & Accumulator (Held) & ", " & Into);
                        else
                           Emit (Float_Move (Single, Source, Into));
                        end if;
                     elsif Is_Register (Source) or else Is_Register (Into)
                     then
                        Emit (Move (Held, Source, Into));
                     else
                        Emit (Move (Held, Source, Accumulator (Held)));
                        Emit (Move (Held, Accumulator (Held), Into));
                     end if;
                  end;

               when Landin.IR.Fused_Multiply_Add =>
                  --  D5140: FMA3's x * y + z, rounded once.  `vfmadd231`
                  --  adds the product to the addend, put first in the
                  --  result's XMM register or else in %xmm0; its
                  --  multiplicand is an XMM register, its multiplier one or
                  --  memory.  An operand in neither is put in a spare XMM
                  --  register, kept on the stack around the instruction.
                  declare
                     Single : constant Boolean :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value)
                         = Landin.Types.F32;
                     Across : constant String :=
                       (if Single then "movd " else "movq ");
                     X : constant String := Value_Operand (Operand (1));
                     Y : constant String := Value_Operand (Operand (2));
                     Z : constant String := Value_Operand (Operand (3));
                     Into : constant String := Value_Operand (Value);

                     --  A general register: neither XMM nor memory.
                     function General (Place : String) return Boolean
                       is (Is_Register (Place) and then not Is_XMM (Place));

                     procedure Bring (Place, Register : String);
                     procedure Bring (Place, Register : String) is
                     begin
                        if Place = Register then
                           null;
                        elsif General (Place) then
                           Emit (Across & Place & ", " & Register);
                        elsif Place (Place'First) = '$' then
                           Emit (Move ((if Single then Landin.Targets.Byte_4
                                        else Landin.Targets.Byte_8),
                                       Place,
                                       Accumulator
                                         ((if Single
                                           then Landin.Targets.Byte_4
                                           else Landin.Targets.Byte_8))));
                           Emit (Across
                                 & Accumulator
                                     ((if Single then Landin.Targets.Byte_4
                                       else Landin.Targets.Byte_8))
                                 & ", " & Register);
                        else
                           Emit (Float_Move (Single, Place, Register));
                        end if;
                     end Bring;

                     type Spare_List is array (1 .. 2) of
                       String (1 .. 6);
                     Candidates : constant array (1 .. 6) of
                       String (1 .. 6) :=
                       ["%xmm1 ", "%xmm2 ", "%xmm3 ", "%xmm4 ", "%xmm5 ",
                        "%xmm6 "];
                     Spares : Spare_List := [others => [others => ' ']];
                     Taken : Natural := 0;

                     function Trim (Name : String) return String
                       is (Name (Name'First .. Name'First + 4));

                     --  D5557: what the spare is kept as on the stack: its YMM
                     --  register whole in a routine with 32-byte vectors,
                     --  one of which it may hold, since the VEX forms that
                     --  write its XMM half clear the rest.
                     Kept_Bytes : constant String :=
                       (if Upper_Written then "$32" else "$16");
                     function Kept (Name : String) return String
                       is (if Upper_Written then "%ymm" & Name (Name'First + 4)
                           else Trim (Name));
                     Keep : constant String :=
                       (if Upper_Written then "vmovdqu " else "movdqu ");

                     function Spare return String;
                     function Spare return String is
                     begin
                        for Name of Candidates loop
                           if Trim (Name) /= X and then Trim (Name) /= Y
                             and then Trim (Name) /= Z
                             and then Trim (Name) /= Into
                             and then (Taken = 0
                                       or else Spares (1) /= Name)
                           then
                              Taken := Taken + 1;
                              Spares (Taken) := Name;
                              Emit ("subq " & Kept_Bytes & ", %rsp");
                              Emit (Keep & Kept (Name) & ", (%rsp)");
                              return Trim (Name);
                           end if;
                        end loop;
                        raise Program_Error;
                     end Spare;

                     Multiplicand : constant String :=
                       (if Is_XMM (X) then X elsif Is_XMM (Y) then Y
                        else "");
                     Multiplier_Place : constant String :=
                       (if Is_XMM (X) then Y elsif Is_XMM (Y) then X
                        else Y);
                     Suffix_Text : constant String :=
                       (if Single then "ss " else "sd ");
                     --  The result's own XMM register, unless it holds a
                     --  multiplicand, which the sum must not overwrite.
                     Sum : constant String :=
                       (if Is_XMM (Into) and then Into /= X
                          and then Into /= Y
                        then Into else "%xmm0");
                  begin
                     Bring (Z, Sum);
                     declare
                        A : constant String :=
                          (if Multiplicand /= "" then Multiplicand
                           else Spare);
                     begin
                        if Multiplicand = "" then
                           Bring (X, A);
                        end if;
                        declare
                           B : constant String :=
                             (if General (Multiplier_Place)
                                or else Multiplier_Place
                                  (Multiplier_Place'First) = '$'
                              then Spare else Multiplier_Place);
                        begin
                           if B /= Multiplier_Place then
                              Bring (Multiplier_Place, B);
                           end if;
                           Emit ("vfmadd231" & Suffix_Text & B & ", " & A
                                 & ", " & Sum);
                        end;
                     end;
                     for Index in reverse 1 .. Taken loop
                        Emit (Keep & "(%rsp), " & Kept (Spares (Index)));
                        Emit ("addq " & Kept_Bytes & ", %rsp");
                     end loop;
                     if Sum = Into then
                        null;
                     elsif General (Into) then
                        Emit (Across & Sum & ", " & Into);
                     else
                        Emit (Float_Move (Single, Sum, Into));
                     end if;
                  end;

               when Landin.IR.Complement =>
                  --  [0330]'s `~` gives its own type back, so every pattern
                  --  it can produce is one the type holds and no edge is
                  --  needed.
                  Integer_Unary
                    ("not" & Suffix (Size_Of_Value (Value)) & " ",
                     Check => "");

               when Landin.IR.Copy_Array =>
                  --  D20 and D32 move bytes directly between storage places or
                  --  fields.  Each field is a declaration-order identity; its
                  --  target offset is derived here.  The instruction stays one
                  --  operation even when D18 makes the extent too large for
                  --  the compiler host to enumerate.
                  declare
                     Source : constant Landin.IR.Storage :=
                       Landin.IR.Source_Of (Of_Unit, Item, Value);
                     Source_Field : constant Natural :=
                       Landin.IR.Source_Field_Of (Of_Unit, Item, Value);
                     Source_Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Source_Path_Of
                         (Of_Unit, Item, Value);
                     Destination : constant Landin.IR.Storage :=
                       Landin.IR.Destination_Of (Of_Unit, Item, Value);
                     Destination_Field : constant Natural :=
                       Landin.IR.Element_Field_Of (Of_Unit, Item, Value);
                     Destination_Nested :
                       constant Landin.IR.Path_Step_Array :=
                         Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Destination_Case : constant Natural :=
                       Landin.IR.Variant_Case_Of (Of_Unit, Item, Value);
                     Destination_Payload_Field : constant Natural :=
                       Landin.IR.Variant_Payload_Field_Of
                         (Of_Unit, Item, Value);

                     Bytes : constant Landin.Targets.Byte_Count :=
                       Whole_Clear_Extent
                         (Source, Source_Field, Source_Nested);
                  begin
                     --  The places were already evaluated by lowering.
                     --  An empty transfer needs no endpoint setup or DF
                     --  change; nonempty string operations still clear DF.
                     if Bytes > 0 then
                        Storage_Address
                          (Destination, Destination_Field, "%rdi",
                           Destination_Case, Destination_Payload_Field,
                           Destination_Nested);
                        Storage_Address
                          (Source, Source_Field, "%rsi",
                           Nested => Source_Nested);
                        if Use_Scalar_Transfer (Bytes) then
                           Emit_Small_Copy
                             (Bytes,
                              Part_Alignment
                                (Source, Source_Field, Source_Nested));
                        elsif Bytes in 16 | 32
                          and then Source_Field = 0
                          and then Destination_Field = 0
                          and then Source_Nested'Length = 0
                          and then Destination_Nested'Length = 0
                          and then
                            ((Landin.IR."="
                                (Source.Kind, Landin.IR.Frame_Slot)
                              and then Landin.IR.Is_Array
                                (Of_Unit, Item, Source.Slot))
                             or else
                             (Landin.IR."="
                                (Destination.Kind, Landin.IR.Frame_Slot)
                              and then Landin.IR.Is_Array
                                (Of_Unit, Item, Destination.Slot)))
                        then
                           Emit_Vector_Copy (Bytes);
                        else
                           Emit
                             ("movabsq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image (Bytes))
                              & ", %rcx");
                           Emit ("cld");
                           Emit ("rep movsb");
                        end if;
                     end if;
                  end;

               when Landin.IR.Copy_Variant =>
                  --  A whole variant-bearing value (D241) moves the complete
                  --  padded unfolded part.  Both endpoints were proved to have
                  --  the same neutral shape; offsets and extent are derived
                  --  for this target here.
                  declare
                     Source : constant Landin.IR.Storage :=
                       Landin.IR.Source_Of (Of_Unit, Item, Value);
                     Destination : constant Landin.IR.Storage :=
                       Landin.IR.Destination_Of (Of_Unit, Item, Value);
                     --  D126: the two endpoints have one shape and need
                     --  not sit in the same place, so each names its own.
                     Field : constant Positive := Positive
                       (Landin.IR.Source_Field_Of
                          (Of_Unit, Item, Value));
                     Into_Field : constant Positive := Positive
                       (Landin.IR.Element_Field_Of
                          (Of_Unit, Item, Value));
                     From_Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Source_Path_Of (Of_Unit, Item, Value);
                     Into_Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Shape : constant Landin.IR.Field_Shape :=
                       Reached_Shape (Source, Field, From_Nested);
                     Bytes : Landin.Targets.Byte_Count;
                     Alignment : Landin.Targets.Byte_Alignment;
                  begin
                     Landin.Backend.Field_Extent
                       (Of_Unit, Shape, Facts, Bytes, Alignment);
                     Storage_Address
                       (Destination, Into_Field, "%rdi",
                        Nested => Into_Nested);
                     Storage_Address
                       (Source, Field, "%rsi", Nested => From_Nested);
                     if Use_Scalar_Transfer (Bytes) then
                        Emit_Small_Copy (Bytes, Alignment);
                     else
                        Emit
                          ("movabsq $"
                           & Trimmed
                               (Landin.Targets.Byte_Count'Image (Bytes))
                           & ", %rcx");
                        Emit ("cld");
                        Emit ("rep movsb");
                     end if;
                  end;

               when Landin.IR.Clear_Array =>
                  --  D32 clears complete array storage without making IR or
                  --  compiler work proportional to D18's extent.  The field
                  --  may be a declaration-order array-field identity.  Field
                  --  zero of aggregate storage is its complete padded extent,
                  --  so [0540]'s all-bit image includes padding.
                  declare
                     Destination : constant Landin.IR.Storage :=
                       Landin.IR.Destination_Of (Of_Unit, Item, Value);
                     Field : constant Natural :=
                       Landin.IR.Element_Field_Of (Of_Unit, Item, Value);
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Bytes : constant Landin.Targets.Byte_Count :=
                       Whole_Clear_Extent (Destination, Field, Nested);
                  begin
                     if Bytes > 0 then
                        Storage_Address
                          (Destination, Field, "%rdi", Nested => Nested);
                        if Use_Scalar_Transfer (Bytes) then
                           Emit_Small_Clear (Bytes);
                        else
                           Emit ("xorl %eax, %eax");
                           Emit
                             ("movabsq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image (Bytes))
                              & ", %rcx");
                           Emit ("cld");
                           Emit ("rep stosb");
                        end if;
                     end if;
                  end;

               when Landin.IR.Load_Variant_Tag =>
                  declare
                     Source : constant Landin.IR.Storage :=
                       Landin.IR.Source_Of (Of_Unit, Item, Value);
                     Field : constant Positive := Positive
                       (Landin.IR.Element_Field_Of
                          (Of_Unit, Item, Value));
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Shape : constant Landin.IR.Field_Shape :=
                       Reached_Shape (Source, Field, Nested);
                     Held : constant Held_Size :=
                       Size_Of (Shape.Element, Facts);
                  begin
                     Storage_Address
                       (Source, Field, "%rcx", Nested => Nested);
                     Carry (Held, "(%rcx)", Value_Operand (Value));
                  end;

               when Landin.IR.Load_Variant_Field =>
                  declare
                     Source : constant Landin.IR.Storage :=
                       Landin.IR.Source_Of (Of_Unit, Item, Value);
                     Field : constant Positive := Positive
                       (Landin.IR.Element_Field_Of
                          (Of_Unit, Item, Value));
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Shape : constant Landin.IR.Field_Shape :=
                       Reached_Shape (Source, Field, Nested);
                     Which : constant Positive := Positive
                       (Landin.IR.Variant_Case_Of
                          (Of_Unit, Item, Value));
                     Payload_Field : constant Positive := Positive
                       (Landin.IR.Variant_Payload_Field_Of
                          (Of_Unit, Item, Value));
                     Leaf : constant Landin.IR.Field_Shape :=
                       Landin.IR.Nth_Variant_Case_Field
                         (Of_Unit, Shape, Which, Payload_Field);
                     At_Offset : constant Landin.Targets.Byte_Count :=
                       Landin.Backend.Variant_Payload_Field_Offset
                         (Of_Unit, Shape, Which, Payload_Field, Facts,
                          Path_Layouts);
                     Held : constant Held_Size :=
                       Size_Of (Leaf.Element, Facts);
                  begin
                     Storage_Address
                       (Source, Field, "%rcx", Nested => Nested);
                     Add_Storage_Offset (At_Offset, "%rcx");
                     Carry (Held, "(%rcx)", Value_Operand (Value));
                  end;

               when Landin.IR.Select_Variant =>
                  declare
                     Destination : constant Landin.IR.Storage :=
                       Landin.IR.Destination_Of (Of_Unit, Item, Value);
                     Field : constant Positive := Positive
                       (Landin.IR.Element_Field_Of
                          (Of_Unit, Item, Value));
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Shape : constant Landin.IR.Field_Shape :=
                       Reached_Shape (Destination, Field, Nested);
                     Offset : Landin.Targets.Byte_Count;
                     Size : Landin.Targets.Byte_Count;
                     Tag : constant Natural :=
                       Landin.IR.Variant_Case_Of
                         (Of_Unit, Item, Value) - 1;
                     Held : constant Held_Size :=
                       Size_Of (Shape.Element, Facts);
                  begin
                     Landin.Backend.Variant_Selected_Payload_Extent
                       (Of_Unit, Shape, Positive (Tag + 1), Facts,
                        Offset, Size);
                     if Size > 0 then
                        Storage_Address
                          (Destination, Field, "%rdi", Nested => Nested);
                        Emit
                          ("movabsq $"
                           & Trimmed
                               (Landin.Targets.Byte_Count'Image (Offset))
                           & ", %rcx");
                        Emit ("addq %rcx, %rdi");
                        if Speed_Unrolled (Size) then
                           Emit_Small_Clear (Size);
                        else
                           Emit
                             ("movabsq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image (Size))
                              & ", %rcx");
                           Emit ("xorl %eax, %eax");
                           Emit ("cld");
                           Emit ("rep stosb");
                        end if;
                     end if;

                     --  Form the part base for the source-order tag.
                     Storage_Address
                       (Destination, Field, "%rcx", Nested => Nested);
                     Emit
                       ("mov" & Suffix (Held) & " $"
                        & Trimmed (Natural'Image (Tag)) & ", (%rcx)");
                  end;

               when Landin.IR.Store_Variant_Field =>
                  declare
                     Destination : constant Landin.IR.Storage :=
                       Landin.IR.Destination_Of (Of_Unit, Item, Value);
                     Field : constant Positive := Positive
                       (Landin.IR.Element_Field_Of
                          (Of_Unit, Item, Value));
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Shape : constant Landin.IR.Field_Shape :=
                       Reached_Shape (Destination, Field, Nested);
                     Which : constant Positive :=
                       Positive
                         (Landin.IR.Variant_Case_Of
                            (Of_Unit, Item, Value));
                     Payload_Field : constant Positive :=
                       Positive
                         (Landin.IR.Variant_Payload_Field_Of
                            (Of_Unit, Item, Value));
                     Leaf : constant Landin.IR.Field_Shape :=
                       Landin.IR.Nth_Variant_Case_Field
                         (Of_Unit, Shape, Which, Payload_Field);
                     At_Offset : constant Landin.Targets.Byte_Count :=
                       Landin.Backend.Variant_Payload_Field_Offset
                         (Of_Unit, Shape, Which, Payload_Field, Facts,
                          Path_Layouts);
                     Held : constant Held_Size :=
                       Size_Of (Leaf.Element, Facts);
                  begin
                     Storage_Address
                       (Destination, Field, "%rcx", Nested => Nested);
                     Add_Storage_Offset (At_Offset, "%rcx");
                     Carry (Held, Value_Operand (Operand (1)), "(%rcx)");
                  end;

               when Landin.IR.Fill_Array =>
                  --  D32 evaluates one scalar and repeats its target-width
                  --  pattern through the destination, which may be an array
                  --  field; the element count, width and both containing and
                  --  suffix offsets stay compact and target-derived.
                  declare
                     Destination : constant Landin.IR.Storage :=
                       Landin.IR.Destination_Of (Of_Unit, Item, Value);
                     Field : constant Natural :=
                       Landin.IR.Element_Field_Of (Of_Unit, Item, Value);
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Which : constant Natural :=
                       Landin.IR.Variant_Case_Of (Of_Unit, Item, Value);
                     Payload_Field : constant Natural :=
                       Landin.IR.Variant_Payload_Field_Of
                         (Of_Unit, Item, Value);
                     Length : constant Landin.IR.Element_Total :=
                       Array_Length_Of
                         (Destination, Field, Which, Payload_Field, Nested);
                     Element : constant Landin.Types.Scalar_Name :=
                       Array_Element_Of
                         (Destination, Field, Which, Payload_Field, Nested);
                     Held : constant Held_Size := Size_Of (Element, Facts);
                     First : constant Landin.IR.Part_Position :=
                       Landin.IR.First_Part_Of (Of_Unit, Item, Value);
                     Count : constant Landin.IR.Element_Total :=
                       Length - (Landin.IR.Element_Total (First) - 1);
                     Offset : constant Landin.Targets.Byte_Count :=
                       Landin.Targets.Byte_Count
                         (Landin.IR.Element_Total (First) - 1)
                       * Landin.Targets.Byte_Count
                           (Landin.Targets.Bytes (Held));
                  begin
                     Storage_Address
                       (Destination, Field, "%rdi", Which, Payload_Field,
                        Nested);
                     if Offset /= 0 then
                        if Machine.Fits_Arithmetic_Immediate (Offset) then
                           Emit
                             ("addq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image (Offset))
                              & ", %rdi");
                        else
                           Emit
                             ("movabsq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image (Offset))
                              & ", %rdx");
                           Emit ("addq %rdx, %rdi");
                        end if;
                     end if;
                     Emit
                       ("mov" & Suffix (Held) & " "
                        & Value_Operand (Operand (1)) & ", "
                        & Accumulator (Held));
                     Emit
                       ("movabsq $"
                        & Trimmed (Landin.IR.Element_Total'Image (Count))
                        & ", %rcx");
                     Emit ("cld");
                     Emit ("rep stos" & Suffix (Held));
                  end;

               when Landin.IR.Load_Datum | Landin.IR.Store_Datum =>
                  --  A module value is named rather than offset from a
                  --  frame, and RIP-relative is how x86-64 names one
                  --  without a relocation the loader has to fix up.
                  declare
                     Datum : constant Landin.IR.Item_Id :=
                       Landin.IR.Datum_Of (Of_Unit, Item, Value);
                     Kind : constant Landin.Types.Scalar_Name :=
                       Landin.IR.Result_Of (Of_Unit, Datum);
                     Held : constant Held_Size := Size_Of (Kind, Facts);
                     --  D496: a thread's instance is at its offset from
                     --  the thread pointer, which the one `%fs`-relative
                     --  operand names in the local-exec model, as D497's
                     --  limit cell is named.
                     --  On Windows the block's address is formed in
                     --  %rcx, selection's scratch, first.
                     Thread : constant Boolean :=
                       Landin.Backend.In_Thread_Storage
                         (Of_Unit, Facts, Datum);
                     Place : constant String :=
                       (if Thread and then Windows_Threads
                        then Thread_Offset (Symbol (Datum)) & "(%rcx)"
                        elsif Thread
                        then "%fs:" & Symbol (Datum) & "@tpoff"
                        else Symbol (Datum) & "(%rip)");
                  begin
                     if Thread and then Windows_Threads then
                        Thread_Base ("%rcx");
                     end if;
                     if Op = Landin.IR.Load_Datum then
                        Deliver_Load (Held, Place);
                     else
                        Carry (Held, Source_Operand (Operand (1)), Place);
                     end if;
                  end;

               when Landin.IR.Load_Element | Landin.IR.Store_Element =>
                  --  [0580] requires the bounds check before any address
                  --  computation.  Keep the index in %rax through the
                  --  unsigned comparison, trap on index >= length, and only
                  --  then scale it and add it to the array's base address.
                  --  D22 lets the base be a module datum's symbol or a
                  --  frame slot's %rbp-relative address; D118's path may move
                  --  that base to an aggregate field, and on to a fixed array
                  --  inside an ordinary child at any depth.
                  declare
                     Reaches_Slot : constant Boolean :=
                       Landin.IR.Reaches_A_Slot (Of_Unit, Item, Value);
                     Index : constant Landin.IR.Value_Id :=
                       Landin.IR.Nth_Operand (Of_Unit, Item, Value, 1);
                     Field : constant Natural :=
                       Landin.IR.Element_Field_Of (Of_Unit, Item, Value);
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Which : constant Natural :=
                       Landin.IR.Variant_Case_Of (Of_Unit, Item, Value);
                     Payload_Field : constant Natural :=
                       Landin.IR.Variant_Payload_Field_Of
                         (Of_Unit, Item, Value);
                     Place : constant Landin.IR.Storage :=
                       (if Reaches_Slot
                        then (if Landin.IR.Is_Address
                          (Of_Unit, Item,
                           Landin.IR.Slot_Of (Of_Unit, Item, Value))
                          then (Kind => Landin.IR.Runtime_Address,
                                Address => Landin.IR.Slot_Of
                                  (Of_Unit, Item, Value))
                          else (Kind => Landin.IR.Frame_Slot,
                                Slot => Landin.IR.Slot_Of
                                  (Of_Unit, Item, Value)))
                        else (Kind => Landin.IR.Module_Datum,
                              Datum => Landin.IR.Datum_Of
                                (Of_Unit, Item, Value)));
                     Length : constant Landin.IR.Element_Total :=
                       Array_Length_Of
                         (Place, Field, Which, Payload_Field, Nested);
                     Element : constant Landin.IR.Field_Shape :=
                       Element_Shape_Of
                         (Place, Field, Which, Payload_Field, Nested);
                     Stride : constant Landin.Targets.Byte_Count :=
                       Element_Bytes_Of
                         (Place, Field, Which, Payload_Field, Nested);
                     --  D121: the element may be an aggregate, and then
                     --  what the operation loads is a leaf inside it.
                     Below : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Element_Path_Of (Of_Unit, Item, Value);
                     Kind : constant Landin.Types.Scalar_Name :=
                       Landin.IR.Shape_At (Of_Unit, Element, Below).Element;
                     Inside : constant Landin.Targets.Byte_Count :=
                       Path_Offset (Element, Below);
                     Held : constant Held_Size := Size_Of (Kind, Facts);
                     Shape : constant Landin.IR.Field_Shape :=
                       Reached_Shape (Place, Field, Nested);
                  begin
                     if Shape.Packing.Bits /= 0 then
                        declare
                           Carrier : constant Held_Size :=
                             Landin.Targets.Packed.Carrier
                               (Shape.Packing.Storage);
                           Mask : constant Landin.Packed.Image :=
                             Landin.Packed.Mask (Shape.Packing.Bits);
                        begin
                           Check_Packed;
                           Storage_Address
                             (Place, Field, "%r10", Nested => Nested);
                           Emit ("movq " & Value_Operand (Index)
                             & ", %rcx");
                           Emit ("cmpq $" & Trimmed
                             (Landin.IR.Element_Total'Image (Length))
                             & ", %rcx");
                           Trap_On ("jae");
                           Emit ("imulq $" & Trimmed
                             (Natural'Image (Shape.Packing.Bits))
                             & ", %rcx");
                           Emit ("addq $" & Trimmed
                             (Natural'Image (Shape.Packing.First))
                             & ", %rcx");
                           Emit ("xorq %rax, %rax");
                           if Op = Landin.IR.Load_Element then
                              Emit ("mov" & Suffix (Carrier)
                                & " (%r10), " & Accumulator (Carrier));
                              Emit ("shrq %cl, %rax");
                              Emit ("movabsq $" & Trimmed
                                (Landin.Packed.Image'Image (Mask))
                                & ", %rdx");
                              Emit ("andq %rdx, %rax");
                              Packed_Atom (Landin.IR.Array_Element_Shape
                                (Of_Unit, Shape).Atoms, Encode => False);
                              Store_Value (Value, Accumulator (Held));
                           else
                              Load_Value (Operand (2));
                              Packed_Atom (Landin.IR.Array_Element_Shape
                                (Of_Unit, Shape).Atoms, Encode => True);
                              if Shape.Packing.Bits < 64 then
                                 Emit ("movq %rax, %rdx");
                                 Emit ("shrq $" & Trimmed
                                   (Natural'Image (Shape.Packing.Bits))
                                   & ", %rdx");
                                 Trap_On
                                   ("jne", Landin.Panics.Bad_Conversion);
                              end if;
                              Emit ("shlq %cl, %rax");
                              Emit ("movq %rax, %rdx");
                              Emit ("movabsq $" & Trimmed
                                (Landin.Packed.Image'Image (Mask))
                                & ", %r11");
                              Emit ("shlq %cl, %r11");
                              Emit ("notq %r11");
                              Emit ("xorq %rax, %rax");
                              Emit ("mov" & Suffix (Carrier)
                                & " (%r10), " & Accumulator (Carrier));
                              Emit ("andq %r11, %rax");
                              Emit ("orq %rdx, %rax");
                              Emit ("mov" & Suffix (Carrier) & " "
                                & Accumulator (Carrier) & ", (%r10)");
                           end if;
                        end;
                        return;
                     end if;
                     if Optimized then
                        declare
                           Access_Operand : constant String :=
                             Indexed_Operand
                               (Place, Field, Which, Payload_Field, Nested,
                                Index, Length, Stride, Inside);
                        begin
                           if Op = Landin.IR.Load_Element then
                              Deliver_Load
                                (Held, Access_Operand);
                           else
                              Store_Through
                                (Held, Source_Operand (Operand (2)),
                                 Access_Operand);
                           end if;
                        end;
                        return;
                     end if;
                     Emit ("movq " & Value_Operand (Index) & ", %rax");
                     if not Unchecked then
                        Emit_Fixed_Bounds_Check (Length);
                     end if;
                     --  An `imul` immediate is a signed 32-bit field, and
                     --  D121's element may be wider than one, so a stride
                     --  that does not fit is formed in a register first.
                     --  A unit stride leaves the checked index unchanged.
                     if Stride = 1 then
                        null;
                     elsif Machine.Fits_Arithmetic_Immediate (Stride) then
                        Emit
                          ("imulq $"
                           & Trimmed
                               (Landin.Targets.Byte_Count'Image (Stride))
                           & ", %rax, %rax");
                     else
                        Emit
                          ("movabsq $"
                           & Trimmed
                               (Landin.Targets.Byte_Count'Image (Stride))
                           & ", %rdx");
                        Emit ("imulq %rdx, %rax");
                     end if;

                     --  Storage_Address first derives the top-level field
                     --  and D76's selected payload offset; only after the
                     --  bounds check above is the scaled index added, and
                     --  only then the run inside the element.
                     Storage_Address
                       (Place, Field, "%rcx", Which, Payload_Field, Nested);
                     Emit ("addq %rax, %rcx");
                     Add_Storage_Offset (Inside, "%rcx");

                     if Op = Landin.IR.Load_Element then
                        Carry (Held, "(%rcx)", Value_Operand (Value));
                     else
                        Carry
                          (Held, Source_Operand (Operand (2)), "(%rcx)");
                     end if;
                  end;

               when Landin.IR.Load_Field | Landin.IR.Store_Field =>
                  declare
                     Place : constant Landin.IR.Storage :=
                       (if Landin.IR.Reaches_A_Slot (Of_Unit, Item, Value)
                        then (if Landin.IR.Is_Address
                          (Of_Unit, Item,
                           Landin.IR.Slot_Of (Of_Unit, Item, Value))
                          then (Kind => Landin.IR.Runtime_Address,
                                Address => Landin.IR.Slot_Of
                                  (Of_Unit, Item, Value))
                          else (Kind => Landin.IR.Frame_Slot,
                                Slot => Landin.IR.Slot_Of
                                  (Of_Unit, Item, Value)))
                        else (Kind => Landin.IR.Module_Datum,
                              Datum => Landin.IR.Datum_Of
                                (Of_Unit, Item, Value)));
                     Which : constant Landin.IR.Part_Position :=
                       Landin.IR.Field_Of (Of_Unit, Item, Value);
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     Shape : constant Landin.IR.Field_Shape :=
                       Landin.IR.Shape_At
                         (Of_Unit, Part_Shape_Of (Place, Which), Nested);
                  begin
                     if Shape.Packing.Bits /= 0 then
                        declare
                           use type Landin.Packed.Image;
                           Held : constant Held_Size :=
                             Landin.Targets.Packed.Carrier
                               (Shape.Packing.Storage);
                           Mask : constant Landin.Packed.Image :=
                             Landin.Packed.Mask (Shape.Packing.Bits);
                           Shift : constant String := Trimmed
                             (Natural'Image (Shape.Packing.First));
                        begin
                           Check_Packed;
                           Storage_Address
                             (Place, Natural (Which), "%rcx",
                              Nested => Nested);
                           Emit ("xorq %rax, %rax");
                           if Op = Landin.IR.Load_Field then
                              Emit ("mov" & Suffix (Held)
                                & " (%rcx), " & Accumulator (Held));
                              Emit ("shrq $" & Shift & ", %rax");
                              Emit ("movabsq $" & Trimmed
                                (Landin.Packed.Image'Image (Mask))
                                & ", %rdx");
                              Emit ("andq %rdx, %rax");
                              Packed_Atom (Shape.Atoms, Encode => False);
                              Store_Value (Value, Accumulator
                                (Size_Of_Value (Value)));
                           else
                              Load_Value (Operand (1));
                              Packed_Atom (Shape.Atoms, Encode => True);
                              if Shape.Packing.Bits < 64 then
                                 Emit ("movq %rax, %rdx");
                                 Emit ("shrq $" & Trimmed
                                   (Natural'Image (Shape.Packing.Bits))
                                   & ", %rdx");
                                 Trap_On
                                   ("jne", Landin.Panics.Bad_Conversion);
                              end if;
                              Emit ("shlq $" & Shift & ", %rax");
                              Emit ("movq %rax, %rdx");
                              Emit ("xorq %rax, %rax");
                              Emit ("mov" & Suffix (Held)
                                & " (%rcx), " & Accumulator (Held));
                              Emit ("movabsq $" & Trimmed
                                (Landin.Packed.Image'Image
                                  (not (Mask * 2 ** Shape.Packing.First)))
                                & ", %r11");
                              Emit ("andq %r11, %rax");
                              Emit ("orq %rdx, %rax");
                              Emit ("mov" & Suffix (Held) & " "
                                & Accumulator (Held) & ", (%rcx)");
                           end if;
                        end;
                        return;
                     end if;
                  end;
                  if Landin.IR.Reaches_A_Slot (Of_Unit, Item, Value) then
                     --  [1810]'s local: a cell in this frame, reached the
                     --  way every other cell is and at the field's own
                     --  displacement inside it.
                     declare
                        Slot : constant Landin.IR.Slot_Id :=
                          Landin.IR.Slot_Of (Of_Unit, Item, Value);
                        Which : constant Landin.IR.Part_Position :=
                          Landin.IR.Field_Of (Of_Unit, Item, Value);
                        Nested : constant Landin.IR.Path_Step_Array :=
                          Landin.IR.Path_Of (Of_Unit, Item, Value);
                     begin
                        if Landin.IR.Is_Address (Of_Unit, Item, Slot) then
                           declare
                              Place : constant Landin.IR.Storage :=
                                (Kind => Landin.IR.Runtime_Address,
                                 Address => Slot);
                              Shape : constant Landin.IR.Field_Shape :=
                                (if Nested'Length = 0
                                 then Part_Shape_Of (Place, Which)
                                 else Landin.IR.Shape_At
                                   (Of_Unit,
                                    Part_Shape_Of (Place, Which), Nested));
                              Held : constant Held_Size :=
                                Size_Of (Shape.Element, Facts);
                              --  What Storage_Address would add to the
                              --  address: the field, then the run below.
                              Offset : constant Landin.Targets.Byte_Count :=
                                Path_Offset
                                  (Landin.IR.Address_Shape
                                     (Of_Unit, Item, Slot),
                                   [1 => (Field => Which, Case_Index => 0)])
                                + (if Nested'Length = 0 then 0
                                   else Path_Offset
                                     (Part_Shape_Of (Place, Which), Nested));
                              Held_In_Register : constant Boolean :=
                                Allocation_Plan.Slot (Positive (Slot)).Kind
                                  = Allocation.GP;
                              Target : Unbounded.Unbounded_String;
                           begin
                              --  Size and speed read at a displacement from
                              --  the address itself, in its register or
                              --  loaded from its home.
                              if Optimized
                                and then Machine.Fits_Arithmetic_Immediate
                                           (Offset)
                              then
                                 if not Held_In_Register then
                                    Emit ("movq " & Slot_Cell (Slot)
                                          & ", %rcx");
                                 end if;
                                 Target := Unbounded.To_Unbounded_String
                                   ((if Offset = 0 then ""
                                     else Trimmed
                                       (Landin.Targets.Byte_Count'Image
                                          (Offset)))
                                    & "("
                                    & (if Held_In_Register
                                       then Slot_Cell (Slot) else "%rcx")
                                    & ")");
                              else
                                 Storage_Address
                                   (Place, Natural (Which), "%rcx",
                                    Nested => Nested);
                                 Target :=
                                   Unbounded.To_Unbounded_String ("(%rcx)");
                              end if;
                              if Op = Landin.IR.Load_Field then
                                 Deliver_Load
                                   (Held, Unbounded.To_String (Target));
                              else
                                 Carry
                                   (Held, Source_Operand (Operand (1)),
                                    Unbounded.To_String (Target));
                              end if;
                              return;
                           end;
                        end if;

                        declare
                           Kind : constant Landin.Types.Scalar_Name :=
                             (if Nested'Length = 0
                              then Landin.IR.Nth_Slot_Part
                                (Of_Unit, Item, Slot, Which)
                              else Landin.IR.Shape_At
                                (Of_Unit,
                                 Part_Shape_Of
                                   ((Kind => Landin.IR.Frame_Slot,
                                     Slot => Slot), Which),
                                 Nested).Element);
                           Held : constant Held_Size := Size_Of (Kind, Facts);
                           Top : constant Landin.Targets.Byte_Count :=
                             Field_Offset
                               (Of_Unit, Item, Layout, Slot, Which, Facts);
                           --  A cell grows downward and [0750] lays a struct
                           --  out upward, so the whole path moves the leaf
                           --  back toward the frame pointer.
                           At_Offset : constant Landin.Targets.Byte_Count :=
                             (if Nested'Length = 0 then Top
                              else Top - Path_Offset
                                (Part_Shape_Of
                                   ((Kind => Landin.IR.Frame_Slot,
                                     Slot => Slot), Which),
                                 Nested));
                           Place : constant String := Cell (At_Offset);
                        begin
                           if Op = Landin.IR.Load_Field then
                              Deliver_Load (Held, Place);
                           else
                              Carry
                                (Held, Source_Operand (Operand (1)), Place);
                           end if;
                        end;
                     end;

                     return;
                  end if;

                  --  [0750] puts the field where the same placement the
                  --  checker used puts it.  A small offset is a displacement
                  --  from the datum's symbol; D18 can make an array offset
                  --  wider than that instruction field, so a large one is
                  --  added to the symbol address in registers.
                  declare
                     Datum : constant Landin.IR.Item_Id :=
                       Landin.IR.Datum_Of (Of_Unit, Item, Value);
                     Which : constant Landin.IR.Part_Position :=
                       Landin.IR.Field_Of (Of_Unit, Item, Value);
                     Nested : constant Landin.IR.Path_Step_Array :=
                       Landin.IR.Path_Of (Of_Unit, Item, Value);
                     At_Offset : constant Landin.Targets.Byte_Count :=
                       Field_Offset (Datum, Which)
                       + (if Nested'Length = 0
                          then Landin.Targets.Byte_Count'(0)
                          else Path_Offset
                            (Part_Shape_Of
                               ((Kind  => Landin.IR.Module_Datum,
                                 Datum => Datum), Which),
                             Nested));
                     Kind : constant Landin.Types.Scalar_Name :=
                       (if Nested'Length = 0
                        then Landin.IR.Nth_Part (Of_Unit, Datum, Which)
                        else Landin.IR.Shape_At
                               (Of_Unit,
                                Part_Shape_Of
                                  ((Kind  => Landin.IR.Module_Datum,
                                    Datum => Datum), Which),
                                Nested).Element);
                     Held : constant Held_Size := Size_Of (Kind, Facts);
                  begin
                     --  A RIP-relative memory operand has a signed 32-bit
                     --  displacement, and its relocation is symbol plus
                     --  offset minus instruction: the offset alone cannot
                     --  prove that it fits.  D18 lets an array span the full
                     --  target range, so form every nonzero element address
                     --  in registers rather than leave that placement
                     --  question to an unencodable relocation.
                     if (Landin.IR.Result_Of (Of_Unit, Datum)
                           = Landin.Types.Fixed_Array
                         or else Has_Wide_Field (Datum))
                       and then At_Offset > 0
                     then
                        if Landin.Backend.In_Thread_Storage
                          (Of_Unit, Facts, Datum)
                        then
                           Thread_Base ("%rcx");
                           Emit ("leaq " & Thread_Offset (Symbol (Datum))
                                 & "(%rcx), %rcx");
                        else
                           Emit ("leaq " & Symbol (Datum) & "(%rip), %rcx");
                        end if;
                        Add_Storage_Offset (At_Offset, "%rcx");

                        if Op = Landin.IR.Load_Field then
                           Deliver_Load (Held, "(%rcx)");
                        else
                           Carry
                             (Held, Source_Operand (Operand (1)), "(%rcx)");
                        end if;
                     else
                        declare
                           Thread : constant Boolean :=
                             Landin.Backend.In_Thread_Storage
                               (Of_Unit, Facts, Datum);
                           Place : constant String :=
                             (if Thread and then not Windows_Threads
                              then "%fs:" else "")
                             & (if Thread then Thread_Offset (Symbol (Datum))
                                else Symbol (Datum))
                             & (if At_Offset = 0 then ""
                                else "+"
                                     & Trimmed
                                         (Landin.Targets.Byte_Count'Image
                                            (At_Offset)))
                             & (if not Thread then "(%rip)"
                                elsif Windows_Threads then "(%rcx)"
                                else "");
                        begin
                           if Thread and then Windows_Threads then
                              Thread_Base ("%rcx");
                           end if;
                           if Op = Landin.IR.Load_Field then
                              Deliver_Load (Held, Place);
                           else
                              Carry
                                (Held, Source_Operand (Operand (1)), Place);
                           end if;
                        end;
                     end if;
                  end;

               when Landin.IR.Add | Landin.IR.Subtract =>
                  declare
                     Kind : constant Landin.Types.Type_Kind :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                  begin
                     if Kind in Landin.Types.Float_Name then
                        Float_Binary
                          ((if Op = Landin.IR.Add then "add" else "sub")
                           & (if Kind = Landin.Types.F32 then "ss"
                              else "sd"));
                        return;
                     end if;

                     --  D187 leaves [0320]'s two's-complement result
                     --  where it was computed, which is what the wrapping
                     --  operators already mean on every target.
                     Integer_Binary
                       ((if Op = Landin.IR.Add then "add" else "sub"),
                        Commutes => Op = Landin.IR.Add,
                        Check =>
                          (if Unchecked then ""
                           elsif Landin.Types.Is_Signed
                             (Landin.Types.Integer_Name (Kind))
                           then "jo" else "jc"));
                  end;

               when Landin.IR.Wrapping_Add
                  | Landin.IR.Wrapping_Subtract =>
                  if Optimized then
                     Flag_Reader := Flag_Test
                       (Of_Unit, Item, Current_Block, Current_Position);
                  end if;
                  Integer_Binary
                    ((if Op = Landin.IR.Wrapping_Add then "add" else "sub"),
                     Commutes => Op = Landin.IR.Wrapping_Add, Check => "");

               when Landin.IR.Divide | Landin.IR.Remainder =>
                  declare
                     Kind : constant Landin.Types.Type_Kind :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                     Held : constant Held_Size := Size_Of_Value (Value);
                     Divide : constant String :=
                       Value_Label (Value) & "_divide";
                     Done : constant String :=
                       Value_Label (Value) & "_done";
                  begin
                     if Kind in Landin.Types.Float_Name then
                        if Op /= Landin.IR.Divide then
                           raise Compiler_Defect with
                             "float remainder passed IR verification";
                        end if;
                        --  D4706: in the quotient's own register, as an
                        --  addition or a product is.
                        Float_Binary
                          (if Kind = Landin.Types.F32 then "divss"
                           else "divsd");
                        return;
                     end if;

                     declare
                        Integer_Kind : constant Landin.Types.Integer_Name :=
                          Landin.Types.Integer_Name (Kind);
                        Signed : constant Boolean :=
                          Landin.Types.Is_Signed (Integer_Kind);
                        Minimum_Pattern : constant Landin.Types.Magnitude :=
                          2 ** Natural
                            (Landin.Types.Width (Integer_Kind, Facts) - 1);
                        Fixed : constant Boolean := Landin.IR.Op_Of
                          (Of_Unit, Item, Operand (2)) = Landin.IR.Number;
                        Magnitude : constant Landin.Types.Magnitude :=
                          (if Fixed then Landin.IR.Number_Of
                             (Of_Unit, Item, Operand (2)) else 0);
                        Negative : constant Boolean :=
                          Fixed and then Landin.IR.Is_Negated
                            (Of_Unit, Item, Operand (2));
                        Data_Register : constant String :=
                          (case Held is
                              when Landin.Targets.Byte_1 => "%dl",
                              when Landin.Targets.Byte_2 => "%dx",
                              when Landin.Targets.Byte_4 => "%edx",
                              when Landin.Targets.Byte_8 => "%rdx");
                        Counter_Register : constant String :=
                          (case Held is
                              when Landin.Targets.Byte_1 => "%cl",
                              when Landin.Targets.Byte_2 => "%cx",
                              when Landin.Targets.Byte_4 => "%ecx",
                              when Landin.Targets.Byte_8 => "%rcx");
                        Power : Landin.Types.Magnitude := Magnitude;
                        Shift : Natural := 0;
                     begin
                        --  A known nonzero divisor needs neither runtime
                        --  guard.  For a power of two, avoid the divide
                        --  instruction as well.  Signed division biases a
                        --  negative numerator before shifting so that its
                        --  quotient truncates toward zero.
                        if Magnitude /= 0 then
                           while Power mod 2 = 0 loop
                              Power := Power / 2;
                              Shift := Shift + 1;
                           end loop;
                        end if;
                        if Fixed and then Magnitude /= 0
                          and then Power = 1
                        then
                           if Op = Landin.IR.Remainder and then Shift = 0
                           then
                              Emit ("mov" & Suffix (Held) & " $0, "
                                    & Value_Operand (Value));
                              return;
                           end if;
                           --  D4708: unsigned, in the result's own
                           --  register, which allocation gives the
                           --  dividend when it dies here.
                           if not Signed and then Optimized
                             and then Shift > 0
                             and then Allocation_Plan.Value
                               (Positive (Value)).Kind = Allocation.GP
                             and then (Op = Landin.IR.Divide
                                       or else Shift <= 31)
                           then
                              declare
                                 Into : constant String :=
                                   Value_Operand (Value);
                                 Left : constant String :=
                                   Value_Operand (Operand (1));
                              begin
                                 if Left /= Into then
                                    Emit ("mov" & Suffix (Held) & " "
                                          & Left & ", " & Into);
                                 end if;
                                 if Op = Landin.IR.Divide then
                                    Emit ("shr" & Suffix (Held) & " $"
                                          & Trimmed (Natural'Image (Shift))
                                          & ", " & Into);
                                 else
                                    Emit ("and" & Suffix (Held) & " $"
                                          & Trimmed
                                              (Landin.Types.Magnitude'Image
                                                 (Magnitude - 1))
                                          & ", " & Into);
                                 end if;
                              end;
                              return;
                           end if;
                           Load_Value (Operand (1));
                           if Signed and then Negative and then Shift = 0
                           then
                              Emit ("movabsq $"
                                    & Trimmed
                                        (Landin.Types.Magnitude'Image
                                           (Minimum_Pattern))
                                    & ", %rdx");
                              Emit ("cmp" & Suffix (Held) & " "
                                    & Data_Register & ", "
                                    & Accumulator (Held));
                              Trap_On ("je");
                           end if;
                           if not Signed and then
                             Op = Landin.IR.Remainder
                           then
                              if Shift <= 31 then
                                 Emit ("and" & Suffix (Held) & " $"
                                       & Trimmed
                                           (Landin.Types.Magnitude'Image
                                              (Magnitude - 1)) & ", "
                                       & Accumulator (Held));
                              else
                                 Emit ("movabsq $"
                                       & Trimmed
                                           (Landin.Types.Magnitude'Image
                                              (Magnitude - 1))
                                       & ", %rdx");
                                 Emit ("andq %rdx, %rax");
                              end if;
                              Store_Value (Value, Accumulator (Held));
                              return;
                           end if;
                           if Signed and then
                             Op = Landin.IR.Remainder
                           then
                              Emit ("mov" & Suffix (Held) & " "
                                    & Accumulator (Held) & ", "
                                    & Counter_Register);
                           end if;
                           if Shift > 0 then
                              if Signed then
                                 Emit ("mov" & Suffix (Held) & " "
                                       & Accumulator (Held) & ", "
                                       & Data_Register);
                                 Emit ("sar" & Suffix (Held) & " $"
                                       & Trimmed (Natural'Image
                                           (Natural (Landin.Types.Width
                                              (Integer_Kind, Facts)) - 1))
                                       & ", " & Data_Register);
                                 Emit ("shr" & Suffix (Held) & " $"
                                       & Trimmed (Natural'Image
                                           (Natural (Landin.Types.Width
                                              (Integer_Kind, Facts)) - Shift))
                                       & ", " & Data_Register);
                                 Emit ("add" & Suffix (Held) & " "
                                       & Data_Register & ", "
                                       & Accumulator (Held));
                              end if;
                              Emit ((if Signed then "sar" else "shr")
                                    & Suffix (Held) & " $"
                                    & Trimmed (Natural'Image (Shift)) & ", "
                                    & Accumulator (Held));
                           end if;
                           if Op = Landin.IR.Remainder then
                              --  x - trunc(x / |d|) * |d| has the sign of x,
                              --  regardless of the divisor's sign.
                              Emit ("shl" & Suffix (Held) & " $"
                                    & Trimmed (Natural'Image (Shift)) & ", "
                                    & Accumulator (Held));
                              Emit ("sub" & Suffix (Held) & " "
                                    & Accumulator (Held) & ", "
                                    & Counter_Register);
                              Store_Value (Value, Counter_Register);
                           else
                              if Negative then
                                 Emit ("neg" & Suffix (Held) & " "
                                       & Accumulator (Held));
                              end if;
                              Store_Value (Value, Accumulator (Held));
                           end if;
                           return;
                        end if;

                        --  Speed multiplies by any other known divisor's
                        --  reciprocal: a high multiply and a shift or two,
                        --  where `div` takes tens of cycles.  The divisor
                        --  is not zero, and minus one is a power of two
                        --  above, so this division has no trap to keep.
                        --  The dividend is widened into RCX, which the
                        --  remainder subtracts from; RDX holds the
                        --  quotient.
                        if Fixed and then Magnitude /= 0
                          and then Options.Optimize
                            = Landin.Optimization.Speed
                        then
                           declare
                              package Reciprocals renames
                                Landin.Backend.Reciprocals;
                              Bits : constant Reciprocals.Dividend_Bits :=
                                Natural (Landin.Types.Width
                                  (Integer_Kind, Facts));
                              Inverse : constant Reciprocals.Reciprocal :=
                                (if Signed
                                 then Reciprocals.Signed_Reciprocal
                                   (Reciprocals.Word (Magnitude), Bits)
                                 else Reciprocals.Unsigned_Reciprocal
                                   (Reciprocals.Word (Magnitude), Bits));
                              Widen : constant String :=
                                (if Signed then
                                   (case Held is
                                       when Landin.Targets.Byte_1 =>
                                         "movsbq ",
                                       when Landin.Targets.Byte_2 =>
                                         "movswq ",
                                       when Landin.Targets.Byte_4 =>
                                         "movslq ",
                                       when Landin.Targets.Byte_8 =>
                                         "movq ")
                                 else
                                   (case Held is
                                       when Landin.Targets.Byte_1 =>
                                         "movzbl ",
                                       when Landin.Targets.Byte_2 =>
                                         "movzwl ",
                                       when Landin.Targets.Byte_4 =>
                                         "movl ",
                                       when Landin.Targets.Byte_8 =>
                                         "movq "));
                           begin
                              Emit (Widen & Value_Operand (Operand (1))
                                    & ", "
                                    & (if Signed
                                         or else Held = Landin.Targets.Byte_8
                                       then "%rcx" else "%ecx"));
                              Emit ("movabsq $"
                                    & Trimmed (Reciprocals.Word'Image
                                        (Inverse.Multiplier))
                                    & ", %rax");
                              Emit ((if Signed then "imulq" else "mulq")
                                    & " %rcx");
                              if Inverse.Add and then Signed then
                                 Emit ("addq %rcx, %rdx");
                              elsif Inverse.Add then
                                 --  (N - T) / 2 + T is (N + T) / 2
                                 --  without the 65th bit.
                                 Emit ("movq %rcx, %rax");
                                 Emit ("subq %rdx, %rax");
                                 Emit ("shrq $1, %rax");
                                 Emit ("addq %rax, %rdx");
                              end if;
                              if Inverse.Shift > 0 then
                                 Emit ((if Signed then "sarq $" else "shrq $")
                                       & Trimmed (Natural'Image
                                           (Inverse.Shift))
                                       & ", %rdx");
                              end if;
                              if Signed then
                                 --  Floor to truncation: a negative
                                 --  quotient is one too low.
                                 Emit ("movq %rdx, %rax");
                                 Emit ("shrq $63, %rax");
                                 Emit ("addq %rax, %rdx");
                              end if;
                              if Op = Landin.IR.Remainder then
                                 --  N - Q * |d| has the dividend's sign
                                 --  whatever the divisor's.
                                 if Magnitude <= 2 ** 31 - 1 then
                                    Emit ("imulq $"
                                          & Trimmed
                                              (Landin.Types.Magnitude'Image
                                                 (Magnitude))
                                          & ", %rdx, %rdx");
                                 else
                                    Emit ("movabsq $"
                                          & Trimmed
                                              (Landin.Types.Magnitude'Image
                                                 (Magnitude))
                                          & ", %rax");
                                    Emit ("imulq %rax, %rdx");
                                 end if;
                                 Emit ("subq %rdx, %rcx");
                                 Store_Value (Value, Counter_Register);
                              else
                                 if Negative then
                                    Emit ("neg" & Suffix (Held) & " "
                                          & Data_Register);
                                 end if;
                                 Store_Value (Value, Data_Register);
                              end if;
                              return;
                           end;
                        end if;

                        if not Fixed or else Magnitude = 0 then
                           Emit ("cmp" & Suffix (Held) & " $0, "
                                 & Value_Operand (Operand (2)));
                           Trap_On ("je");
                        end if;

                        if Signed and then not Fixed then
                           Emit ("cmp" & Suffix (Held) & " $-1, "
                                 & Value_Operand (Operand (2)));
                           Emit ("jne " & Divide);
                           Emit ("movabsq $"
                                 & Trimmed
                                     (Landin.Types.Magnitude'Image
                                        (Minimum_Pattern))
                                 & ", %rax");
                           Emit ("cmp" & Suffix (Held) & " "
                                 & Value_Operand (Operand (1)) & ", "
                                 & Accumulator (Held));
                           if Op = Landin.IR.Divide then
                              Trap_On ("je");
                           else
                              Emit ("jne " & Divide);
                              Emit ("mov" & Suffix (Held) & " $0, "
                                    & Value_Operand (Value));
                              Emit ("jmp " & Done);
                           end if;
                           Put (Divide & ":");
                        end if;

                        Emit ("mov" & Suffix (Held) & " "
                              & Value_Operand (Operand (1)) & ", "
                              & Accumulator (Held));
                        if Signed then
                           Emit
                             (case Held is
                                 when Landin.Targets.Byte_1 => "cbtw",
                                 when Landin.Targets.Byte_2 => "cwtd",
                                 when Landin.Targets.Byte_4 => "cltd",
                                 when Landin.Targets.Byte_8 => "cqto");
                        else
                           case Held is
                              when Landin.Targets.Byte_1 =>
                                 Emit ("movb $0, %ah");
                              when Landin.Targets.Byte_2 =>
                                 Emit ("xorw %dx, %dx");
                              when Landin.Targets.Byte_4 =>
                                 Emit ("xorl %edx, %edx");
                              when Landin.Targets.Byte_8 =>
                                 Emit ("xorq %rdx, %rdx");
                           end case;
                        end if;
                        Emit ((if Signed then "idiv" else "div")
                              & Suffix (Held) & " "
                              & Value_Operand (Operand (2)));
                        Store_Value
                          (Value,
                           (if Op = Landin.IR.Divide
                            then Accumulator (Held)
                            else
                              (case Held is
                                  when Landin.Targets.Byte_1 => "%ah",
                                  when Landin.Targets.Byte_2 => "%dx",
                                  when Landin.Targets.Byte_4 => "%edx",
                                  when Landin.Targets.Byte_8 => "%rdx")));
                        if Op = Landin.IR.Remainder then
                           Put (Done & ":");
                        end if;
                     end;
                  end;

               when Landin.IR.Multiply =>
                  declare
                     Kind : constant Landin.Types.Type_Kind :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                     Held : constant Held_Size := Size_Of_Value (Value);
                  begin
                     if Kind in Landin.Types.Float_Name then
                        Float_Binary
                          (if Kind = Landin.Types.F32 then "mulss"
                           else "mulsd");
                        return;
                     end if;

                     declare
                        Signed : constant Boolean :=
                          Landin.Types.Is_Signed
                            (Landin.Types.Integer_Name (Kind));
                     begin
                        --  Size and speed take a signed product in the
                        --  two- or three-operand `imul`, whose overflow
                        --  flag is the one-operand form's; an unsigned one
                        --  needs `mul`'s high half, and a byte has neither.
                        --  A product proved not to overflow is the low half
                        --  at either signedness, `imul`'s too (D2208).
                        if Optimized and then (Signed or else Unchecked)
                          and then Held /= Landin.Targets.Byte_1
                        then
                           Integer_Binary
                             ("imul", Commutes => True,
                              Check => (if Unchecked then "" else "jo"));
                           return;
                        end if;
                        Emit ("mov" & Suffix (Held) & " "
                              & Value_Operand (Operand (1)) & ", "
                              & Accumulator (Held));
                        Emit ((if Signed then "imul" else "mul")
                              & Suffix (Held) & " "
                              & Value_Operand (Operand (2)));
                        if not Unchecked then
                           Trap_On (if Signed then "jo" else "jc");
                        end if;
                        Emit ("mov" & Suffix (Held) & " "
                              & Accumulator (Held) & ", "
                              & Value_Operand (Value));
                     end;
                  end;

               when Landin.IR.Wrapping_Multiply =>
                  declare
                     Kind : constant Landin.Types.Integer_Name :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                     Held : constant Held_Size := Size_Of_Value (Value);
                  begin
                     --  D5340: the low half the last high product's
                     --  multiply left in %rax, when its registers are these.
                     --  Only operands in general registers can be: a
                     --  constant, such as the zero upper word of a 128-bit
                     --  product of widened u64 factors, has no location to
                     --  compare (D7881, D7901).
                     if Low_In_Rax and then Held = Landin.Targets.Byte_8
                       and then Allocation_Plan.Value
                                  (Positive (Operand (1))).Kind
                                = Allocation.GP
                       and then Allocation_Plan.Value
                                  (Positive (Operand (2))).Kind
                                = Allocation.GP
                       and then
                         ((Value_Operand (Operand (1))
                             = Unbounded.To_String (Low_Left)
                           and then Value_Operand (Operand (2))
                             = Unbounded.To_String (Low_Right))
                          or else (Value_Operand (Operand (1))
                                     = Unbounded.To_String (Low_Right)
                                   and then Value_Operand (Operand (2))
                                     = Unbounded.To_String (Low_Left)))
                     then
                        Low_In_Rax := False;
                        Store_Value (Value, "%rax");
                        return;
                     end if;
                     --  The low half is the same product at either
                     --  signedness, and `imul` has it without a high one.
                     if Optimized and then Held /= Landin.Targets.Byte_1 then
                        Integer_Binary
                          ("imul", Commutes => True, Check => "");
                        return;
                     end if;
                     Load_Value (Operand (1));
                     Emit ((if Landin.Types.Is_Signed (Kind)
                            then "imul" else "mul")
                           & Suffix (Held) & " "
                           & Value_Operand (Operand (2)));
                     Emit ("mov" & Suffix (Held) & " "
                           & Accumulator (Held) & ", "
                           & Value_Operand (Value));
                  end;

               when Landin.IR.Equal_To
                  | Landin.IR.Not_Equal_To
                  | Landin.IR.Less_Than
                  | Landin.IR.Less_Or_Equal
                  | Landin.IR.Greater_Than
                  | Landin.IR.Greater_Or_Equal =>
                  declare
                     Kind : constant Landin.Types.Scalar_Name :=
                       Landin.IR.Result_Of
                         (Of_Unit, Item, Operand (1));
                     Held : constant Held_Size := Size_Of (Kind, Facts);
                     Signed : constant Boolean :=
                       Kind in Landin.Types.Integer_Name
                       and then Landin.Types.Is_Signed
                                  (Landin.Types.Integer_Name (Kind));
                     Condition : constant String :=
                       (case Op is
                           when Landin.IR.Equal_To => "sete",
                           when Landin.IR.Not_Equal_To => "setne",
                           when Landin.IR.Less_Than =>
                             (if Signed then "setl" else "setb"),
                           when Landin.IR.Less_Or_Equal =>
                             (if Signed then "setle" else "setbe"),
                           when Landin.IR.Greater_Than =>
                             (if Signed then "setg" else "seta"),
                           when Landin.IR.Greater_Or_Equal =>
                             (if Signed then "setge" else "setae"),
                           when others =>
                             raise Landin.Compiler_Defect
                               with "an unreachable operator case");
                     --  A comparison whose one use is the branch right
                     --  after it leaves its verdict in the flags.
                     Fuses : constant Boolean :=
                       Optimized and then Uses (Positive (Value)) = 1
                       and then Next_Instruction /= Landin.IR.No_Value
                       and then Landin.IR.Op_Of
                         (Of_Unit, Item, Next_Instruction) = Landin.IR.Branch
                       and then Landin.IR.Nth_Operand
                         (Of_Unit, Item, Next_Instruction, 1) = Value;
                     --  So does one whose one use is the choice after it.
                     Feeds_Choice : constant Boolean :=
                       Optimized and then Uses (Positive (Value)) = 1
                       and then Allocation.Flags_Choice
                         (Of_Unit, Item, Value);

                     procedure Ordered_Equal_Branch
                       (Equal, Other : Landin.IR.Block_Id);

                     --  Equality is ZF set with PF clear: an unordered
                     --  pair sets both.
                     procedure Ordered_Equal_Branch
                       (Equal, Other : Landin.IR.Block_Id)
                     is
                        Following : constant Landin.IR.Block_Id :=
                          Current_Block + 1;
                     begin
                        Emit ("jne " & Label (Item, Other));
                        if Equal = Following then
                           Emit ("jp " & Label (Item, Other));
                        else
                           Emit ("jnp " & Label (Item, Equal));
                           if Other /= Following then
                              Emit ("jmp " & Label (Item, Other));
                           end if;
                        end if;
                     end Ordered_Equal_Branch;
                  begin
                     if Kind in Landin.Types.Float_Name and then Feeds_Choice
                     then
                        --  As below: "above" and "above or equal" are
                        --  false for an unordered pair, and less and
                        --  less-or-equal swap their operands to be those.
                        declare
                           Swapped : constant Boolean :=
                             Op in Landin.IR.Less_Than
                                 | Landin.IR.Less_Or_Equal;
                           Left : constant String :=
                             Value_Operand
                               (if Swapped then Operand (2)
                                else Operand (1));
                           Right : constant String :=
                             Value_Operand
                               (if Swapped then Operand (1)
                                else Operand (2));
                        begin
                           if not Is_XMM (Left) then
                              Emit (Float_Move
                                      (Kind = Landin.Types.F32,
                                       Left, "%xmm0"));
                           end if;
                           Emit ((if Kind = Landin.Types.F32
                                  then "ucomiss " else "ucomisd ")
                                 & Right & ", "
                                 & (if Is_XMM (Left) then Left
                                    else "%xmm0"));
                           Choice_Flags := Unbounded.To_Unbounded_String
                             (if Op in Landin.IR.Less_Than
                                     | Landin.IR.Greater_Than
                              then "a" else "ae");
                        end;
                        Fused_Choice := Next_Instruction;
                        return;
                     elsif Kind in Landin.Types.Float_Name and then Fuses then
                        --  D162's comparisons are false for an unordered
                        --  NaN, except inequality.  ucomis sets ZF, PF and
                        --  CF for one, so "above" and "above or equal",
                        --  which need CF clear, are false without a parity
                        --  test, and less and less-or-equal swap their
                        --  operands to be those.  The left operand is
                        --  compared where it lives when that is a register.
                        declare
                           Swapped : constant Boolean :=
                             Op in Landin.IR.Less_Than
                                 | Landin.IR.Less_Or_Equal;
                           Left : constant String :=
                             Value_Operand
                               (if Swapped then Operand (2)
                                else Operand (1));
                           Right : constant String :=
                             Value_Operand
                               (if Swapped then Operand (1)
                                else Operand (2));
                           Yes : constant Landin.IR.Block_Id :=
                             Landin.IR.Target_Of
                               (Of_Unit, Item, Next_Instruction);
                           No : constant Landin.IR.Block_Id :=
                             Landin.IR.Alternative_Of
                               (Of_Unit, Item, Next_Instruction);
                        begin
                           if not Is_XMM (Left) then
                              Emit (Float_Move
                                      (Kind = Landin.Types.F32,
                                       Left, "%xmm0"));
                           end if;
                           Emit ((if Kind = Landin.Types.F32
                                  then "ucomiss " else "ucomisd ")
                                 & Right & ", "
                                 & (if Is_XMM (Left) then Left
                                    else "%xmm0"));
                           case Op is
                              when Landin.IR.Less_Than
                                 | Landin.IR.Greater_Than =>
                                 Conditional_Branch ("a", Yes, No);
                              when Landin.IR.Less_Or_Equal
                                 | Landin.IR.Greater_Or_Equal =>
                                 Conditional_Branch ("ae", Yes, No);
                              when Landin.IR.Equal_To =>
                                 Ordered_Equal_Branch (Yes, No);
                              when Landin.IR.Not_Equal_To =>
                                 Ordered_Equal_Branch (No, Yes);
                              when others =>
                                 raise Compiler_Defect with
                                   "non-comparison in comparison emission";
                           end case;
                        end;
                        Fused_Branch := Next_Instruction;
                        return;
                     elsif Kind in Landin.Types.Float_Name then
                        Emit (Float_Move
                                (Kind = Landin.Types.F32,
                                 Value_Operand (Operand (1)), "%xmm0"));
                        Emit ((if Kind = Landin.Types.F32
                               then "ucomiss " else "ucomisd ")
                              & Value_Operand (Operand (2)) & ", %xmm0");
                        case Op is
                           when Landin.IR.Equal_To =>
                              Emit ("sete %al");
                              Emit ("setnp %cl");
                              Emit ("andb %cl, %al");
                           when Landin.IR.Not_Equal_To =>
                              Emit ("setne %al");
                              Emit ("setp %cl");
                              Emit ("orb %cl, %al");
                           when Landin.IR.Less_Than
                              | Landin.IR.Less_Or_Equal =>
                              Emit
                                ((if Op = Landin.IR.Less_Than
                                  then "setb " else "setbe ") & "%al");
                              Emit ("setnp %cl");
                              Emit ("andb %cl, %al");
                           when Landin.IR.Greater_Than =>
                              Emit ("seta %al");
                           when Landin.IR.Greater_Or_Equal =>
                              Emit ("setae %al");
                           when others =>
                              raise Compiler_Defect with
                                "non-comparison in comparison emission";
                        end case;
                        Emit ("movb %al, " & Value_Operand (Value));
                        return;
                     end if;

                     --  Size and speed compare a left operand held in a
                     --  register where it lives, and a right one that fits
                     --  as its immediate.
                     if Value = Flag_Reader then
                        Flag_Reader := Landin.IR.No_Value;
                     elsif Optimized
                       and then Allocation_Plan.Value
                         (Positive (Operand (1))).Kind = Allocation.GP
                     then
                        Emit ("cmp" & Suffix (Held) & " "
                              & Source_Operand (Operand (2)) & ", "
                              & Value_Operand (Operand (1), Held));
                     else
                        Load_Value (Operand (1));
                        Emit ("cmp" & Suffix (Held) & " "
                              & Source_Operand (Operand (2)) & ", "
                              & Accumulator (Held));
                     end if;
                     if Fuses then
                        Conditional_Branch
                          (Condition (Condition'First + 3 .. Condition'Last),
                           Landin.IR.Target_Of
                             (Of_Unit, Item, Next_Instruction),
                           Landin.IR.Alternative_Of
                             (Of_Unit, Item, Next_Instruction));
                        Fused_Branch := Next_Instruction;
                     elsif Feeds_Choice then
                        Choice_Flags := Unbounded.To_Unbounded_String
                          (Condition (Condition'First + 3 .. Condition'Last));
                        Fused_Choice := Next_Instruction;
                     else
                        Emit (Condition & " %al");
                        Store_Value (Value, "%al");
                     end if;
                  end;

               when Landin.IR.Choose =>
                  --  D338: the false value in the accumulator, replaced
                  --  by the true one when the condition holds.  cmov has
                  --  no immediate and no byte form, so a constant or a
                  --  narrow true value goes through %rcx first; a float
                  --  travels in its bits.  No move touches the flags a
                  --  comparison right before may have left the condition
                  --  in.  A choice of one or zero is the condition itself.
                  declare
                     Condition : constant Landin.IR.Value_Id := Operand (1);
                     If_True : constant Landin.IR.Value_Id := Operand (2);
                     If_False : constant Landin.IR.Value_Id := Operand (3);
                     Kind : constant Landin.Types.Scalar_Name :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                     Held : constant Held_Size := Size_Of_Value (Value);
                     Wide : constant Boolean := Held = Landin.Targets.Byte_8;
                     Fused : constant Boolean := Value = Fused_Choice;
                     Flags : constant String :=
                       (if Fused then Unbounded.To_String (Choice_Flags)
                        else "ne");
                     True_Place : Allocation.Location renames
                       Allocation_Plan.Value (Positive (If_True));

                     function Is_Number
                       (Which : Landin.IR.Value_Id;
                        Of_Value : Landin.Types.Magnitude) return Boolean
                       is (Landin.IR.Op_Of (Of_Unit, Item, Which)
                             = Landin.IR.Number
                           and then Kind in Landin.Types.Integer_Name
                           and then Landin.IR.Number_Of
                             (Of_Unit, Item, Which) = Of_Value
                           and then (Of_Value = 0
                                     or else not Landin.IR.Is_Negated
                                       (Of_Unit, Item, Which)));

                     Counts_Up : constant Boolean :=
                       Is_Number (If_True, 1) and then Is_Number (If_False, 0);
                     Counts_Down : constant Boolean :=
                       Is_Number (If_True, 0) and then Is_Number (If_False, 1);

                     --  D4500: the condition under which the choice is one.
                     Holds : constant String :=
                       (if Counts_Up then Flags
                        else Inverse_Condition (Flags));
                     --  The update right after a fused choice of one or
                     --  zero that is its one use, when the update cannot
                     --  trap, has a word or doubleword register to live in,
                     --  and its other operand is no constant; No_Value
                     --  otherwise.
                     function Increment return Landin.IR.Value_Id;

                     function Increment return Landin.IR.Value_Id is
                        Sum : constant Landin.IR.Value_Id := Next_Instruction;
                     begin
                        if not Optimized or else not Fused
                          or else not (Counts_Up or else Counts_Down)
                          or else Holds not in "ae" | "b"
                          or else Uses (Positive (Value)) /= 1
                          or else Sum = Landin.IR.No_Value
                        then
                           return Landin.IR.No_Value;
                        end if;
                        if not (Landin.IR.Op_Of (Of_Unit, Item, Sum)
                                  = Landin.IR.Wrapping_Add
                                or else
                                  (Holds = "b"
                                   and then Landin.IR.Op_Of
                                     (Of_Unit, Item, Sum)
                                     = Landin.IR.Wrapping_Subtract
                                   and then Landin.IR.Nth_Operand
                                     (Of_Unit, Item, Sum, 2) = Value)
                                or else
                                  (Landin.IR.Op_Of (Of_Unit, Item, Sum)
                                     = Landin.IR.Add
                                   and then Landin.IR.Is_Unchecked
                                     (Of_Unit, Item, Sum)))
                          or else
                            (Landin.IR.Nth_Operand (Of_Unit, Item, Sum, 1)
                               = Value)
                            = (Landin.IR.Nth_Operand (Of_Unit, Item, Sum, 2)
                                 = Value)
                          or else Size_Of_Value (Sum)
                            not in Landin.Targets.Byte_4
                                 | Landin.Targets.Byte_8
                          or else Allocation_Plan.Value (Positive (Sum)).Kind
                            /= Allocation.GP
                        then
                           return Landin.IR.No_Value;
                        end if;
                        declare
                           Other : constant Landin.IR.Value_Id :=
                             Landin.IR.Nth_Operand
                               (Of_Unit, Item, Sum,
                                (if Landin.IR.Nth_Operand
                                      (Of_Unit, Item, Sum, 1) = Value
                                 then 2 else 1));
                        begin
                           return
                             (if Landin.IR.Op_Of (Of_Unit, Item, Other)
                                   = Landin.IR.Number
                                or else Allocation_Plan.Value
                                  (Positive (Other)).Kind
                                  not in Allocation.GP | Allocation.Stack
                              then Landin.IR.No_Value else Sum);
                        end;
                     end Increment;

                     Sum : constant Landin.IR.Value_Id := Increment;
                  begin
                     if Sum /= Landin.IR.No_Value then
                        --  D4500: the sum is the other addend plus one less
                        --  the carry, `sbb $-1`, when the choice is one on
                        --  a clear carry, and plus the carry, `adc $0`,
                        --  when it is one on a set carry.  The move that
                        --  first carries the addend into the sum's register
                        --  leaves the flags as they were.
                        declare
                           Width : constant Held_Size := Size_Of_Value (Sum);
                           Other : constant Landin.IR.Value_Id :=
                             Landin.IR.Nth_Operand
                               (Of_Unit, Item, Sum,
                                (if Landin.IR.Nth_Operand
                                      (Of_Unit, Item, Sum, 1) = Value
                                 then 2 else 1));
                           Into : constant String := Value_Operand (Sum);
                        begin
                           Carry (Width, Source_Operand (Other), Into);
                           --  Subtracting the borrow takes sbb $0.
                           Emit ((if Holds = "ae"
                                    or else Landin.IR.Op_Of
                                      (Of_Unit, Item, Sum)
                                      = Landin.IR.Wrapping_Subtract
                                  then "sbb" else "adc")
                                 & Suffix (Width)
                                 & (if Holds = "ae" then " $-1, " else " $0, ")
                                 & Into);
                        end;
                        Fused_Increment := Sum;
                        return;
                     end if;
                     if Optimized and then (Counts_Up or else Counts_Down)
                     then
                        declare
                           --  D2574: the zero extension writes the choice's
                           --  own register when it has one, at 32 bits,
                           --  which clears the rest of it: no move after.
                           In_Register : constant Boolean :=
                             Allocation_Plan.Value (Positive (Value)).Kind
                               = Allocation.GP;
                           Into : constant String :=
                             (if In_Register
                              then Allocation.Name
                                (Allocation_Plan.Value
                                   (Positive (Value)).Register,
                                 Landin.Targets.Byte_4)
                              else "%eax");
                        begin
                           if Fused then
                              Emit ("set"
                                    & (if Counts_Up then Flags
                                       else Inverse_Condition (Flags))
                                    & " %al");
                              Emit ("movzbl %al, " & Into);
                           else
                              Emit ("movzbl " & Value_Operand (Condition)
                                    & ", " & Into);
                              if Counts_Down then
                                 Emit ("xorl $1, " & Into);
                              end if;
                           end if;
                           if not In_Register then
                              Store_Value (Value, Accumulator (Held));
                           end if;
                        end;
                        return;
                     end if;
                     Load_Value (If_False);
                     declare
                        Direct : constant Boolean :=
                          Held >= Landin.Targets.Byte_4
                          and then True_Place.Kind
                            in Allocation.GP | Allocation.Stack;
                        Other : constant String :=
                          (if Direct then Value_Operand (If_True)
                           elsif Wide then "%rcx" else "%ecx");
                     begin
                        if not Direct then
                           if True_Place.Kind = Allocation.SSE then
                              Emit ((if Wide then "movq " else "movd ")
                                    & Value_Operand (If_True) & ", "
                                    & Other);
                           else
                              Emit (Move
                                (Held, Source_Operand (If_True),
                                 (case Held is
                                     when Landin.Targets.Byte_1 => "%cl",
                                     when Landin.Targets.Byte_2 => "%cx",
                                     when Landin.Targets.Byte_4 => "%ecx",
                                     when Landin.Targets.Byte_8 => "%rcx")));
                           end if;
                        end if;
                        if not Fused then
                           Emit ("cmpb $0, " & Value_Operand (Condition));
                        end if;
                        Emit ("cmov" & Flags & " " & Other & ", "
                              & (if Wide then "%rax" else "%eax"));
                     end;
                     Store_Value (Value, Accumulator (Held));
                  end;

               when Landin.IR.Failure_Test =>
                  declare
                     Status : constant String :=
                       (if Operand (1) = Status_Load then "%r10d"
                        else Value_Operand (Operand (1)));
                  begin
                     --  A status in a register is tested against itself,
                     --  which encodes shorter than a comparison with zero.
                     if Is_Register (Status) then
                        Emit ("testl " & Status & ", " & Status);
                     else
                        Emit ("cmpl $0, " & Status);
                     end if;
                     --  A test whose one use is the branch right after it,
                     --  as lowering makes every call's, leaves its verdict
                     --  in the flags, as a comparison does.
                     if Optimized and then Uses (Positive (Value)) = 1
                       and then Next_Instruction /= Landin.IR.No_Value
                       and then Landin.IR.Op_Of
                         (Of_Unit, Item, Next_Instruction) = Landin.IR.Branch
                       and then Landin.IR.Nth_Operand
                         (Of_Unit, Item, Next_Instruction, 1) = Value
                     then
                        Conditional_Branch
                          ("ne",
                           Landin.IR.Target_Of
                             (Of_Unit, Item, Next_Instruction),
                           Landin.IR.Alternative_Of
                             (Of_Unit, Item, Next_Instruction));
                        Fused_Branch := Next_Instruction;
                     else
                        Emit ("setne %al");
                        Emit ("movb %al, " & Value_Operand (Value));
                     end if;
                  end;

               when Landin.IR.Function_Address =>
                  declare
                     Callee : constant Landin.IR.Item_Id :=
                       Landin.IR.Callee_Of (Of_Unit, Item, Value);
                     Imported : constant Boolean :=
                       Landin.IR.Is_External (Of_Unit, Callee);
                  begin
                     --  A PIE cannot use a PC32 address relocation to an
                     --  imported definition. The GOT supplies its address.
                     --  COFF has no GOT, and Clang assembles `@GOTPCREL`
                     --  there as a plain load from the function, which
                     --  read its first instructions as the address
                     --  (D2471): the import's address is its `__imp_`
                     --  pointer, which a DLL's import fills and the
                     --  MinGW link makes for a definition it links in,
                     --  as arm64's COFF address takes it.
                     if Imported and then COFF then
                        --  A quoted name keeps the prefix inside its quotes.
                        declare
                           Name : constant String := Symbol (Callee);
                        begin
                           Emit ("movq "
                                 & (if Name (Name'First) = '"'
                                    then """__imp_"
                                      & Name (Name'First + 1 .. Name'Last)
                                    else "__imp_" & Name)
                                 & "(%rip), %rax");
                        end;
                     else
                        Emit
                          ((if Imported then "movq " else "leaq ")
                           & Symbol (Callee)
                           & (if Imported then "@GOTPCREL" else "")
                           & "(%rip), %rax");
                     end if;
                  end;
                  Emit ("movq %rax, " & Value_Operand (Value));

               when Landin.IR.Evidence_Address =>
                  Emit
                    ("leaq "
                     & Evidence_Symbol
                         (Landin.IR.Evidence_Of (Of_Unit, Item, Value))
                     & "(%rip), %rax");
                  Emit ("movq %rax, " & Value_Operand (Value));

               when Landin.IR.Evidence_Function =>
                  declare
                     Which : constant Natural :=
                       Landin.IR.Evidence_Entry_Of (Of_Unit, Item, Value);
                     Offset : constant Landin.Targets.Byte_Count :=
                       Landin.Targets.Evidence_Function_Offset
                         (Facts, Positive (Which));
                  begin
                     Emit ("movq " & Value_Operand (Operand (1)) & ", %rax");
                     if Landin.IR.Evidence_Is_Erased
                       (Of_Unit, Landin.IR.Evidence_Of (Of_Unit, Item, Value))
                     then
                        --  The saved descriptor is data then table. The
                        --  paired self projection reads this same snapshot.
                        Emit ("movq 8(%rax), %rax");
                     end if;
                     Emit
                       ("movq "
                        & Trimmed
                            (Landin.Targets.Byte_Count'Image (Offset))
                        & "(%rax), %rax");
                     Emit ("movq %rax, " & Value_Operand (Value));
                  end;

               when Landin.IR.Evidence_Parent =>
                  declare
                     Witness : constant Landin.IR.Evidence_Id :=
                       Landin.IR.Evidence_Of (Of_Unit, Item, Value);
                     Offset : constant Landin.Targets.Byte_Count :=
                       Landin.Targets.Evidence_Function_Offset
                         (Facts,
                          Landin.IR.Evidence_Entry_Count (Of_Unit, Witness)
                          + Landin.IR.Evidence_Entry_Of
                              (Of_Unit, Item, Value));
                  begin
                     Emit ("movq " & Value_Operand (Operand (1)) & ", %rax");
                     Emit
                       ("movq "
                        & Trimmed
                            (Landin.Targets.Byte_Count'Image (Offset))
                        & "(%rax), %rax");
                     Emit ("movq %rax, " & Value_Operand (Value));
                  end;

               when Landin.IR.Evidence_Self =>
                  declare
                     Receiver : constant Landin.IR.Value_Id :=
                       Landin.IR.Nth_Operand
                         (Of_Unit, Item, Operand (1), 1);
                  begin
                     Emit ("movq " & Value_Operand (Receiver) & ", %rax");
                     Emit ("movq (%rax), %rax");
                     Emit ("movq %rax, " & Value_Operand (Value));
                  end;

               when Landin.IR.Call | Landin.IR.Indirect_Call =>
                  if (if Op = Landin.IR.Indirect_Call
                      then Landin.IR.Signature_Uses_C_ABI
                        (Of_Unit,
                         Landin.IR.Call_Signature (Of_Unit, Item, Value))
                      else Is_C_Item
                        (Landin.IR.Callee_Of (Of_Unit, Item, Value)))
                  then
                     Emit_C_Call (Value);
                     return;
                  end if;
                  --  [1920] names every parameter once and in order, so the
                  --  operands are already the argument list.  The first six
                  --  scalars fill the internal convention's integer
                  --  registers; each later scalar occupies an eight-byte
                  --  stack slot, in source order from the current `%rsp`.
                  --  Round the whole outgoing run to the target's stack
                  --  alignment, keeping the call boundary aligned without
                  --  making padding part of the argument run.  A `-> none`
                  --  callee defines nothing, and [1930] says there is no
                  --  result there to store.
                  declare
                     Gives : constant Landin.Types.Type_Kind :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                     Indirect : constant Boolean :=
                       Landin.IR.Op_Of (Of_Unit, Item, Value)
                         = Landin.IR.Indirect_Call;
                     Callee : constant Landin.IR.Item_Id :=
                       (if Indirect then Landin.IR.No_Item
                        else Landin.IR.Callee_Of
                          (Of_Unit, Item, Value));
                     Offset : constant Natural :=
                       (if Indirect then 1 else 0);
                     --  A C callee reads a narrow integer argument as the
                     --  32-bit register: GCC and Clang assume the caller
                     --  extended it, and passing only the low byte left the
                     --  upper bits to chance.  The internal
                     --  convention keeps the exact width for Landin callees,
                     --  which copy the width they declared.
                     External : constant Boolean :=
                       not Indirect
                       and then Landin.IR.Is_External (Of_Unit, Callee);
                     Count : constant Natural :=
                       Landin.IR.Operand_Count (Of_Unit, Item, Value) - Offset;

                     function Extension
                       (Argument : Landin.IR.Value_Id;
                        Held     : Held_Size;
                        Wide     : Held_Size) return String;

                     function Extension
                       (Argument : Landin.IR.Value_Id;
                        Held     : Held_Size;
                        Wide     : Held_Size) return String
                     is
                        Signed : constant Boolean :=
                          Landin.IR.Result_Of (Of_Unit, Item, Argument)
                            in Landin.Types.I8 | Landin.Types.I16;
                     begin
                        return "mov" & (if Signed then "s" else "z")
                          & Suffix (Held) & Suffix (Wide);
                     end Extension;
                     Stack_Bytes : constant Landin.Targets.Byte_Count :=
                       Native_Argument_Bytes (Count, Facts);
                  begin
                     Reserve_Stack
                       (Stack_Bytes, "call_"
                        & Trimmed (Landin.IR.Value_Id'Image (Value)));

                     for Index in 1 .. Count loop
                        declare
                           Argument : constant Landin.IR.Value_Id :=
                             Operand (Index + Offset);
                           Held : constant Held_Size :=
                             Size_Of_Value (Argument);
                           Narrow : constant Boolean :=
                             External
                             and then Held in Landin.Targets.Byte_1
                                              | Landin.Targets.Byte_2;
                        begin
                           if Index <= Register_Arguments then
                              if Narrow then
                                 Emit (Extension
                                         (Argument, Held,
                                          Landin.Targets.Byte_4)
                                       & " " & Value_Operand (Argument) & ", "
                                       & Argument_Register
                                           (Index, Landin.Targets.Byte_4));
                              else
                                 Emit ("mov" & Suffix (Held) & " "
                                       & Value_Operand (Argument) & ", "
                                       & Argument_Register (Index, Held));
                              end if;
                           elsif Narrow then
                              Emit (Extension
                                      (Argument, Held, Landin.Targets.Byte_8)
                                    & " " & Value_Operand (Argument)
                                    & ", %rax");
                              Emit ("movq %rax, "
                                    & Trimmed
                                        (Landin.Targets.Byte_Count'Image
                                           (Landin.Targets.Byte_Count
                                              (Index - Register_Arguments - 1)
                                            * Stack_Argument_Bytes))
                                    & "(%rsp)");
                           else
                              Carry
                                (Held, Value_Operand (Argument),
                                 Trimmed
                                   (Landin.Targets.Byte_Count'Image
                                      (Landin.Targets.Byte_Count
                                         (Index - Register_Arguments - 1)
                                       * Stack_Argument_Bytes))
                                 & "(%rsp)");
                           end if;
                        end;
                     end loop;

                     if Indirect then
                        Emit ("call *" & Value_Operand (Operand (1)));
                     else
                        Emit ("call " & Symbol (Callee));
                     end if;

                     if Landin.IR.Failure_Slot_Of
                          (Of_Unit, Item, Value) /= Landin.IR.No_Slot
                     then
                        Emit
                          ("movl %r10d, "
                           & Slot_Cell
                               (Landin.IR.Failure_Slot_Of
                                  (Of_Unit, Item, Value)));
                     end if;

                     if Stack_Bytes > 0 then
                        if Clears_Frame (Of_Unit, Meanings, Names, Item) then
                           Emit ("xorl %edx, %edx");
                           for I in 1 .. Stack_Bytes / 8 loop
                              Emit ("movq %rdx, " & Trimmed
                                (Landin.Targets.Byte_Count'Image
                                  ((I - 1) * 8)) & "(%rsp)");
                           end loop;
                        end if;
                        Emit ("addq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image
                                     (Stack_Bytes))
                              & ", %rsp");
                     end if;

                     if Gives in Landin.Types.Scalar_Name then
                        declare
                           Held : constant Held_Size :=
                             Size_Of (Gives, Facts);
                        begin
                           if Allocation_Plan.Value (Positive (Value)).Kind
                             = Allocation.SSE
                           then
                              Store_Value (Value, Accumulator (Held));
                           else
                              Emit ("mov" & Suffix (Held) & " "
                                    & Accumulator (Held) & ", "
                                    & Value_Operand (Value));
                           end if;
                        end;
                     end if;
                  end;

               when Landin.IR.Jump =>
                  if not Optimized or else Landin.IR.Target_Of
                    (Of_Unit, Item, Value) /= Current_Block + 1
                  then
                     Emit ("jmp " & Label
                       (Item, Landin.IR.Target_Of (Of_Unit, Item, Value)));
                  end if;

               when Landin.IR.Branch =>
                  if Value /= Fused_Branch then
                     --  A bool is a byte, and zero is [1870]'s false.
                     Emit ("cmpb $0, " & Value_Operand (Operand (1)));
                     Conditional_Branch
                       ("ne", Landin.IR.Target_Of (Of_Unit, Item, Value),
                        Landin.IR.Alternative_Of (Of_Unit, Item, Value));
                  end if;

               when Landin.IR.Leave =>
                  if Is_C_Item (Item) then
                     Emit_C_Result (Value);
                     Emit_Epilogue (Value);
                     return;
                  end if;
                  --  [1810]'s return carries what the named return place
                  --  held; a `-> none` routine carries nothing.
                  if Result in Landin.Types.Scalar_Name then
                     Load_Value (Operand (1));
                  elsif Result in Landin.Types.Aggregate
                                   | Landin.Types.Fixed_Array
                  then
                     declare
                        Return_Address : constant Landin.IR.Slot_Id :=
                          Landin.IR.Nth_Parameter (Of_Unit, Item, 1);
                        Return_Value : constant Landin.IR.Slot_Id :=
                          Landin.IR.Result_Slot (Of_Unit, Item);
                        Bytes : constant Landin.Targets.Byte_Count :=
                          Whole_Clear_Extent
                            ((Kind => Landin.IR.Frame_Slot,
                              Slot => Return_Value), 0,
                             Landin.IR.No_Path_Steps);
                     begin
                        Emit ("movq " & Slot_Cell (Return_Address)
                              & ", %rdi");
                        Storage_Address
                          ((Kind => Landin.IR.Frame_Slot,
                            Slot => Return_Value), 0, "%rsi");
                        if Speed_Unrolled (Bytes) then
                           Emit_Small_Copy
                             (Bytes,
                              Part_Alignment
                                ((Kind => Landin.IR.Frame_Slot,
                                  Slot => Return_Value),
                                 0, Landin.IR.No_Path_Steps));
                        else
                           Emit
                             ("movabsq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image (Bytes))
                              & ", %rcx");
                           Emit ("cld");
                           Emit ("rep movsb");
                        end if;
                        Emit ("movq " & Slot_Cell (Return_Address)
                              & ", %rax");
                     end;
                  end if;

                  if Landin.IR.Signature_Of (Of_Unit, Item)
                       /= Landin.IR.No_Signature
                    and then Landin.IR.Signature_Errors
                      (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item))
                        /= Landin.IR.No_Atom_Set
                  then
                     Emit ("xorl %r10d, %r10d");
                  end if;
                  Emit_Epilogue (Value);

               when Landin.IR.Halt =>
                  Emit_Panic;

               when Landin.IR.Fail =>
                  Emit ("movl " & Value_Operand (Operand (1)) & ", %r10d");
                  if Clears_Frame (Of_Unit, Meanings, Names, Item) then
                     Emit ("xorl %eax, %eax");
                  end if;
                  Emit_Epilogue (Value);
            end case;
            declare
               Atoms : constant Landin.IR.Atom_Set_Id :=
                 Landin.IR.Atom_Set_Of (Of_Unit, Item, Value);
            begin
               if Landin.IR.Validates_Atoms (Of_Unit, Item, Value)
                 and then not
                   (Optimized and then Proven (Positive (Value)) = 1)
               then
                  declare
                     Done : constant String := Value_Label (Value) & "_valid";
                  begin
                     if Landin.IR.Admits_Reserved_Zero
                       (Of_Unit, Item, Value)
                     then
                        Emit ("cmpl $0, " & Value_Operand (Value));
                        Emit ("je " & Done);
                     end if;
                     declare
                        Runs : constant Code_Runs :=
                          Runs_Of (Of_Unit, Atoms_Ranked, Atoms);
                     begin
                        --  A code outside the last run fails, so a valid
                        --  code there falls through to the load's use.
                        for Index in Runs'Range loop
                           declare
                              Run : constant Code_Run := Runs (Index);
                              Next : constant String :=
                                Done & "_" & Trimmed (Positive'Image (Index));
                              Last : constant Boolean := Index = Runs'Last;
                           begin
                              if Run.Low = Run.High then
                                 Emit ("cmpl $" & Trimmed
                                   (Positive'Image (Run.Low))
                                   & ", " & Value_Operand (Value));
                                 if Last then
                                    Trap_On
                                      ("jne", Landin.Panics.Bad_Conversion);
                                 else
                                    Emit ("je " & Done);
                                 end if;
                              else
                                 Emit ("cmpl $" & Trimmed
                                   (Positive'Image (Run.Low))
                                   & ", " & Value_Operand (Value));
                                 if Last then
                                    Trap_On
                                      ("jb", Landin.Panics.Bad_Conversion);
                                 else
                                    Emit ("jb " & Next);
                                 end if;
                                 Emit ("cmpl $" & Trimmed
                                   (Positive'Image (Run.High))
                                   & ", " & Value_Operand (Value));
                                 if Last then
                                    Trap_On
                                      ("ja", Landin.Panics.Bad_Conversion);
                                 else
                                    Emit ("jbe " & Done);
                                    Put (Next & ":");
                                 end if;
                              end if;
                           end;
                        end loop;
                        if Runs'Length = 0 then
                           Emit_Panic (Landin.Panics.Bad_Conversion);
                        end if;
                     end;
                     Put (Done & ":");
                  end;
               end if;
            end;
         end Emit_Instruction;

      begin
         for Block in 1 .. Landin.IR.Block_Count (Of_Unit, Item) loop
            for Position in 1 .. Landin.IR.Length
              (Of_Unit, Item, Landin.IR.Block_Id (Block))
            loop
               declare
                  Value : constant Landin.IR.Value_Id := Landin.IR.Nth_Value
                    (Of_Unit, Item, Landin.IR.Block_Id (Block), Position);
               begin
                  if Landin.IR.Op_Of (Of_Unit, Item, Value) in
                    Landin.IR.Leave | Landin.IR.Fail
                  then
                     Exit_Count := Exit_Count + 1;
                  end if;
               end;
            end loop;
         end loop;

         if Is_Exported_Item (Item) then
            Put (Character'Val (9) & ".globl " & Symbol (Item));
         end if;

         Put_Directive (Function_Type (Symbol (Item)));
         Put (Symbol (Item) & ":");
         Machine.Start
           (Streams (Positive (Item)), Shareable (Positive (Item)));
         Capturing := Item;
         if Debug /= null then
            if COFF then
               Put (Codeview.Function_Id (Item));
               for Copy in 1 .. Landin.IR.Inline_Site_Count (Of_Unit, Item)
               loop
                  Put (Codeview.Inline_Site_Id
                    (Debug.all, Of_Unit, Item, Copy));
               end loop;
            end if;
            Put (Dwarf.Label_Name (Local_Prefix, "begin", Item) & ":");
            Put (Line_Of
              (Item, Landin.IR.Origin_Of (Of_Unit, Item)));
            if CFI then
               Emit (".cfi_startproc");
            end if;
         end if;

         --  A naked routine is its text and nothing else: no frame record
         --  and no saved register.  It is a process's own entry, which no
         --  caller entered, so its return address is undefined; text that
         --  falls off its end traps.
         if Landin.IR.Signature_Machine
           (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item))
             = Landin.Machine.Naked_Routine
         then
            if CFI then
               Emit (".cfi_undefined %rip");
            end if;
            for Position in 1 .. Landin.IR.Length (Of_Unit, Item, 1) loop
               declare
                  Value : constant Landin.IR.Value_Id :=
                    Landin.IR.Nth_Value (Of_Unit, Item, 1, Position);
               begin
                  if Debug /= null then
                     Put (Dwarf.Label_Name
                       (Local_Prefix, "value", Item, Natural (Value)) & ":");
                     Put (Line_Of
                       (Item, Landin.IR.Origin_Of
                          (Of_Unit, Item, Value)));
                  end if;
                  if Landin.IR.Op_Of (Of_Unit, Item, Value)
                    = Landin.IR.Assembly
                  then
                     Emit_Naked_Text
                       (Landin.Source.Names.Spelling
                          (Names, Landin.IR.Assembly_Text
                             (Of_Unit, Item, Value)));
                  end if;
                  if Debug /= null then
                     Put (Dwarf.Label_Name
                       (Local_Prefix, "after", Item, Natural (Value)) & ":");
                  end if;
               end;
            end loop;
            Emit_Verbatim ("ud2");
            if Debug /= null then
               Put (Dwarf.Label_Name (Local_Prefix, "end", Item) & ":");
               if CFI then
                  Emit (".cfi_endproc");
               end if;
            end if;
            Flush_Held;
            Capturing := Landin.IR.No_Item;
            Statistics (Positive (Item)) :=
              (Item => Item, Naked => True, others => <>);
            Put_Directive (Size_To_Here (Symbol (Item)));
            return;
         end if;

         --  [1550]'s frame pointer, set up before anything reads a cell.
         --  On Windows the unwind table describes the frame record and no
         --  more: whatever the routine reserves or saves after it, the
         --  frame pointer recovers the caller's stack pointer, and no
         --  exception unwinds through a Landin frame to need a register
         --  the frame saved.
         if COFF then
            Emit (".seh_proc " & Symbol (Item));
         end if;
         Emit ("pushq %rbp");
         if CFI then
            Emit (".cfi_def_cfa_offset 16");
            Emit (".cfi_offset %rbp, -16");
         end if;
         if COFF then
            Emit (".seh_pushreg %rbp");
         end if;
         Emit ("movq %rsp, %rbp");
         if CFI then
            Emit (".cfi_def_cfa_register %rbp");
         end if;
         if COFF then
            Emit (".seh_setframe %rbp, 0");
            Emit (".seh_endprologue");
         end if;

         --  The hosted entry keeps its source-level no-argument shape.  The
         --  frame-pointer push aligned the stack for this C call, before any
         --  body code can clobber argc, argv and envp in rdi, rsi and rdx.
         --  C-owned startup calls the same initializer explicitly; ordinary
         --  exports and callbacks never do.
         --  D5155: the level check runs before anything the level could
         --  have reached, the initializer among it.  argc, argv and envp
         --  are kept on the frame across it; four words keep the stack as
         --  aligned as the frame pointer's push left it.
         if Item = Hosted_Entry and then Level_Check /= Landin.IR.No_Item then
            Emit ("pushq %rdi");
            Emit ("pushq %rsi");
            Emit ("pushq %rdx");
            Emit ("subq $8, %rsp");
            Emit ("call " & Symbol (Level_Check));
            Emit ("addq $8, %rsp");
            Emit ("popq %rdx");
            Emit ("popq %rsi");
            Emit ("popq %rdi");
         end if;
         if Item = Hosted_Entry and then Initializer /= Landin.IR.No_Item then
            Emit ("call " & Symbol (Initializer));
         end if;

         --  D471: the frame is checked against the current stack's limit
         --  before it is reserved, unless the routine calls nothing and
         --  its frame is one the margin pays for.  The selected handler is
         --  not checked: it stores zero in the cell, so that it and what
         --  it calls run on what a failed check left, without a check
         --  that would enter it again.
         if Checks then
            if Panic /= null and then Item = Landin.Panics.Handler (Panic.all)
            then
               if Windows_Threads then
                  Thread_Base ("%r11");
               end if;
               Emit ("movq $0, " & Limit_Cell);
            elsif not Landin.Backend.Call_Free (Of_Unit, Item)
              or else Extent (Layout) > Unchecked_Bytes
            then
               Check_Limit (Extent (Layout));
            end if;
         end if;
         Reserve_Stack (Extent (Layout), "frame");
         if Panic /= null and then Item = Landin.Panics.Handler (Panic.all)
         then
            Emit ("movl $1, %eax");
            Emit ("xchgl %eax, " & Local_Prefix
              & "landin_panic_active(%rip)");
            Emit ("testl %eax, %eax");
            Emit ("jz " & Label (Item, 1) & "_panic_first");
            Emit ("ud2");
            Put (Label (Item, 1) & "_panic_first:");
         end if;

         --  Windows x64 preserves RDI, RSI and XMM6 to XMM15 across a
         --  call, which the native convention does not: a routine C calls
         --  keeps them below its frame, and its teardown puts them back.
         if Keeps_Win64_Registers (Item) then
            Reserve_Stack (Win64_Save_Bytes, "win64_saves");
            Emit ("movq %rdi, 0(%rsp)");
            Emit ("movq %rsi, 8(%rsp)");
            for Index in 6 .. 15 loop
               Emit ("movups %xmm" & Trimmed (Natural'Image (Index)) & ", "
                     & Trimmed (Natural'Image (16 * (Index - 5)))
                     & "(%rsp)");
            end loop;
         end if;

         for Register in Allocation.Saved_Register loop
            if Allocation_Plan.Used (Register) then
               Emit ("movq "
                     & Allocation.Name (Register, Landin.Targets.Byte_8)
                     & ", " & Cell (Save_Offset
                       (Layout, Allocation.Save_Index
                          (Allocation_Plan, Register))));
               if CFI then
                  Emit (".cfi_offset " & Trimmed (Natural'Image
                    (Dwarf.Register_Number (Register))) & ", -"
                    & Trimmed (Landin.Targets.Byte_Count'Image
                      (Save_Offset (Layout, Allocation.Save_Index
                        (Allocation_Plan, Register)) + 16)));
               end if;
            end if;
         end loop;

         if Is_C_Item (Item) then
            Emit_C_Entry;
         else
            --  A scalar parameter is copied directly into its slot.  D94's
            --  aggregate argument transports an address in the same position;
            --  preserve every such address before any byte copy clobbers the
            --  integer argument registers, then copy into the parameter's own
            --  aggregate frame slot.  The copy is what keeps `in` by value.
            for Index in 1 .. Landin.IR.Parameter_Count (Of_Unit, Item) loop
               declare
                  Slot : constant Landin.IR.Slot_Id :=
                    Landin.IR.Nth_Parameter (Of_Unit, Item, Index);
               begin
                  if not Landin.IR.Is_Aggregate (Of_Unit, Item, Slot)
                    and then not Landin.IR.Is_Array (Of_Unit, Item, Slot)
                  then
                     declare
                        Held : constant Held_Size := Size_Of_Slot (Slot);
                     begin
                        if Index <= Register_Arguments and then Optimized
                        then
                           --  Nothing when the slot is held where it
                           --  arrives; a float slot in an XMM register.
                           Carry
                             (Held, Argument_Register (Index, Held),
                              Slot_Cell (Slot));
                        elsif Index <= Register_Arguments then
                           Emit ("mov" & Suffix (Held) & " "
                                 & Argument_Register (Index, Held) & ", "
                                 & Slot_Cell (Slot));
                        else
                           Carry
                             (Held,
                              Trimmed
                                (Landin.Targets.Byte_Count'Image
                                   (16 + Landin.Targets.Byte_Count
                                           (Index - Register_Arguments - 1)
                                         * Stack_Argument_Bytes))
                              & "(%rbp)",
                              Slot_Cell (Slot));
                        end if;
                     end;
                  end if;
               end;
            end loop;

            for Index in 1 .. Landin.IR.Parameter_Count (Of_Unit, Item) loop
               declare
                  Slot : constant Landin.IR.Slot_Id :=
                    Landin.IR.Nth_Parameter (Of_Unit, Item, Index);
               begin
                  if Landin.IR.Is_Aggregate (Of_Unit, Item, Slot)
                    or else Landin.IR.Is_Array (Of_Unit, Item, Slot)
                  then
                     Pushed_Arguments := Pushed_Arguments + 8;
                     Deepest_Area := Landin.Targets.Byte_Count'Max
                       (Deepest_Area, Pushed_Arguments);
                     if Index <= Register_Arguments then
                        Emit
                          ("pushq "
                           & Argument_Register (Index, Landin.Targets.Byte_8));
                     else
                        Emit
                          ("pushq "
                           & Trimmed
                               (Landin.Targets.Byte_Count'Image
                                  (16 + Landin.Targets.Byte_Count
                                          (Index - Register_Arguments - 1)
                                        * Stack_Argument_Bytes))
                           & "(%rbp)");
                     end if;
                  end if;
               end;
            end loop;

            for Index in reverse
              1 .. Landin.IR.Parameter_Count (Of_Unit, Item)
            loop
               declare
                  Slot : constant Landin.IR.Slot_Id :=
                    Landin.IR.Nth_Parameter (Of_Unit, Item, Index);
               begin
                  if Landin.IR.Is_Aggregate (Of_Unit, Item, Slot)
                    or else Landin.IR.Is_Array (Of_Unit, Item, Slot)
                  then
                     declare
                        Bytes : Landin.Targets.Byte_Count;
                        Alignment : Landin.Targets.Byte_Alignment;
                        Zero_Label : constant String := Label (Item, 1)
                          & "_zero_arg_" & Trimmed (Natural'Image (Index));
                        Done_Label : constant String := Zero_Label & "_done";
                     begin
                        if Landin.IR.Is_Aggregate (Of_Unit, Item, Slot) then
                           Landin.Backend.Aggregate_Extent
                             (Of_Unit, Item, Slot, Facts, Bytes, Alignment);
                        else
                           Landin.Backend.Field_Extent
                             (Of_Unit,
                              Landin.IR.Whole_Slot_Array_Shape
                                (Of_Unit, Item, Slot),
                              Facts, Bytes, Alignment);
                        end if;
                        Emit ("popq %rsi");
                        Storage_Address
                          ((Kind => Landin.IR.Frame_Slot, Slot => Slot),
                           0, "%rdi");
                        Emit ("testq %rsi, %rsi");
                        Emit ("jz " & Zero_Label);
                        if Bytes <= Unrolled_Transfer
                          or else Speed_Unrolled (Bytes)
                        then
                           Move_Unrolled (Bytes, Copy => True,
                                          Alignment => Alignment);
                        else
                           Emit
                             ("movabsq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image (Bytes))
                              & ", %rcx");
                           Emit ("cld");
                           Emit ("rep movsb");
                        end if;
                        Emit ("jmp " & Done_Label);
                        Put (Zero_Label & ":");
                        Emit ("xorl %eax, %eax");
                        if Bytes <= Unrolled_Transfer
                          or else Speed_Unrolled (Bytes)
                        then
                           Move_Unrolled (Bytes, Copy => False);
                        else
                           Emit
                             ("movabsq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image (Bytes))
                              & ", %rcx");
                           Emit ("cld");
                           Emit ("rep stosb");
                        end if;
                        Put (Done_Label & ":");
                     end;
                  end if;
               end;
            end loop;

            --  Landin.IR.In_Place's parameter is an address slot, stored
            --  above like a scalar, through which the body reads its
            --  caller's storage.  D97's zero carrier still clears the
            --  parameter's own home, which the parameter then addresses.
            for Index in 1 .. Landin.IR.Parameter_Count (Of_Unit, Item) loop
               declare
                  Slot : constant Landin.IR.Slot_Id :=
                    Landin.IR.Nth_Parameter (Of_Unit, Item, Index);
                  Home : constant Landin.IR.Slot_Id :=
                    Landin.IR.In_Place_Home (Of_Unit, Item, Slot);
               begin
                  if Home /= Landin.IR.No_Slot then
                     declare
                        Bytes : Landin.Targets.Byte_Count;
                        Alignment : Landin.Targets.Byte_Alignment;
                        Done_Label : constant String := Label (Item, 1)
                          & "_zero_arg_" & Trimmed (Natural'Image (Index))
                          & "_done";
                        Held : constant String := Slot_Cell (Slot);
                     begin
                        if Landin.IR.Is_Aggregate (Of_Unit, Item, Home) then
                           Landin.Backend.Aggregate_Extent
                             (Of_Unit, Item, Home, Facts, Bytes, Alignment);
                        else
                           Landin.Backend.Field_Extent
                             (Of_Unit,
                              Landin.IR.Whole_Slot_Array_Shape
                                (Of_Unit, Item, Home),
                              Facts, Bytes, Alignment);
                        end if;
                        if Allocation_Plan.Slot (Positive (Slot)).Kind
                          = Allocation.GP
                        then
                           Emit ("testq " & Held & ", " & Held);
                        else
                           Emit ("cmpq $0, " & Held);
                        end if;
                        Emit ("jnz " & Done_Label);
                        Storage_Address
                          ((Kind => Landin.IR.Frame_Slot, Slot => Home),
                           0, "%rdi");
                        Emit ("xorl %eax, %eax");
                        if Bytes <= Unrolled_Transfer
                          or else Speed_Unrolled (Bytes)
                        then
                           Move_Unrolled (Bytes, Copy => False);
                        else
                           Emit
                             ("movabsq $"
                              & Trimmed
                                  (Landin.Targets.Byte_Count'Image (Bytes))
                              & ", %rcx");
                           Emit ("cld");
                           Emit ("rep stosb");
                        end if;
                        Storage_Address
                          ((Kind => Landin.IR.Frame_Slot, Slot => Home),
                           0, "%rax");
                        Emit ("movq %rax, " & Held);
                        Put (Done_Label & ":");
                     end;
                  end if;
               end;
            end loop;
         end if;

         if Optimized then
            Count_Uses (Of_Unit, Item, Uses, References);
            Prove_Atom_Loads;
            Unread := [others => 0];
            for Index in Unread'Range loop
               declare
                  Value : constant Landin.IR.Value_Id :=
                    Landin.IR.Value_Id (Index);
               begin
                  if Landin.IR.Op_Of (Of_Unit, Item, Value)
                       = Landin.IR.Slice_Address
                    and then Landin.IR.Is_Unchecked (Of_Unit, Item, Value)
                  then
                     declare
                        Length : constant Positive := Positive
                          (Landin.IR.Nth_Operand (Of_Unit, Item, Value, 2));
                     begin
                        Unread (Length) := Unread (Length) + 1;
                     end;
                  end if;
               end;
            end loop;
         end if;
         if Options.Optimize = Landin.Optimization.Speed then
            Find_Loop_Heads;
         end if;
         --  D5340: the blocks whose one way in is the jump that ends the
         --  block before them, across whose labels %rax keeps the low half
         --  of a high product.
         if Optimized then
            Find_Fallthroughs (Of_Unit, Item, Only_From_Previous);
         end if;
         for Index in 1 .. Landin.IR.Block_Count (Of_Unit, Item) loop
            declare
               Block : constant Landin.IR.Block_Id :=
                 Landin.IR.Block_Id (Index);
               Keeps_Rax : Boolean := False;
            begin
               Packed_Until := 0;
               Current_Block := Block;
               if Loop_Heads'Length > 0 and then Loop_Heads (Index) /= 0 then
                  if Transferred then
                     Emit (".p2align 5");
                  elsif Loop_Heads (Index) = 2 then
                     null;
                  else
                     Emit (".p2align 4,,10");
                     Emit (".p2align 3");
                  end if;
               end if;
               Keeps_Rax := Low_In_Rax and then Only_From_Previous'Length > 0
                 and then Only_From_Previous (Index) = 1;
               Put (Label (Item, Block) & ":");
               Low_In_Rax := Keeps_Rax;
               Transferred := False;

               for Position in 1 .. Landin.IR.Length
                                      (Of_Unit, Item, Block)
               loop
                  Current_Position := Position;
                  Next_Instruction :=
                    (if Position < Landin.IR.Length (Of_Unit, Item, Block)
                     then Landin.IR.Nth_Value
                       (Of_Unit, Item, Block, Position + 1)
                     else Landin.IR.No_Value);
                  declare
                     Value : constant Landin.IR.Value_Id :=
                       Landin.IR.Nth_Value (Of_Unit, Item, Block, Position);
                  begin
                     if Debug /= null then
                        Put (Dwarf.Label_Name
                          (Local_Prefix, "value", Item, Natural (Value))
                          & ":");
                        Put (Value_Line_Of (Item, Value));
                     end if;
                     if Position = 1 and then Optimized and then Has_BMI2
                       and then Debug = null and then Block > Chain_End
                     then
                        Select_Chain (Block);
                     end if;
                     if Block > Chain_End
                       or else (Block = Chain_End
                                and then Position = Landin.IR.Length
                                  (Of_Unit, Item, Block))
                     then
                        Emit_Instruction (Value);
                     end if;
                     if Debug /= null then
                        Put (Dwarf.Label_Name
                          (Local_Prefix, "after", Item, Natural (Value))
                          & ":");
                     end if;
                  end;
               end loop;
            end;
         end loop;

         if Exit_Count > 1 then
            Put (Shared_Epilogue & ":");
            --  The rare paths and traps after this teardown run in the
            --  body's frame.
            if CFI and then
              (not Traps.Is_Empty or else not Rare_Paths.Is_Empty)
            then
               Emit (".cfi_remember_state");
            end if;
            Emit_Epilogue_Body;
            if CFI and then
              (not Traps.Is_Empty or else not Rare_Paths.Is_Empty)
            then
               Emit (".cfi_restore_state");
            end if;
         end if;
         for Line of Rare_Paths loop
            declare
               Text : constant String := Unbounded.To_String (Line);
            begin
               if Text (Text'Last) = ':'
                 or else Text (Text'First) = Character'Val (9)
               then
                  Put (Text);
               else
                  Emit (Text);
               end if;
            end;
         end loop;
         Emit_Traps;
         --  D471: a frame or an area that does not fit traps at the
         --  routine's own site.  Nothing below the frame record has been
         --  reserved or written for it, or what was is given back, so the
         --  handler or the report runs from the frame record.
         if Limit_Trapped then
            Put (Limit_Trap & ":");
            if Debug /= null then
               Put (Line_Of
                 (Item, Landin.IR.Origin_Of (Of_Unit, Item)));
            end if;
            Emit ("movq %rbp, %rsp");
            Emit_Panic_At
              (Landin.IR.Origin_Of (Of_Unit, Item),
               Landin.Panics.Stack_Exhausted);
         end if;

         if Debug /= null then
            Put (Dwarf.Label_Name (Local_Prefix, "end", Item) & ":");
            if CFI then
               Emit (".cfi_endproc");
            end if;
         end if;
         Flush_Held;
         Capturing := Landin.IR.No_Item;
         if Shareable (Positive (Item)) then
            Machine.Seal (Streams (Positive (Item)));
         end if;
         Statistics (Positive (Item)) :=
           Machine.Statistics (Streams (Positive (Item)));
         declare
            Counts : Landin.Build_Reports.Routine_Statistics renames
              Statistics (Positive (Item));
         begin
            Counts.Item := Item;
            Counts.Frame_Bytes := Extent (Layout);
            Counts.Spill_Bytes := Spill_Bytes (Layout);
            Counts.Save_Bytes := Save_Bytes (Layout);
            Counts.Register_Count := Allocation.Held_Count (Allocation_Plan);
            Counts.Spill_Count := Allocation_Plan.Spill_Homes;
            Counts.Stack_Bytes := 16 + Extent (Layout) + Deepest_Area;
            Counts.Calls_Panic := Calls_Panic;
            if Keeps_Win64_Registers (Item) then
               Counts.Stack_Bytes := Counts.Stack_Bytes + Win64_Save_Bytes;
            end if;
         end;
         if COFF then
            Emit (".seh_endproc");
         end if;
         Put_Directive (Size_To_Here (Symbol (Item)));
      end Emit_Routine;

      --  The value a datum's block describes.  [1460] says nothing runs
      --  before the entry point, so this walk is a fold and not an
      --  interpreter: it reaches the block's own Leave and answers with
      --  what that carries.
      function Folded (Item : Landin.IR.Item_Id) return Landin.Types.Folded;

      --  Each datum is folded once.  [0130] makes a module a set, so one
      --  module value may name another as often as it likes: `b = a + a`
      --  reaches `a` twice, and a chain of those without this would cost
      --  two folds per link and so double with every one of them.  The
      --  state is here for the second reason as well -- a cycle names
      --  nothing at all and [1940] refuses it, so meeting one here is a
      --  defect rather than something to fold.
      type Fold_State is (Unseen, Running, Settled);

      type Item_Folds is array (Positive range <>) of Landin.Types.Folded;
      package Item_Fold_Buffers is new Landin.Backend.Work_Arrays
        (Landin.Types.Folded, Item_Folds, 0);
      type Fold_States is array (Positive range <>) of Fold_State;
      package Fold_State_Buffers is new Landin.Backend.Work_Arrays
        (Fold_State, Fold_States, Unseen);
      Fold_Data : Item_Fold_Buffers.Buffer
        (Landin.IR.Item_Count (Of_Unit));
      Fold_State_Data : Fold_State_Buffers.Buffer
        (Landin.IR.Item_Count (Of_Unit));
      Fold_Of : Item_Folds renames Fold_Data.Data.all;
      Fold_At : Fold_States renames Fold_State_Data.Data.all;

      function Folded (Item : Landin.IR.Item_Id) return Landin.Types.Folded is
         Answer : Landin.Types.Folded := 0;

         --  [0410] fixes the order of a binary's operands, so the lowering
         --  carries the left one through a slot.  A fold therefore reads
         --  slots as well as values, even though nothing here runs.
         type Folded_Values is array (Positive range <>)
           of Landin.Types.Folded;
         package Folded_Buffers is new Work_Arrays
           (Landin.Types.Folded, Folded_Values, 0);
         Held_Data : Folded_Buffers.Buffer
           (Landin.IR.Value_Count (Of_Unit, Item));
         Slot_Data : Folded_Buffers.Buffer
           (Landin.IR.Slot_Count (Of_Unit, Item));
         Held : Folded_Values renames Held_Data.Data.all;
         Slots : Folded_Values renames Slot_Data.Data.all;

         function Bits_Of
           (Value : Landin.IR.Value_Id) return Landin.Targets.Bit_Width;

         function Bits_Of
           (Value : Landin.IR.Value_Id) return Landin.Targets.Bit_Width
         is
            Kind : constant Landin.Types.Scalar_Name :=
              Landin.IR.Result_Of (Of_Unit, Item, Value);
         begin
            return Fold_Width (Kind, Facts);
         end Bits_Of;

         function Signed_At (Value : Landin.IR.Value_Id) return Boolean;

         function Signed_At (Value : Landin.IR.Value_Id) return Boolean is
            Kind : constant Landin.Types.Scalar_Name :=
              Landin.IR.Result_Of (Of_Unit, Item, Value);
         begin
            return Kind in Landin.Types.Integer_Name
                   and then Landin.Types.Is_Signed
                              (Landin.Types.Integer_Name (Kind));
         end Signed_At;

         function Of_Value (Value : Landin.IR.Value_Id)
           return Landin.Types.Folded
           is (Held (Natural (Value)));

         function Operand_Of
           (Value : Landin.IR.Value_Id; Index : Positive)
           return Landin.IR.Value_Id
           is (Landin.IR.Nth_Operand (Of_Unit, Item, Value, Index));
      begin
         --  D177 resolves every module bool through the shared static-image
         --  folder.  In particular, a short-circuit Branch is routine CFG
         --  and never reaches this datum-emission walk.
         if Landin.IR.Has_Bool_Image (Of_Unit, Item) then
            return Landin.IR.Bool_Image (Of_Unit, Item);
         end if;

         case Fold_At (Natural (Item)) is
            when Settled =>
               return Fold_Of (Natural (Item));

            when Running =>
               raise Compiler_Defect
                 with "a module value names itself through a chain the "
                      & "checker was to have refused";

            when Unseen =>
               Fold_At (Natural (Item)) := Running;
         end case;

         for Block in 1 .. Landin.IR.Block_Count (Of_Unit, Item) loop
            for Position in 1 .. Landin.IR.Length
                                   (Of_Unit, Item,
                                    Landin.IR.Block_Id (Block))
            loop
               declare
                  Value : constant Landin.IR.Value_Id :=
                    Landin.IR.Nth_Value
                      (Of_Unit, Item, Landin.IR.Block_Id (Block), Position);
                  Op : constant Landin.IR.Opcode :=
                    Landin.IR.Op_Of (Of_Unit, Item, Value);
               begin
                  case Op is
                     when Landin.IR.Broadcast | Landin.IR.Lanewise
                        | Landin.IR.Extract_Lane | Landin.IR.Insert_Lane
                  | Landin.IR.Any_Lane =>
                        raise Landin.Compiler_Defect with
                          "a vector reached a datum (D4560)";
                     when Landin.IR.Number =>
                        --  [1880]'s minus is carried apart from [1770]'s
                        --  magnitude, and this is where the two meet.
                        Held (Natural (Value)) :=
                          (if Landin.IR.Is_Negated (Of_Unit, Item, Value)
                           then -Landin.Types.Folded
                                   (Landin.IR.Number_Of
                                      (Of_Unit, Item, Value))
                           else Landin.Types.Folded
                                  (Landin.IR.Number_Of
                                     (Of_Unit, Item, Value)));

                     when Landin.IR.Truth =>
                        Held (Natural (Value)) :=
                          (if Landin.IR.Truth_Of (Of_Unit, Item, Value)
                           then 1 else 0);

                     when Landin.IR.Atom =>
                        Held (Natural (Value)) :=
                          Landin.Types.Folded
                            (Atom_Code
                               (Atoms_Ranked,
                                Landin.IR.Atom_Of
                                  (Of_Unit, Item, Value)));

                     --  [0370] in a module value, folded here for the
                     --  same reason the shifts are: it needs a target.
                     when Landin.IR.Measurement_Kind =>
                        declare
                           Size : Landin.Targets.Byte_Count;
                           Alignment : Landin.Targets.Byte_Alignment;
                        begin
                           Measurement_Extent
                             (Of_Unit, Item, Value, Facts, Size, Alignment);
                           Held (Natural (Value)) :=
                             (if Op /= Landin.IR.Measure_Align
                              then Landin.Types.Folded (Size)
                              else Landin.Types.Folded (Alignment));
                        end;

                     when Landin.IR.Load_Datum =>
                        --  [0130] makes a module a set, so one module value
                        --  may name another written below it.
                        Held (Natural (Value)) :=
                          Folded
                            (Landin.IR.Datum_Of (Of_Unit, Item, Value));

                     when Landin.IR.Load =>
                        Held (Natural (Value)) :=
                          Slots (Natural
                                   (Landin.IR.Slot_Of
                                      (Of_Unit, Item, Value)));

                     when Landin.IR.Store =>
                        Slots (Natural
                                 (Landin.IR.Slot_Of (Of_Unit, Item, Value)))
                          := Of_Value (Operand_Of (Value, 1));

                     when Landin.IR.Range_Check =>
                        --  A mandatory integer-to-pointer nonnull check
                        --  reaches this walk, so an in-range static operand
                        --  passes through while an impossible image remains
                        --  an internal failure.
                        declare
                           Source : constant Landin.IR.Value_Id :=
                             Operand_Of (Value, 1);
                           Folded_Source : constant Landin.Types.Folded :=
                             Of_Value (Source);
                           Lower : constant Landin.Types.Folded :=
                             Landin.IR.Range_Lower (Of_Unit, Item, Value);
                           Upper : constant Landin.Types.Folded :=
                             Landin.IR.Range_Upper (Of_Unit, Item, Value);
                        begin
                           if Folded_Source < Lower
                             or else Folded_Source > Upper
                           then
                              raise Compiler_Defect with
                                "an out-of-range module image passed checking";
                           end if;
                           Held (Natural (Value)) := Folded_Source;
                        end;

                     when Landin.IR.Conversion =>
                        declare
                           Source : constant Landin.IR.Value_Id :=
                             Operand_Of (Value, 1);
                           From : constant Landin.Types.Type_Kind :=
                             Landin.IR.Result_Of (Of_Unit, Item, Source);
                           Into_Type : constant Landin.Types.Type_Kind :=
                             Landin.IR.Result_Of (Of_Unit, Item, Value);
                        begin
                           if From in Landin.Types.Float_Name
                             and then Into_Type in Landin.Types.Float_Name
                           then
                              declare
                                 Converted : Landin.Types.Magnitude;
                                 Overflowed : Boolean;
                              begin
                                 Landin.Types.Convert_Float_Width
                                   (Landin.Types.Magnitude
                                      (Of_Value (Source)),
                                    Landin.Types.Float_Name (From),
                                    Landin.Types.Float_Name (Into_Type),
                                    Converted, Overflowed);
                                 if Overflowed then
                                    raise Compiler_Defect with
                                      "an overflowing module float"
                                      & " conversion passed checking";
                                 end if;
                                 Held (Natural (Value)) :=
                                   Landin.Types.Folded (Converted);
                              end;
                           elsif From = Landin.Types.Bool
                             and then Into_Type in Landin.Types.Float_Name
                           then
                              Held (Natural (Value)) :=
                                Landin.Types.Folded
                                  (Landin.Types.Convert_Bool_To_Float
                                     (Of_Value (Source),
                                      Landin.Types.Float_Name (Into_Type)));
                           elsif From in Landin.Types.Integer_Name
                             and then Into_Type in Landin.Types.Float_Name
                           then
                              Held (Natural (Value)) :=
                                Landin.Types.Folded
                                  (Landin.Types.Convert_Integer_To_Float
                                     (Of_Value (Source),
                                      Landin.Types.Float_Name (Into_Type)));
                           elsif From in Landin.Types.Float_Name
                             and then Into_Type in Landin.Types.Integer_Name
                           then
                              declare
                                 Converted : Landin.Types.Folded;
                                 Overflowed : Boolean;
                              begin
                                 Landin.Types.Convert_Float_To_Integer
                                   (Landin.Types.Magnitude
                                      (Of_Value (Source)),
                                    Landin.Types.Float_Name (From),
                                    Landin.Types.Integer_Name (Into_Type),
                                    Facts, Converted, Overflowed);
                                 if Overflowed then
                                    raise Compiler_Defect with
                                      "an overflowing module float-to-"
                                      & "integer conversion passed checking";
                                 end if;
                                 Held (Natural (Value)) := Converted;
                              end;
                           elsif From in Landin.Types.Float_Name
                             and then Into_Type = Landin.Types.Bool
                           then
                              declare
                                 Converted : Landin.Types.Folded;
                                 Overflowed : Boolean;
                              begin
                                 Landin.Types.Convert_Float_To_Bool
                                   (Landin.Types.Magnitude
                                      (Of_Value (Source)),
                                    Landin.Types.Float_Name (From),
                                    Converted, Overflowed);
                                 if Overflowed then
                                    raise Compiler_Defect with
                                      "an impossible module float-to-bool"
                                      & " conversion passed checking";
                                 end if;
                                 Held (Natural (Value)) := Converted;
                              end;
                           else
                              Held (Natural (Value)) := Of_Value (Source);
                           end if;
                        end;

                     when Landin.IR.Negation =>
                        if Landin.IR.Result_Of (Of_Unit, Item, Value)
                             in Landin.Types.Float_Name
                        then
                           Held (Natural (Value)) :=
                             Landin.Types.Folded
                               (Landin.Types.Negated_Float
                                  (Landin.Types.Magnitude
                                     (Of_Value (Operand_Of (Value, 1))),
                                   Landin.Types.Float_Name
                                     (Landin.IR.Result_Of
                                        (Of_Unit, Item, Value))));
                        else
                           Held (Natural (Value)) :=
                             -Of_Value (Operand_Of (Value, 1));
                        end if;

                     when Landin.IR.Logical_Not =>
                        Held (Natural (Value)) :=
                          1 - Of_Value (Operand_Of (Value, 1));

                     when Landin.IR.Complement =>
                        --  A width operation, so it is the one place the
                        --  pattern rather than the number is what is meant.
                        declare
                           Bits : constant Landin.Targets.Bit_Width :=
                             Bits_Of (Value);
                        begin
                           Held (Natural (Value)) :=
                             As_Number
                               (Mask (not To_Pattern
                                            (Of_Value
                                               (Operand_Of (Value, 1)),
                                             Bits),
                                      Bits),
                                Bits, Signed_At (Value));
                        end;

                     when Landin.IR.Rotate_Left =>
                        --  Simplification forms one only in routines.
                        raise Compiler_Defect with
                          "a rotate in a static datum";
                     when Landin.IR.Multiply_High =>
                        --  D4820: simplification forms one only in
                        --  routines.
                        raise Compiler_Defect with
                          "a high product in a static datum";
                     when Landin.IR.Add | Landin.IR.Subtract
                        | Landin.IR.Multiply | Landin.IR.Divide
                        | Landin.IR.Remainder
                        | Landin.IR.Wrapping_Add
                        | Landin.IR.Wrapping_Subtract
                        | Landin.IR.Wrapping_Multiply
                        | Landin.IR.Bitwise_And | Landin.IR.Bitwise_Xor
                        | Landin.IR.Bitwise_Or
                        | Landin.IR.Shift_Left | Landin.IR.Shift_Right
                        | Landin.IR.Equal_To | Landin.IR.Not_Equal_To
                        | Landin.IR.Less_Than | Landin.IR.Less_Or_Equal
                        | Landin.IR.Greater_Than
                        | Landin.IR.Greater_Or_Equal =>
                        declare
                           Left_Id : constant Landin.IR.Value_Id :=
                             Operand_Of (Value, 1);
                           A : constant Landin.Types.Folded :=
                             Of_Value (Left_Id);
                           B : constant Landin.Types.Folded :=
                             Of_Value (Operand_Of (Value, 2));

                           --  A comparison gives a bool back, so its own
                           --  width and sign say nothing about the
                           --  operands'.
                           Compares : constant Boolean :=
                             Op in Landin.IR.Equal_To
                                 .. Landin.IR.Greater_Or_Equal;
                           Bits : constant Landin.Targets.Bit_Width :=
                             (if Compares then Bits_Of (Left_Id)
                              else Bits_Of (Value));
                           Signed : constant Boolean :=
                             (if Compares then Signed_At (Left_Id)
                              else Signed_At (Value));

                           Left : constant Pattern := To_Pattern (A, Bits);
                           Right : constant Pattern := To_Pattern (B, Bits);

                           function Truth (Of_It : Boolean)
                             return Landin.Types.Folded
                             is (if Of_It then 1 else 0);

                           --  A width operation's answer, read back as the
                           --  number that pattern stands for.
                           function Narrowed (Bits_Wide : Pattern)
                             return Landin.Types.Folded
                             is (As_Number (Mask (Bits_Wide, Bits),
                                            Bits, Signed));

                           --  [0320] and D13: an amount at or past the
                           --  width gives zero, on every shift.
                           Exhausted : constant Boolean :=
                             Op in Landin.IR.Shift_Left
                                 | Landin.IR.Shift_Right
                             and then B >= Landin.Types.Folded (Bits);
                        begin
                           if Landin.IR.Result_Of
                                (Of_Unit, Item, Left_Id)
                                  in Landin.Types.Float_Name
                           then
                              if Compares then
                                 Held (Natural (Value)) :=
                                   Truth
                                     (Landin.Types.Float_Comparison_Result
                                        (Landin.Types.Magnitude (A),
                                         Landin.Types.Magnitude (B),
                                         Landin.Types.Float_Name
                                           (Landin.IR.Result_Of
                                              (Of_Unit, Item, Left_Id)),
                                         (case Op is
                                             when Landin.IR.Equal_To =>
                                               Landin.Types.Float_Equal,
                                             when Landin.IR.Not_Equal_To =>
                                               Landin.Types.Float_Not_Equal,
                                             when Landin.IR.Less_Than =>
                                               Landin.Types.Float_Less,
                                             when Landin.IR.Less_Or_Equal =>
                                               Landin.Types
                                                 .Float_Less_Or_Equal,
                                             when Landin.IR.Greater_Than =>
                                               Landin.Types.Float_Greater,
                                             when others =>
                                               Landin.Types
                                                 .Float_Greater_Or_Equal)));
                              else
                                 Held (Natural (Value)) :=
                                   Landin.Types.Folded
                                     (Landin.Types.Float_Arithmetic_Result
                                        (Landin.Types.Magnitude (A),
                                         Landin.Types.Magnitude (B),
                                         Landin.Types.Float_Name
                                           (Landin.IR.Result_Of
                                              (Of_Unit, Item, Left_Id)),
                                         (case Op is
                                             when Landin.IR.Add =>
                                               Landin.Types.Float_Add,
                                             when Landin.IR.Subtract =>
                                               Landin.Types.Float_Subtract,
                                             when Landin.IR.Multiply =>
                                               Landin.Types.Float_Multiply,
                                             when others =>
                                               Landin.Types.Float_Divide)));
                              end if;
                           else
                              Held (Natural (Value)) :=
                                (case Op is
                                 --  A checked operator has no width to
                                 --  answer at: [1460] gives a module value
                                 --  no moment in which to trap, so the
                                 --  whole expression is worked out and the
                                 --  checker refuses the answer no type
                                 --  holds.  That is why these do not mask.
                                 when Landin.IR.Add => A + B,
                                 when Landin.IR.Subtract => A - B,
                                 when Landin.IR.Multiply => A * B,
                                 --  Ada's own division truncates toward
                                 --  zero and its remainder takes the
                                 --  dividend's sign, which is [0290].
                                 when Landin.IR.Divide => A / B,
                                 when Landin.IR.Remainder => A rem B,
                                 --  [0300]'s wrapping forms are width
                                 --  operations and say so by name.
                                 when Landin.IR.Wrapping_Add =>
                                   Narrowed (Left + Right),
                                 when Landin.IR.Wrapping_Subtract =>
                                   Narrowed (Left - Right),
                                 when Landin.IR.Wrapping_Multiply =>
                                   Narrowed (Left * Right),
                                 when Landin.IR.Bitwise_And =>
                                   Narrowed (Left and Right),
                                 when Landin.IR.Bitwise_Xor =>
                                   Narrowed (Left xor Right),
                                 when Landin.IR.Bitwise_Or =>
                                   Narrowed (Left or Right),
                                 when Landin.IR.Shift_Left =>
                                   (if Exhausted then 0
                                    else Narrowed
                                           (Left * 2 ** Natural (Right))),
                                 --  A negative arithmetic shift is the
                                 --  complement of the logical shift of the
                                 --  complement, and every complement in
                                 --  that sentence is at this type's width
                                 --  rather than at the pattern's 64.
                                 when Landin.IR.Shift_Right =>
                                   (if Exhausted then 0
                                    elsif Signed and then A < 0
                                    then Narrowed
                                           (not (Mask (not Left, Bits)
                                                 / 2 ** Natural (Right)))
                                    else Narrowed
                                           (Left / 2 ** Natural (Right))),
                                 when Landin.IR.Equal_To => Truth (A = B),
                                 when Landin.IR.Not_Equal_To =>
                                   Truth (A /= B),
                                 when Landin.IR.Less_Than => Truth (A < B),
                                 when Landin.IR.Less_Or_Equal =>
                                   Truth (A <= B),
                                 when Landin.IR.Greater_Than =>
                                   Truth (A > B),
                                    when others => Truth (A >= B));
                           end if;
                        end;

                     when Landin.IR.Leave =>
                        Answer := Of_Value (Operand_Of (Value, 1));

                     when Landin.IR.Failure_Test
                        | Landin.IR.Function_Address
                        | Landin.IR.Code_Address
                        | Landin.IR.Evidence_Address
                        | Landin.IR.Evidence_Function
                        | Landin.IR.Evidence_Parent
                        | Landin.IR.Evidence_Self | Landin.IR.Call
                        | Landin.IR.Memory_Access | Landin.IR.Assembly
                        | Landin.IR.Square_Root | Landin.IR.Bit_Cast
                        | Landin.IR.Half_Conversion
                        | Landin.IR.Fused_Multiply_Add
                        | Landin.IR.Load_Indirect | Landin.IR.Store_Indirect
                        | Landin.IR.Indirect_Call | Landin.IR.Storage_Address
                        | Landin.IR.Place_Address | Landin.IR.Slice_Address
                        | Landin.IR.Empty_Slice_Base
                        | Landin.IR.Pointer_Address
                        | Landin.IR.Store_Datum
                        | Landin.IR.Load_Field | Landin.IR.Store_Field
                        | Landin.IR.Load_Element | Landin.IR.Store_Element
                        | Landin.IR.Copy_Array | Landin.IR.Copy_Variant
                        | Landin.IR.Clear_Array
                        | Landin.IR.Fill_Array
                        | Landin.IR.Load_Variant_Tag
                        | Landin.IR.Load_Variant_Field
                        | Landin.IR.Select_Variant
                        | Landin.IR.Store_Variant_Field
                        | Landin.IR.Choose
                        | Landin.IR.Jump | Landin.IR.Branch
                        | Landin.IR.Fail | Landin.IR.Halt =>
                        --  [1940] admits none of these in a module value,
                        --  and [1830] refuses a call there by name.
                        raise Compiler_Defect
                          with "a module value reached the backend holding "
                               & Landin.IR.Opcode'Image (Op);
                  end case;
               end;
            end loop;
         end loop;

         Fold_Of (Natural (Item)) := Answer;
         Fold_At (Natural (Item)) := Settled;
         return Answer;
      end Folded;

      --  How wide a store the assembler is asked for, at each size.
      function Directive (Size : Held_Size) return String
        is (case Size is
               when Landin.Targets.Byte_1 => ".byte",
               when Landin.Targets.Byte_2 => ".word",
               when Landin.Targets.Byte_4 => ".long",
               when Landin.Targets.Byte_8 => ".quad");

      --  D536: how many repeated bodies the image being written is inside,
      --  where a short run is written as plain values.
      Repeating : Natural := 0;

      --  D536: Count copies of one scalar, as `.zero` or `.fill` where one
      --  directive writes them and as nested repetitions of the scalar's
      --  own directive where `.fill` cannot carry its eight bytes; inside a
      --  repeated body a short run is plain values.
      procedure Emit_Scalar_Run
        (Count : Landin.IR.Element_Total;
         Held  : Held_Size;
         Value : Landin.Types.Folded);

      procedure Emit_Scalar_Run
        (Count : Landin.IR.Element_Total;
         Held  : Held_Size;
         Value : Landin.Types.Folded)
      is
         procedure Emit_Value;

         procedure Emit_Value is
         begin
            Emit (Directive (Held) & " "
                  & Trimmed (Landin.Types.Folded'Image (Value)));
         end Emit_Value;

         procedure Emit_Copies is new Landin.Backend.Repeat
           (Emit, Emit_Value);
      begin
         if Count = 0 then
            return;
         elsif Landin.Backend.Is_Plain (Count, Held, Repeating > 0) then
            Emit (Landin.Backend.Plain_Run
              (Count, Held, Value, Directive (Held)));
         elsif Landin.Backend.Is_Filled (Held, Value) then
            Emit (Landin.Backend.Scalar_Run (Count, Held, Value));
         else
            Emit_Copies (Count);
         end if;
      end Emit_Scalar_Run;

      procedure Emit_Datum (Item : Landin.IR.Item_Id);

      procedure Emit_Slice_Image_Datum (Item : Landin.IR.Item_Id);

      procedure Emit_Aggregate_Datum (Item : Landin.IR.Item_Id);

      procedure Emit_Recursive_Image_Datum (Item : Landin.IR.Item_Id);

      procedure Emit_Array_Datum (Item : Landin.IR.Item_Id);

      procedure Emit_Reserved
        (Item      : Landin.IR.Item_Id;
         Size      : Landin.Targets.Byte_Count;
         Alignment : Landin.Targets.Byte_Alignment);

      --  [0670]'s module state.  The item carries its fields' types and
      --  this works out the same placement the checker did, because it is
      --  Landin.Targets.Placement over the same run against the same
      --  description.  D10 makes the whole of it zero, so the assembler is
      --  asked for that many zero bytes rather than for a value per field.
      procedure Emit_Aggregate_Datum (Item : Landin.IR.Item_Id) is
         Placed  : Landin.Targets.Placement;
         Ignored : Landin.Targets.Byte_Count;
      begin
         Place_Fields (Item, Placed, 0, Ignored);
         Emit_Reserved
           (Item,
            Landin.Targets.Size_Of (Placed),
            Landin.Targets.Alignment_Of (Placed));
      end Emit_Aggregate_Datum;

      --  D132 and recursive arrays share one descriptor-tree writer.  Replay
      --  ordinary-child and selected-payload placement against this target;
      --  array sequences repeat the complete child image at its padded size.
      --  Descriptors carry no byte offsets: every gap and tail is derived
      --  here and emitted as zero, never stored per logical array element.
      procedure Emit_Recursive_Image_Datum
        (Item : Landin.IR.Item_Id)
      is
         Datum_Layouts : Landin.IR.Shape_Measurement.Layout_Cache;
         Placed : Landin.Targets.Placement;
         Ignored : Landin.Targets.Byte_Count;
         Written : Landin.Targets.Byte_Count := 0;
         Size : Landin.Targets.Byte_Count;
         Alignment : Landin.Targets.Byte_Alignment;
         Is_Array : constant Boolean :=
           Landin.IR.Has_Recursive_Array_Image (Of_Unit, Item);
         Top_Plan : constant Landin.Targets.Layouts.Plan :=
           (if Is_Array then Landin.Targets.Layouts.Make ([])
            else Datum_Layout (Of_Unit, Item, Facts));

         procedure Emit_Packed
           (Shape : Landin.IR.Field_Shape;
            Parent : Landin.IR.Aggregate_Field_Image;
            Top : Boolean := False);

         procedure Emit_Packed
           (Shape : Landin.IR.Field_Shape;
            Parent : Landin.IR.Aggregate_Field_Image;
            Top : Boolean := False)
         is
            use type Landin.Packed.Image;
            Bits : Landin.Packed.Image := 0;
            Storage : Natural := 0;
            Count : constant Natural :=
              (if Top then Landin.IR.Field_Count (Of_Unit, Item)
               else Landin.IR.Aggregate_Field_Count (Of_Unit, Shape));
         begin
            for Index in 1 .. Count loop
               declare
                  Leaf : constant Landin.IR.Field_Shape :=
                    (if Top then Landin.IR.Nth_Field_Shape
                       (Of_Unit, Item, Index)
                     else Landin.IR.Nth_Aggregate_Field
                       (Of_Unit, Shape, Index));
                  Image : constant Landin.IR.Aggregate_Field_Image :=
                    (if Top then Landin.IR.Field_Image_Of
                       (Of_Unit, Item, Index)
                     else Landin.IR.Descendant_Image_Of
                       (Of_Unit, Item, Parent, Index));
                  Scalar : constant Landin.Types.Folded :=
                    (if Top then Landin.IR.Nth_Field_Image
                       (Of_Unit, Item, Index) else Image.Value);
               begin
                  Bits := Bits or Landin.IR.Packed_Field_Image
                    (Of_Unit, Item, Leaf, Image, Scalar);
                  Storage := Leaf.Packing.Storage;
               end;
            end loop;
            Emit (Directive (Landin.Targets.Packed.Carrier (Storage)) & " "
              & Trimmed (Landin.Packed.Image'Image (Bits)));
         end Emit_Packed;

         procedure Emit_Zero (Bytes : Landin.Targets.Byte_Count);

         procedure Emit_Field
           (Shape : Landin.IR.Field_Shape;
            Image : Landin.IR.Aggregate_Field_Image;
            Flat  : Landin.Types.Folded;
            Top   : Boolean := False);

         procedure Emit_Children
           (Shape  : Landin.IR.Field_Shape;
            Parent : Landin.IR.Aggregate_Field_Image);

         procedure Emit_Array
           (Shape : Landin.IR.Field_Shape;
            Image : Landin.IR.Aggregate_Field_Image);

         procedure Emit_Variant
           (Shape : Landin.IR.Field_Shape;
            Image : Landin.IR.Aggregate_Field_Image);

         procedure Emit_Zero (Bytes : Landin.Targets.Byte_Count) is
         begin
            if Bytes > 0 then
               Emit (Landin.Backend.Zero_Run (Bytes, Repeating > 0));
            end if;
         end Emit_Zero;

         --  D536: Copies of one element after the first, as one directive
         --  when the element is a plain scalar or writes only zeros, and
         --  as nested repetitions of its image otherwise.
         procedure Emit_Run
           (Element : Landin.IR.Field_Shape;
            Child   : Landin.IR.Aggregate_Field_Image;
            Copies  : Landin.IR.Element_Total);

         procedure Emit_Run
           (Element : Landin.IR.Field_Shape;
            Child   : Landin.IR.Aggregate_Field_Image;
            Copies  : Landin.IR.Element_Total)
         is
            procedure Emit_Element;

            procedure Emit_Element is
            begin
               Emit_Field (Element, Child, Child.Value);
            end Emit_Element;

            procedure Emit_Copies is new Landin.Backend.Repeat
              (Emit, Emit_Element);

            Element_Size : Landin.Targets.Byte_Count;
            Element_Alignment : Landin.Targets.Byte_Alignment;
         begin
            if Element.Kind = Landin.IR.Scalar_Field_Shape
              and then Child.Target = Landin.IR.No_Item
              and then Element.Atoms = Landin.IR.No_Atom_Set
            then
               Emit_Scalar_Run
                 (Copies, Size_Of (Element.Element, Facts), Child.Value);
            elsif Element.Kind /= Landin.IR.Scalar_Field_Shape
              and then Landin.Backend.Is_Zero_Image
                (Of_Unit, Item, Element, Child)
            then
               Landin.Backend.Field_Extent
                 (Of_Unit, Element, Facts, Element_Size, Element_Alignment);
               pragma Unreferenced (Element_Alignment);
               Emit_Zero (Landin.Targets.Byte_Count (Copies) * Element_Size);
            else
               Repeating := Repeating + 1;
               Emit_Copies (Copies);
               Repeating := Repeating - 1;
            end if;
         end Emit_Run;

         procedure Emit_Array
           (Shape : Landin.IR.Field_Shape;
            Image : Landin.IR.Aggregate_Field_Image)
         is
            Field_Size : Landin.Targets.Byte_Count;
            Field_Alignment : Landin.Targets.Byte_Alignment;
         begin
            Landin.Backend.Field_Extent
              (Of_Unit, Shape, Facts, Field_Size, Field_Alignment);
            pragma Unreferenced (Field_Alignment);

            if Image.Slice then
               declare
                  Element_Size : Landin.Targets.Byte_Count;
                  Element_Alignment : Landin.Targets.Byte_Alignment;
               begin
                  Landin.Backend.Field_Extent
                    (Of_Unit, Image.Slice_Element, Facts,
                     Element_Size, Element_Alignment);
                  declare
                     Offset : constant Landin.Targets.Byte_Count :=
                       Landin.Targets.Byte_Count (Image.Slice_First)
                       * Element_Size;
                     Base : constant String :=
                       (if Image.Target = Landin.IR.No_Item
                        then Trimmed
                          (Landin.Targets.Byte_Alignment'Image
                             (Element_Alignment))
                        else Symbol (Image.Target)
                          & (if Offset = 0 then ""
                             else " + " & Trimmed
                               (Landin.Targets.Byte_Count'Image (Offset))));
                  begin
                     Emit (".quad " & Base);
                     Emit
                       (".quad "
                        & Trimmed (Landin.Types.Folded'Image (Image.Value)));
                  end;
               end;
            elsif Image.Form = Landin.IR.Element_Sequence then
               --  Count is stored children, not logical elements.  Only
               --  the final child repeats; its complete target-laid-out
               --  image (including tail padding) is the array stride.
               --  Descendant_Image_Of skips descriptor roots, whereas
               --  Nth_Descriptor_Element below skips numeric fields only.
               if (Image.Count = 0
                   and then (Image.Value /= 0 or else Shape.Length /= 0))
                 or else (Image.Count > 0
                   and then
                     (Landin.IR.Element_Total (Image.Count - 1)
                        > Shape.Length
                      or else Image.Value /= Landin.Types.Folded
                        (Shape.Length
                         - Landin.IR.Element_Total (Image.Count - 1))))
               then
                  raise Landin.Compiler_Defect with
                    "a recursive array image has the wrong coverage";
               end if;
               for Position in 1 .. Image.Count loop
                  declare
                     Child : constant Landin.IR.Aggregate_Field_Image :=
                       Landin.IR.Descendant_Image_Of
                         (Of_Unit, Item, Image, Position);
                     Copies : constant Landin.Types.Folded :=
                       (if Position = Image.Count then Image.Value else 1);
                  begin
                     --  A zero suffix was evaluated but stores nothing.
                     if Copies = 1 then
                        Emit_Field
                          (Landin.IR.Array_Element_Shape (Of_Unit, Shape),
                           Child, Child.Value);
                     elsif Copies > 1 then
                        Emit_Run
                          (Landin.IR.Array_Element_Shape (Of_Unit, Shape),
                           Child, Landin.IR.Element_Total (Copies));
                     end if;
                  end;
               end loop;
            elsif Image.Form = Landin.IR.Absent then
               Emit_Zero (Field_Size);
            elsif Landin.IR.Array_Element_Is_Aggregate (Of_Unit, Shape) then
               raise Landin.Compiler_Defect with
                 "a complete array element has a numeric image";
            elsif Image.Form = Landin.IR.Finite then
               for Position in 1 .. Image.Count loop
                  Emit
                    (Directive (Size_Of (Shape.Element, Facts)) & " "
                     & Trimmed
                         (Landin.Types.Folded'Image
                            (Landin.IR.Nth_Descriptor_Element
                               (Of_Unit, Item, Image,
                                Landin.IR.Part_Position (Position)))));
               end loop;
            elsif Image.Form
                    in Landin.IR.Repeated | Landin.IR.Hybrid
            then
               if Image.Form = Landin.IR.Hybrid then
                  for Position in 1 .. Image.Count loop
                     Emit
                       (Directive (Size_Of (Shape.Element, Facts)) & " "
                        & Trimmed
                            (Landin.Types.Folded'Image
                               (Landin.IR.Nth_Descriptor_Element
                                  (Of_Unit, Item, Image,
                                   Landin.IR.Part_Position (Position)))));
                  end loop;
               end if;
               Emit_Scalar_Run
                 (Shape.Length - Landin.IR.Element_Total (Image.Count),
                  Size_Of (Shape.Element, Facts), Image.Value);
            else
               raise Landin.Compiler_Defect with
                 "a malformed recursive array image reached x86-64";
            end if;
         end Emit_Array;

         procedure Emit_Variant
           (Shape : Landin.IR.Field_Shape;
            Image : Landin.IR.Aggregate_Field_Image)
         is
            Field_Size : Landin.Targets.Byte_Count;
            Field_Alignment : Landin.Targets.Byte_Alignment;
         begin
            Landin.Backend.Field_Extent
              (Of_Unit, Shape, Facts, Field_Size, Field_Alignment);
            pragma Unreferenced (Field_Alignment);

            if Image.Form = Landin.IR.Absent then
               Emit_Zero (Field_Size);
               return;
            end if;

            if Image.Form /= Landin.IR.Selected then
               raise Landin.Compiler_Defect with
                 "a malformed recursive variant image reached x86-64";
            end if;

            declare
               Selected : constant Positive := Positive (Image.Value);
               In_Field : Landin.Targets.Byte_Count :=
                 Landin.Targets.Byte_Count
                   (Landin.Targets.Bytes (Size_Of (Shape.Element, Facts)));
            begin
               Emit
                 (Directive (Size_Of (Shape.Element, Facts)) & " "
                  & Trimmed (Natural'Image (Natural (Selected) - 1)));

               for Payload in 1 .. Image.Count loop
                  declare
                     Leaf : constant Landin.IR.Field_Shape :=
                       Landin.IR.Nth_Variant_Case_Field
                         (Of_Unit, Shape, Selected, Payload);
                     Payload_Image : constant
                       Landin.IR.Aggregate_Field_Image :=
                         Landin.IR.Descendant_Image_Of
                           (Of_Unit, Item, Image, Payload);
                     At_Payload : constant Landin.Targets.Byte_Count :=
                       Landin.Backend.Variant_Payload_Field_Offset
                         (Of_Unit, Shape, Selected, Payload, Facts,
                          Datum_Layouts);
                     Payload_Size : Landin.Targets.Byte_Count;
                     Payload_Alignment : Landin.Targets.Byte_Alignment;
                  begin
                     Landin.Backend.Field_Extent
                       (Of_Unit, Leaf, Facts, Payload_Size,
                        Payload_Alignment);
                     pragma Unreferenced (Payload_Alignment);
                     if At_Payload > In_Field then
                        Emit_Zero (At_Payload - In_Field);
                     end if;
                     Emit_Field
                       (Leaf, Payload_Image, Payload_Image.Value);
                     In_Field := At_Payload + Payload_Size;
                  end;
               end loop;

               if Field_Size > In_Field then
                  Emit_Zero (Field_Size - In_Field);
               end if;
            end;
         end Emit_Variant;

         procedure Emit_Children
           (Shape  : Landin.IR.Field_Shape;
            Parent : Landin.IR.Aggregate_Field_Image)
         is
            Plan : constant Landin.Targets.Layouts.Plan :=
              Aggregate_Layout (Of_Unit, Shape, Facts);
            Child_Written : Landin.Targets.Byte_Count := 0;
            Child_Size : Landin.Targets.Byte_Count;
            Child_Alignment : Landin.Targets.Byte_Alignment;
         begin
            if Landin.IR.Layout_Of (Of_Unit, Shape) = Landin.Layouts.Packed
            then
               Emit_Packed (Shape, Parent);
               return;
            end if;
            for Child in Plan.Offsets'Range loop
               declare
                  Leaf : constant Landin.IR.Field_Shape :=
                    Landin.IR.Nth_Aggregate_Field
                      (Of_Unit, Shape, Child);
                  Image : constant Landin.IR.Aggregate_Field_Image :=
                    Landin.IR.Descendant_Image_Of
                      (Of_Unit, Item, Parent, Child);
                  At_Child : constant Landin.Targets.Byte_Count :=
                    Plan.Offsets (Child);
               begin
                  Landin.Backend.Field_Extent
                    (Of_Unit, Leaf, Facts, Child_Size, Child_Alignment);
                  if At_Child > Child_Written then
                     Emit_Zero (At_Child - Child_Written);
                  end if;
                  Emit_Field (Leaf, Image, Image.Value);
                  Child_Written := At_Child + Child_Size;
               end;
            end loop;

            if Plan.Size > Child_Written then
               Emit_Zero (Plan.Size - Child_Written);
            end if;
         end Emit_Children;

         procedure Emit_Field
           (Shape : Landin.IR.Field_Shape;
            Image : Landin.IR.Aggregate_Field_Image;
            Flat  : Landin.Types.Folded;
            Top   : Boolean := False)
         is
            Field_Size : Landin.Targets.Byte_Count;
            Field_Alignment : Landin.Targets.Byte_Alignment;
         begin
            case Shape.Kind is
               when Landin.IR.Scalar_Field_Shape =>
                  Emit
                    (Directive (Size_Of (Shape.Element, Facts)) & " "
                     & (if Image.Target /= Landin.IR.No_Item
                        then Symbol (Image.Target)
                        elsif Shape.Atoms /= Landin.IR.No_Atom_Set
                        then Trimmed (Positive'Image
                          (Atom_Code
                             (Atoms_Ranked, Landin.IR.Declaration_Id
                                (if Top then Flat else Image.Value))))
                        else Trimmed
                          (Landin.Types.Folded'Image
                             ((if Top then Flat else Image.Value)))));

               when Landin.IR.Array_Field_Shape =>
                  Emit_Array (Shape, Image);

               when Landin.IR.Aggregate_Field_Shape =>
                  if Image.Form = Landin.IR.Absent then
                     Landin.Backend.Field_Extent
                       (Of_Unit, Shape, Facts, Field_Size,
                        Field_Alignment);
                     Emit_Zero (Field_Size);
                  elsif Image.Form = Landin.IR.Nested then
                     Emit_Children (Shape, Image);
                  else
                     raise Landin.Compiler_Defect with
                       "a malformed nested image reached x86-64";
                  end if;

               when Landin.IR.Variant_Field_Shape =>
                  Emit_Variant (Shape, Image);
            end case;
         end Emit_Field;
      begin
         if Is_Array then
            Landin.Backend.Field_Extent
              (Of_Unit, Landin.IR.Whole_Array_Shape (Of_Unit, Item),
               Facts, Size, Alignment);
         else
            Place_Fields (Item, Placed, 0, Ignored);
            Size := Landin.Targets.Size_Of (Placed);
            Alignment := Landin.Targets.Alignment_Of (Placed);
         end if;

         if Is_Exported_Item (Item) then
            Put (Character'Val (9) & ".globl " & Symbol (Item));
         end if;
         Put_Directive (Object_Type (Symbol (Item)));
         Put
           (Character'Val (9) & ".align "
            & Trimmed (Landin.Targets.Byte_Alignment'Image (Alignment)));
         Put (Symbol (Item) & ":");
         if not Is_Array
           and then Landin.IR.Layout_Of (Of_Unit, Item) = Landin.Layouts.Packed
         then
            Emit_Packed ((others => <>), (others => <>), Top => True);
            Put_Directive (Size_To_Here (Symbol (Item)));
            return;
         end if;


         if Is_Array then
            Emit_Array
              (Landin.IR.Whole_Array_Shape (Of_Unit, Item),
               Landin.IR.Array_Image_Of (Of_Unit, Item));
            Written := Size;
         end if;
         for Field in Top_Plan.Offsets'Range loop
            declare
               Shape : constant Landin.IR.Field_Shape :=
                 Landin.IR.Nth_Field_Shape (Of_Unit, Item, Field);
               Image : constant Landin.IR.Aggregate_Field_Image :=
                 Landin.IR.Field_Image_Of (Of_Unit, Item, Field);
               Field_Size : Landin.Targets.Byte_Count;
               Field_Alignment : Landin.Targets.Byte_Alignment;
               At_Field : constant Landin.Targets.Byte_Count :=
                 Top_Plan.Offsets (Field);
            begin
               Landin.Backend.Field_Extent
                 (Of_Unit, Shape, Facts, Field_Size, Field_Alignment);
               pragma Unreferenced (Field_Alignment);
               if At_Field > Written then
                  Emit_Zero (At_Field - Written);
               end if;
               Emit_Field
                 (Shape, Image,
                  Landin.IR.Nth_Field_Image (Of_Unit, Item, Field),
                  Top => True);
               Written := At_Field + Field_Size;
            end;
         end loop;

         if Size > Written then
            Emit_Zero (Size - Written);
         end if;
         Put
           (Character'Val (9) & Symbol_Size
              (Symbol (Item),
               Trimmed (Landin.Targets.Byte_Count'Image (Size))));
      end Emit_Recursive_Image_Datum;

      --  Whether a module value has an absent zero image, and so is storage
      --  to reserve rather than bytes to carry.  D66 gives an aggregate its
      --  first written image; omitted and whole-`zeroed` aggregates still
      --  have none.  An
      --  array datum is zero when it has no image at all.  A D24 literal image
      --  that happens to be every-position-zero is written as `.data` anyway;
      --  D34 deliberately represents a repeated zero pattern as no image, so
      --  that form remains storage the loader zeroes in this section.
      function Is_All_Zero (Item : Landin.IR.Item_Id) return Boolean;

      function Is_All_Zero (Item : Landin.IR.Item_Id) return Boolean is
      begin
         if Landin.IR.Signature_Of (Of_Unit, Item)
              /= Landin.IR.No_Signature
           or else Landin.IR.Address_Target (Of_Unit, Item)
             /= Landin.IR.No_Item
         then
            return False;
         end if;

         if Landin.IR.Result_Of (Of_Unit, Item) = Landin.Types.Aggregate then
            return not Landin.IR.Has_Image (Of_Unit, Item);
         end if;

         if Landin.IR.Result_Of (Of_Unit, Item)
            = Landin.Types.Fixed_Array
         then
            return not Landin.IR.Has_Image (Of_Unit, Item);
         end if;

         return Folded (Item) = 0;
      end Is_All_Zero;

      --  Reserved and not written: `.zero` in a section the assembler
      --  marks NOBITS costs no bytes in the object or the image, while
      --  the same directive in `.data` costs every one of them.
      procedure Emit_Reserved
        (Item      : Landin.IR.Item_Id;
         Size      : Landin.Targets.Byte_Count;
         Alignment : Landin.Targets.Byte_Alignment)
      is
         Bytes : constant String :=
           Trimmed (Landin.Targets.Byte_Count'Image (Size));
      begin
         if Is_Exported_Item (Item) then
            Put (Character'Val (9) & ".globl " & Symbol (Item));
         end if;

         Put_Directive (Object_Type (Symbol (Item)));
         Put (Character'Val (9) & ".align "
              & Trimmed (Landin.Targets.Byte_Alignment'Image (Alignment)));
         Put (Symbol (Item) & ":");
         Emit (".zero " & Bytes);
         Put_Directive (Symbol_Size (Symbol (Item), Bytes));
      end Emit_Reserved;

      --  [0520]'s array: the element repeated, so its extent is one
      --  multiplication and its alignment is the element's own.  A length
      --  of zero takes no room and aligns to a byte, having no element to
      --  be aligned as.
      --  The extent the zero-image emitters below reserve for `Item`.
      function Reserved_Extent
        (Item : Landin.IR.Item_Id) return Landin.Targets.Byte_Count;

      function Reserved_Extent
        (Item : Landin.IR.Item_Id) return Landin.Targets.Byte_Count is
      begin
         case Landin.IR.Result_Of (Of_Unit, Item) is
            when Landin.Types.Aggregate =>
               declare
                  Placed  : Landin.Targets.Placement;
                  Ignored : Landin.Targets.Byte_Count;
               begin
                  Place_Fields (Item, Placed, 0, Ignored);
                  return Landin.Targets.Size_Of (Placed);
               end;
            when Landin.Types.Fixed_Array =>
               declare
                  Size : Landin.Targets.Byte_Count;
                  Alignment : Landin.Targets.Byte_Alignment;
               begin
                  Landin.Backend.Field_Extent
                    (Of_Unit, Landin.IR.Array_Element_Shape (Of_Unit, Item),
                     Facts, Size, Alignment);
                  return Landin.Targets.Byte_Count
                    (Landin.IR.Array_Length (Of_Unit, Item)) * Size;
               end;
            when others =>
               return Landin.Targets.Byte_Count
                 (Landin.Targets.Bytes
                    (Size_Of (Landin.IR.Result_Of (Of_Unit, Item), Facts)));
         end case;
      end Reserved_Extent;

      procedure Emit_Array_Datum (Item : Landin.IR.Item_Id) is
         Length : constant Landin.IR.Element_Total :=
           Landin.IR.Array_Length (Of_Unit, Item);
         --  D121: the element may be an ordinary struct, whose extent and
         --  alignment are its own padded layout.
         Size : Landin.Targets.Byte_Count;
         Alignment : Landin.Targets.Byte_Alignment;
      begin
         Landin.Backend.Field_Extent
           (Of_Unit, Landin.IR.Array_Element_Shape (Of_Unit, Item),
            Facts, Size, Alignment);
         Emit_Reserved
           (Item,
            Landin.Targets.Byte_Count (Length) * Size,
            (if Length = 0 then 1 else Alignment));
      end Emit_Array_Datum;

      --  D24/D34: an array datum with an image.  Each literal element becomes
      --  one directive of its own size; a repetition becomes one run
      --  (D536).  Nonzero or mixed images reach `.data`, while
      --  omitted, explicit-zero and repeated-zero images stay in `.bss`.  A
      --  negative fold is written as the number
      --  the assembler encodes at this width -- the same spelling
      --  Emit_Datum already uses.
      procedure Emit_Array_Image_Datum (Item : Landin.IR.Item_Id);

      procedure Emit_Array_Image_Datum (Item : Landin.IR.Item_Id) is
      begin
         if Landin.IR.Has_Recursive_Array_Image (Of_Unit, Item) then
            Emit_Recursive_Image_Datum (Item);
            return;
         end if;

         --  Do not even ask for a scalar width until recursive roots have
         --  been excluded: their immediate element need not be scalar.
         declare
            Length : constant Landin.IR.Element_Total :=
              Landin.IR.Array_Length (Of_Unit, Item);
            Element : constant Landin.Types.Scalar_Name :=
              Landin.IR.Array_Element (Of_Unit, Item);
            Held : constant Held_Size := Size_Of (Element, Facts);
            Bytes : constant String :=
              Trimmed
                (Landin.Targets.Byte_Count'Image
                   (Landin.Targets.Byte_Count (Length)
                    * Landin.Targets.Byte_Count
                        (Landin.Targets.Bytes (Held))));
         begin
            if Is_Exported_Item (Item) then
               Put (Character'Val (9) & ".globl " & Symbol (Item));
            end if;

            Put_Directive (Object_Type (Symbol (Item)));
            Put (Character'Val (9) & ".align "
                 & Trimmed
                     (Landin.Targets.Byte_Alignment'Image
                        (Landin.Targets.Alignment_Of (Facts, Held))));
            Put (Symbol (Item) & ":");

            if Landin.IR.Is_Repeated_Image (Of_Unit, Item) then
               --  D38 writes its finite prefix first, then one run of the
               --  suffix value for N - k positions (D536).  Assembly size
               --  depends on the written prefix, never the target-sized
               --  extent.
               declare
                  Prefix : constant Landin.IR.Element_Total :=
                    Landin.IR.Image_Prefix_Length (Of_Unit, Item);
               begin
                  if Prefix > 0 then
                     for Position in Landin.IR.Part_Position'(1)
                                     .. Landin.IR.Part_Position (Prefix)
                     loop
                        Emit
                          (Directive (Held) & " "
                           & Trimmed
                               (Landin.Types.Folded'Image
                                  (Landin.IR.Nth_Image
                                     (Of_Unit, Item, Position))));
                     end loop;
                  end if;
                  Emit_Scalar_Run
                    (Length - Prefix, Held,
                     Landin.IR.Repeated_Image_Value (Of_Unit, Item));
               end;
            else
               for Position in Landin.IR.Part_Position'(1)
                               .. Landin.IR.Part_Position (Length)
               loop
                  Emit
                    (Directive (Held) & " "
                     & Trimmed
                         (Landin.Types.Folded'Image
                            (Landin.IR.Nth_Image
                               (Of_Unit, Item, Position))));
               end loop;
            end if;

            Put_Directive (Symbol_Size (Symbol (Item), Bytes));
         end;
      end Emit_Array_Image_Datum;

      procedure Emit_Slice_Image_Datum (Item : Landin.IR.Item_Id) is
         Source : constant Landin.IR.Item_Id :=
           Landin.IR.Slice_Image_Source (Of_Unit, Item);
         Element : constant Landin.IR.Field_Shape :=
           Landin.IR.Slice_Image_Element (Of_Unit, Item);
         Element_Size : Landin.Targets.Byte_Count;
         Alignment : Landin.Targets.Byte_Alignment;
      begin
         Landin.Backend.Field_Extent
           (Of_Unit, Element, Facts, Element_Size, Alignment);
         if Is_Exported_Item (Item) then
            Put (Character'Val (9) & ".globl " & Symbol (Item));
         end if;
         Put_Directive (Object_Type (Symbol (Item)));
         Put (Character'Val (9) & ".align 8");
         Put (Symbol (Item) & ":");
         declare
            Offset : constant Landin.Targets.Byte_Count :=
              Landin.Targets.Byte_Count
                (Landin.IR.Slice_Image_First (Of_Unit, Item))
              * Element_Size;
            Base : constant String :=
              (if Source = Landin.IR.No_Item
               then Trimmed
                 (Landin.Targets.Byte_Alignment'Image (Alignment))
               else Symbol (Source)
                 & (if Offset = 0 then ""
                    else " + " & Trimmed
                      (Landin.Targets.Byte_Count'Image (Offset))));
         begin
            Emit (".quad " & Base);
         end;
         Emit
           (".quad "
            & Trimmed
                (Landin.IR.Element_Total'Image
                   (Landin.IR.Slice_Image_Length (Of_Unit, Item))));
         Put_Directive (Symbol_Size (Symbol (Item), "16"));
      end Emit_Slice_Image_Datum;

      procedure Emit_Datum (Item : Landin.IR.Item_Id) is
         Kind : constant Landin.Types.Scalar_Name :=
           Landin.IR.Result_Of (Of_Unit, Item);
         Held : constant Held_Size := Size_Of (Kind, Facts);
         --  A function datum is a static relocation to its verified routine
         --  target; D181's cstring datum similarly relocates to read-only
         --  bytes.  Every other scalar is the folded number the assembler
         --  encodes at this width.
         Written : constant String :=
           (if Landin.IR.Signature_Of (Of_Unit, Item)
                 /= Landin.IR.No_Signature
            then Symbol (Landin.IR.Function_Target (Of_Unit, Item))
            elsif Landin.IR.Address_Target (Of_Unit, Item)
                    /= Landin.IR.No_Item
            then Symbol (Landin.IR.Address_Target (Of_Unit, Item))
            else Trimmed (Landin.Types.Folded'Image (Folded (Item))));
         Bytes : constant String :=
           Trimmed (Positive'Image (Landin.Targets.Bytes (Held)));
      begin
         if Is_Exported_Item (Item) then
            Put (Character'Val (9) & ".globl " & Symbol (Item));
         end if;

         Put_Directive (Object_Type (Symbol (Item)));
         Put (Character'Val (9) & ".align "
              & Trimmed
                  (Landin.Targets.Byte_Alignment'Image
                     (Landin.Targets.Alignment_Of (Facts, Held))));
         Put (Symbol (Item) & ":");
         Emit (Directive (Held) & " " & Written);
         Put_Directive (Symbol_Size (Symbol (Item), Bytes));
      end Emit_Datum;

      Any_Written  : Boolean := False;
      Any_Reserved : Boolean := False;
      Any_Read_Only : Boolean := False;

   begin
      --  Synthetic widths remain an assembly-text layout probe. This
      --  renderer always spells ELF symbols; dispatch never emits that probe
      --  as a program, nor admits another real target through this seam.
      if Landin.Targets.Capabilities.Backend_For (Facts)
        not in Landin.Targets.Capabilities.X86_64_ELF
             | Landin.Targets.Capabilities.X86_64_COFF
        and then Facts /= Landin.Targets.Synthetic_32
      then
         raise Compiler_Defect
           with "x86-64 emission needs x86-64 ELF or COFF facts";
      end if;
      Validate_Linkage;
      Allocate_Symbols;
      Landin.IR.Visit_Address_Exposures (Of_Unit, Note_Exposed'Access);
      for Index in 1 .. Landin.IR.Item_Count (Of_Unit) loop
         declare
            Item : constant Landin.IR.Item_Id := Landin.IR.Item_Id (Index);
         begin
            if Landin.IR.Kind_Of (Of_Unit, Item) = Landin.IR.Routine
              and then not Landin.IR.Is_External (Of_Unit, Item)
              and then Landin.IR.Signature_Machine
                (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item))
                  /= Landin.Machine.Naked_Routine
            then
               Landin.Backend.Add (Own_Bodies, Symbol (Item));
            end if;
         end;
      end loop;
      if Optimized then
         for Index in Shareable'Range loop
            declare
               Item : constant Landin.IR.Item_Id := Landin.IR.Item_Id (Index);
            begin
               --  Naked text has its own emission lifecycle and may contain
               --  assembler directives, outside instruction-body sharing.
               Shareable (Index) :=
                 Landin.IR.Kind_Of (Of_Unit, Item) = Landin.IR.Routine
                 and then Landin.IR.Signature_Machine
                   (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item))
                     /= Landin.Machine.Naked_Routine
                 and then Item /= Hosted_Entry
                 and then not Is_Exported_Item (Item)
                 and then not Is_Forced (Item);
            end;
         end loop;
         Landin.IR.Visit_Address_Exposures (Of_Unit, Exclude_Exposed'Access);
      end if;
      --  Selection/allocation happen once per body before comparing final
      --  instruction evidence.  The entry symbol is deliberately excluded
      --  from local-label canonicalization; self relocations stay exact.
      for Index in 1 .. Landin.IR.Item_Count (Of_Unit) loop
         declare
            Item : constant Landin.IR.Item_Id := Landin.IR.Item_Id (Index);
         begin
            if Landin.IR.Kind_Of (Of_Unit, Item) = Landin.IR.Routine
              and then not Landin.IR.Is_External (Of_Unit, Item)
            then
               Out_Text := Unbounded.Null_Unbounded_String;
               if Debug = null then
                  declare
                     Plan : constant Allocation.Plan :=
                       Allocation.Make (Of_Unit, Item, Facts, Options);
                     Layout : constant Frame := Allocation.Frame_For
                       (Of_Unit, Item, Facts, Plan, Options);
                  begin
                     Returns_To_Foreign := Returns_Elsewhere (Item);
                     Upper_Written := Writes_Upper (Item);
                     Emit_Routine (Item, Plan, Layout);
                     Upper_Written := False;
                  end;
               else
                  Saved.Plans (Index) := new Allocation.Plan'
                    (Allocation.Make (Of_Unit, Item, Facts, Options));
                  Saved.Frames (Index) := new Frame'
                    (Allocation.Frame_For
                       (Of_Unit, Item, Facts, Saved.Plans (Index).all,
                        Options));
                  Returns_To_Foreign := Returns_Elsewhere (Item);
                  Upper_Written := Writes_Upper (Item);
                  Emit_Routine
                    (Item, Saved.Plans (Index).all, Saved.Frames (Index).all);
                  Upper_Written := False;
               end if;
               Flush_Held;
               Bodies (Index) := Out_Text;
            end if;
         end;
      end loop;
      Out_Text := Unbounded.Null_Unbounded_String;
      if Debug /= null then
         Unbounded.Append
           (Out_Text,
            (if COFF then Codeview.Files (Debug.all)
             else Dwarf.Preamble (Debug.all, Local_Prefix)));
      end if;
      Put (Character'Val (9) & ".text");

      --  A routine shares with the first earlier routine that can.  Two
      --  optimized bodies can share only when their canonical streams are
      --  equal, two reference bodies only when they instantiate one
      --  template, and either only when their signatures have one ABI, so
      --  each routine is compared with the earlier routines that agree with
      --  it on a digest of those, still in item order: the one found is the
      --  one a comparison with every earlier routine would find.  Nothing
      --  shares under debugging.
      if Debug = null then
         declare
            use type Ada.Containers.Hash_Type;

            package Position_Vectors is new Ada.Containers.Vectors
              (Index_Type => Positive, Element_Type => Positive);

            function Same (Key : Ada.Containers.Hash_Type)
              return Ada.Containers.Hash_Type;

            function Same (Key : Ada.Containers.Hash_Type)
              return Ada.Containers.Hash_Type is (Key);

            package Bucket_Maps is new Ada.Containers.Hashed_Maps
              (Key_Type => Ada.Containers.Hash_Type,
               Element_Type => Position_Vectors.Vector,
               Hash => Same, Equivalent_Keys => "=",
               "=" => Position_Vectors."=");

            Buckets : Bucket_Maps.Map;

            --  What Signatures_Have_One_ABI compares, and nothing it may
            --  let differ: its flags, its counts and each part's carrier
            --  size, convention and escape, and an aggregate or array
            --  part's length, element and nominal identity.  Signatures with
            --  one ABI have one digest.
            function ABI_Digest (Signature : Landin.IR.Signature_Id)
              return Ada.Containers.Hash_Type;

            function ABI_Digest (Signature : Landin.IR.Signature_Id)
              return Ada.Containers.Hash_Type
            is
               Result : Ada.Containers.Hash_Type := 0;

               procedure Mix (Value : Natural);

               procedure Mix (Value : Natural) is
               begin
                  Result := Result * 31 + Ada.Containers.Hash_Type (Value);
               end Mix;

               procedure Mix (Part : Landin.IR.Signature_Part);

               procedure Mix (Part : Landin.IR.Signature_Part) is
               begin
                  Mix (Landin.IR.Parameter_Convention'Pos (Part.Convention));
                  Mix (Boolean'Pos (Part.Escaping));
                  if Part.Kind in Landin.Types.Scalar_Name
                    and then Part.Kind not in Landin.Types.Float_Name
                  then
                     Mix (Landin.Targets.Scalar_Size'Pos
                       (Landin.Types.Storage_Size
                          (Landin.Types.Scalar_Name (Part.Kind), Facts)));
                  else
                     Mix (100 + Landin.Types.Type_Kind'Pos (Part.Kind));
                  end if;
                  if Part.Kind in Landin.Types.Aggregate
                                | Landin.Types.Fixed_Array
                  then
                     Mix (Natural (Part.Length mod 2 ** 30));
                     Mix (Landin.Types.Scalar_Name'Pos (Part.Element));
                     Mix (if Part.Nominal = Landin.IR.No_Nominal_Type then 0
                          else Landin.IR.Nominal_Identities.Position
                            (Of_Unit, Part.Nominal));
                  end if;
               end Mix;
            begin
               if Signature = Landin.IR.No_Signature then
                  return 0;
               end if;
               Mix (Boolean'Pos
                 (Landin.IR.Signature_Uses_C_ABI (Of_Unit, Signature)));
               Mix (Boolean'Pos
                 (Landin.IR.Signature_Has_Erased_Self (Of_Unit, Signature)));
               Mix (Boolean'Pos
                 (Landin.IR.Signature_Never_Returns (Of_Unit, Signature)));
               Mix (Boolean'Pos
                 (Landin.IR.Signature_Is_Variadic (Of_Unit, Signature)));
               Mix (Boolean'Pos (Landin.IR.Signature_Errors
                 (Of_Unit, Signature) = Landin.IR.No_Atom_Set));
               Mix (Landin.IR.Signature_Parameter_Count (Of_Unit, Signature));
               Mix (Landin.IR.Signature_Result_Count (Of_Unit, Signature));
               for Index in 1 .. Landin.IR.Signature_Parameter_Count
                 (Of_Unit, Signature)
               loop
                  Mix (Landin.IR.Nth_Signature_Parameter
                    (Of_Unit, Signature, Index));
               end loop;
               for Index in 1 .. Landin.IR.Signature_Result_Count
                 (Of_Unit, Signature)
               loop
                  Mix (Landin.IR.Nth_Signature_Result
                    (Of_Unit, Signature, Index));
               end loop;
               return Result;
            end ABI_Digest;
         begin
            for Right in 1 .. Landin.IR.Item_Count (Of_Unit) loop
               declare
                  Item : constant Landin.IR.Item_Id :=
                    Landin.IR.Item_Id (Right);
                  Template : constant Landin.IR.Declaration_Id :=
                    Landin.IR.Generic_Template_Of (Of_Unit, Item);
               begin
                  if Landin.IR.Kind_Of (Of_Unit, Item) = Landin.IR.Routine
                    and then not Landin.IR.Is_External (Of_Unit, Item)
                    and then (if Optimized then
                                Shareable (Right)
                                and then not Has_Inline_Map_Table (Right)
                              else Template /= Landin.IR.No_Declaration)
                  then
                     declare
                        Key : constant Ada.Containers.Hash_Type :=
                          (if Optimized
                           then Machine.Digest (Streams (Right))
                           else Ada.Containers.Hash_Type (Template))
                          * 31 + ABI_Digest
                            (Landin.IR.Signature_Of (Of_Unit, Item));
                        Found : constant Bucket_Maps.Cursor :=
                          Buckets.Find (Key);
                     begin
                        if Bucket_Maps.Has_Element (Found) then
                           for Left of Buckets.Constant_Reference (Found)
                           loop
                              if Final_Bodies_Can_Share
                                (Landin.IR.Item_Id (Left), Item)
                              then
                                 Shared_With (Right) :=
                                   Landin.IR.Item_Id (Left);
                                 --  Sharing uses streams and signatures,
                                 --  never the discarded assembly text.
                                 Bodies (Right) :=
                                   Unbounded.Null_Unbounded_String;
                                 exit;
                              end if;
                           end loop;
                           Buckets.Reference (Found).Append (Right);
                        else
                           Buckets.Insert
                             (Key, Position_Vectors.To_Vector (Right, 1));
                        end if;
                     end;
                  end if;
               end;
            end loop;
         end;
      end if;

      for Index in 1 .. Landin.IR.Item_Count (Of_Unit) loop
         declare
            Item : constant Landin.IR.Item_Id := Landin.IR.Item_Id (Index);
         begin
            if Landin.IR.Kind_Of (Of_Unit, Item) = Landin.IR.Routine then
               if Landin.IR.Is_External (Of_Unit, Item) then
                  null;
               elsif Shared_With (Index) = Landin.IR.No_Item then
                  Begin_Item_Section
                    (".text.landin_routine_", """ax"",@progbits", Index);
                  --  Speed starts every routine on a cache line, so where
                  --  its loops and branches fall within a line is its own
                  --  code's doing and no longer moves when a routine before
                  --  it grows or shrinks.  Without it, reverse-complement's
                  --  unchanged hot loop came to share instruction cache sets
                  --  with the routines it calls when inlining grew earlier
                  --  ones, ran from the decoder rather than the op cache,
                  --  and took a third longer than with this alignment.
                  if Options.Optimize = Landin.Optimization.Speed then
                     Put (Character'Val (9) & ".p2align 6");
                  end if;
                  Unbounded.Append (Out_Text, Bodies (Index));
                  Bodies (Index) := Unbounded.Null_Unbounded_String;
                  Landin.Build_Reports.Append (Report, Statistics (Index));
               else
                  --  An alias is still this routine's symbol: an exported one
                  --  keeps its visibility and its function type, so a
                  --  linker and a debugger see it as before the fold.
                  if Is_Exported_Item (Item) then
                     Emit (".globl " & Symbol (Item));
                  end if;
                  Put_Directive (Function_Type (Symbol (Item)));
                  Emit
                    (".set " & Symbol (Item) & ", "
                     & Symbol (Shared_With (Index)));
                  --  An alias adds no instruction or frame storage of its own.
                  --  Its representative's report describes the executed body.
                  Landin.Build_Reports.Append
                    (Report, Landin.Build_Reports.Routine_Statistics'
                       (Item => Item, Shared_With => Shared_With (Index),
                        others => <>));
               end if;
            elsif Landin.Backend.In_Read_Only_Section (Of_Unit, Facts, Item)
            then
               Any_Read_Only := True;
            elsif Is_All_Zero (Item) then
               Any_Reserved := True;
            else
               Any_Written := True;
            end if;
         end;
      end loop;

      for From in Landin.Types.Float_Name loop
         if Float_Decode_Used (From) then
            Emit_Float_Decode (From);
         end if;
      end loop;

      --  D450 and D447.  The switch routine is out of line, one per
      --  program, so that its unwind information is exact at every
      --  instruction rather than threaded through a caller's frame.  It is
      --  called with the address to save through in %rdi and the stack
      --  pointer to resume in %rsi.  It pushes %rbp, the callee-saved
      --  registers and the current stack's limit (D472) on the leaving
      --  stack, stores %rsp, loads the resumed one and pops the limit into
      --  its cell and the same six registers before returning into the
      --  resumed context.
      --  Both stacks hold the same 64 bytes at the switch, so one CFA rule,
      --  %rsp plus what remains pushed, is right at every instruction:
      --  stopped before the store, a debugger unwinds into the leaving
      --  fibre's frames, and after the load into the resumed fibre's.
      --  Every caller-saved register is left changed, as by a call.  On
      --  Windows the routine is Emit_Windows_Switch's, below.
      --
      --  The start routine is the return address of a prepared stack's
      --  first frame: the switch's pops leave the entry in %r12, its
      --  argument in %r13 and zero in %rbp, so the frame-pointer chain ends
      --  at the entry's first frame, and its unwind information says the
      --  return address is undefined, which ends a debugger's walk there.
      --  A first frame returns past the routine's opening nop, never run,
      --  because a debugger looks up a return address less one and must
      --  find it inside this description and this symbol.  An entry is
      --  `-> noreturn`; if it returns anyway, that is D232's `unreachable`
      --  at site zero, as a firmware entry's return is.
      if Stack_Used then
         declare
            Pushed : constant array (1 .. 6) of String (1 .. 4) :=
              ["%rbp", "%rbx", "%r12", "%r13", "%r14", "%r15"];

            --  D2479 and D2480: Windows' switch saves the limit and the
            --  TEB's base, limit and deallocation base for the stack it
            --  leaves, in that order above the stack pointer it stores, and
            --  puts back those the resumed stack saved, before the same
            --  six registers.  Its table describes the six pushes and the
            --  four words' allocation, every instruction until the
            --  allocation is undone runs with all of them on the stack, and
            --  what follows is an epilogue Windows' unwinder reads, ADD to
            --  RSP, pops and RET; both stacks hold the same words at the
            --  switch, so one table is right on either side of the load of
            --  RSP.
            procedure Emit_Windows_Switch;
            procedure Emit_Windows_Switch is
               subtype Word_Index is Natural range 0 .. 3;
               Area : constant String :=
                 Trimmed (Natural'Image (8 * (1 + TEB_Words)));
               --  The limit's cell, then the TEB's StackBase, StackLimit
               --  and DeallocationStack.
               function Saved (Index : Word_Index) return String
                 is (case Index is
                       when 0 => Limit_Cell,
                       when 1 => "%gs:8",
                       when 2 => "%gs:16",
                       when 3 => "%gs:5240");
               function At_Slot (Index : Natural) return String
                 is ((if Index = 0 then ""
                      else Trimmed (Natural'Image (8 * Index)))
                     & "(%rsp)");
            begin
               Emit (".seh_proc " & Stack_Switcher);
               for Index in Pushed'Range loop
                  Emit ("pushq " & Pushed (Index));
                  Emit (".seh_pushreg " & Pushed (Index));
               end loop;
               Emit ("subq $" & Area & ", %rsp");
               Emit (".seh_stackalloc " & Area);
               Emit (".seh_endprologue");
               --  %r11 keeps the thread's block for the cell: the same
               --  thread resumes on the other stack.
               if Windows_Threads then
                  Thread_Base ("%r11");
               end if;
               for Index in Word_Index loop
                  Emit ("movq " & Saved (Index) & ", %rax");
                  Emit ("movq %rax, " & At_Slot (Index));
               end loop;
               Emit ("movq %rsp, (%rdi)");
               Emit ("movq %rsi, %rsp");
               for Index in Word_Index loop
                  Emit ("movq " & At_Slot (Index) & ", %rax");
                  Emit ("movq %rax, " & Saved (Index));
               end loop;
               Emit ("addq $" & Area & ", %rsp");
               for Index in reverse Pushed'Range loop
                  Emit ("popq " & Pushed (Index));
               end loop;
               Emit ("ret");
               Emit (".seh_endproc");
            end Emit_Windows_Switch;
         begin
            Put (Character'Val (9)
                 & Section (".text.landin_stack", """ax"",@progbits"));
            Put_Directive (Function_Type (Stack_Switcher));
            Put (Stack_Switcher & ":");
            if COFF then
               Emit_Windows_Switch;
            else
               if CFI then
                  Emit (".cfi_startproc");
               end if;
               for Index in Pushed'Range loop
                  Emit ("pushq " & Pushed (Index));
                  if CFI then
                     Emit (".cfi_def_cfa_offset "
                           & Trimmed (Natural'Image (8 + 8 * Index)));
                     Emit (".cfi_offset " & Pushed (Index) & ", -"
                           & Trimmed (Natural'Image (8 + 8 * Index)));
                  end if;
               end loop;
               Emit ("pushq " & Limit_Cell);
               if CFI then
                  Emit (".cfi_def_cfa_offset 64");
               end if;
               Emit ("movq %rsp, (%rdi)");
               Emit ("movq %rsi, %rsp");
               Emit ("popq " & Limit_Cell);
               if CFI then
                  Emit (".cfi_def_cfa_offset 56");
               end if;
               for Index in reverse Pushed'Range loop
                  Emit ("popq " & Pushed (Index));
                  if CFI then
                     Emit (".cfi_def_cfa_offset "
                           & Trimmed (Natural'Image (8 * Index)));
                     Emit (".cfi_restore " & Pushed (Index));
                  end if;
               end loop;
               Emit ("ret");
               if CFI then
                  Emit (".cfi_endproc");
               end if;
            end if;
            if COFF and then Debug /= null then
               Put (Codeview.Routine_End (Local_Prefix, Stack_Switcher) & ":");
            end if;
            Put_Directive (Size_To_Here (Stack_Switcher));

            Put_Directive (Function_Type (Stack_Start));
            Put (Stack_Start & ":");
            if CFI then
               Emit (".cfi_startproc");
               Emit (".cfi_undefined %rip");
            end if;
            --  D2480: on Windows the start routine's table describes no
            --  prologue, so an unwinder takes its return address from the
            --  stack, the zero word the first frame laid, which ends its
            --  walk there.
            if COFF then
               Emit (".seh_proc " & Stack_Start);
               Emit (".seh_endprologue");
            end if;
            Emit ("nop");
            Put (Stack_Entered & ":");
            Emit ("movq %r13, %rdi");
            Emit ("call *%r12");
            if Panic /= null and then Landin.Panics.Handler (Panic.all)
              /= Landin.IR.No_Item
            then
               Emit ("movl $" & Trimmed (Positive'Image
                 (Landin.Panics.Code
                    (Panic.all, Landin.Panics.Unreachable))) & ", %edi");
               Emit ("xorl %esi, %esi");
               Emit ("call " & Symbol (Landin.Panics.Handler (Panic.all)));
               Emit ("ud2");
            elsif Panic /= null
              and then Landin.Panics.Reports_Default (Panic.all)
            then
               Emit_Report_Call
                 (Landin.Provenance.No_Origin, Landin.Panics.Unreachable);
            else
               Emit ("ud2");
            end if;
            if CFI then
               Emit (".cfi_endproc");
            end if;
            if COFF then
               Emit (".seh_endproc");
            end if;
            if COFF and then Debug /= null then
               Put (Codeview.Routine_End (Local_Prefix, Stack_Start) & ":");
            end if;
            Put_Directive (Size_To_Here (Stack_Start));
         end;
      end if;

      --  D2092's pool, after every routine that reads it.
      for Pattern of Pool_32 loop
         Put (Character'Val (9) & Section
              (".rodata.cst4.landin_"
               & (if True then "f32_" else "f64_")
               & Trimmed (Landin.Types.Magnitude'Image (Pattern)),
               """aM"",@progbits,4"));
         Emit (".p2align 2");
         Put (Pool_Label (True, Pattern) & ":");
         Emit (".long " & Trimmed (Landin.Types.Magnitude'Image (Pattern)));
      end loop;
      for Pattern of Pool_64 loop
         Put (Character'Val (9) & Section
              (".rodata.cst8.landin_"
               & (if False then "f32_" else "f64_")
               & Trimmed (Landin.Types.Magnitude'Image (Pattern)),
               """aM"",@progbits,8"));
         Emit (".p2align 3");
         Put (Pool_Label (False, Pattern) & ":");
         Emit (".quad " & Trimmed (Landin.Types.Magnitude'Image (Pattern)));
      end loop;
      --  D4560: the sign bit of every lane of a YMM register, which a
      --  vector negation flips, as the scalar one does.
      for Single in Sign_Mask_Used'Range loop
         if Sign_Mask_Used (Single) then
            Put (Character'Val (9) & Section
                 (".rodata.cst32.landin_vector_sign_"
                  & (if Single then "f32" else "f64"),
                  """aM"",@progbits,32"));
            Emit (".p2align 5");
            Put (Sign_Mask_Label (Single) & ":");
            for Lane in 1 .. (if Single then 8 else 4) loop
               Emit ((if Single then ".long 0x80000000"
                      else ".quad 0x8000000000000000"));
            end loop;
         end if;
      end loop;

      --  D161: read-only images sit in `.rodata`, so a write through a
      --  reference the checker should have refused faults instead of
      --  silently changing every reader's literal.  D3014: so does every
      --  immutable module value whose image the loader need not write,
      --  a wholly zero one with its zeros.
      if Any_Read_Only then
         for Index in 1 .. Landin.IR.Item_Count (Of_Unit) loop
            declare
               Item : constant Landin.IR.Item_Id :=
                 Landin.IR.Item_Id (Index);
            begin
               if Landin.IR.Kind_Of (Of_Unit, Item) = Landin.IR.Datum
                 and then Landin.Backend.In_Read_Only_Section
                   (Of_Unit, Facts, Item)
               then
                  Begin_Item_Section
                    (".rodata.landin_datum_", """a"",@progbits", Index);
                  if Landin.IR.Is_Read_Only (Of_Unit, Item) then
                     Emit_Array_Image_Datum (Item);
                  elsif Is_All_Zero (Item) then
                     if Landin.IR.Result_Of (Of_Unit, Item)
                        = Landin.Types.Aggregate
                     then
                        Emit_Aggregate_Datum (Item);
                     elsif Landin.IR.Result_Of (Of_Unit, Item)
                           = Landin.Types.Fixed_Array
                     then
                        Emit_Array_Datum (Item);
                     else
                        Emit_Reserved
                          (Item,
                           Landin.Targets.Byte_Count
                             (Landin.Targets.Bytes
                                (Size_Of
                                   (Landin.IR.Result_Of (Of_Unit, Item),
                                    Facts))),
                           Landin.Targets.Alignment_Of
                             (Facts,
                              Size_Of
                                (Landin.IR.Result_Of (Of_Unit, Item),
                                 Facts)));
                     end if;
                  elsif Landin.IR.Result_Of (Of_Unit, Item)
                     = Landin.Types.Aggregate
                  then
                     Emit_Recursive_Image_Datum (Item);
                  elsif Landin.IR.Has_Slice_Image (Of_Unit, Item) then
                     Emit_Slice_Image_Datum (Item);
                  elsif Landin.IR.Result_Of (Of_Unit, Item)
                        = Landin.Types.Fixed_Array
                  then
                     Emit_Array_Image_Datum (Item);
                  else
                     Emit_Datum (Item);
                  end if;
               end if;
            end;
         end loop;
      end if;

      if Landin.IR.Evidence_Count (Of_Unit) > 0 then
         declare
            Kept : constant Kept_Entries :=
              Kept_Evidence_Entries
                (Of_Unit,
                 (if Panic = null then Landin.IR.No_Item
                  else Landin.Panics.Handler (Panic.all)),
                 Meanings, Names);
         begin
            for Position in 1 .. Landin.IR.Evidence_Count (Of_Unit) loop
               declare
                  Evidence : constant Landin.IR.Evidence_Id :=
                    Landin.IR.Evidence_Id (Position);
                  Alias_Previous : constant Boolean := Position > 1
                    and then Shares_Evidence_Table
                      (Of_Unit, Landin.IR.Evidence_Id (Position - 1),
                       Evidence);
                  Alias_Next : constant Boolean :=
                    Position < Landin.IR.Evidence_Count (Of_Unit)
                      and then Shares_Evidence_Table
                        (Of_Unit, Evidence,
                         Landin.IR.Evidence_Id (Position + 1));
                  Size : Landin.Targets.Byte_Count;
                  Alignment : Landin.Targets.Byte_Alignment;
               begin
                  if not Alias_Previous then
                     Begin_Item_Section
                       (".data.rel.ro.local.landin_evidence_",
                        """aw"",@progbits", Position);
                     Landin.Backend.Field_Extent
                       (Of_Unit, Landin.IR.Evidence_Represented
                          (Of_Unit, Evidence), Facts, Size, Alignment);
                     Emit
                       (".balign "
                        & Trimmed
                            (Landin.Targets.Byte_Alignment'Image
                               (Landin.Targets.Pointer_Alignment (Facts))));
                     Put (Evidence_Symbol (Evidence) & ":");
                     if Alias_Next then
                        Put (Evidence_Symbol
                          (Landin.IR.Evidence_Id (Position + 1)) & ":");
                     end if;
                     Emit
                       (".quad "
                        & Trimmed (Landin.Targets.Byte_Count'Image (Size)));
                     Emit
                       (".quad "
                        & Trimmed
                            (Landin.Targets.Byte_Alignment'Image (Alignment)));
                     for Which in 1 .. Landin.IR.Evidence_Entry_Count
                       (Of_Unit, Evidence)
                     loop
                        --  D374: an entry nothing can project is a zero word.
                        if Is_Kept (Kept, Evidence, Which) then
                           Emit
                             (".quad "
                              & Symbol
                                  (Landin.IR.Evidence_Entry_Target
                                     (Of_Unit, Evidence, Which)));
                        else
                           Emit (".quad 0");
                        end if;
                     end loop;
                     --  D1949: the parent cells follow the entries.
                     for Cell in 1 .. Landin.IR.Evidence_Parent_Count
                       (Of_Unit, Evidence)
                     loop
                        Emit
                          (".quad "
                           & Evidence_Symbol
                               (Landin.IR.Evidence_Parent_Target
                                  (Of_Unit, Evidence, Cell)));
                     end loop;
                  end if;
               end;
            end loop;
         end;
      end if;

      --  Data follows every routine rather than interrupting them.  Written
      --  first and reserved second, in the order the declarations were made
      --  inside each; each object is its own collectable input section.
      if Any_Written then
         for Index in 1 .. Landin.IR.Item_Count (Of_Unit) loop
            declare
               Item : constant Landin.IR.Item_Id :=
                 Landin.IR.Item_Id (Index);
            begin
               if Landin.IR.Kind_Of (Of_Unit, Item) = Landin.IR.Datum
                 and then not Landin.Backend.In_Read_Only_Section
                   (Of_Unit, Facts, Item)
                 and then not Is_All_Zero (Item)
               then
                  Begin_Item_Section
                    (".data.landin_datum_", """aw"",@progbits", Index);
                  if Landin.IR.Result_Of (Of_Unit, Item)
                     = Landin.Types.Aggregate
                  then
                     Emit_Recursive_Image_Datum (Item);
                  elsif Landin.IR.Has_Slice_Image (Of_Unit, Item) then
                     Emit_Slice_Image_Datum (Item);
                  elsif Landin.IR.Result_Of (Of_Unit, Item)
                        = Landin.Types.Fixed_Array
                  then
                     Emit_Array_Image_Datum (Item);
                  else
                     Emit_Datum (Item);
                  end if;
               end if;
            end;
         end loop;
      end if;

      --  Reserved data are laid out smallest first (Smallest_First), so
      --  the one object as large as RIP-relative reach admits sits last.
      if Any_Reserved then
         declare
            function Reserved (Index : Positive) return Boolean
            is (Landin.IR.Kind_Of (Of_Unit, Landin.IR.Item_Id (Index))
                  = Landin.IR.Datum
                and then not Landin.Backend.In_Read_Only_Section
                  (Of_Unit, Facts, Landin.IR.Item_Id (Index))
                and then Is_All_Zero (Landin.IR.Item_Id (Index)));

            Count : Natural := 0;
         begin
            for Index in 1 .. Landin.IR.Item_Count (Of_Unit) loop
               if Reserved (Index) then
                  Count := Count + 1;
               end if;
            end loop;
            declare
               Items : Landin.Backend.Item_Array (1 .. Count);
               Extents : Landin.Backend.Extent_Array (1 .. Count);
               Next : Natural := 0;
            begin
               for Index in 1 .. Landin.IR.Item_Count (Of_Unit) loop
                  if Reserved (Index) then
                     Next := Next + 1;
                     Items (Next) := Landin.IR.Item_Id (Index);
                     Extents (Next) :=
                       Reserved_Extent (Landin.IR.Item_Id (Index));
                  end if;
               end loop;
               for Item of Landin.Backend.Smallest_First (Items, Extents)
               loop
                  --  D496: a thread's instances are laid out by the system
                  --  from the image's TLS segment, every one zeroed.
                  if Landin.Backend.In_Thread_Storage (Of_Unit, Facts, Item)
                  then
                     Begin_Item_Section
                       (".tbss.landin_datum_", """awT"",@nobits",
                        Positive (Item));
                  else
                     Begin_Item_Section
                       (".bss.landin_datum_", """aw"",@nobits",
                        Positive (Item));
                  end if;
                  if Landin.IR.Result_Of (Of_Unit, Item)
                     = Landin.Types.Aggregate
                  then
                     Emit_Aggregate_Datum (Item);
                  elsif Landin.IR.Result_Of (Of_Unit, Item)
                        = Landin.Types.Fixed_Array
                  then
                     Emit_Array_Datum (Item);
                  else
                     Emit_Reserved
                       (Item,
                        Landin.Targets.Byte_Count
                          (Landin.Targets.Bytes
                             (Size_Of
                                (Landin.IR.Result_Of (Of_Unit, Item),
                                 Facts))),
                        Landin.Targets.Alignment_Of
                          (Facts,
                           Size_Of
                             (Landin.IR.Result_Of (Of_Unit, Item),
                              Facts)));
                  end if;
               end loop;
            end;
         end;
      end if;

      --  D361's writer, which D5020 calls from every failed check: the
      --  record after the call says which line, and the writer forms it
      --  in Buffer_Bytes of stack, below the stack pointer in x86-64's red
      --  zone on Linux and below the aligned stack elsewhere, or finds it
      --  whole in the table.  It keeps a frame record on every system.
      --  Standard error is descriptor 2, and the line's address and length
      --  go as a C call's first two arguments.
      --  Linux is asked by its system call, which a static image has;
      --  FreeBSD only through its C library, which every FreeBSD image
      --  links, so the stack is aligned for C first.  It does not return:
      --  the terminal instruction follows, as it follows every report.
      --  The return address stays where the call put it, so a debugger's
      --  backtrace names the failed check.
      if Reports.Used then
         Put (Character'Val (9)
              & Section (".text.landin_trap_report", """ax"",@progbits"));
         Put_Directive (Function_Type (Reporter));
         Put (Reporter & ":");
         if CFI then
            Emit (".cfi_startproc");
         end if;
         if Landin.Targets.Capabilities.Hosted_System_Of (Facts)
           = Landin.Targets.Capabilities.Linux
         then
            --  A frame record, as off Linux, so that a debugger that
            --  unwinds by the frame pointer finds the failed check's frame
            --  above this one rather than its caller's.
            Emit ("pushq %rbp");
            if CFI then
               Emit (".cfi_def_cfa_offset 16");
               Emit (".cfi_offset %rbp, -16");
            end if;
            Emit ("movq %rsp, %rbp");
            if CFI then
               Emit (".cfi_def_cfa_register %rbp");
            end if;
            Emit ("movq 8(%rbp), %rdi");
            Emit_Report_Line ("-" & Trimmed (Natural'Image
              (Landin.Backend.Trap_Reports.Buffer_Bytes)) & "(%rsp)");
            Emit ("movq %rsi, %rdx");
            Emit ("movq %rdi, %rsi");
            Emit ("movl $2, %edi");
            Emit ("movl $1, %eax");
            Emit ("syscall");
         else
            if COFF then
               Emit (".seh_proc " & Reporter);
            end if;
            Emit ("pushq %rbp");
            if CFI then
               Emit (".cfi_def_cfa_offset 16");
               Emit (".cfi_offset %rbp, -16");
            end if;
            if COFF then
               Emit (".seh_pushreg %rbp");
            end if;
            Emit ("movq %rsp, %rbp");
            if CFI then
               Emit (".cfi_def_cfa_register %rbp");
            end if;
            if COFF then
               Emit (".seh_setframe %rbp, 0");
               Emit (".seh_endprologue");
            end if;
            --  D491: in a program that prepares a stack, the C call runs
            --  on the report's own stack, aligned for C, whatever stack
            --  failed; the frame pointer still names the frame record,
            --  so a debugger unwinds to the failed check.
            if Prepares and then Report_Stack_Bytes > 0 then
               --  D498: one report stack serves every thread.  The first
               --  report claims it; a later one writes nothing and waits
               --  for the first to end the process.
               if Landin.Backend.Report_Claims_Latch (Facts) then
                  Emit ("movl $1, %eax");
                  Emit ("xchgl %eax, " & Report_Latch & "(%rip)");
                  Emit ("testl %eax, %eax");
                  Emit ("jz " & Report_Latch & "_claimed");
                  Put (Report_Latch & "_waiting:");
                  Emit ("pause");
                  Emit ("jmp " & Report_Latch & "_waiting");
                  Put (Report_Latch & "_claimed:");
               end if;
               Emit ("leaq " & Report_Stack & "+"
                     & Trimmed (Landin.Targets.Byte_Count'Image
                       (Report_Stack_Bytes)) & "(%rip), %rsp");
               if COFF then
                  --  Windows dispatches the trap's exception only on a
                  --  stack within the bounds the thread's TEB holds, its
                  --  base at GS:8 and its limit at GS:16: the report's
                  --  stack becomes the thread's before anything faults.
                  Emit ("movq %rsp, %gs:8");
                  Emit ("leaq " & Report_Stack & "(%rip), %rax");
                  Emit ("movq %rax, %gs:16");
               end if;
            else
               Emit ("andq $-16, %rsp");
            end if;
            Emit ("subq $" & Trimmed (Natural'Image
              (Landin.Backend.Trap_Reports.Buffer_Bytes)) & ", %rsp");
            Emit ("movq 8(%rbp), %rdi");
            Emit_Report_Line ("(%rsp)");
            if COFF then
               --  Windows: standard error is kernel32's handle -12, and
               --  WriteFile takes the handle, the bytes, their count,
               --  where to say how many it wrote and no overlap.  The
               --  shadow area the convention reserves for four register
               --  arguments sits below the fifth, and RDI and RSI, which
               --  hold the line, survive GetStdHandle as the convention
               --  preserves them.
               Emit ("subq $48, %rsp");
               Emit ("movl $-12, %ecx");
               Emit ("call GetStdHandle");
               Emit ("movq %rax, %rcx");
               Emit ("movq %rdi, %rdx");
               Emit ("movl %esi, %r8d");
               Emit ("leaq 40(%rsp), %r9");
               Emit ("movq $0, 32(%rsp)");
               Emit ("call WriteFile");
            else
               Emit ("movq %rsi, %rdx");
               Emit ("movq %rdi, %rsi");
               Emit ("movl $2, %edi");
               Emit ("call " & Landin.Targets.Capabilities.Link_Symbol
                 (Link_Facts, "write"));
            end if;
         end if;
         Emit ("ud2");
         if CFI then
            Emit (".cfi_endproc");
         end if;
         if COFF then
            Emit (".seh_endproc");
         end if;
         Put_Directive (Size_To_Here (Reporter));
         --  D5020's table: each entry's offset from the table, zero for a
         --  kind no site names, then the strings, and a final empty one.
         Put (Character'Val (9) & Section
              (".rodata.landin_trap_table", """a"",@progbits"));
         Emit (".p2align 2");
         Put (Report_Table & ":");
         for Index in 0 .. Reports.Count - 1 loop
            Emit (if Reports.Text (Index) = "" then ".4byte 0"
                  else ".4byte " & Report_Entry (Index) & "-"
                    & Report_Table);
         end loop;
         for Index in 0 .. Reports.Count - 1 loop
            if Reports.Text (Index) /= "" then
               Put (Report_Entry (Index) & ":");
               Emit (".asciz " & Landin.Backend.Trap_Reports.Quoted
                 (Reports.Text (Index)));
            end if;
         end loop;
         Emit (".byte 0");
         if Prepares and then Report_Stack_Bytes > 0 then
            Emit (Push_Section (".bss.landin_report_stack",
                                """aw"",@nobits"));
            Emit (".balign 16");
            Put (Report_Stack & ":");
            Emit (".zero " & Trimmed (Landin.Targets.Byte_Count'Image
              (Report_Stack_Bytes)));
            Emit (ELF.Pop_Section);
            if Landin.Backend.Report_Claims_Latch (Facts) then
               Emit (Push_Section (".bss.landin_report_latch",
                                   """aw"",@nobits"));
               Emit (".balign 4");
               Put (Report_Latch & ":");
               Emit (".zero 4");
               Emit (ELF.Pop_Section);
            end if;
         end if;
      end if;

      if Debug /= null and then COFF then
         Unbounded.Append (Out_Text, Codeview.Sections
           (Of_Unit, Meanings, Names, Facts, Options, Debug.all,
            Local_Prefix, Symbol'Access, Is_Exported_Item'Access,
            Cached_Plan'Access, Cached_Frame'Access, Trapped'Access,
            Stack_Switch => (if Stack_Used then Stack_Switcher else ""),
            Stack_Start => (if Stack_Used then Stack_Start else "")));
      elsif Debug /= null then
         Unbounded.Append (Out_Text, Dwarf.Sections
           (Of_Unit, Meanings, Names, Facts, Options, Debug.all,
            Local_Prefix, Symbol'Access, Cached_Plan'Access,
            Cached_Frame'Access, Trapped'Access));
      end if;
      if not COFF then
         Put (Character'Val (9) & ELF.No_Executable_Stack);
      end if;
      if Stack_Used then
         if Landin.Backend.Has_Threads (Facts) then
            Emit (Push_Section (".tbss.landin_stack_limit",
                                """awT"",@nobits"));
         else
            Emit (Push_Section (".bss.landin_stack_limit",
                                """aw"",@nobits"));
         end if;
         Emit (".balign 8");
         Put (Stack_Limit & ":");
         Emit (".zero 8");
         Emit (ELF.Pop_Section);
      end if;
      --  D2954: every import or export whose link name the assembler would
      --  take as its own label is spelled by its substitute, and the
      --  object's directives bind each substitute to its name.
      if COFF then
         declare
            Opened : Boolean := False;
         begin
            for Index in 1 .. Landin.IR.Item_Count (Of_Unit) loop
               declare
                  Item : constant Landin.IR.Item_Id :=
                    Landin.IR.Item_Id (Index);
                  Name : constant String :=
                    Unbounded.To_String (Allocated_Symbols (Index));
               begin
                  if Landin.Targets.Capabilities.Is_COFF_Private (Name)
                    and then (Landin.IR.Is_External (Of_Unit, Item)
                              or else Is_Exported_Item (Item))
                  then
                     if not Opened then
                        Emit (Landin.Backend.COFF.Directives_Section);
                        Opened := True;
                     end if;
                     Emit (Landin.Backend.COFF.Alternate_Name
                             (Name,
                              Defined => not Landin.IR.Is_External
                                (Of_Unit, Item)));
                  end if;
               end;
            end loop;
         end;
      end if;
      --  Windows' TLS directory, which no C runtime brings (D2188): the
      --  template's bounds, the `.tls` section's first byte and the
      --  `.tls$zzz` marker's, which every `.tls$NAME` sorts between, the
      --  index the loader writes, no callbacks, and no zeros beyond the
      --  template.  LLD points the image's directory entry at the symbol
      --  `_tls_used`, which it keeps whether or not anything refers to
      --  it, so a program with no thread storage has no directory.
      if Windows_Threads
        and then (Stack_Used
                  or else
                    (for some Index in 1 .. Landin.IR.Item_Count (Of_Unit)
                     => Landin.Backend.In_Thread_Storage
                          (Of_Unit, Facts, Landin.IR.Item_Id (Index))))
      then
         Emit (Push_Section (".data.landin_tls", """aw"",@progbits"));
         Emit (".balign 8");
         Emit (".globl _tls_used");
         Put ("_tls_used:");
         Emit (".quad " & Local_Prefix & "landin_tls_start");
         Emit (".quad " & Local_Prefix & "landin_tls_end");
         Emit (".quad _tls_index");
         Emit (".quad " & Local_Prefix & "landin_tls_callbacks");
         Emit (".long 0");
         Emit (".long 0");
         Emit (".globl _tls_index");
         Put ("_tls_index:");
         Emit (".long 0");
         Emit (".balign 8");
         Put (Local_Prefix & "landin_tls_callbacks:");
         Emit (".quad 0");
         Emit (ELF.Pop_Section);
         --  D2327: the start marker holds a byte, as the C runtime's
         --  `_tls_start` does.  Microsoft's linker folds the template into
         --  `.rdata` and counts a SECREL32 from the `.tls` contribution,
         --  and an empty one it drops, so every offset counted from
         --  `.rdata`'s start instead; LLD counts from the same byte.
         Emit (".pushsection .tls,""dw""");
         Put (Local_Prefix & "landin_tls_start:");
         Emit (".byte 0");
         Emit (ELF.Pop_Section);
         Emit (".pushsection .tls$zzz,""dw""");
         Put (Local_Prefix & "landin_tls_end:");
         Emit (ELF.Pop_Section);
      end if;
      if Panic /= null and then Landin.Panics.Handler (Panic.all)
        /= Landin.IR.No_Item
      then
         Emit (Push_Section (".bss.landin_panic", """aw"",@nobits"));
         Emit (".balign 4");
         Put (Local_Prefix & "landin_panic_active:");
         Emit (".zero 4");
         Emit (ELF.Pop_Section);
      end if;
      Assembly := Out_Text;
   end Emit;

end Landin.Backend.X86_64;
