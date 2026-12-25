with Ada.Containers.Vectors;
with Landin.IR.Control_Flow;
with Landin.IR.Dominance;
with Landin.IR.Effects;
with Landin.IR.Scratch_Arrays;
with Landin.IR.Verifier;

package body Landin.IR.Hoisting is
   use type Ada.Containers.Count_Type;
   use type Landin.Optimization.Objective;
   use type Landin.Types.Magnitude;
   use type Landin.Targets.Architecture;

   subtype Code_Ref is Code_Vectors.Constant_Reference_Type;

   package Block_Arrays is new Scratch_Arrays (Block_Id, No_Block);
   package Counts is new Scratch_Arrays (Natural, 0);
   package Flags is new Scratch_Arrays (Boolean, False);

   --  What a value in a qualifying loop is: something the loop changes;
   --  an invariant operand not worth moving on its own, a constant an
   --  instruction can take as it is or a load of a slot the loop leaves
   --  alone; or an invariant value that may move.
   --  A load of a slot that holds an address the loop leaves alone is
   --  Copied: it may be stored before the loop with the store it feeds
   --  (D6080), but nothing is computed from it there.
   type Value_Class is (Varies, Copied, Operand_Only, Invariant);
   package Classes is new Scratch_Arrays (Value_Class, Varies);

   --  One moved value: its item, the preheader it is made in, the value,
   --  and the new slot that carries it, which is the item's next.
   type Move is record
      Item : Item_Id := No_Item;
      Preheader : Block_Id := No_Block;
      Value : Value_Id := No_Value;
      Slot : Slot_Id := No_Slot;
      Carrier : Slot_Record;
      --  An address move makes Place's address, which the loop's element
      --  accesses then reach through Slot, rather than Value.
      Address : Boolean := False;
      Place : Storage;
      --  A store move (D6080) stores Value to Slot, the loop's own slot,
      --  whose one store in the loop it replaces; no new slot carries it.
      Existing : Boolean := False;
   end record;
   package Move_Vectors is new Ada.Containers.Vectors (Positive, Move);
   package Value_Maps is new Ada.Containers.Vectors (Positive, Value_Id);
   package Block_Maps is new Ada.Containers.Vectors (Positive, Block_Id);

   type Storage_Pair is array (1 .. 2) of Storage;

   function Plain (Code : Instruction) return Boolean
     is (Code.Pointee = No_Pointee
         and then Code.Signature = No_Signature
         and then Code.Atom_Set = No_Atom_Set);

   function Number_Result (Code : Instruction) return Boolean
     is (Code.Result in Landin.Types.Integer_Name
           | Landin.Types.Float_Name);

   procedure Run
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective) is
   begin
      Verifier.Verify (Into, Facts);
      Run_On_Verified (Into, Facts, Objective);
   end Run;

   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective)
   is
      --  How many registers a loop's slots and moved values may take
      --  before a move would push a slot out of its register: the slot
      --  registers each backend allocates over an interval, less a few
      --  its values use.  RV64 offers floats eighteen float registers
      --  (D3696).
      Integer_Budget : constant Natural :=
        (case Landin.Targets.Architecture_Of (Facts) is
            when Landin.Targets.X86_64 => 4,
            when Landin.Targets.Arm64 => 12,
            when Landin.Targets.RV64 => 10,
            when others => 0);
      --  D6080: a store moves only in a loop whose integer slots fit
      --  these, since the slot then lives over the whole loop.  arm64's
      --  allocator moved a longer-lived slot to the frame in a loop with
      --  more slots than its budget; x86-64's kept fasta's in registers
      --  over a loop of twelve.
      Store_Integer_Budget : constant Natural :=
        (case Landin.Targets.Architecture_Of (Facts) is
            when Landin.Targets.X86_64 => Natural'Last,
            when others => Integer_Budget);
      Float_Budget : constant Natural :=
        (case Landin.Targets.Architecture_Of (Facts) is
            when Landin.Targets.X86_64 => 13,
            when Landin.Targets.Arm64 => 16,
            when Landin.Targets.RV64 => 16,
            when others => 0);

      --  SysV x86-64 preserves no XMM register across a call, so a
      --  float moved out of a loop that calls would wait in memory; a
      --  loop without one offers its slots XMM1-XMM13 (D2159).
      Float_Lost : constant Boolean :=
        Landin.Targets.Architecture_Of (Facts) = Landin.Targets.X86_64;

      --  RISC-V compares two registers, or one with zero, so there a
      --  constant a loop compares with is made in every iteration unless
      --  a register holds it.
      Compares_Registers : constant Boolean :=
        Landin.Targets.Architecture_Of (Facts) = Landin.Targets.RV64;

      --  Which arrays' addresses a loop holds.  arm64 forms both a
      --  frame array's and a module datum's address with instructions of
      --  their own each time; x86-64 indexes a frame array from rbp in the
      --  access itself, so only a datum's leaq is worth a register there.
      --  RV64 measured no better with either.
      Frame_Bases : constant Boolean :=
        Landin.Targets.Architecture_Of (Facts) = Landin.Targets.Arm64;
      Datum_Bases : constant Boolean :=
        Landin.Targets.Architecture_Of (Facts)
          in Landin.Targets.Arm64 | Landin.Targets.X86_64;

      procedure Hoist;
      procedure Hoist is
         Moves : Move_Vectors.Vector;
         --  By index in Into.Code: the move a value becomes a load for, and
         --  whether it is dropped.  By index in Into.Blocks: the first move
         --  a preheader makes.
         Root_Owner : constant Counts.Owner :=
           Counts.Create (Natural (Into.Code.Length));
         Drop_Owner : constant Flags.Owner :=
           Flags.Create (Natural (Into.Code.Length));
         Reach_Owner : constant Counts.Owner :=
           Counts.Create (Natural (Into.Code.Length));
         --  By index in Into.Code: the chain move whose slot a value is
         --  stored in right after it is made (D6100).
         Carry_Owner : constant Counts.Owner :=
           Counts.Create (Natural (Into.Code.Length));
         --  By index in Into.Slots: the carrier an address temporary is
         --  read as in its place, once its one store is dropped (D6100).
         Alias_Owner : constant Counts.Owner :=
           Counts.Create (Natural (Into.Slots.Length));
         First_Move_Owner : constant Counts.Owner :=
           Counts.Create (Natural (Into.Blocks.Length));
         Touched_Owner : constant Flags.Owner :=
           Flags.Create (Item_Count (Into));

         procedure Plan_Item (Item : Item_Id);
         procedure Plan_Item (Item : Item_Id) is
            Item_Before_Moves : constant Natural := Natural (Moves.Length);
            Held : constant Item_Record :=
              Into.Items.Element (Positive (Item));
            Root : Counts.Elements renames Root_Owner.Data.all;
            Drop : Flags.Elements renames Drop_Owner.Data.all;
            Reach : Counts.Elements renames Reach_Owner.Data.all;
            Carry : Counts.Elements renames Carry_Owner.Data.all;
            Alias : Counts.Elements renames Alias_Owner.Data.all;
            First_Move : Counts.Elements renames First_Move_Owner.Data.all;
            Total : constant Natural := Held.Blocks.Count;
            Graph : constant Control_Flow.Graph :=
              Control_Flow.Make (Into, Item);
            Eligible_Owner : constant Flags.Owner :=
              Flags.Create (Held.Slots.Count);
            Eligible : Flags.Elements renames Eligible_Owner.Data.all;
            Stored_In_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Held.Slots.Count);
            Stored_In : Block_Arrays.Elements renames Stored_In_Owner.Data.all;
            Class_Owner : constant Classes.Owner :=
              Classes.Create (Held.Values.Count);
            Class : Classes.Elements renames Class_Owner.Data.all;
            Live_Owner : constant Counts.Owner :=
              Counts.Create (Held.Values.Count);
            Live : Counts.Elements renames Live_Owner.Data.all;
            --  The depth-first walk, as Landin.IR.Layout's.
            Order_Owner : constant Counts.Owner := Counts.Create (Total);
            Order : Counts.Elements renames Order_Owner.Data.all;
            Tried_Owner : constant Counts.Owner := Counts.Create (Total);
            Tried : Counts.Elements renames Tried_Owner.Data.all;
            On_Path_Owner : constant Flags.Owner := Flags.Create (Total);
            On_Path : Flags.Elements renames On_Path_Owner.Data.all;
            Path_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Total);
            Path : Block_Arrays.Elements renames Path_Owner.Data.all;
            Heads_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Total);
            Heads : Block_Arrays.Elements renames Heads_Owner.Data.all;
            Head_Total : Natural := 0;
            First_Back_Owner : constant Counts.Owner := Counts.Create (Total);
            First_Back : Counts.Elements renames First_Back_Owner.Data.all;
            Back_Source_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (2 * Total);
            Back_Source : Block_Arrays.Elements renames
              Back_Source_Owner.Data.all;
            Back_Next_Owner : constant Counts.Owner :=
              Counts.Create (2 * Total);
            Back_Next : Counts.Elements renames Back_Next_Owner.Data.all;
            Back_Total : Natural := 0;
            --  The innermost loop holding each block, by its head; the head
            --  whose loop a block was last found in; that loop's blocks.
            Loop_Of_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Total);
            Loop_Of : Block_Arrays.Elements renames Loop_Of_Owner.Data.all;
            Stamp_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Total);
            Stamp : Block_Arrays.Elements renames Stamp_Owner.Data.all;
            Members_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Total);
            Members : Block_Arrays.Elements renames Members_Owner.Data.all;
            Height : Natural := 0;
            Clock : Natural := 0;
            Added : Natural := 0;
            Seen_Owner : constant Counts.Owner :=
              Counts.Create (Held.Slots.Count);
            Seen : Counts.Elements renames Seen_Owner.Data.all;
            Scan : Natural := 0;
            Parameter_Owner : constant Flags.Owner :=
              Flags.Create (Held.Slots.Count);
            Parameter : Flags.Elements renames Parameter_Owner.Data.all;
            --  A slot only its own stores change: nothing but a load or a
            --  store names it, and no access reaches into it as a place.
            Fixed_Owner : constant Flags.Owner :=
              Flags.Create (Held.Slots.Count);
            Fixed : Flags.Elements renames Fixed_Owner.Data.all;
            Compared_Owner : constant Flags.Owner :=
              Flags.Create (Held.Values.Count);
            Compared : Flags.Elements renames Compared_Owner.Data.all;
            Counted_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Held.Slots.Count);
            Counted : Block_Arrays.Elements renames Counted_Owner.Data.all;
            --  D6081: a slot read and written only whole or field by
            --  field, which nothing else names, and the loop whose blocks
            --  last wrote it in any way.
            Fielded_Owner : constant Flags.Owner :=
              Flags.Create (Held.Slots.Count);
            Fielded : Flags.Elements renames Fielded_Owner.Data.all;
            --  D6080: a scalar slot that nothing names but its loads, its
            --  stores and the indirect accesses through the address it
            --  holds.  Every Eligible slot is one.
            Copyable_Owner : constant Flags.Owner :=
              Flags.Create (Held.Slots.Count);
            Copyable : Flags.Elements renames Copyable_Owner.Data.all;
            Field_Stored_In_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Held.Slots.Count);
            Field_Stored_In : Block_Arrays.Elements renames
              Field_Stored_In_Owner.Data.all;
            --  D6080: each private slot's loads in the routine, and for
            --  the loop last analysed (by Store_Stamp and Load_Stamp) its
            --  stores, the one store's value position, its loads, and
            --  whether its one store moves to the preheader.
            Loads_Total_Owner : constant Counts.Owner :=
              Counts.Create (Held.Slots.Count);
            Loads_Total : Counts.Elements renames Loads_Total_Owner.Data.all;
            Store_Stamp_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Held.Slots.Count);
            Store_Stamp : Block_Arrays.Elements renames
              Store_Stamp_Owner.Data.all;
            Store_Count_Owner : constant Counts.Owner :=
              Counts.Create (Held.Slots.Count);
            Store_Count : Counts.Elements renames Store_Count_Owner.Data.all;
            Store_At_Owner : constant Counts.Owner :=
              Counts.Create (Held.Slots.Count);
            Store_At : Counts.Elements renames Store_At_Owner.Data.all;
            Load_Stamp_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Held.Slots.Count);
            Load_Stamp : Block_Arrays.Elements renames
              Load_Stamp_Owner.Data.all;
            Load_Count_Owner : constant Counts.Owner :=
              Counts.Create (Held.Slots.Count);
            Load_Count : Counts.Elements renames Load_Count_Owner.Data.all;
            Moved_Store_Owner : constant Block_Arrays.Owner :=
              Block_Arrays.Create (Held.Slots.Count);
            Moved_Store : Block_Arrays.Elements renames
              Moved_Store_Owner.Data.all;
            Dominators : Dominance.Tree;
            Dominators_Built : Boolean := False;

            function Code_At (Value : Value_Id) return Code_Ref
              is (Into.Code.Constant_Reference
                    (Held.Values.First + Positive (Value)));

            function Operand (Code : Instruction; Position : Positive)
              return Value_Id
              is (Into.Operands.Element (Code.First_Arg + Position));

            function Block_Start (Block : Block_Id) return Natural
              is (Into.Blocks.Element (Held.Blocks.First + Positive (Block))
                    .First_Value - Held.Values.First);

            function Block_Length (Block : Block_Id) return Natural
              is (Into.Blocks.Element (Held.Blocks.First + Positive (Block))
                    .Values);

            function Ending (Block : Block_Id) return Code_Ref
              is (Code_At (Value_Id (Block_Start (Block)
                                     + Block_Length (Block))));

            procedure Pin (Place : Storage);
            procedure Pin (Place : Storage) is
            begin
               case Place.Kind is
                  when Frame_Slot =>
                     if Place.Slot /= No_Slot then
                        Eligible (Positive (Place.Slot)) := False;
                        Fixed (Positive (Place.Slot)) := False;
                        Fielded (Positive (Place.Slot)) := False;
                        Copyable (Positive (Place.Slot)) := False;
                     end if;
                  when Runtime_Address =>
                     if Place.Address /= No_Slot then
                        Eligible (Positive (Place.Address)) := False;
                        Fielded (Positive (Place.Address)) := False;
                        Copyable (Positive (Place.Address)) := False;
                     end if;
                  when Module_Datum => null;
               end case;
            end Pin;

            --  An operation that, over invariant operands, may be made
            --  before the loop: no trap, call, memory access or control.
            function Movable (Code : Instruction) return Boolean;
            function Movable (Code : Instruction) return Boolean is
            begin
               if not Plain (Code) or else Code.Args = 0 then
                  return False;
               end if;
               case Code.Op is
                  when Complement | Logical_Not | Square_Root
                     | Half_Conversion
                     | Wrapping_Multiply | Wrapping_Add | Wrapping_Subtract
                     | Bitwise_And | Bitwise_Xor | Bitwise_Or | Rotate_Left
                     | Multiply_High | Comparison_Kind | Choose | Bit_Cast
                     | Fused_Multiply_Add =>
                     return True;
                  when Add | Subtract | Multiply | Negation =>
                     return Code.Result in Landin.Types.Float_Name
                       or else Code.Unchecked;
                  when Divide =>
                     return Code.Result in Landin.Types.Float_Name;
                  --  D4713: a conversion that cannot trap and changes the
                  --  representation: an integer to a float, an f32 to an
                  --  f64, or an integer to a wider one holding every
                  --  value of its type.  A conversion to an integer of the
                  --  same width may make an address, whose consumers ask
                  --  what produced it, so it stays.
                  when Conversion =>
                     declare
                        From : constant Landin.Types.Type_Kind :=
                          Code_At (Operand (Code, 1)).Result;
                     begin
                        if From in Landin.Types.Integer_Name
                          and then Code.Result in Landin.Types.Float_Name
                        then
                           return True;
                        elsif From = Landin.Types.F32
                          and then Code.Result = Landin.Types.F64
                        then
                           return True;
                        elsif From in Landin.Types.Integer_Name
                          and then Code.Result in Landin.Types.Integer_Name
                        then
                           declare
                              Source : constant Landin.Types.Integer_Name :=
                                Landin.Types.Integer_Name (From);
                              Target : constant Landin.Types.Integer_Name :=
                                Landin.Types.Integer_Name (Code.Result);
                              Source_Width : constant Natural := Natural
                                (Landin.Types.Width (Source, Facts));
                              Target_Width : constant Natural := Natural
                                (Landin.Types.Width (Target, Facts));
                           begin
                              return Target_Width > Source_Width
                                and then
                                  (Landin.Types.Is_Signed (Target)
                                   or else not Landin.Types.Is_Signed
                                     (Source));
                           end;
                        end if;
                        return False;
                     end;
                  when Shift_Left | Shift_Right =>
                     --  A shift traps only on a negative amount ([1950]).
                     declare
                        Amount : constant Landin.Types.Type_Kind :=
                          Code_At (Operand (Code, 2)).Result;
                     begin
                        return Code.Unchecked
                          or else (Amount in Landin.Types.Integer_Name
                                   and then not Landin.Types.Is_Signed
                                     (Landin.Types.Integer_Name (Amount)));
                     end;
                  when others =>
                     return False;
               end case;
            end Movable;

            --  D6100: an element's address that is a function of its index
            --  and of a base that only a store to its address slot
            --  changes: no check, path, variant or field below the
            --  element's own.
            function Element_Address (Code : Instruction) return Boolean
              is (Code.Op = Storage_Address and then Plain (Code)
                  and then Code.Indexed_Address and then Code.Unchecked
                  and then Code.Args = 1
                  and then Code.Nested.Count = 0
                  and then Code.Below_Element.Count = 0
                  and then Code.Variant_Case = 0
                  and then Code.Variant_Payload_Field = 0
                  and then Code.Result in Landin.Types.Integer_Name
                  and then
                    (Code.Destination.Kind /= Runtime_Address
                     or else (Code.Destination.Address /= No_Slot
                              and then Fixed
                                (Positive (Code.Destination.Address)))));

            --  Whether two element addresses are the same address when
            --  their indexes are loads of one slot, or one constant.
            function Same_Address (Left, Right : Instruction) return Boolean;
            function Same_Address (Left, Right : Instruction) return Boolean
            is
            begin
               if not Element_Address (Left)
                 or else not Element_Address (Right)
                 or else Left.Destination /= Right.Destination
                 or else Left.Element_Field /= Right.Element_Field
                 or else Left.Result /= Right.Result
               then
                  return False;
               end if;
               declare
                  L : constant Code_Ref := Code_At (Operand (Left, 1));
                  R : constant Code_Ref := Code_At (Operand (Right, 1));
               begin
                  return L.Result = R.Result and then L.Op = R.Op
                    and then
                      ((L.Op = Load and then L.Slot = R.Slot
                        and then Eligible (Positive (L.Slot)))
                       or else (L.Op = Number and then L.Number = R.Number
                                and then L.Negated = R.Negated));
               end;
            end Same_Address;

            --  The address slot an element address V is carried to in its
            --  block, as a carrier of V's own made elsewhere would be:
            --  its shape, with no name, home or origin of its own.  A
            --  carrier that is not Addressed says V fills none.
            function Carrier_Of (V : Positive) return Slot_Record;
            function Carrier_Of (V : Positive) return Slot_Record is
               Made : constant Code_Ref := Code_At (Value_Id (V));
               Block : constant Block_Id := Made.In_Block;
            begin
               for Later in V + 1
                 .. Block_Start (Block) + Block_Length (Block)
               loop
                  declare
                     Code : constant Code_Ref :=
                       Code_At (Value_Id (Later));
                  begin
                     if Code.Op = Store and then Code.Args = 1
                       and then Operand (Code, 1) = Value_Id (V)
                     then
                        declare
                           Filled : Slot_Record := Into.Slots.Element
                             (Held.Slots.First + Positive (Code.Slot));
                        begin
                           if Filled.Addressed then
                              Filled.Declaration := No_Declaration;
                              Filled.Home := No_Slot;
                              Filled.Origin := No_Slot;
                              Filled.First_Piece := No_Slot;
                              Filled.Site := Made.Site;
                              Filled.Inlined := Into.Blocks.Element
                                (Held.Blocks.First + Positive (Block))
                                .Inlined;
                              return Filled;
                           end if;
                        end;
                     end if;
                  end;
               end loop;
               return (others => <>);
            end Carrier_Of;

            --  Whether Code indexes a whole array of plain scalars, a frame
            --  slot that is not a parameter or a module datum: the storage,
            --  and the shape an address slot reaching it has.
            function Array_Reached
              (Code : Instruction; Place : out Storage;
               Shape : out Field_Shape) return Boolean;
            function Array_Reached
              (Code : Instruction; Place : out Storage;
               Shape : out Field_Shape) return Boolean is
            begin
               Place := (Kind => Module_Datum, Datum => No_Item);
               Shape := (others => <>);
               if Code.Op not in Load_Element | Store_Element
                 or else Code.Element_Field /= 0 or else Code.Nested.Count /= 0
                 or else Code.Below_Element.Count /= 0
                 or else Code.Variant_Case /= 0
                 or else Code.Variant_Payload_Field /= 0
                 or else Code.Signature /= No_Signature
               then
                  return False;
               end if;
               if Code.Slot /= No_Slot then
                  declare
                     Slot : constant Slot_Record := Into.Slots.Element
                       (Held.Slots.First + Positive (Code.Slot));
                  begin
                     if not Frame_Bases or else not Slot.Array_Shape
                       or else Slot.Addressed
                       or else Parameter (Positive (Code.Slot))
                     then
                        return False;
                     end if;
                  end;
                  Place := (Kind => Frame_Slot, Slot => Code.Slot);
                  Shape := Whole_Slot_Array_Shape (Into, Item, Code.Slot);
               elsif Datum_Bases and then Code.Named /= No_Item
                 and then Result_Of (Into, Code.Named)
                   = Landin.Types.Fixed_Array
               then
                  Place := (Kind => Module_Datum, Datum => Code.Named);
                  Shape := Whole_Array_Shape (Into, Code.Named);
               else
                  return False;
               end if;
               return Shape.Kind = Array_Field_Shape
                 and then Shape.Nominal = No_Nominal_Type
                 and then Shape.Signature = No_Signature
                 and then Shape.Atoms = No_Atom_Set
                 and then Shape.Pointee = No_Pointee
                 and then Shape.Packing.Bits = 0;
            end Array_Reached;

            procedure Analyse (Head : Block_Id);
            procedure Analyse (Head : Block_Id) is
               Member_Total : Natural := 0;
               Read_At : Positive;
               Edge : Natural;
               Escaped : Boolean := False;
               Preheader : Block_Id := No_Block;
               Outside : Natural := 0;
               Integer_Held : Natural := 0;
               Float_Held : Natural := 0;
               Calls : Boolean := False;
               Loop_Moves : constant Natural := Natural (Moves.Length);

               --  Whether a move of Code may take one more register, and
               --  the move of an equal constant this loop already made.
               function Room (Code : Instruction) return Boolean
                 is (if Code.Result in Landin.Types.Float_Name
                     then Float_Held < Float_Budget
                       and then not (Calls and then Float_Lost)
                     else Integer_Held < Integer_Budget);

               --  Whether a slot read only within an iteration may hold a
               --  register over the whole loop, taking it if so.
               function Claim (Slot : Slot_Id) return Boolean;
               function Claim (Slot : Slot_Id) return Boolean is
               begin
                  if Into.Slots.Element
                    (Held.Slots.First + Positive (Slot)).Of_Type
                    in Landin.Types.Float_Name
                  then
                     if Float_Held < Float_Budget
                       and then not (Calls and then Float_Lost)
                     then
                        Float_Held := Float_Held + 1;
                        return True;
                     end if;
                  elsif Integer_Held < Integer_Budget then
                     Integer_Held := Integer_Held + 1;
                     return True;
                  end if;
                  return False;
               end Claim;

               function Same_Constant
                 (Code : Instruction; Code_Value : Value_Id) return Natural;
               function Same_Constant
                 (Code : Instruction; Code_Value : Value_Id) return Natural is
               begin
                  --  D6100: equal element addresses share a slot.
                  if Code.Op = Storage_Address then
                     for Index in Loop_Moves + 1 .. Natural (Moves.Length)
                     loop
                        if not Moves.Element (Index).Existing
                          and then not Moves.Element (Index).Address
                          and then Same_Address
                            (Code_At (Moves.Element (Index).Value), Code)
                        then
                           return Index;
                        end if;
                     end loop;
                  end if;
                  --  D6081: equal field reads share a slot too.
                  if Code.Op = Load_Field then
                     for Index in Loop_Moves + 1 .. Natural (Moves.Length)
                     loop
                        declare
                           Earlier : constant Code_Ref :=
                             Code_At (Moves.Element (Index).Value);
                        begin
                           if not Moves.Element (Index).Existing
                             and then not Moves.Element (Index).Address
                             and then Earlier.Op = Load_Field
                             and then Earlier.Slot = Code.Slot
                             and then Earlier.Part = Code.Part
                             and then Earlier.Result = Code.Result
                             and then Path_Of
                               (Into, Item, Moves.Element (Index).Value)
                               = Path_Of (Into, Item, Code_Value)
                           then
                              return Index;
                           end if;
                        end;
                     end loop;
                  end if;
                  if Code.Op = Number then
                     for Index in Loop_Moves + 1 .. Natural (Moves.Length)
                     loop
                        declare
                           Earlier : constant Code_Ref :=
                             Code_At (Moves.Element (Index).Value);
                        begin
                           if Earlier.Op = Number
                             and then Earlier.Result = Code.Result
                             and then Earlier.Number = Code.Number
                             and then Earlier.Negated = Code.Negated
                           then
                              return Index;
                           end if;
                        end;
                     end loop;
                  end if;
                  return 0;
               end Same_Constant;

               procedure Classify_All;
               procedure Classify_All is
               begin
                  for Index in 1 .. Member_Total loop
                     declare
                        Block : constant Block_Id := Members (Index);
                        First : constant Positive := Block_Start (Block) + 1;
                        Last : constant Natural :=
                          Block_Start (Block) + Block_Length (Block);
                     begin
                        if Loop_Of (Positive (Block)) = Head then
                           for V in First .. Last loop
                              declare
                                 Code : constant Code_Ref :=
                                   Code_At (Value_Id (V));
                                 All_Invariant : Boolean := True;
                              begin
                                 if not Plain (Code) then
                                    Class (V) := Varies;
                                 elsif Code.Op = Load then
                                    Class (V) :=
                                      (if Stored_In (Positive (Code.Slot))
                                          = Head
                                       then Varies
                                       elsif Eligible (Positive (Code.Slot))
                                       then Operand_Only
                                       elsif Copyable (Positive (Code.Slot))
                                       then Copied
                                       else Varies);
                                 --  D6081: a field of a slot no store in
                                 --  the loop reaches is read before it.
                                 elsif Code.Op = Load_Field
                                   and then Code.Slot /= No_Slot
                                   and then Fielded (Positive (Code.Slot))
                                   and then Field_Stored_In
                                     (Positive (Code.Slot)) /= Head
                                   and then Number_Result (Code)
                                 then
                                    Class (V) := Invariant;
                                 elsif Code.Op in Number | Truth | Atom then
                                    Class (V) :=
                                      (if Code.Result
                                           in Landin.Types.Float_Name
                                       then Invariant else Operand_Only);
                                 elsif Element_Address (Code) then
                                    --  D6100: an element of a base the
                                    --  loop does not change, at an
                                    --  invariant index; held across a
                                    --  call it would push the loop's own
                                    --  slots out of the saved registers.
                                    Class (V) :=
                                      (if Class (Positive (Operand (Code, 1)))
                                            not in Varies | Copied
                                         and then
                                           (Code.Destination.Kind
                                              /= Runtime_Address
                                            or else Stored_In
                                              (Positive
                                                 (Code.Destination.Address))
                                              /= Head)
                                         and then Carrier_Of (V).Addressed
                                         and then not Calls
                                       then Invariant else Varies);
                                 elsif Movable (Code) then
                                    for A in 1 .. Code.Args loop
                                       All_Invariant := All_Invariant
                                         and then Class
                                           (Positive (Operand (Code, A)))
                                           not in Varies | Copied;
                                    end loop;
                                    Class (V) :=
                                      (if All_Invariant then Invariant
                                       else Varies);
                                 else
                                    Class (V) := Varies;
                                 end if;
                              end;
                           end loop;
                        end if;
                     end;
                  end loop;
               end Classify_All;

               procedure Join (Block : Block_Id);
               procedure Join (Block : Block_Id) is
               begin
                  if Stamp (Positive (Block)) /= Head then
                     Stamp (Positive (Block)) := Head;
                     Member_Total := Member_Total + 1;
                     Members (Member_Total) := Block;
                  end if;
               end Join;
            begin
               if Head = First_Block then
                  return;
               end if;
               Join (Head);
               Edge := First_Back (Positive (Head));
               while Edge /= 0 loop
                  Join (Back_Source (Edge));
                  Edge := Back_Next (Edge);
               end loop;
               Read_At := 2;
               while Read_At <= Member_Total and then not Escaped loop
                  Edge := Control_Flow.First_Predecessor
                    (Graph, Members (Read_At));
                  while Edge /= 0 loop
                     declare
                        Source : constant Block_Id :=
                          Control_Flow.Predecessor (Graph, Edge);
                     begin
                        Escaped := Escaped or else Source = First_Block;
                        Join (Source);
                     end;
                     Edge := Control_Flow.Next_Predecessor (Graph, Edge);
                  end loop;
                  Read_At := Read_At + 1;
               end loop;
               for Index in 1 .. Member_Total loop
                  if Loop_Of (Positive (Members (Index))) = No_Block then
                     Loop_Of (Positive (Members (Index))) := Head;
                  end if;
               end loop;
               if Escaped then
                  return;
               end if;
               --  The one block outside the loop that reaches its head.
               Edge := Control_Flow.First_Predecessor (Graph, Head);
               while Edge /= 0 loop
                  declare
                     Source : constant Block_Id :=
                       Control_Flow.Predecessor (Graph, Edge);
                  begin
                     if Stamp (Positive (Source)) /= Head then
                        Outside := Outside + 1;
                        Preheader := Source;
                     end if;
                  end;
                  Edge := Control_Flow.Next_Predecessor (Graph, Edge);
               end loop;
               if Outside /= 1 or else Ending (Preheader).Op /= Jump
                 or else First_Move (Held.Blocks.First + Positive (Preheader))
                   /= 0
               then
                  return;
               end if;
               for Index in 1 .. Member_Total loop
                  declare
                     Block : constant Block_Id := Members (Index);
                  begin
                     for V in Block_Start (Block) + 1
                       .. Block_Start (Block) + Block_Length (Block)
                     loop
                        declare
                           Code : constant Code_Ref :=
                             Code_At (Value_Id (V));
                        begin
                           if Code.Op in Store | Store_Field
                             and then Code.Slot /= No_Slot
                             and then Fielded (Positive (Code.Slot))
                           then
                              Field_Stored_In (Positive (Code.Slot)) := Head;
                           end if;
                           if Code.Op = Store
                             and then Copyable (Positive (Code.Slot))
                           then
                              Stored_In (Positive (Code.Slot)) := Head;
                              if Store_Stamp (Positive (Code.Slot)) /= Head
                              then
                                 Store_Stamp (Positive (Code.Slot)) := Head;
                                 Store_Count (Positive (Code.Slot)) := 0;
                              end if;
                              Store_Count (Positive (Code.Slot)) :=
                                Store_Count (Positive (Code.Slot)) + 1;
                              Store_At (Positive (Code.Slot)) := V;
                           elsif Code.Op = Load
                             and then Copyable (Positive (Code.Slot))
                           then
                              if Load_Stamp (Positive (Code.Slot)) /= Head
                              then
                                 Load_Stamp (Positive (Code.Slot)) := Head;
                                 Load_Count (Positive (Code.Slot)) := 0;
                              end if;
                              Load_Count (Positive (Code.Slot)) :=
                                Load_Count (Positive (Code.Slot)) + 1;
                           end if;
                        end;
                     end loop;
                  end;
               end loop;
               --  The slots the loop needs in registers: those some block
               --  of it reads before it writes them.
               for Index in 1 .. Member_Total loop
                  declare
                     Block : constant Block_Id := Members (Index);
                  begin
                     Scan := Scan + 1;
                     for V in Block_Start (Block) + 1
                       .. Block_Start (Block) + Block_Length (Block)
                     loop
                        declare
                           Code : constant Code_Ref :=
                             Code_At (Value_Id (V));
                        begin
                           Calls := Calls
                             or else Effects.Of_Code (Code.Op).Calls;
                           if Code.Op in Load | Store
                             and then Seen (Positive (Code.Slot)) /= Scan
                           then
                              Seen (Positive (Code.Slot)) := Scan;
                              if Code.Op = Load
                                and then Counted (Positive (Code.Slot))
                                  /= Head
                              then
                                 Counted (Positive (Code.Slot)) := Head;
                                 if Into.Slots.Element
                                   (Held.Slots.First
                                    + Positive (Code.Slot)).Of_Type
                                   in Landin.Types.Float_Name
                                 then
                                    Float_Held := Float_Held + 1;
                                 else
                                    Integer_Held := Integer_Held + 1;
                                 end if;
                              end if;
                           end if;
                        end;
                     end loop;
                  end;
               end loop;
               Classify_All;
               --  D6080: a private slot the loop stores once, with a value
               --  that does not vary, in a block of its own whose store
               --  comes before every load of the slot, which only the loop
               --  reads, holds that value from the store on: the store is
               --  made at the end of the preheader instead, and the loop
               --  reads a slot it no longer stores.
               declare
                  Any : Boolean := False;
               begin
                  for Index in 1 .. Member_Total loop
                     declare
                        Block : constant Block_Id := Members (Index);
                     begin
                        if Loop_Of (Positive (Block)) = Head then
                           for V in Block_Start (Block) + 1
                             .. Block_Start (Block) + Block_Length (Block)
                           loop
                              declare
                                 Code : constant Code_Ref :=
                                   Code_At (Value_Id (V));
                              begin
                                 if Code.Op = Store
                                   and then not Calls
                                   and then Copyable (Positive (Code.Slot))
                                   and then Store_Count (Positive (Code.Slot))
                                     = 1
                                   and then Load_Stamp (Positive (Code.Slot))
                                     = Head
                                   and then Load_Count (Positive (Code.Slot))
                                     = Loads_Total (Positive (Code.Slot))
                                   and then Class
                                     (Positive (Operand (Code, 1))) /= Varies
                                   and then Code_At (Operand (Code, 1)).Op
                                     in Load | Load_Field
                                   and then
                                     (Counted (Positive (Code.Slot)) = Head
                                      or else Claim (Code.Slot))
                                   and then Integer_Held
                                     <= Store_Integer_Budget
                                 then
                                    Moved_Store (Positive (Code.Slot)) := Head;
                                    Any := True;
                                 end if;
                              end;
                           end loop;
                        end if;
                     end;
                  end loop;
                  if Any then
                     if not Dominators_Built then
                        Dominance.Build (Dominators, Graph);
                        Dominators_Built := True;
                     end if;
                     --  A load the store does not come before reads what
                     --  the slot held on entry.
                     for Index in 1 .. Member_Total loop
                        declare
                           Block : constant Block_Id := Members (Index);
                        begin
                           for V in Block_Start (Block) + 1
                             .. Block_Start (Block) + Block_Length (Block)
                           loop
                              declare
                                 Code : constant Code_Ref :=
                                   Code_At (Value_Id (V));
                              begin
                                 if Code.Op = Load
                                   and then Moved_Store (Positive (Code.Slot))
                                     = Head
                                 then
                                    declare
                                       At_Store : constant Natural :=
                                         Store_At (Positive (Code.Slot));
                                       Store_Block : constant Block_Id :=
                                         Code_At (Value_Id (At_Store))
                                           .In_Block;
                                    begin
                                       if (if Store_Block = Block
                                           then At_Store > V
                                           else not Dominance.Dominates
                                             (Dominators, Store_Block, Block))
                                       then
                                          Moved_Store (Positive (Code.Slot))
                                            := No_Block;
                                       end if;
                                    end;
                                 end if;
                              end;
                           end loop;
                        end;
                     end loop;
                     Any := False;
                     for Index in 1 .. Member_Total loop
                        declare
                           Block : constant Block_Id := Members (Index);
                        begin
                           for V in Block_Start (Block) + 1
                             .. Block_Start (Block) + Block_Length (Block)
                           loop
                              declare
                                 Code : constant Code_Ref :=
                                   Code_At (Value_Id (V));
                              begin
                                 if Code.Op = Store
                                   and then Moved_Store (Positive (Code.Slot))
                                     = Head
                                 then
                                    Stored_In (Positive (Code.Slot)) :=
                                      No_Block;
                                    Any := True;
                                 end if;
                              end;
                           end loop;
                        end;
                     end loop;
                     --  The loads of a slot whose store moved no longer vary.
                     if Any then
                        Classify_All;
                     end if;
                  end if;
               end;
               for Index in 1 .. Member_Total loop
                  declare
                     Block : constant Block_Id := Members (Index);
                     First : constant Positive := Block_Start (Block) + 1;
                     Last : constant Natural :=
                       Block_Start (Block) + Block_Length (Block);
                  begin
                     if Loop_Of (Positive (Block)) = Head then
                        --  Backward, what still has a reader made as itself:
                        --  an invariant nothing reads is dropped, an invariant
                        --  number something reads moves and reads nothing
                        --  here, and the rest stay and read their operands.
                        for V in reverse First .. Last loop
                           declare
                              Code : constant Code_Ref :=
                                Code_At (Value_Id (V));
                              At_Code : constant Positive :=
                                Held.Values.First + V;
                           begin
                              if Class (V) /= Varies and then Live (V) = 0 then
                                 Drop (At_Code) := True;
                              elsif Code.Op = Store
                                and then Moved_Store (Positive (Code.Slot))
                                  = Head
                              then
                                 Drop (At_Code) := True;
                                 Moves.Append
                                   (Move'(Item => Item, Preheader => Preheader,
                                     Value => Operand (Code, 1),
                                     Slot => Code.Slot,
                                     Carrier => <>,
                                     Address => False,
                                     Place => <>,
                                     Existing => True));
                              elsif Number_Result (Code)
                                and then (Class (V) = Invariant
                                          or else Compared (V))
                                and then Same_Constant
                                  (Code, Value_Id (V)) /= 0
                              then
                                 Root (At_Code) :=
                                   Same_Constant (Code, Value_Id (V));
                              elsif Number_Result (Code)
                                and then (Class (V) = Invariant
                                          or else Compared (V))
                                and then Room (Code)
                              then
                                 if Code.Result in Landin.Types.Float_Name
                                 then
                                    Float_Held := Float_Held + 1;
                                 else
                                    Integer_Held := Integer_Held + 1;
                                 end if;
                                 Added := Added + 1;
                                 Moves.Append
                                   (Move'(Item => Item, Preheader => Preheader,
                                     Value => Value_Id (V),
                                     Slot => Slot_Id
                                       (Held.Slots.Count + Added),
                                     Carrier =>
                                       (if Code.Op = Storage_Address
                                        then Carrier_Of (V)
                                        else
                                          (Of_Type => Code.Result,
                                           Site => Code.Site,
                                           Inlined => Into.Blocks.Element
                                             (Held.Blocks.First
                                              + Positive (Block)).Inlined,
                                           others => <>)),
                                     Address => False,
                                     Place => <>,
                                     Existing => False));
                                 Root (At_Code) := Moves.Last_Index;
                              else
                                 for A in 1 .. Code.Args loop
                                    Live (Positive (Operand (Code, A))) :=
                                      Live (Positive (Operand (Code, A))) + 1;
                                    if Compares_Registers
                                      and then Code.Op in Comparison_Kind
                                    then
                                       declare
                                          Read : constant Code_Ref :=
                                            Code_At (Operand (Code, A));
                                       begin
                                          Compared
                                            (Positive (Operand (Code, A))) :=
                                            Read.Op = Number
                                            and then Read.Result
                                              in Landin.Types.Integer_Name
                                            and then Read.Number /= 0;
                                       end;
                                    end if;
                                 end loop;
                              end if;
                           end;
                        end loop;
                     end if;
                  end;
               end loop;
               --  An element access to a whole array, in the frame or a
               --  module datum, reaches it through an address made once.
               for Index in 1 .. Member_Total loop
                  declare
                     Block : constant Block_Id := Members (Index);
                  begin
                     if Loop_Of (Positive (Block)) = Head then
                        for V in Block_Start (Block) + 1
                          .. Block_Start (Block) + Block_Length (Block)
                        loop
                           declare
                              Code : constant Code_Ref :=
                                Code_At (Value_Id (V));
                              Place : Storage;
                              Shape : Field_Shape;
                              Found : Natural := 0;
                           begin
                              if Array_Reached (Code, Place, Shape) then
                                 for M in Loop_Moves + 1
                                   .. Natural (Moves.Length)
                                 loop
                                    if Moves.Element (M).Address
                                      and then Moves.Element (M).Place = Place
                                    then
                                       Found := M;
                                    end if;
                                 end loop;
                                 if Found = 0
                                   and then Integer_Held < Integer_Budget
                                 then
                                    Integer_Held := Integer_Held + 1;
                                    Added := Added + 1;
                                    Moves.Append
                                      (Move'(Item => Item,
                                             Preheader => Preheader,
                                             Value => Value_Id (V),
                                             Slot => Slot_Id
                                               (Held.Slots.Count + Added),
                                             Carrier =>
                                               (Of_Type => Landin.Types.Usize,
                                                Element => Shape,
                                                Addressed => True,
                                                Site => Code.Site,
                                                Inlined => Into.Blocks.Element
                                                  (Held.Blocks.First
                                                   + Positive (Block)).Inlined,
                                                others => <>),
                                             Address => True,
                                             Place => Place,
                                             Existing => False));
                                    Found := Moves.Last_Index;
                                 end if;
                                 Reach (Held.Values.First + V) := Found;
                              end if;
                           end;
                        end loop;
                     end if;
                  end;
               end loop;
            end Analyse;
            --  D6100: an element address a straight run of blocks made
            --  before, in a block that jumps to the next and is its only
            --  way in, is read from a slot the earlier one is stored in,
            --  while neither its index slot nor its base was stored since.
            procedure Reuse_Chains;
            procedure Reuse_Chains is
               --  How many blocks back an earlier address is looked for.
               Reach_Limit : constant := 8;

               function Only_Way_In (Block : Block_Id) return Block_Id;
               function Only_Way_In (Block : Block_Id) return Block_Id is
                  Edge : constant Natural :=
                    Control_Flow.First_Predecessor (Graph, Block);
                  Source : Block_Id;
               begin
                  if Edge = 0
                    or else Control_Flow.Next_Predecessor (Graph, Edge) /= 0
                  then
                     return No_Block;
                  end if;
                  Source := Control_Flow.Predecessor (Graph, Edge);
                  if Source = Block or else Ending (Source).Op /= Jump
                    or else Ending (Source).Target /= Block
                  then
                     return No_Block;
                  end if;
                  return Source;
               end Only_Way_In;

               --  Whether Code stores the index slot or the base of Code.
               function Changes (Code, Of_Address : Instruction)
                 return Boolean
                 is (Code.Op = Store
                     and then
                       (Code.Slot = Code_At (Operand (Of_Address, 1)).Slot
                        or else
                          (Of_Address.Destination.Kind = Runtime_Address
                           and then Code.Slot
                             = Of_Address.Destination.Address)));

               --  Whether the only reader of Value in Block is Reader.
               function Read_Once (Value : Value_Id; Block : Block_Id)
                 return Boolean;
               function Read_Once (Value : Value_Id; Block : Block_Id)
                 return Boolean
               is
                  Readers : Natural := 0;
               begin
                  for V in Block_Start (Block) + 1
                    .. Block_Start (Block) + Block_Length (Block)
                  loop
                     declare
                        Code : constant Code_Ref := Code_At (Value_Id (V));
                     begin
                        for A in 1 .. Code.Args loop
                           if Operand (Code, A) = Value then
                              Readers := Readers + 1;
                           end if;
                        end loop;
                     end;
                  end loop;
                  return Readers = 1;
               end Read_Once;

               function Free (V : Positive) return Boolean
                 is (Root (Held.Values.First + V) = 0
                     and then not Drop (Held.Values.First + V));
            begin
               for B in 1 .. Total loop
                  for V in Block_Start (Block_Id (B)) + 1
                    .. Block_Start (Block_Id (B)) + Block_Length (Block_Id (B))
                  loop
                     declare
                        Code : constant Code_Ref := Code_At (Value_Id (V));
                        Within : Block_Id := Block_Id (B);
                        At_Value : Natural := V - 1;
                        Steps : Natural := 0;
                        Found : Natural := 0;
                        Stopped : Boolean := False;
                     begin
                        if Element_Address (Code) and then Free (V)
                          and then Code_At (Operand (Code, 1)).Op = Load
                          and then Eligible
                            (Positive (Code_At (Operand (Code, 1)).Slot))
                        then
                           while Found = 0 and then not Stopped loop
                              if At_Value = Block_Start (Within) then
                                 Within := Only_Way_In (Within);
                                 Steps := Steps + 1;
                                 if Within = No_Block
                                   or else Within = Block_Id (B)
                                   or else Steps > Reach_Limit
                                 then
                                    Stopped := True;
                                 else
                                    At_Value := Block_Start (Within)
                                      + Block_Length (Within);
                                 end if;
                              else
                                 declare
                                    Earlier : constant Code_Ref :=
                                      Code_At (Value_Id (At_Value));
                                 begin
                                    --  Across a call the slot would wait
                                    --  in memory where forming it again
                                    --  costs less.
                                    if Changes (Earlier, Code)
                                      or else Effects.Of_Code (Earlier.Op)
                                        .Calls
                                    then
                                       Stopped := True;
                                    elsif Same_Address (Earlier, Code)
                                      and then Free (At_Value)
                                      and then Carrier_Of (At_Value).Addressed
                                    then
                                       Found := At_Value;
                                       --  Its index read where it is made.
                                       for Between in
                                         Natural (Operand (Earlier, 1)) + 1
                                           .. At_Value - 1
                                       loop
                                          if Changes
                                            (Code_At (Value_Id (Between)),
                                             Code)
                                          then
                                             Found := 0;
                                             Stopped := True;
                                          end if;
                                       end loop;
                                    end if;
                                 end;
                                 At_Value := At_Value - 1;
                              end if;
                           end loop;
                        end if;
                        if Found /= 0 then
                           if Carry (Held.Values.First + Found) = 0 then
                              Added := Added + 1;
                              Moves.Append
                                (Move'(Item => Item, Preheader => No_Block,
                                       Value => Value_Id (Found),
                                       Slot => Slot_Id
                                         (Held.Slots.Count + Added),
                                       Carrier => Carrier_Of (Found),
                                       Address => False,
                                       Place => <>,
                                       Existing => False));
                              Carry (Held.Values.First + Found) :=
                                Moves.Last_Index;
                           end if;
                           Root (Held.Values.First + V) :=
                             Carry (Held.Values.First + Found);
                           if Read_Once (Operand (Code, 1), Block_Id (B)) then
                              Drop (Held.Values.First
                                    + Positive (Operand (Code, 1))) := True;
                           end if;
                        end if;
                     end;
                  end loop;
               end loop;
            end Reuse_Chains;
            --  D6100: an undeclared address slot that one store fills with
            --  an element address a carrier now holds, and that only
            --  accesses later in that block reach through, is read as the
            --  carrier itself: the store is dropped, and so is the load of
            --  the carrier when nothing else reads it.
            procedure Alias_Temporaries;
            procedure Alias_Temporaries is
               Stores_Owner : constant Counts.Owner :=
                 Counts.Create (Held.Slots.Count);
               Stores : Counts.Elements renames Stores_Owner.Data.all;
               --  The value of each slot's one store, and whether anything
               --  but an access reaching through it as a runtime address
               --  in that store's block, after it, names the slot.
               Filled_At_Owner : constant Counts.Owner :=
                 Counts.Create (Held.Slots.Count);
               Filled_At : Counts.Elements renames Filled_At_Owner.Data.all;
               Named_Owner : constant Flags.Owner :=
                 Flags.Create (Held.Slots.Count);
               Named : Flags.Elements renames Named_Owner.Data.all;

               procedure Reached (Place : Storage; V : Positive);
               procedure Reached (Place : Storage; V : Positive) is
               begin
                  case Place.Kind is
                     when Frame_Slot =>
                        if Place.Slot /= No_Slot then
                           Named (Positive (Place.Slot)) := True;
                        end if;
                     when Runtime_Address =>
                        if Place.Address /= No_Slot then
                           declare
                              T : constant Positive :=
                                Positive (Place.Address);
                           begin
                              if Filled_At (T) = 0 or else Filled_At (T) >= V
                                or else Code_At (Value_Id (Filled_At (T)))
                                  .In_Block
                                  /= Code_At (Value_Id (V)).In_Block
                              then
                                 Named (T) := True;
                              end if;
                           end;
                        end if;
                     when Module_Datum => null;
                  end case;
               end Reached;
            begin
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     if Code.Op = Store then
                        Stores (Positive (Code.Slot)) :=
                          Stores (Positive (Code.Slot)) + 1;
                        Filled_At (Positive (Code.Slot)) := V;
                     elsif Code.Slot /= No_Slot then
                        Named (Positive (Code.Slot)) := True;
                     end if;
                     for A in 1 .. Code.Assembly_Run.Count loop
                        declare
                           Output : constant Slot_Id :=
                             Into.Assembly_Operands.Element
                               (Code.Assembly_Run.First + A).Output;
                        begin
                           if Output /= No_Slot then
                              Named (Positive (Output)) := True;
                           end if;
                        end;
                     end loop;
                  end;
               end loop;
               --  A store is seen before the accesses after it, so a reach
               --  is judged against the one store when it is the only one.
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     Reached (Code.Source, V);
                     Reached (Code.Destination, V);
                  end;
               end loop;
               for V in 1 .. Held.Values.Count loop
                  declare
                     At_Code : constant Positive := Held.Values.First + V;
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                     Moved : constant Natural :=
                       (if Carry (At_Code) /= 0 then Carry (At_Code)
                        elsif Code.Op = Storage_Address
                          and then Root (At_Code) /= 0
                          and then not Moves.Element (Root (At_Code)).Address
                        then Root (At_Code)
                        else 0);
                     Readers : Natural := 0;
                     Dropped : Natural := 0;
                  begin
                     if Moved /= 0 and then not Drop (At_Code) then
                        for Later in V + 1 .. Block_Start (Code.In_Block)
                          + Block_Length (Code.In_Block)
                        loop
                           declare
                              Reader : constant Code_Ref :=
                                Code_At (Value_Id (Later));
                           begin
                              for A in 1 .. Reader.Args loop
                                 if Operand (Reader, A) = Value_Id (V) then
                                    Readers := Readers + 1;
                                    if Reader.Op = Store and then A = 1
                                      and then Stores
                                        (Positive (Reader.Slot)) = 1
                                      and then not Named
                                        (Positive (Reader.Slot))
                                    then
                                       declare
                                          T : constant Slot_Record :=
                                            Into.Slots.Element
                                              (Held.Slots.First
                                               + Positive (Reader.Slot));
                                          C : constant Slot_Record :=
                                            Moves.Element (Moved).Carrier;
                                       begin
                                          if T.Addressed
                                            and then T.Declaration
                                              = No_Declaration
                                            and then Same_Shape
                                              (Into, T.Element, C.Element)
                                          then
                                             Alias (Held.Slots.First
                                                    + Positive (Reader.Slot))
                                               := Natural
                                                 (Moves.Element (Moved).Slot);
                                             Drop (Held.Values.First
                                                   + Later) := True;
                                             Dropped := Dropped + 1;
                                          end if;
                                       end;
                                    end if;
                                 end if;
                              end loop;
                           end;
                        end loop;
                        if Readers = Dropped and then Carry (At_Code) = 0 then
                           Drop (At_Code) := True;
                        end if;
                     end if;
                  end;
               end loop;
            end Alias_Temporaries;
         begin
            for P in 1 .. Parameter_Count (Into, Item) loop
               Parameter (Positive (Nth_Parameter (Into, Item, P))) := True;
            end loop;
            for S in 1 .. Held.Slots.Count loop
               declare
                  Slot : constant Slot_Record :=
                    Into.Slots.Element (Held.Slots.First + S);
               begin
                  Fixed (S) := True;
                  Eligible (S) :=
                    not Slot.Aggregate and then not Slot.Array_Shape
                    and then not Slot.Addressed
                    and then Slot.Signature = No_Signature
                    and then Slot.Atom_Set = No_Atom_Set
                    and then Slot.Pointee = No_Pointee;
                  Fielded (S) := not Slot.Addressed and then not Slot.Vector;
                  Copyable (S) :=
                    not Slot.Aggregate and then not Slot.Array_Shape
                    and then not Slot.Vector;
               end;
            end loop;
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Code_Ref := Code_At (Value_Id (V));
               begin
                  Pin (Code.Source);
                  if Code.Op = Place_Address
                    and then Code.Destination.Kind = Frame_Slot
                    and then Code.Destination.Slot /= No_Slot
                  then
                     --  Fielded's answer waits for where the address goes.
                     Eligible (Positive (Code.Destination.Slot)) := False;
                     Copyable (Positive (Code.Destination.Slot)) := False;
                     Fixed (Positive (Code.Destination.Slot)) := False;
                  else
                     Pin (Code.Destination);
                  end if;
                  if Code.Slot /= No_Slot and then Code.Op not in Load | Store
                  then
                     Eligible (Positive (Code.Slot)) := False;
                     Fixed (Positive (Code.Slot)) := False;
                  end if;
                  if Code.Slot /= No_Slot
                    and then
                      (Code.Op not in Load | Store | Load_Field | Store_Field
                       or else Code.Below_Element.Count /= 0
                       or else Code.Element_Field /= 0
                       or else Code.Variant_Case /= 0
                       or else Code.Variant_Payload_Field /= 0)
                  then
                     Fielded (Positive (Code.Slot)) := False;
                  end if;
                  if Code.Slot /= No_Slot
                    and then Code.Op not in Load | Store | Load_Indirect
                                          | Store_Indirect
                  then
                     Copyable (Positive (Code.Slot)) := False;
                  end if;
                  if Code.Op = Load and then Code.Slot /= No_Slot then
                     Loads_Total (Positive (Code.Slot)) :=
                       Loads_Total (Positive (Code.Slot)) + 1;
                  end if;
                  for A in 1 .. Code.Assembly_Run.Count loop
                     declare
                        Output : constant Slot_Id :=
                          Into.Assembly_Operands.Element
                            (Code.Assembly_Run.First + A).Output;
                     begin
                        if Output /= No_Slot then
                           Eligible (Positive (Output)) := False;
                           Fixed (Positive (Output)) := False;
                           Fielded (Positive (Output)) := False;
                           Copyable (Positive (Output)) := False;
                        end if;
                     end;
                  end loop;
               end;
            end loop;
            --  D6081: a place's address that is only stored, once, to a
            --  slot whose loads only ever address indirect loads, reads
            --  the place and writes nothing, so the place stays Fielded;
            --  any other use of it may write the place.
            declare
               Escapes_Owner : constant Flags.Owner :=
                 Flags.Create (Held.Values.Count);
               Escapes : Flags.Elements renames Escapes_Owner.Data.all;
               Stored_To_Owner : constant Counts.Owner :=
                 Counts.Create (Held.Values.Count);
               Stored_To : Counts.Elements renames Stored_To_Owner.Data.all;
               Reads_Only_Owner : constant Flags.Owner :=
                 Flags.Create (Held.Slots.Count);
               Reads_Only : Flags.Elements renames Reads_Only_Owner.Data.all;
            begin
               for S in 1 .. Held.Slots.Count loop
                  Reads_Only (S) := True;
               end loop;
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     if Code.Slot /= No_Slot
                       and then Code.Op not in Load | Store | Load_Indirect
                     then
                        Reads_Only (Positive (Code.Slot)) := False;
                     end if;
                     for Place of Storage_Pair'(Code.Source, Code.Destination)
                     loop
                        if Place.Kind = Frame_Slot
                          and then Place.Slot /= No_Slot
                        then
                           Reads_Only (Positive (Place.Slot)) := False;
                        elsif Place.Kind = Runtime_Address
                          and then Place.Address /= No_Slot
                        then
                           Reads_Only (Positive (Place.Address)) := False;
                        end if;
                     end loop;
                     for A in 1 .. Code.Args loop
                        declare
                           Used : constant Positive :=
                             Positive (Operand (Code, A));
                        begin
                           if Code.Op = Load_Indirect and then A = 1 then
                              null;
                           elsif Code.Op = Store and then A = 1
                             and then Code_At (Value_Id (Used)).Op
                               = Place_Address
                             and then Stored_To (Used) = 0
                           then
                              Stored_To (Used) := Natural (Code.Slot);
                           else
                              Escapes (Used) := True;
                           end if;
                        end;
                     end loop;
                     for A in 1 .. Code.Assembly_Run.Count loop
                        declare
                           Output : constant Slot_Id :=
                             Into.Assembly_Operands.Element
                               (Code.Assembly_Run.First + A).Output;
                        begin
                           if Output /= No_Slot then
                              Reads_Only (Positive (Output)) := False;
                           end if;
                        end;
                     end loop;
                  end;
               end loop;
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     if Code.Op = Load and then Escapes (V) then
                        Reads_Only (Positive (Code.Slot)) := False;
                     end if;
                  end;
               end loop;
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     if Code.Op = Place_Address
                       and then Code.Destination.Kind = Frame_Slot
                       and then Code.Destination.Slot /= No_Slot
                       and then (Escapes (V) or else Stored_To (V) = 0
                                 or else not Reads_Only (Stored_To (V)))
                     then
                        Fielded (Positive (Code.Destination.Slot)) := False;
                     end if;
                  end;
               end loop;
            end;
            --  The walk from the entry: an edge to a block still on the path
            --  closes a loop there, and heads finish inner loops first.
            Height := 1;
            Clock := 1;
            Path (1) := First_Block;
            Order (1) := 1;
            On_Path (1) := True;
            while Height > 0 loop
               declare
                  Block : constant Positive := Positive (Path (Height));
               begin
                  if Tried (Block) < 2 then
                     Tried (Block) := Tried (Block) + 1;
                     declare
                        Target : constant Block_Id := Control_Flow.Successor
                          (Graph, Block_Id (Block), Tried (Block));
                     begin
                        if Target = No_Block then
                           null;
                        elsif Order (Positive (Target)) = 0 then
                           Clock := Clock + 1;
                           Order (Positive (Target)) := Clock;
                           On_Path (Positive (Target)) := True;
                           Height := Height + 1;
                           Path (Height) := Target;
                        elsif On_Path (Positive (Target)) then
                           Back_Total := Back_Total + 1;
                           Back_Source (Back_Total) := Block_Id (Block);
                           Back_Next (Back_Total) :=
                             First_Back (Positive (Target));
                           First_Back (Positive (Target)) := Back_Total;
                        end if;
                     end;
                  else
                     On_Path (Block) := False;
                     Height := Height - 1;
                     if First_Back (Block) /= 0 then
                        Head_Total := Head_Total + 1;
                        Heads (Head_Total) := Block_Id (Block);
                     end if;
                  end if;
               end;
            end loop;
            for Index in 1 .. Head_Total loop
               declare
                  Before : constant Natural := Natural (Moves.Length);
                  Head : constant Block_Id := Heads (Index);
               begin
                  Analyse (Head);
                  if Natural (Moves.Length) > Before then
                     --  Moves.Element (Before + 1).Preheader is this loop's.
                     First_Move
                       (Held.Blocks.First
                        + Positive (Moves.Element (Before + 1).Preheader)) :=
                       Before + 1;
                  end if;
               end;
            end loop;
            Reuse_Chains;
            Alias_Temporaries;
            if Natural (Moves.Length) > Item_Before_Moves then
               Touched_Owner.Data (Positive (Item)) := True;
            end if;
         end Plan_Item;

         --  Copy every item into fresh slot, code and operand runs: each
         --  item's new slots after its own, each moved value made again at
         --  the end of its preheader and stored, and read where it was.
         procedure Rebuild;
         procedure Rebuild is
            Root : Counts.Elements renames Root_Owner.Data.all;
            Drop : Flags.Elements renames Drop_Owner.Data.all;
            Reach : Counts.Elements renames Reach_Owner.Data.all;
            Carry : Counts.Elements renames Carry_Owner.Data.all;
            Alias : Counts.Elements renames Alias_Owner.Data.all;
            First_Move : Counts.Elements renames First_Move_Owner.Data.all;
            Touched : Flags.Elements renames Touched_Owner.Data.all;
            Slots : Slot_Vectors.Vector;
            Code : Code_Vectors.Vector;
            Args : Value_Ref_Vectors.Vector;
            Assembled : Assembly_Operand_Vectors.Vector;
            Next_Move : Positive := 1;
         begin
            Slots.Reserve_Capacity (Into.Slots.Length + Moves.Length);
            Code.Reserve_Capacity (Into.Code.Length + 2 * Moves.Length);
            Args.Reserve_Capacity (Into.Operands.Length + 2 * Moves.Length);
            Assembled.Reserve_Capacity (Into.Assembly_Operands.Length);
            for I in 1 .. Item_Count (Into) loop
               if not Touched (I) then
                  declare
                     Old : constant Item_Record := Into.Items.Element (I);
                     Held : Item_Record := Old;
                  begin
                     Held.Slots := (First => Natural (Slots.Length),
                                    Count => Old.Slots.Count);
                     for S in 1 .. Old.Slots.Count loop
                        Slots.Append
                          (Into.Slots.Element (Old.Slots.First + S));
                     end loop;
                     Held.Values := (First => Natural (Code.Length),
                                     Count => Old.Values.Count);
                     for B in 1 .. Old.Blocks.Count loop
                        declare
                           At_Block : constant Positive :=
                             Old.Blocks.First + B;
                        begin
                           if Into.Blocks (At_Block).Values > 0 then
                              Into.Blocks (At_Block).First_Value :=
                                Into.Blocks (At_Block).First_Value
                                - Old.Values.First + Held.Values.First;
                           end if;
                        end;
                     end loop;
                     for V in 1 .. Old.Values.Count loop
                        declare
                           Was : constant Code_Ref :=
                             Into.Code.Constant_Reference
                               (Old.Values.First + V);
                           First_Arg : constant Natural :=
                             Natural (Args.Length);
                           First_Asm : constant Natural :=
                             Natural (Assembled.Length);
                        begin
                           for A in 1 .. Was.Args loop
                              Args.Append
                                (Into.Operands.Element (Was.First_Arg + A));
                           end loop;
                           for A in 1 .. Was.Assembly_Run.Count loop
                              Assembled.Append
                                (Into.Assembly_Operands.Element
                                   (Was.Assembly_Run.First + A));
                           end loop;
                           Code.Append (Was.Element.all);
                           declare
                              Placed : constant Code_Vectors.Reference_Type :=
                                Code.Reference (Positive (Code.Length));
                           begin
                              Placed.First_Arg := First_Arg;
                              Placed.Assembly_Run.First := First_Asm;
                           end;
                        end;
                     end loop;
                     Into.Items (I) := Held;
                  end;
               else
                  declare
                     Old : constant Item_Record := Into.Items.Element (I);
                     Held : Item_Record := Old;
                     Map : Value_Maps.Vector;
                     Made_Map : Value_Maps.Vector;
                     Made_In : Block_Maps.Vector;

                     function Old_Code (Value : Value_Id) return Code_Ref
                       is (Into.Code.Constant_Reference
                             (Old.Values.First + Positive (Value)));

                     --  A runtime address read through a temporary a carrier
                     --  stands for reads through the carrier.
                     function Through (Place : Storage) return Storage
                       is (if Place.Kind = Runtime_Address
                             and then Place.Address /= No_Slot
                             and then Alias
                               (Old.Slots.First + Positive (Place.Address))
                                 /= 0
                           then (Kind => Runtime_Address,
                                 Address => Slot_Id
                                   (Alias (Old.Slots.First
                                           + Positive (Place.Address))))
                           else Place);

                     function Append
                       (Made : Instruction;
                        Operands : Value_Ref_Vectors.Vector)
                        return Value_Id;
                     function Append
                       (Made : Instruction;
                        Operands : Value_Ref_Vectors.Vector)
                        return Value_Id
                     is
                        At_Block : constant Positive :=
                          Old.Blocks.First + Positive (Made.In_Block);
                        First_Arg : constant Natural := Natural (Args.Length);
                        First_Asm : constant Natural :=
                          Natural (Assembled.Length);
                     begin
                        for Operand of Operands loop
                           Args.Append (Operand);
                        end loop;
                        for A in 1 .. Made.Assembly_Run.Count loop
                           Assembled.Append
                             (Into.Assembly_Operands.Element
                                (Made.Assembly_Run.First + A));
                        end loop;
                        if Into.Blocks (At_Block).Values = 0 then
                           Into.Blocks (At_Block).First_Value :=
                             Natural (Code.Length);
                        end if;
                        Into.Blocks (At_Block).Values :=
                          Into.Blocks (At_Block).Values + 1;
                        Code.Append (Made);
                        declare
                           Now : constant Code_Vectors.Reference_Type :=
                             Code.Reference (Positive (Code.Length));
                        begin
                           Now.First_Arg := First_Arg;
                           Now.Args := Natural (Operands.Length);
                           Now.Assembly_Run.First := First_Asm;
                        end;
                        Held.Values.Count := Held.Values.Count + 1;
                        return Value_Id (Held.Values.Count);
                     end Append;

                     function Append_One
                       (Made : Instruction; Operand : Value_Id)
                        return Value_Id;
                     function Append_One
                       (Made : Instruction; Operand : Value_Id)
                        return Value_Id
                     is
                        At_Block : constant Positive :=
                          Old.Blocks.First + Positive (Made.In_Block);
                        First_Arg : constant Natural := Natural (Args.Length);
                        First_Asm : constant Natural :=
                          Natural (Assembled.Length);
                     begin
                        Args.Append (Operand);
                        for A in 1 .. Made.Assembly_Run.Count loop
                           Assembled.Append
                             (Into.Assembly_Operands.Element
                                (Made.Assembly_Run.First + A));
                        end loop;
                        if Into.Blocks (At_Block).Values = 0 then
                           Into.Blocks (At_Block).First_Value :=
                             Natural (Code.Length);
                        end if;
                        Into.Blocks (At_Block).Values :=
                          Into.Blocks (At_Block).Values + 1;
                        Code.Append (Made);
                        declare
                           Now : constant Code_Vectors.Reference_Type :=
                             Code.Reference (Positive (Code.Length));
                        begin
                           Now.First_Arg := First_Arg;
                           Now.Args := 1;
                           Now.Assembly_Run.First := First_Asm;
                        end;
                        Held.Values.Count := Held.Values.Count + 1;
                        return Value_Id (Held.Values.Count);
                     end Append_One;

                     --  Value made again in Block from its invariant operands.
                     function Remake (Value : Value_Id; Block : Block_Id)
                       return Value_Id;
                     function Remake (Value : Value_Id; Block : Block_Id)
                       return Value_Id
                     is
                        Was : constant Code_Ref := Old_Code (Value);
                        Operands : Value_Ref_Vectors.Vector;
                     begin
                        if Made_In (Positive (Value)) = Block then
                           return Made_Map (Positive (Value));
                        end if;
                        for A in 1 .. Was.Args loop
                           Operands.Append
                             (Remake
                                (Into.Operands.Element (Was.First_Arg + A),
                                 Block));
                        end loop;
                        declare
                           Now : Instruction := Was.Element.all;
                        begin
                           Now.In_Block := Block;
                           Made_Map (Positive (Value)) :=
                             Append (Now, Operands);
                        end;
                        Made_In (Positive (Value)) := Block;
                        return Made_Map (Positive (Value));
                     end Remake;

                     --  The moves Block makes at its end, store moves or the
                     --  others.
                     procedure Make_Moves (Block : Block_Id;
                                           Existing : Boolean);
                     procedure Make_Moves (Block : Block_Id;
                                           Existing : Boolean)
                     is
                        Scan : Positive :=
                          First_Move (Old.Blocks.First + Positive (Block));
                     begin
                        while Scan <= Natural (Moves.Length)
                          and then Moves.Element (Scan).Item = Item_Id (I)
                          and then Moves.Element (Scan).Preheader = Block
                        loop
                           if Moves.Element (Scan).Existing = Existing then
                              declare
                                 Moved : constant Move := Moves.Element (Scan);
                                 Made : constant Value_Id :=
                                   (if Moved.Address
                                    then Append
                                      (Instruction'
                                         (Op => Storage_Address,
                                          Result => Landin.Types.Usize,
                                          Site => Old_Code (Moved.Value).Site,
                                          In_Block => Block,
                                          Destination => Moved.Place,
                                          others => <>),
                                       Value_Ref_Vectors.Empty_Vector)
                                    else Remake (Moved.Value, Block));
                              begin
                                 if Append_One
                                   (Instruction'
                                      (Op => Store,
                                       Site => Old_Code (Moved.Value).Site,
                                       In_Block => Block,
                                       Slot => Moved.Slot, others => <>),
                                    Made)
                                   = No_Value
                                 then
                                    raise Landin.Compiler_Defect;
                                 end if;
                              end;
                           end if;
                           Scan := Scan + 1;
                        end loop;
                     end Make_Moves;
                     Operands : Value_Ref_Vectors.Vector;
                  begin
                     Held.Slots := (First => Natural (Slots.Length),
                                    Count => 0);
                     for S in 1 .. Old.Slots.Count loop
                        Slots.Append
                          (Into.Slots.Element (Old.Slots.First + S));
                     end loop;
                     declare
                        Scan : Natural := Next_Move;
                     begin
                        while Scan <= Natural (Moves.Length)
                          and then Moves.Element (Scan).Item = Item_Id (I)
                        loop
                           if not Moves.Element (Scan).Existing then
                              Slots.Append (Moves.Element (Scan).Carrier);
                              if Slot_Id
                                  (Natural (Slots.Length) - Held.Slots.First)
                                /= Moves.Element (Scan).Slot
                              then
                                 raise Landin.Compiler_Defect with
                                   "hoisting misnumbered a slot";
                              end if;
                           end if;
                           Scan := Scan + 1;
                        end loop;
                        Next_Move := Scan;
                     end;
                     Held.Slots.Count :=
                       Natural (Slots.Length) - Held.Slots.First;

                     Held.Values := (First => Natural (Code.Length),
                                     Count => 0);
                     for B in 1 .. Old.Blocks.Count loop
                        Into.Blocks (Old.Blocks.First + B).First_Value := 0;
                        Into.Blocks (Old.Blocks.First + B).Values := 0;
                     end loop;
                     Map.Append (No_Value, Ada.Containers.Count_Type
                       (Old.Values.Count));
                     Made_Map.Append (No_Value, Ada.Containers.Count_Type
                       (Old.Values.Count));
                     Made_In.Append (No_Block, Ada.Containers.Count_Type
                       (Old.Values.Count));
                     for V in 1 .. Old.Values.Count loop
                        declare
                           At_Code : constant Positive := Old.Values.First + V;
                           Was : constant Code_Ref :=
                             Into.Code.Constant_Reference (At_Code);
                        begin
                           if Was.Op = Jump
                             and then First_Move
                               (Old.Blocks.First + Positive (Was.In_Block))
                               /= 0
                           then
                              --  Store moves first, so that a moved value
                              --  reading a slot whose store moved reads what
                              --  the loop would have.
                              Make_Moves (Was.In_Block, Existing => True);
                              Make_Moves (Was.In_Block, Existing => False);
                           end if;
                           if Drop (At_Code) then
                              null;
                           elsif Root (At_Code) /= 0 then
                              Map (V) := Append
                                (Instruction'
                                   (Op => Load, Result => Was.Result,
                                    Site => Was.Site,
                                    In_Block => Was.In_Block,
                                    Slot => Moves.Element
                                      (Root (At_Code)).Slot,
                                    others => <>),
                                 Value_Ref_Vectors.Empty_Vector);
                           else
                              Operands.Clear;
                              for A in 1 .. Was.Args loop
                                 declare
                                    Before : constant Value_Id :=
                                      Into.Operands.Element
                                        (Was.First_Arg + A);
                                 begin
                                    if Map (Positive (Before)) = No_Value
                                    then
                                       raise Landin.Compiler_Defect with
                                         "hoisting dropped a value still "
                                         & "read";
                                    end if;
                                    Operands.Append (Map (Positive (Before)));
                                 end;
                              end loop;
                              declare
                                 Now : Instruction := Was.Element.all;
                              begin
                                 Now.Source := Through (Was.Source);
                                 Now.Destination := Through (Was.Destination);
                                 if Reach (At_Code) /= 0 then
                                    Now.Slot := Moves.Element
                                      (Reach (At_Code)).Slot;
                                    Now.Named := No_Item;
                                 end if;
                                 Map (V) := Append (Now, Operands);
                              end;
                              if Carry (At_Code) /= 0
                                and then Append_One
                                  (Instruction'
                                     (Op => Store, Site => Was.Site,
                                      In_Block => Was.In_Block,
                                      Slot => Moves.Element
                                        (Carry (At_Code)).Slot,
                                      others => <>),
                                   Map (V))
                                  = No_Value
                              then
                                 raise Landin.Compiler_Defect;
                              end if;
                           end if;
                        end;
                     end loop;
                     Into.Items (I) := Held;
                  end;
               end if;
            end loop;
            Into.Slots.Move (Slots);
            Into.Code.Move (Code);
            Into.Operands.Move (Args);
            Into.Assembly_Operands.Move (Assembled);
         end Rebuild;
      begin
         for I in 1 .. Item_Count (Into) loop
            if Kind_Of (Into, Item_Id (I)) = Routine
              and then not Is_External (Into, Item_Id (I))
              and then Block_Count (Into, Item_Id (I)) > 2
            then
               Plan_Item (Item_Id (I));
            end if;
         end loop;
         if not Moves.Is_Empty then
            Rebuild;
            Verifier.Verify_Pass (Into, Facts);
         end if;
      end Hoist;
   begin
      if Objective = Landin.Optimization.Speed
        and then not Landin.Targets.Is_Firmware (Facts)
      then
         Hoist;
      end if;
   end Run_On_Verified;
end Landin.IR.Hoisting;
