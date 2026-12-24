with Ada.Containers.Generic_Sort;
with Ada.Containers.Ordered_Maps;
with Landin.Backend.C_ABI;
with Landin.Backend.Work_Arrays;
with Landin.IR.Control_Flow;
with Landin.IR.Liveness;
with Landin.Memory;
with Landin.Targets.Layouts;
with Landin.Types;

package body Landin.Backend.X86_64.Allocation is

   use type Landin.IR.Atom_Set_Id;
   use type Landin.IR.Block_Id;
   use type Landin.IR.Declaration_Id;
   use type Landin.IR.Field_Shape_Kind;
   use type Landin.IR.Opcode;
   use type Landin.IR.Signature_Id;
   use type Landin.IR.Slot_Id;
   use type Landin.IR.Storage_Kind;
   use type Landin.Optimization.Objective;
   use type Landin.Targets.Scalar_Size;
   use type Landin.Types.Magnitude;
   use type Landin.Types.Type_Kind;

   Value_Order : constant array (1 .. 11) of General_Register :=
     [RSI, RDI, R8, R9, R10, R11, RBX, R12, R13, R14, R15];

   --  The slots placed in one register for their whole interval, by the
   --  position each interval opens at.
   package Reservations is new Ada.Containers.Ordered_Maps
     (Key_Type => Natural, Element_Type => Positive);

   --  Per-routine scratch.  Instantiated here, once, rather than in each
   --  call that uses it: every instance elaborates a controlled buffer
   --  type, and registering a tagged type on every routine is not free.
   type Counts is array (Positive range <>) of Natural;
   type Blocks is array (Positive range <>) of Landin.IR.Block_Id;
   package Count_Buffers is new Work_Arrays (Natural, Counts, 0);
   package Block_Buffers is new Work_Arrays
     (Landin.IR.Block_Id, Blocks, Landin.IR.No_Block);
   package Mask_Buffers is new Work_Arrays (Boolean, Home_Mask, False);
   package Value_Buffers is new Work_Arrays (Natural, Spill_Assignments, 0);
   package Extent_Buffers is new Work_Arrays
     (Landin.Targets.Layouts.Field_Extent,
      Landin.Targets.Layouts.Field_Extent_Array, (0, 1));

   function Name (Register : General_Register; Size : Width) return String is
   begin
      case Register is
         when RBX =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%bl",
                       when Landin.Targets.Byte_2 => "%bx",
                       when Landin.Targets.Byte_4 => "%ebx",
                       when Landin.Targets.Byte_8 => "%rbx");
         when R12 =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%r12b",
                       when Landin.Targets.Byte_2 => "%r12w",
                       when Landin.Targets.Byte_4 => "%r12d",
                       when Landin.Targets.Byte_8 => "%r12");
         when R13 =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%r13b",
                       when Landin.Targets.Byte_2 => "%r13w",
                       when Landin.Targets.Byte_4 => "%r13d",
                       when Landin.Targets.Byte_8 => "%r13");
         when R14 =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%r14b",
                       when Landin.Targets.Byte_2 => "%r14w",
                       when Landin.Targets.Byte_4 => "%r14d",
                       when Landin.Targets.Byte_8 => "%r14");
         when R15 =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%r15b",
                       when Landin.Targets.Byte_2 => "%r15w",
                       when Landin.Targets.Byte_4 => "%r15d",
                       when Landin.Targets.Byte_8 => "%r15");
         when RSI =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%sil",
                       when Landin.Targets.Byte_2 => "%si",
                       when Landin.Targets.Byte_4 => "%esi",
                       when Landin.Targets.Byte_8 => "%rsi");
         when RDI =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%dil",
                       when Landin.Targets.Byte_2 => "%di",
                       when Landin.Targets.Byte_4 => "%edi",
                       when Landin.Targets.Byte_8 => "%rdi");
         when R8 =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%r8b",
                       when Landin.Targets.Byte_2 => "%r8w",
                       when Landin.Targets.Byte_4 => "%r8d",
                       when Landin.Targets.Byte_8 => "%r8");
         when R9 =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%r9b",
                       when Landin.Targets.Byte_2 => "%r9w",
                       when Landin.Targets.Byte_4 => "%r9d",
                       when Landin.Targets.Byte_8 => "%r9");
         when R10 =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%r10b",
                       when Landin.Targets.Byte_2 => "%r10w",
                       when Landin.Targets.Byte_4 => "%r10d",
                       when Landin.Targets.Byte_8 => "%r10");
         when R11 =>
            return (case Size is
                       when Landin.Targets.Byte_1 => "%r11b",
                       when Landin.Targets.Byte_2 => "%r11w",
                       when Landin.Targets.Byte_4 => "%r11d",
                       when Landin.Targets.Byte_8 => "%r11");
      end case;
   end Name;

   function Number (Register : SSE_Register) return Natural is
     (if Register in High_SSE then SSE_Register'Pos (Register) + 8
      else SSE_Register'Pos (Register) - SSE_Register'Pos (XMM1) + 1);

   function Name (Register : SSE_Register) return String is
     ("%xmm" & Natural'Image (Number (Register))
      (2 .. Natural'Image (Number (Register))'Last));

   function SSE_Count (Of_Plan : Plan) return Natural is
      Count : Natural := 0;
   begin
      for Used of Of_Plan.Used_SSE loop
         if Used then
            Count := Count + 1;
         end if;
      end loop;
      return Count;
   end SSE_Count;

   function Held_Count (Of_Plan : Plan) return Natural is
      Held : array (General_Register) of Boolean := [others => False];
      Held_SSE : SSE_Register_Set := [others => False];
      Count : Natural := 0;

      procedure Note (Place : Location);
      procedure Note (Place : Location) is
      begin
         case Place.Kind is
            when GP => Held (Place.Register) := True;
            when SSE => Held_SSE (Place.Float_Register) := True;
            when Absent | Stack => null;
         end case;
      end Note;
   begin
      for Place of Of_Plan.Slot loop
         Note (Place);
      end loop;
      for Place of Of_Plan.Value loop
         Note (Place);
      end loop;
      for Used of Held loop
         Count := Count + Boolean'Pos (Used);
      end loop;
      for Used of Held_SSE loop
         Count := Count + Boolean'Pos (Used);
      end loop;
      return Count;
   end Held_Count;

   function Save_Count (Of_Plan : Plan) return Natural is
      Count : Natural := 0;
   begin
      for Used of Of_Plan.Used loop
         if Used then
            Count := Count + 1;
         end if;
      end loop;
      return Count;
   end Save_Count;

   function Save_Index
     (Of_Plan : Plan; Register : Saved_Register) return Positive
   is
      Count : Natural := 0;
   begin
      for Which in Saved_Register loop
         if Of_Plan.Used (Which) then
            Count := Count + 1;
         end if;
         if Which = Register and then Of_Plan.Used (Which) then
            return Positive (Count);
         end if;
      end loop;
      raise Landin.Compiler_Defect with "an unsaved register has no save home";
   end Save_Index;

   function Is_Switch
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean
   is
      use type Landin.Memory.Operation;
   begin
      return Landin.IR.Op_Of (Of_Unit, Item, Value) = Landin.IR.Memory_Access
        and then Landin.IR.Memory_Operation (Of_Unit, Item, Value)
          = Landin.Memory.Stack_Switch;
   end Is_Switch;

   function Packed_Part
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean
   is
      Op : constant Landin.IR.Opcode := Landin.IR.Op_Of (Of_Unit, Item, Value);
   begin
      if Op not in Landin.IR.Load_Field | Landin.IR.Store_Field
        | Landin.IR.Load_Element | Landin.IR.Store_Element
      then
         return False;
      end if;
      declare
         --  The storage and the shapes selection reaches, as it forms
         --  them for the access.
         Place : constant Landin.IR.Storage :=
           (if Landin.IR.Reaches_A_Slot (Of_Unit, Item, Value)
            then (if Landin.IR.Is_Address
                    (Of_Unit, Item, Landin.IR.Slot_Of (Of_Unit, Item, Value))
                  then (Kind => Landin.IR.Runtime_Address,
                        Address => Landin.IR.Slot_Of (Of_Unit, Item, Value))
                  else (Kind => Landin.IR.Frame_Slot,
                        Slot => Landin.IR.Slot_Of (Of_Unit, Item, Value)))
            else (Kind => Landin.IR.Module_Datum,
                  Datum => Landin.IR.Datum_Of (Of_Unit, Item, Value)));

         function Part_Shape
           (Which : Landin.IR.Part_Position) return Landin.IR.Field_Shape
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
                      Landin.IR.Address_Shape (Of_Unit, Item, Place.Address))
                   else Landin.IR.Nth_Aggregate_Field
                     (Of_Unit,
                      Landin.IR.Address_Shape (Of_Unit, Item, Place.Address),
                      Positive (Which))));

         function Root_Shape (Field : Natural) return Landin.IR.Field_Shape
         is (if Field > 0
             then Part_Shape (Landin.IR.Part_Position (Field))
             else (case Place.Kind is
                      when Landin.IR.Module_Datum =>
                        Landin.IR.Whole_Array_Shape (Of_Unit, Place.Datum),
                      when Landin.IR.Frame_Slot =>
                        Landin.IR.Whole_Slot_Array_Shape
                          (Of_Unit, Item, Place.Slot),
                      when Landin.IR.Runtime_Address =>
                        Landin.IR.Address_Shape
                          (Of_Unit, Item, Place.Address)));
      begin
         return Landin.IR.Shape_At
           (Of_Unit,
            (if Op in Landin.IR.Load_Element | Landin.IR.Store_Element
             then Root_Shape
               (Landin.IR.Element_Field_Of (Of_Unit, Item, Value))
             else Part_Shape (Landin.IR.Field_Of (Of_Unit, Item, Value))),
            Landin.IR.Path_Of (Of_Unit, Item, Value)).Packing.Bits /= 0;
      end;
   end Packed_Part;

   function Touches
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id;
      Register : Caller_Saved) return Boolean
   is
      use type Landin.Memory.Operation;
      --  D2088: what %r10 and %r11 are selection's scratch for besides.
      Scratch : constant Boolean := Register in R10 | R11;
   begin
      case Landin.IR.Op_Of (Of_Unit, Item, Value) is
         when Landin.IR.Call | Landin.IR.Indirect_Call
            | Landin.IR.Copy_Array | Landin.IR.Copy_Variant
            | Landin.IR.Clear_Array | Landin.IR.Fill_Array
            | Landin.IR.Select_Variant | Landin.IR.Assembly =>
            return True;
         when Landin.IR.Memory_Access =>
            --  D450: a switch calls out of line and resumes another
            --  stack, which leaves every caller-saved register changed.
            --  Preparing a stack forms its limit in %r11.
            return Is_Switch (Of_Unit, Item, Value)
              or else
                (Scratch
                 and then Landin.IR.Memory_Operation (Of_Unit, Item, Value)
                   = Landin.Memory.Stack_Prepare);
         when Landin.IR.Fail =>
            --  The failure's code leaves in %r10.
            return Register = R10;
         when Landin.IR.Leave =>
            --  A scalar result moves to the accumulator and a `-> none`
            --  routine moves nothing; the teardown names none of them.
            --  A routine that may fail clears %r10 for its success.
            return Landin.IR.Result_Of (Of_Unit, Item)
                     not in Landin.Types.Scalar_Name
                       | Landin.Types.No_Value
              or else
                (Landin.IR.Signature_Of (Of_Unit, Item)
                   /= Landin.IR.No_Signature
                 and then
                   (Landin.IR.Signature_Uses_C_ABI
                      (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item))
                    or else
                      (Register = R10
                       and then Landin.IR.Signature_Errors
                         (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item))
                         /= Landin.IR.No_Atom_Set)));
         when Landin.IR.Conversion =>
            --  Decoding a float into an integer.
            return Register in R8 | R9
              and then Landin.IR.Result_Of (Of_Unit, Item, Value)
                in Landin.Types.Integer_Name
              and then Landin.IR.Result_Of
                (Of_Unit, Item,
                 Landin.IR.Nth_Operand (Of_Unit, Item, Value, 1))
                in Landin.Types.Float_Name;
         when Landin.IR.Load_Field | Landin.IR.Load_Element =>
            --  An atom is carried as a u32, which a packed part
            --  translates through a table searched with %r8 and %r9; a
            --  packed part is reached through %r10 and masked through
            --  %r11.  The first keeps to every u32: narrowed to the
            --  packed part, it gave SHA-256's eight words registers its
            --  round's temporaries then lacked, 8% more instructions
            --  (D2088).
            return (Register in R8 | R9
                    and then Landin.IR.Result_Of (Of_Unit, Item, Value)
                      in Landin.Types.U32 | Landin.Types.Atom_Value)
              or else (Scratch and then Packed_Part (Of_Unit, Item, Value));
         when Landin.IR.Store_Field | Landin.IR.Store_Element =>
            return (Register in R8 | R9
                    and then Landin.IR.Result_Of
                      (Of_Unit, Item, Landin.IR.Nth_Operand
                         (Of_Unit, Item, Value,
                          (if Landin.IR.Op_Of (Of_Unit, Item, Value)
                                = Landin.IR.Store_Field then 1 else 2)))
                      in Landin.Types.U32 | Landin.Types.Atom_Value)
              or else (Scratch and then Packed_Part (Of_Unit, Item, Value));
         when others =>
            return False;
      end case;
   end Touches;

   --  [1630]: the callee-saved registers some block of the routine
   --  declares.  None of them holds a value anywhere in the routine, and
   --  each is saved and restored by it, which is what declaring one means.
   function Declared
     (Of_Unit : Landin.IR.Unit; Item : Landin.IR.Item_Id)
      return Register_Set;

   function Declared
     (Of_Unit : Landin.IR.Unit; Item : Landin.IR.Item_Id)
      return Register_Set
   is
      Result : Register_Set := [others => False];
   begin
      for Index in 1 .. Landin.IR.Value_Count (Of_Unit, Item) loop
         declare
            Value : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Index);
         begin
            if Landin.IR.Op_Of (Of_Unit, Item, Value) = Landin.IR.Assembly then
               for Which in 1 .. Landin.IR.Assembly_Operand_Count
                 (Of_Unit, Item, Value)
               loop
                  declare
                     Named : constant String := Landin.IR.Register_Of
                       (Landin.IR.Nth_Assembly_Operand
                          (Of_Unit, Item, Value, Which));
                  begin
                     for Register in Saved_Register loop
                        if Named = Name (Register, Landin.Targets.Byte_8)
                          (2 .. Name (Register, Landin.Targets.Byte_8)'Last)
                        then
                           Result (Register) := True;
                        end if;
                     end loop;
                  end;
               end loop;
            end if;
         end;
      end loop;
      return Result;
   end Declared;

   function Immediate
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id;
      Facts : Landin.Targets.Target_Facts) return String
   is
      Kind : constant Landin.Types.Type_Kind :=
        Landin.IR.Result_Of (Of_Unit, Item, Value);
   begin
      if Landin.IR.Op_Of (Of_Unit, Item, Value) /= Landin.IR.Number
        or else Kind not in Landin.Types.Integer_Name
      then
         return "";
      end if;
      declare
         Bits : constant Natural := Natural
           (Landin.Types.Width (Landin.Types.Integer_Name (Kind), Facts));
         Highest : constant Landin.Types.Magnitude :=
           (if Bits = 64 then Landin.Types.Magnitude'Last
            else 2 ** Bits - 1);
         Digits_Of : constant Landin.Types.Magnitude :=
           Landin.IR.Number_Of (Of_Unit, Item, Value);
         --  The checker has refused a literal its type cannot hold, so
         --  this is selection's own pattern for it and needs no mask.
         Pattern : constant Landin.Types.Magnitude :=
           (if not Landin.IR.Is_Negated (Of_Unit, Item, Value)
              or else Digits_Of = 0
            then Digits_Of
            else Highest - Digits_Of + 1);
         Negative : constant Boolean := Pattern >= 2 ** (Bits - 1);
         --  The signed reading's magnitude.  Only a 64-bit instruction
         --  widens its immediate, so only there can it fail to fit.
         Size : constant Landin.Types.Magnitude :=
           (if Negative then Highest - Pattern + 1 else Pattern);
         Image : constant String := Landin.Types.Magnitude'Image (Size);
      begin
         if Bits = 64 and then Size > (if Negative then 2 ** 31
                                        else 2 ** 31 - 1)
         then
            return "";
         end if;
         return "$" & (if Negative then "-" else "")
           & Image (Image'First + 1 .. Image'Last);
      end;
   end Immediate;

   --  Whether selection writes operand Position of User as an immediate
   --  whenever that operand has one; see the specification.  A signed
   --  `imul` has a 16-, 32- and 64-bit immediate form, and a wrapping
   --  multiply's low half is the same at either signedness; an unsigned
   --  checked multiply needs `mul`'s high half, which has none.
   function Takes_Immediate
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      User : Landin.IR.Value_Id;
      Position : Positive;
      Facts : Landin.Targets.Target_Facts) return Boolean;

   --  D4708: whether Value is an unsigned integer division or remainder
   --  by a constant power of two above one.
   function Unsigned_Power_Division
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean;

   function Unsigned_Power_Division
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean
   is
      Op : constant Landin.IR.Opcode := Landin.IR.Op_Of (Of_Unit, Item, Value);
      Kind : constant Landin.Types.Type_Kind :=
        Landin.IR.Result_Of (Of_Unit, Item, Value);
   begin
      if Op not in Landin.IR.Divide | Landin.IR.Remainder
        or else Kind not in Landin.Types.Integer_Name
        or else Landin.Types.Is_Signed (Landin.Types.Integer_Name (Kind))
      then
         return False;
      end if;
      declare
         Divisor : constant Landin.IR.Value_Id :=
           Landin.IR.Nth_Operand (Of_Unit, Item, Value, 2);
         Magnitude : Landin.Types.Magnitude;
      begin
         if Landin.IR.Op_Of (Of_Unit, Item, Divisor) /= Landin.IR.Number
           or else Landin.IR.Is_Negated (Of_Unit, Item, Divisor)
         then
            return False;
         end if;
         Magnitude := Landin.IR.Number_Of (Of_Unit, Item, Divisor);
         if Magnitude < 2 then
            return False;
         end if;
         while Magnitude mod 2 = 0 loop
            Magnitude := Magnitude / 2;
         end loop;
         return Magnitude = 1;
      end;
   end Unsigned_Power_Division;

   function Takes_Immediate
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      User : Landin.IR.Value_Id;
      Position : Positive;
      Facts : Landin.Targets.Target_Facts) return Boolean
   is
      Kind : constant Landin.Types.Type_Kind :=
        Landin.IR.Result_Of (Of_Unit, Item, User);
      Wide : constant Boolean :=
        Kind in Landin.Types.Integer_Name
        and then Size_Of (Kind, Facts) /= Landin.Targets.Byte_1;
   begin
      case Landin.IR.Op_Of (Of_Unit, Item, User) is
         when Landin.IR.Add | Landin.IR.Subtract =>
            return Position = 2 and then Kind in Landin.Types.Integer_Name;
         when Landin.IR.Wrapping_Add | Landin.IR.Wrapping_Subtract
            | Landin.IR.Bitwise_And | Landin.IR.Bitwise_Xor
            | Landin.IR.Bitwise_Or =>
            return Position = 2;
         when Landin.IR.Multiply =>
            return Position = 2 and then Wide
              and then (Landin.Types.Is_Signed
                          (Landin.Types.Integer_Name (Kind))
                        or else Landin.IR.Is_Unchecked
                          (Of_Unit, Item, User));
         when Landin.IR.Wrapping_Multiply =>
            return Position = 2 and then Wide;
         when Landin.IR.Rotate_Left =>
            return Position = 2;
         --  D4708: an unsigned division by a power of two is a shift and
         --  its remainder a mask, each of an immediate.
         when Landin.IR.Divide | Landin.IR.Remainder =>
            return Position = 2
              and then Unsigned_Power_Division (Of_Unit, Item, User);
         when Landin.IR.Shift_Left | Landin.IR.Shift_Right =>
            declare
               Amount : constant Landin.IR.Value_Id :=
                 Landin.IR.Nth_Operand (Of_Unit, Item, User, 2);
            begin
               return Position = 2
                 and then Landin.IR.Op_Of (Of_Unit, Item, Amount)
                   = Landin.IR.Number
                 and then not Landin.IR.Is_Negated (Of_Unit, Item, Amount);
            end;
         when Landin.IR.Equal_To | Landin.IR.Not_Equal_To
            | Landin.IR.Less_Than | Landin.IR.Less_Or_Equal
            | Landin.IR.Greater_Than | Landin.IR.Greater_Or_Equal =>
            return Position = 2;
         when Landin.IR.Choose =>
            return Position in 2 | 3;
         when Landin.IR.Store | Landin.IR.Store_Field
            | Landin.IR.Store_Datum =>
            return Position = 1;
         when Landin.IR.Store_Element | Landin.IR.Store_Indirect =>
            return Position = 2;
         when others =>
            return False;
      end case;
   end Takes_Immediate;

   function Pooled
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean
     is (Landin.IR.Op_Of (Of_Unit, Item, Value) = Landin.IR.Number
         and then Landin.IR.Result_Of (Of_Unit, Item, Value)
           in Landin.Types.Float_Name);

   --  D3736: whether operand Position of an Op is the value it stores to
   --  memory: a pointer's target, an element, a field or a module datum.
   --  Selection writes it with one move from wherever it is held, an XMM
   --  register's movss or movsd included, and a packed field crosses it
   --  into %rax first.
   function Stores_Operand
     (Op : Landin.IR.Opcode; Position : Positive) return Boolean
     is (case Op is
            when Landin.IR.Store_Indirect | Landin.IR.Store_Element =>
               Position = 2,
            when Landin.IR.Store_Field | Landin.IR.Store_Datum =>
               Position = 1,
            when others => False);

   --  D2092: whether selection reads operand Position of User through
   --  any memory operand: either operand of a float add, subtract,
   --  multiply or divide, which Float_Binary and the division move into
   --  their register or read as the SSE source, and of a float
   --  comparison, which loads its left side into %xmm0 when it is not in
   --  a register and compares the right one where it lies.
   function Takes_Memory
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      User : Landin.IR.Value_Id;
      Position : Positive) return Boolean;

   function Takes_Memory
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      User : Landin.IR.Value_Id;
      Position : Positive) return Boolean is
   begin
      case Landin.IR.Op_Of (Of_Unit, Item, User) is
         when Landin.IR.Add | Landin.IR.Subtract | Landin.IR.Multiply
            | Landin.IR.Divide =>
            return Position in 1 | 2
              and then Landin.IR.Result_Of (Of_Unit, Item, User)
                in Landin.Types.Float_Name;
         --  D3195: `sqrtss` and `sqrtsd` read their source where it is.
         when Landin.IR.Square_Root =>
            return Position = 1;
         --  D4560: a float broadcast or a float lane inserted reads its
         --  scalar from memory as well, with no alignment.
         when Landin.IR.Broadcast =>
            return Position = 1
              and then Landin.IR.Lane_Type_Of (Of_Unit, Item, User)
                in Landin.Types.Float_Name;
         when Landin.IR.Insert_Lane =>
            return Position = 2
              and then Landin.IR.Lane_Type_Of (Of_Unit, Item, User)
                in Landin.Types.Float_Name;
         when Landin.IR.Equal_To | Landin.IR.Not_Equal_To
            | Landin.IR.Less_Than | Landin.IR.Less_Or_Equal
            | Landin.IR.Greater_Than | Landin.IR.Greater_Or_Equal =>
            return Position in 1 | 2
              and then Landin.IR.Result_Of
                (Of_Unit, Item, Landin.IR.Nth_Operand (Of_Unit, Item, User, 1))
                in Landin.Types.Float_Name;
         when others =>
            return False;
      end case;
   end Takes_Memory;

   function Flags_Choice
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean
   is
      use type Landin.IR.Value_Id;
      Next : constant Landin.IR.Value_Id := Value + 1;
      Op : constant Landin.IR.Opcode :=
        Landin.IR.Op_Of (Of_Unit, Item, Value);
   begin
      return Op in Landin.IR.Equal_To | Landin.IR.Not_Equal_To
                 | Landin.IR.Less_Than | Landin.IR.Less_Or_Equal
                 | Landin.IR.Greater_Than | Landin.IR.Greater_Or_Equal
        and then (Op not in Landin.IR.Equal_To | Landin.IR.Not_Equal_To
                  or else Landin.IR.Result_Of
                    (Of_Unit, Item,
                     Landin.IR.Nth_Operand (Of_Unit, Item, Value, 1))
                    not in Landin.Types.Float_Name)
        and then Natural (Next) <= Landin.IR.Value_Count (Of_Unit, Item)
        and then Landin.IR.Block_Of (Of_Unit, Item, Next)
          = Landin.IR.Block_Of (Of_Unit, Item, Value)
        and then Landin.IR.Op_Of (Of_Unit, Item, Next) = Landin.IR.Choose
        and then Landin.IR.Nth_Operand (Of_Unit, Item, Next, 1) = Value
        and then Landin.IR.Nth_Operand (Of_Unit, Item, Next, 2) /= Value
        and then Landin.IR.Nth_Operand (Of_Unit, Item, Next, 3) /= Value;
   end Flags_Choice;

   --  One pass over every operand: a constant that some use needs in a
   --  location keeps the one it has, and every other constant with an
   --  immediate is left absent, so it takes no register and no home.
   --  D2092: so is a float constant every use of which takes a memory
   --  operand; selection reads it from the read-only pool.
   procedure Omit_Immediates
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Facts : Landin.Targets.Target_Facts;
      Values : in out Location_Vectors.Vector);

   procedure Omit_Immediates
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Facts : Landin.Targets.Target_Facts;
      Values : in out Location_Vectors.Vector)
   is
      Count : constant Natural := Landin.IR.Value_Count (Of_Unit, Item);
      Kept_Data : Mask_Buffers.Buffer (Count);
      Kept : Home_Mask renames Kept_Data.Data.all;
      Loaded_Data : Mask_Buffers.Buffer (Count);
      Loaded : Home_Mask renames Loaded_Data.Data.all;
   begin
      for Index in 1 .. Count loop
         declare
            User : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Index);
         begin
            for Position in 1 .. Landin.IR.Operand_Count
              (Of_Unit, Item, User)
            loop
               if not Takes_Immediate
                 (Of_Unit, Item, User, Position, Facts)
               then
                  Kept (Positive (Landin.IR.Nth_Operand
                    (Of_Unit, Item, User, Position))) := True;
               end if;
               if not Takes_Memory (Of_Unit, Item, User, Position) then
                  Loaded (Positive (Landin.IR.Nth_Operand
                    (Of_Unit, Item, User, Position))) := True;
               end if;
            end loop;
         end;
      end loop;
      for Index in 1 .. Count loop
         if not Kept (Index)
           and then Immediate
             (Of_Unit, Item, Landin.IR.Value_Id (Index), Facts) /= ""
         then
            Values (Index).Kind := Absent;
         elsif not Loaded (Index)
           and then Pooled (Of_Unit, Item, Landin.IR.Value_Id (Index))
         then
            Values (Index).Kind := Absent;
         end if;
      end loop;
   end Omit_Immediates;

   function Vector_Size
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id;
      Facts : Landin.Targets.Target_Facts) return Landin.Targets.Scalar_Size
     is (if Landin.IR.Lanes_Of (Of_Unit, Item, Value)
              * Landin.Targets.Bytes (Size_Of (Landin.IR.Lane_Type_Of
                  (Of_Unit, Item, Value), Facts)) = 32
         then Landin.Targets.Byte_32 else Landin.Targets.Byte_16);

   function Slot_Vector_Size
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Slot : Landin.IR.Slot_Id;
      Facts : Landin.Targets.Target_Facts) return Landin.Targets.Scalar_Size
     is (if Natural (Landin.IR.Slot_Array_Length (Of_Unit, Item, Slot))
              * Landin.Targets.Bytes (Size_Of (Landin.IR.Slot_Array_Element
                  (Of_Unit, Item, Slot), Facts)) = 32
         then Landin.Targets.Byte_32 else Landin.Targets.Byte_16);

   --  D4560: whether a value of Kind is held in the XMM registers' class:
   --  a float, or a vector.
   function Is_SSE (Kind : Landin.Types.Type_Kind) return Boolean
     is (Kind in Landin.Types.Float_Name
         or else Kind = Landin.Types.Fixed_Array);

   function Make
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Facts : Landin.Targets.Target_Facts;
      Options : Landin.Optimization.Options) return Plan
   is
      Slot_Count : constant Natural := Landin.IR.Slot_Count (Of_Unit, Item);
      Value_Count : constant Natural := Landin.IR.Value_Count (Of_Unit, Item);
      Result : Plan (Slot_Count, Value_Count);
   begin
      Result.Slot := Location_Vectors.To_Vector
        (Location'(others => <>), Ada.Containers.Count_Type (Slot_Count));
      Result.Value := Location_Vectors.To_Vector
        (Location'(others => <>), Ada.Containers.Count_Type (Value_Count));
      Result.Used := Declared (Of_Unit, Item);
      if Options.Optimize = Landin.Optimization.None then
         --  No liveness, promotion or reuse scratch belongs to reference
         --  emission.  Every scalar retains its individual instruction home.
         for Index in 1 .. Slot_Count loop
            Result.Slot (Index).Kind := Stack;
            Result.Slot (Index).Home := Index;
            if not Landin.IR.Is_Aggregate
              (Of_Unit, Item, Landin.IR.Slot_Id (Index))
              and then not Landin.IR.Is_Array
                (Of_Unit, Item, Landin.IR.Slot_Id (Index))
            then
               Result.Slot (Index).Size := Size_Of
                 (Landin.IR.Type_Of
                    (Of_Unit, Item, Landin.IR.Slot_Id (Index)), Facts);
            end if;
         end loop;
         for Index in 1 .. Value_Count loop
            declare
               Kind : constant Landin.Types.Type_Kind := Landin.IR.Result_Of
                 (Of_Unit, Item, Landin.IR.Value_Id (Index));
            begin
               if Kind in Landin.Types.Scalar_Name then
                  Result.Spill_Homes := Result.Spill_Homes + 1;
                  Result.Value (Index) :=
                    (Kind => Stack, Size => Size_Of (Kind, Facts),
                     Home => Result.Spill_Homes, others => <>);
               elsif Kind = Landin.Types.Fixed_Array then
                  Result.Spill_Homes := Result.Spill_Homes + 1;
                  Result.Value (Index) :=
                    (Kind => Stack,
                     Size => Vector_Size
                       (Of_Unit, Item, Landin.IR.Value_Id (Index), Facts),
                     Home => Result.Spill_Homes, others => <>);
               end if;
            end;
         end loop;
         return Result;
      end if;
      declare
         Start_Data, Last_Data, Sequence_Data :
           Count_Buffers.Buffer (Value_Count);
         Use_Data, Weight_Data, Ref_Depth_Data :
           Count_Buffers.Buffer (Slot_Count);
         Block_Data : Block_Buffers.Buffer (Slot_Count);
         Across_Data, Eligible_Data, Parameter_Data, Alias_Data,
           Deferred_Data :
           Mask_Buffers.Buffer (Slot_Count);
         --  How many stores write each slot.
         Store_Data : Count_Buffers.Buffer (Slot_Count);
         Stores : Counts renames Store_Data.Data.all;
         Float_Data : Mask_Buffers.Buffer (Value_Count);
         --  Each slot's first and last load or store, by position; the slot
         --  a position's store opens for a span of its own; and how many
         --  calls the routine has made by each position.
         First_Use_Data, Last_Use_Data : Count_Buffers.Buffer (Slot_Count);
         Opening_Data, Call_Data : Count_Buffers.Buffer (Value_Count);
         First_Use : Counts renames First_Use_Data.Data.all;
         Last_Use : Counts renames Last_Use_Data.Data.all;
         Opening : Counts renames Opening_Data.Data.all;
         Calls_Through : Counts renames Call_Data.Data.all;
         Calls : Natural := 0;
         Has_Assembly : Boolean := False;
         Starts : Counts renames Start_Data.Data.all;
         Lasts : Counts renames Last_Data.Data.all;
         Sequence : Counts renames Sequence_Data.Data.all;
         Uses : Counts renames Use_Data.Data.all;
         Weights : Counts renames Weight_Data.Data.all;
         --  D4703: the deepest loop nesting of each slot's references.
         Ref_Depth : Counts renames Ref_Depth_Data.Data.all;
         First_Block : Blocks renames Block_Data.Data.all;
         Across_Blocks : Home_Mask renames Across_Data.Data.all;
         Eligible : Home_Mask renames Eligible_Data.Data.all;
         Parameter_Slot : Home_Mask renames Parameter_Data.Data.all;
         Alias : Home_Mask renames Alias_Data.Data.all;
         --  Slots the scan gives a span rather than Place_Intervals a
         --  register for their interval.
         Deferred : Home_Mask renames Deferred_Data.Data.all;
         Float_Eligible : Home_Mask renames Float_Data.Data.all;
         Permanent : constant Register_Set := Result.Used;
         Busy_Until : array (General_Register) of Natural := [others => 0];
         --  The registers a forwarded right operand's address names.
         Named : array (General_Register) of Boolean := [others => False];
         --  At speed, whether a register last held a source variable and
         --  no value has taken it since: a debugger reads the variable there
         --  until something writes over it, so it is the last offered.
         Variable_Held : array (General_Register) of Boolean :=
           [others => False];
         SSE_Busy_Until : array (SSE_Register) of Natural := [others => 0];
         --  The last use of the values placed in each register so far,
         --  apart from the slot intervals Busy_Until also counts: D2157's
         --  value may take its slot's register only once these are past.
         Value_Until : array (General_Register) of Natural := [others => 0];
         SSE_Value_Until : array (SSE_Register) of Natural := [others => 0];
         --  Release buckets make spill reuse linear in instruction count,
         --  without scanning all previous homes at every definition.
         Release_Data : Count_Buffers.Buffer (Value_Count + 1);
         Next_Release_Data, Free_Data : Count_Buffers.Buffer (Value_Count);
         Releases : Counts renames Release_Data.Data.all;
         Next_Release : Counts renames Next_Release_Data.Data.all;
         Free_Homes : array (Landin.Targets.Scalar_Size) of Natural :=
           [others => 0];
         Next_Free : Counts renames Free_Data.Data.all;
         Tick : Natural := 0;
         Traffic : Natural := 0;
         Allocate_GP : constant Boolean :=
           Options.Optimize /= Landin.Optimization.None;
         --  Whether a callee-saved register may be given: a routine with
         --  little traffic would spend more saving one than it saves.
         Saves : Boolean := True;
         --  Whether the entry copies an aggregate argument, which writes
         --  the first two argument registers after the scalar ones moved.
         Entry_Copies : Boolean := False;
         --  Whether the entry clears an in-place parameter's home for a
         --  zero carrier (Landin.IR.In_Place), which writes the first
         --  argument register, through which it clears, after the scalar
         --  ones moved.
         Entry_Clears : Boolean := False;
         --  The parameter slot arriving in each register, if any, which
         --  the entry reads in order: no other parameter may move into
         --  one before that.
         Arriving : array (Caller_Saved) of Natural := [others => 0];
         C_Entry : constant Boolean :=
           Landin.IR.Signature_Of (Of_Unit, Item) /= Landin.IR.No_Signature
           and then Landin.IR.Signature_Uses_C_ABI
             (Of_Unit, Landin.IR.Signature_Of (Of_Unit, Item));
         --  Size too: SysV saves no XMM register, so holding a float in
         --  one costs no prologue, and its operations are shorter than
         --  their frame forms.
         Allocate_SSE : Boolean := not C_Entry;
         --  Speed ranks slots by references weighted with the loop nesting
         --  of their blocks, and lets a source variable's register hold it
         --  only over its live interval.  Size keeps the static count, and
         --  a variable it holds in a register is held there throughout.
         Weighted : constant Boolean :=
           Options.Optimize = Landin.Optimization.Speed;
         Graph : constant Landin.IR.Control_Flow.Graph :=
           Landin.IR.Control_Flow.Make (Of_Unit, Item);
         Depth : constant Landin.IR.Liveness.Count_Vectors.Vector :=
           (if Weighted then Landin.IR.Liveness.Loop_Depths (Graph)
            else Landin.IR.Liveness.Count_Vectors.Empty_Vector);
         Spans : Landin.IR.Liveness.Interval_Vectors.Vector :=
           Landin.IR.Liveness.Slot_Intervals (Of_Unit, Item, Graph);
         --  The slots placed for their whole interval before the scan
         --  below, each register's in order of where they open, and the
         --  next of them each register has still to open.
         Interval_Data : Count_Buffers.Buffer (Slot_Count);
         Interval_Slots : Counts renames Interval_Data.Data.all;
         --  How many operations before each position plus one use the
         --  argument registers, how many use those or %r8 and %r9, and
         --  how many write %r10 and %r11 (D2088).
         Argument_Data, Wide_Data, R10_Data, R11_Data :
           Count_Buffers.Buffer (Value_Count + 1);
         Argument_Uses : Counts renames Argument_Data.Data.all;
         Wide_Uses : Counts renames Wide_Data.Data.all;
         R10_Uses : Counts renames R10_Data.Data.all;
         R11_Uses : Counts renames R11_Data.Data.all;
         --  For each load, the position of the next store to its slot in
         --  the same block, and of the next load of it there, if any.
         Written_Data, Loaded_Data : Count_Buffers.Buffer (Value_Count);
         Written_After : Counts renames Written_Data.Data.all;
         Loaded_After : Counts renames Loaded_Data.Data.all;
         --  For each slot, the last position at which a load read in its
         --  register so far is still read.
         Read_Data : Count_Buffers.Buffer (Slot_Count);
         Read_Until : Counts renames Read_Data.Data.all;
         --  For each value computed in a slot's register by Rewrites, that
         --  slot.
         Chain_Data : Count_Buffers.Buffer (Value_Count);
         Chained : Counts renames Chain_Data.Data.all;
         --  D5276: the deepest loop nesting at which each value is
         --  defined or read, at speed (size counts no loops); and the
         --  value each XMM register was last given to by the scan's own
         --  choice, the only kind of holder it may take a register back
         --  from, else 0.
         Use_Depth_Data : Count_Buffers.Buffer (Value_Count);
         Use_Depth : Counts renames Use_Depth_Data.Data.all;
         SSE_Holder : array (SSE_Register) of Natural := [others => 0];
         --  The last position of the slot spans the scan has opened in
         --  each XMM register so far.
         SSE_Span_Until : array (SSE_Register) of Natural := [others => 0];
         Placed : array (General_Register) of Reservations.Map;
         Placed_SSE : array (SSE_Register) of Reservations.Map;
         Upcoming : array (General_Register) of Reservations.Cursor :=
           [others => Reservations.No_Element];
         Upcoming_SSE : array (SSE_Register) of Reservations.Cursor;

         procedure Pin (Place : Landin.IR.Storage);
         procedure Pin_Value (Value : Landin.IR.Value_Id);
         procedure Count_Use
           (Of_Slot : Landin.IR.Slot_Id; Value : Landin.IR.Value_Id);
         procedure Reach
           (Place : Landin.IR.Storage; Value : Landin.IR.Value_Id);
         procedure Place_Intervals;
         procedure Open (Position : Natural);
         function Inherited (Value : Landin.IR.Value_Id) return Natural;
         function Clear
           (Register : General_Register; Position, Last : Natural)
            return Boolean;
         function Clear
           (Register : SSE_Register; Position, Last : Natural)
            return Boolean;
         function Stored_Into (Value : Positive) return Natural;
         function Slot_Read (Value : Positive) return Positive;
         function Read_In_Place (Value : Positive) return Boolean;
         function Released_By (Value : Positive) return Natural;
         function Rewrites (Value, Left : Natural) return Natural;
         function Forwardable (Value : Positive) return Boolean;
         function Overwrites (Value : Positive) return Natural;
         function Opens_At_Store
           (Value : Positive; Position : Natural) return Natural;
         function Widens (Value : Positive) return Boolean;
         function Folds (Value : Positive) return Boolean;
         function Float_Forwardable (Value : Positive) return Boolean;

         --  D2654: an unsigned widening of a byte or halfword, which may
         --  take the register of a variable it reads for the last time:
         --  the variable keeps its value there, as a debugger reads it.
         function Widens (Value : Positive) return Boolean is
           (Landin.IR.Op_Of (Of_Unit, Item, Landin.IR.Value_Id (Value))
              = Landin.IR.Conversion
            and then Landin.IR.Result_Of
              (Of_Unit, Item, Landin.IR.Value_Id (Value))
              in Landin.Types.Integer_Name
            and then Landin.IR.Result_Of (Of_Unit, Item,
              Landin.IR.Nth_Operand
                (Of_Unit, Item, Landin.IR.Value_Id (Value), 1))
              in Landin.Types.U8 | Landin.Types.U16);

         --  The left operand of an operation selection computes where its
         --  result lives, when that operand's last use is this one; else 0.
         function Inherited (Value : Landin.IR.Value_Id) return Natural is
         begin
            if Landin.IR.Op_Of (Of_Unit, Item, Value) in Landin.IR.Add
              | Landin.IR.Subtract | Landin.IR.Multiply
              | Landin.IR.Wrapping_Add | Landin.IR.Wrapping_Subtract
              | Landin.IR.Wrapping_Multiply | Landin.IR.Bitwise_And
              | Landin.IR.Bitwise_Xor | Landin.IR.Bitwise_Or
              | Landin.IR.Negation | Landin.IR.Complement
              | Landin.IR.Logical_Not | Landin.IR.Square_Root
              | Landin.IR.Shift_Left
              | Landin.IR.Shift_Right | Landin.IR.Rotate_Left
              | Landin.IR.Pointer_Address | Landin.IR.Conversion
              or else
                (Landin.IR.Op_Of (Of_Unit, Item, Value) = Landin.IR.Divide
                 and then Landin.IR.Result_Of (Of_Unit, Item, Value)
                   in Landin.Types.Float_Name)
              or else Unsigned_Power_Division (Of_Unit, Item, Value)
            then
               declare
                  Left : constant Positive := Positive
                    (Landin.IR.Nth_Operand (Of_Unit, Item, Value, 1));
               begin
                  if Lasts (Left) = Starts (Positive (Value)) then
                     return Left;
                  end if;
               end;
            end if;
            return 0;
         end Inherited;

         --  Whether User computes where Current, dying there, lives: the
         --  operand it inherits (Inherited), or D4716 the right operand of
         --  an integer addition or bitwise operation, which selection
         --  computes with the left one into the right one's register.
         function Continues
           (User : Landin.IR.Value_Id; Current : Positive) return Boolean;
         function Continues
           (User : Landin.IR.Value_Id; Current : Positive) return Boolean is
         begin
            return Inherited (User) = Current
              or else
                (Landin.IR.Op_Of (Of_Unit, Item, User) in Landin.IR.Add
                   | Landin.IR.Wrapping_Add | Landin.IR.Bitwise_And
                   | Landin.IR.Bitwise_Or | Landin.IR.Bitwise_Xor
                 and then Landin.IR.Result_Of (Of_Unit, Item, User)
                   in Landin.Types.Integer_Name
                 and then Landin.IR.Operand_Count (Of_Unit, Item, User) = 2
                 and then Positive
                   (Landin.IR.Nth_Operand (Of_Unit, Item, User, 2)) = Current
                 and then Positive
                   (Landin.IR.Nth_Operand (Of_Unit, Item, User, 1)) /= Current
                 and then Lasts (Current) = Starts (Positive (User)));
         end Continues;

         --  SysV preserves no XMM register across a call, so an XMM
         --  location must not hold anything a call lies strictly inside.
         function Crosses_Call (First, Last : Natural) return Boolean is
           (Last > First + 1
            and then Calls_Through (Last - 1) > Calls_Through (First));

         --  Nor may a slot's interval hold one over a call at any position
         --  but its last, where the slot is read or the block ends; the
         --  interval may open at a block it is live into.
         function Interval_Crosses_Call
           (Span : Landin.IR.Liveness.Interval) return Boolean is
           (Span.Last > 1
            and then Calls_Through (Span.Last - 1)
              > (if Span.First <= 1 then 0
                 else Calls_Through (Span.First - 1)));

         --  Whether selection leaves a caller-saved register alone from
         --  Position through Last, which Touches answers for each
         --  operation; position zero is the entry, which copies aggregate
         --  arguments through the first two and clears an in-place
         --  parameter's home through the first.  D2088: the entry probes
         --  the stack through %r11 before it moves any parameter, which
         --  leaves it to %r10 and %r11 alone, but a C entry transports
         --  its arguments through both.  A routine with assembly gives a
         --  location none of them at all, so its blocks' operands move
         --  straight into their registers.
         function Untouched
           (Register : Caller_Saved; Position, Last : Natural)
            return Boolean is
           (if Has_Assembly then False
            elsif Position = 0 and then Entry_Copies
              and then Register in RSI | RDI
            then False
            elsif Position = 0 and then Entry_Clears and then Register = RDI
            then False
            elsif Position = 0 and then C_Entry
              and then Register in R10 | R11
            then False
            else
              (case Register is
                  when RSI | RDI =>
                     Argument_Uses (Last + 1)
                       = Argument_Uses (Natural'Max (Position, 1)),
                  when R8 | R9 =>
                     Wide_Uses (Last + 1)
                       = Wide_Uses (Natural'Max (Position, 1)),
                  when R10 =>
                     R10_Uses (Last + 1)
                       = R10_Uses (Natural'Max (Position, 1)),
                  when R11 =>
                     R11_Uses (Last + 1)
                       = R11_Uses (Natural'Max (Position, 1))));

         --  Whether a location from Position through Last may take
         --  Register: nothing holds it now, and the next slot interval
         --  placed in it opens after Last, or at Last by storing what is
         --  read there for the last time.
         function Reserved_After
           (Next : Reservations.Cursor; Last : Natural) return Boolean is
           (not Reservations.Has_Element (Next)
            or else Last < Reservations.Key (Next)
            or else
              (Last = Reservations.Key (Next)
               and then Landin.IR.Op_Of
                 (Of_Unit, Item, Landin.IR.Value_Id (Sequence (Last)))
                 = Landin.IR.Store
               and then Positive (Landin.IR.Slot_Of
                 (Of_Unit, Item, Landin.IR.Value_Id (Sequence (Last))))
                 = Reservations.Element (Next)));

         function Clear
           (Register : General_Register; Position, Last : Natural)
            return Boolean is
           ((Register in Caller_Saved
             or else (Saves and then not Permanent (Register)))
            and then Busy_Until (Register) <= Position
            and then Reserved_After (Upcoming (Register), Last)
            and then (Register not in Caller_Saved
                      or else Untouched (Register, Position, Last)));

         function Clear
           (Register : SSE_Register; Position, Last : Natural)
            return Boolean is
           (SSE_Busy_Until (Register) <= Position
            and then Reserved_After (Upcoming_SSE (Register), Last));

         --  The slot a value's last use stores it into, when that store
         --  opens the slot's placed interval; else 0.  The value may take
         --  the slot's register, and the store then moves nothing.
         function Stored_Into (Value : Positive) return Natural is
            User : constant Landin.IR.Value_Id :=
              Landin.IR.Value_Id (Sequence (Lasts (Value)));
         begin
            if Landin.IR.Op_Of (Of_Unit, Item, User) = Landin.IR.Store then
               declare
                  Slot : constant Positive :=
                    Positive (Landin.IR.Slot_Of (Of_Unit, Item, User));
               begin
                  if Interval_Slots (Slot) /= 0
                    and then Spans (Slot).First = Lasts (Value)
                  then
                     return Slot;
                  end if;
               end;
            end if;
            return 0;
         end Stored_Into;

         function Slot_Read (Value : Positive) return Positive is
           (Positive (Landin.IR.Slot_Of
              (Of_Unit, Item, Landin.IR.Value_Id (Value))));

         --  At speed, whether a debugger describes Slot in its register
         --  until something writes over it: a source variable.
         --  D4560: whether Register holds the second operand of the
         --  lanewise operation or lane insertion Index, which SSE2's
         --  two-operand forms would overwrite before reading it.
         function Second_Operand_In
           (Index : Positive; Register : SSE_Register) return Boolean;
         function Second_Operand_In
           (Index : Positive; Register : SSE_Register) return Boolean
         is
            Id : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Index);
         begin
            if Landin.IR.Op_Of (Of_Unit, Item, Id)
                 not in Landin.IR.Lanewise | Landin.IR.Insert_Lane
              or else Landin.IR.Operand_Count (Of_Unit, Item, Id) < 2
            then
               return False;
            end if;
            declare
               Second : Location renames Result.Value
                 (Positive (Landin.IR.Nth_Operand (Of_Unit, Item, Id, 2)));
            begin
               return Second.Kind = SSE
                 and then Second.Float_Register = Register;
            end;
         end Second_Operand_In;

         --  Whether slot Slot belongs to the XMM registers' class: a
         --  float, or D4560's vector slot.
         function SSE_Slot (Slot : Positive) return Boolean is
           (if Landin.IR.Is_Array (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
            then Landin.IR.Is_Vector_Slot
              (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
            else not Landin.IR.Is_Aggregate
                   (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
              and then Landin.IR.Type_Of
                (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
                in Landin.Types.Float_Name);

         function Described (Slot : Positive) return Boolean is
           (Weighted
            and then Landin.IR.Declares
              (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
              /= Landin.IR.No_Declaration);

         --  Whether Value is a load holding such a variable's register,
         --  which no other value may then compute in: the variable would
         --  vanish from the debugger at its last use.
         function Holds_Variable (Value : Positive) return Boolean is
           (Landin.IR.Op_Of (Of_Unit, Item, Landin.IR.Value_Id (Value))
              = Landin.IR.Load
            and then Described (Slot_Read (Value))
            and then Result.Slot (Slot_Read (Value)).Kind = GP
            and then Result.Value (Value).Register
              = Result.Slot (Slot_Read (Value)).Register);

         --  A load whose value dies before the slot is next stored, and
         --  while the slot still holds its register, is that register:
         --  nothing writes it in between, so the load moves nothing.
         function Read_In_Place (Value : Positive) return Boolean is
         begin
            if Has_Assembly or else Result.Value (Value).Address_Required
              or else Landin.IR.Op_Of
                (Of_Unit, Item, Landin.IR.Value_Id (Value)) /= Landin.IR.Load
            then
               return False;
            end if;
            declare
               Slot : constant Positive := Slot_Read (Value);
               Holds_Through : constant Natural :=
                 (if Interval_Slots (Slot) /= 0 then Spans (Slot).Last
                  else Last_Use (Slot));
            begin
               --  An XMM register only for a value every use of which
               --  reads one.
               return (Result.Slot (Slot).Kind = GP
                       or else (Result.Slot (Slot).Kind = SSE
                                and then Float_Eligible (Value)))
                 and then Lasts (Value) <= Written_After (Value)
                 and then Lasts (Value) <= Holds_Through;
            end;
         end Read_In_Place;

         --  The slot whose register a value may be computed in when Left,
         --  the operand it inherits, is a load read in that register, and
         --  a chain of values each inheriting the one before ends in a
         --  store back into that slot: nothing loads the slot between, no
         --  other operand is there, and any store between stores a value
         --  of the chain, so the slot's old value is not needed once Left
         --  dies here and no store moves anything.  `inc`, `dec` and
         --  `total = total + x + 3` are the case.  An address slot is read
         --  by every access through it, so it is left out.  Marks the
         --  chain in Chained; else 0.
         function Rewrites (Value, Left : Natural) return Natural is
         begin
            if Left = 0 or else Has_Assembly
              or else Landin.IR.Op_Of
                (Of_Unit, Item, Landin.IR.Value_Id (Left)) /= Landin.IR.Load
              or else Result.Value (Left).Kind /= GP
            then
               return 0;
            end if;
            declare
               Slot : constant Positive := Slot_Read (Left);
               Register : constant Register_Id :=
                 Result.Value (Left).Register;
               Current : Positive := Value;
               Next : Natural := Written_After (Left);
            begin
               if Result.Slot (Slot).Kind /= GP
                 or else Result.Slot (Slot).Register /= Register
                 or else Landin.IR.Is_Address
                   (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
                 or else Read_Until (Slot) > Starts (Value)
                 --  D5558: no other value still holds the register: D4714's
                 --  narrowing in place reads it after this one begins,
                 --  as may a value stored into the slot earlier.
                 or else Value_Until (Register) > Starts (Value)
               then
                  return 0;
               end if;
               for Position in 2 .. Landin.IR.Operand_Count
                 (Of_Unit, Item, Landin.IR.Value_Id (Value))
               loop
                  declare
                     Other : Location renames Result.Value
                       (Positive (Landin.IR.Nth_Operand
                          (Of_Unit, Item, Landin.IR.Value_Id (Value),
                           Position)));
                  begin
                     if Other.Kind = GP and then Other.Register = Register
                     then
                        return 0;
                     end if;
                  end;
               end loop;
               --  Each value of the chain dies in the next, which inherits
               --  it, until the last is stored back into the slot.
               Chained (Current) := Slot;
               loop
                  --  D4716: or until one the slot's next store stores and
                  --  something reads after it, as D2157's value is: nothing
                  --  loads the slot before that store, nothing loads or
                  --  stores it from there to the value's last use, and no
                  --  other slot's interval opens in the register before
                  --  then, so nothing that works in the register begins
                  --  while it holds the value for its uses.
                  if Next /= Natural'Last and then Next < Lasts (Current)
                    and then Positive (Landin.IR.Nth_Operand
                      (Of_Unit, Item, Landin.IR.Value_Id (Sequence (Next)),
                       1)) = Current
                    and then Loaded_After (Left) > Next
                    --  No interval placed in the register opens before
                    --  then: the slot's own may end at the store.
                    and then Reserved_After
                      (Upcoming (Register), Lasts (Current))
                    --  D5558: nor does a call or selection's own use change it
                    --  from the store on, where the slot's interval may
                    --  have ended, as Clear asks of any value.
                    and then (Register not in Caller_Saved
                              or else Untouched
                                (Register, Next, Lasts (Current)))
                    and then
                      (for all P in Next + 1 .. Lasts (Current) =>
                         Landin.IR.Op_Of
                           (Of_Unit, Item, Landin.IR.Value_Id (Sequence (P)))
                           not in Landin.IR.Load | Landin.IR.Store
                         or else Positive (Landin.IR.Slot_Of
                           (Of_Unit, Item, Landin.IR.Value_Id (Sequence (P))))
                           /= Slot)
                  then
                     return Slot;
                  end if;
                  declare
                     User : constant Landin.IR.Value_Id :=
                       Landin.IR.Value_Id (Sequence (Lasts (Current)));
                  begin
                     exit when Landin.IR.Op_Of (Of_Unit, Item, User)
                         = Landin.IR.Store
                       and then Positive
                         (Landin.IR.Slot_Of (Of_Unit, Item, User)) = Slot;
                     if not Continues (User, Current)
                       or else Result.Value (Positive (User)).Kind /= Stack
                       or else Result.Value (Positive (User)).Address_Required
                       or else Is_SSE
                         (Landin.IR.Result_Of (Of_Unit, Item, User))
                     then
                        Next := 0;
                        exit;
                     end if;
                     Current := Positive (User);
                     Chained (Current) := Slot;
                  end;
               end loop;
               --  Every store to the slot between stores a value of the
               --  chain, and nothing loads it.
               while Next /= 0 and then Next < Lasts (Current) loop
                  Next :=
                    (if Chained (Positive (Landin.IR.Nth_Operand
                          (Of_Unit, Item,
                           Landin.IR.Value_Id (Sequence (Next)), 1)))
                        = Slot
                     then Written_After (Sequence (Next)) else 0);
               end loop;
               if Next = Lasts (Current)
                 and then Loaded_After (Left) > Lasts (Current)
               then
                  return Slot;
               end if;
               --  No chain after all.
               Current := Value;
               while Chained (Current) = Slot loop
                  Chained (Current) := 0;
                  exit when not Continues
                    (Landin.IR.Value_Id (Sequence (Lasts (Current))),
                     Current);
                  Current := Sequence (Lasts (Current));
               end loop;
               return 0;
            end;
         end Rewrites;

         --  The slot a load reads for the last time in the register it
         --  holds there; else 0.
         function Released_By (Value : Positive) return Natural is
         begin
            if Landin.IR.Op_Of (Of_Unit, Item, Landin.IR.Value_Id (Value))
              /= Landin.IR.Load
            then
               return 0;
            end if;
            declare
               Slot : constant Positive := Slot_Read (Value);
            begin
               if (Result.Slot (Slot).Kind = GP
                   or else (Result.Slot (Slot).Kind = SSE
                            and then Float_Eligible (Value)))
                 and then (if Interval_Slots (Slot) /= 0
                           then Spans (Slot).Last
                           else Last_Use (Slot)) = Starts (Value)
               then
                  return Slot;
               end if;
            end;
            return 0;
         end Released_By;

         --  D2157: the slot a value's first store stores it into, or the
         --  first store of a chain of values each the next one's left
         --  operand, when
         --  that slot holds a register over the whole of the value's span,
         --  nothing else loads or stores the slot inside the span and no
         --  load of it read in its register is read after the value
         --  begins: the slot's old content is dead there, so the value may
         --  be computed in that register, the store moves nothing, and a
         --  later use reads it there.  The span is short, so looking
         --  through it costs little; else 0.
         function Overwrites (Value : Positive) return Natural is
            Longest : constant := 32;
            Store_At : Natural := 0;
            --  The value of the chain stored: Value, or the last of the
            --  values each inheriting the one before as its left operand.
            Current : Positive := Value;
         begin
            if Has_Assembly then
               return 0;
            end if;
            loop
               if Lasts (Current) <= Starts (Current)
                 or else Lasts (Current) - Starts (Value) > Longest
               then
                  return 0;
               end if;
               --  The first store of the value; its uses after it read
               --  the slot's register, which holds it from there on.
               for Position in Starts (Current) + 1 .. Lasts (Current) loop
                  declare
                     User : constant Landin.IR.Value_Id :=
                       Landin.IR.Value_Id (Sequence (Position));
                  begin
                     if Landin.IR.Op_Of (Of_Unit, Item, User)
                         = Landin.IR.Store
                       and then Positive
                         (Landin.IR.Nth_Operand (Of_Unit, Item, User, 1))
                         = Current
                     then
                        Store_At := Position;
                        exit;
                     end if;
                  end;
               end loop;
               exit when Store_At /= 0;
               declare
                  User : constant Landin.IR.Value_Id :=
                    Landin.IR.Value_Id (Sequence (Lasts (Current)));
               begin
                  if Inherited (User) /= Current
                    or else Result.Value (Current).Address_Required
                  then
                     return 0;
                  end if;
                  Current := Positive (User);
               end;
            end loop;
            declare
               Slot : constant Positive := Positive (Landin.IR.Slot_Of
                 (Of_Unit, Item, Landin.IR.Value_Id (Sequence (Store_At))));
               Held : Location renames Result.Slot (Slot);
            begin
               if Interval_Slots (Slot) = 0
                 or else Held.Kind not in GP | SSE
                 or else Landin.IR.Is_Address
                   (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
                 or else Spans (Slot).First > Starts (Value)
                 or else Spans (Slot).Last < Lasts (Current)
                 or else Read_Until (Slot) > Starts (Value)
               then
                  return 0;
               end if;
               --  No operand but the left one is read from the register:
               --  selection computes into it after moving the left one in.
               --  D5176: a lanewise fused multiply-add reads any of its
               --  operands there, its addend the sum it adds to.
               for Which in 2 .. Landin.IR.Operand_Count
                 (Of_Unit, Item, Landin.IR.Value_Id (Value))
               loop
                  exit when Landin.IR.Op_Of
                      (Of_Unit, Item, Landin.IR.Value_Id (Value))
                      = Landin.IR.Lanewise
                    and then Landin.IR.Lane_Op_Of
                      (Of_Unit, Item, Landin.IR.Value_Id (Value))
                      = Landin.IR.Fused_Multiply_Add;
                  declare
                     Other : Location renames Result.Value
                       (Positive (Landin.IR.Nth_Operand
                          (Of_Unit, Item, Landin.IR.Value_Id (Value),
                           Which)));
                  begin
                     if Other.Kind = Held.Kind
                       and then
                         (if Held.Kind = GP
                          then Other.Register = Held.Register
                          else Other.Float_Register = Held.Float_Register)
                     then
                        return 0;
                     end if;
                  end;
               end loop;
               for Position in Starts (Value) + 1 .. Lasts (Current) loop
                  declare
                     Between : constant Landin.IR.Value_Id :=
                       Landin.IR.Value_Id (Sequence (Position));
                  begin
                     if Position /= Store_At
                       and then Landin.IR.Op_Of (Of_Unit, Item, Between)
                         in Landin.IR.Load | Landin.IR.Store
                       and then Positive
                         (Landin.IR.Slot_Of (Of_Unit, Item, Between)) = Slot
                     then
                        return 0;
                     end if;
                  end;
               end loop;
               return Slot;
            end;
         end Overwrites;

         --  D2654: the slot a value's first store stores it into when
         --  that slot's interval, placed in a general register, opens after
         --  the value begins and no later than that store, is the next
         --  interval the register opens, the register is free from here to
         --  there and no call or argument transport writes it, nothing
         --  else loads or stores the slot inside the value's span, and no
         --  operand but the left one lives in the register: the value may
         --  be made in it, as D2157 makes one whose slot already holds it,
         --  and the store moves nothing.  Else 0.
         function Opens_At_Store
           (Value : Positive; Position : Natural) return Natural is
            Store_At : Natural := 0;
         begin
            if Has_Assembly or else Lasts (Value) <= Starts (Value)
              or else Lasts (Value) - Starts (Value) > 32
              or else Result.Value (Value).Address_Required
            then
               return 0;
            end if;
            for P in Starts (Value) + 1 .. Lasts (Value) loop
               declare
                  User : constant Landin.IR.Value_Id :=
                    Landin.IR.Value_Id (Sequence (P));
               begin
                  if Landin.IR.Op_Of (Of_Unit, Item, User) = Landin.IR.Store
                    and then Positive
                      (Landin.IR.Nth_Operand (Of_Unit, Item, User, 1))
                      = Value
                  then
                     Store_At := P;
                     exit;
                  end if;
               end;
            end loop;
            if Store_At = 0 then
               return 0;
            end if;
            declare
               Slot : constant Positive := Positive (Landin.IR.Slot_Of
                 (Of_Unit, Item, Landin.IR.Value_Id (Sequence (Store_At))));
               Held : Location renames Result.Slot (Slot);
            begin
               if Interval_Slots (Slot) = 0
                 or else Landin.IR.Is_Address
                   (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
                 or else Spans (Slot).First <= Starts (Value)
                 or else Spans (Slot).First > Store_At
                 or else Spans (Slot).Last < Lasts (Value)
               then
                  return 0;
               end if;
               case Held.Kind is
                  when GP =>
                     if not Reservations.Has_Element
                         (Upcoming (Held.Register))
                       or else Reservations.Element
                         (Upcoming (Held.Register)) /= Slot
                       or else Busy_Until (Held.Register) > Position
                       or else Value_Until (Held.Register) > Position
                       or else Named (Held.Register)
                       or else (Held.Register in Caller_Saved
                                and then not Untouched
                                  (Held.Register, Position,
                                   Spans (Slot).First))
                     then
                        return 0;
                     end if;
                  --  D4712: a float slot's XMM register likewise, for a
                  --  float value every use of which reads one.
                  when SSE =>
                     if not Float_Eligible (Value)
                       or else not Reservations.Has_Element
                         (Upcoming_SSE (Held.Float_Register))
                       or else Reservations.Element
                         (Upcoming_SSE (Held.Float_Register)) /= Slot
                       or else SSE_Busy_Until (Held.Float_Register)
                         > Position
                       or else SSE_Value_Until (Held.Float_Register)
                         > Position
                     then
                        return 0;
                     end if;
                  when others =>
                     return 0;
               end case;
               for Which in 1 .. Landin.IR.Operand_Count
                 (Of_Unit, Item, Landin.IR.Value_Id (Value))
               loop
                  declare
                     Other : Location renames Result.Value
                       (Positive (Landin.IR.Nth_Operand
                          (Of_Unit, Item, Landin.IR.Value_Id (Value),
                           Which)));
                  begin
                     if Which > 1 and then Other.Kind = Held.Kind
                       and then
                         (if Held.Kind = GP
                          then Other.Register = Held.Register
                          else Other.Float_Register = Held.Float_Register)
                     then
                        return 0;
                     end if;
                  end;
               end loop;
               for P in Starts (Value) + 1 .. Lasts (Value) loop
                  declare
                     Between : constant Landin.IR.Value_Id :=
                       Landin.IR.Value_Id (Sequence (P));
                  begin
                     if P /= Store_At
                       and then Landin.IR.Op_Of (Of_Unit, Item, Between)
                         in Landin.IR.Load | Landin.IR.Store
                       and then Positive
                         (Landin.IR.Slot_Of (Of_Unit, Item, Between)) = Slot
                     then
                        return 0;
                     end if;
                  end;
               end loop;
               return Slot;
            end;
         end Opens_At_Store;

         --  D2156: whether a load from memory is read where it lies by
         --  its one use, the next operation, as that operation's right
         --  operand, which then reads the memory operand in place of a
         --  register: a register would cost a move and hold nothing more.
         function Folds (Value : Positive) return Boolean is
            Id : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Value);
            Op : constant Landin.IR.Opcode :=
              Landin.IR.Op_Of (Of_Unit, Item, Id);
         begin
            return Op in Landin.IR.Load_Datum | Landin.IR.Load_Element
                       | Landin.IR.Load_Field | Landin.IR.Load_Indirect
                       | Landin.IR.Load
              and then Landin.IR.Result_Of (Of_Unit, Item, Id)
                /= Landin.Types.Fixed_Array
              and then (Op /= Landin.IR.Load
                        or else Result.Slot (Slot_Read (Value)).Kind = Stack)
              and then Forwardable (Value)
              and then Landin.IR.Op_Of
                (Of_Unit, Item, Landin.IR.Value_Id (Sequence (Lasts (Value))))
                not in Landin.IR.Store | Landin.IR.Rotate_Left
                  | Landin.IR.Complement
              and then Positive (Landin.IR.Nth_Operand
                (Of_Unit, Item,
                 Landin.IR.Value_Id (Sequence (Lasts (Value))), 2)) = Value;
         end Folds;

         --  D2156: whether a value no register was free for may live
         --  nowhere: its one use is the very next operation, which
         --  selection emits reading it before it writes the accumulator
         --  or any register the value's memory operand names.  A load
         --  then hands that operation its memory operand, and an integer
         --  operation leaves its result in the accumulator, where it
         --  computes one with no register.  The user is an integer
         --  operation selection does with Integer_Binary or
         --  Integer_Unary, or a store to a slot.
         function Forwardable (Value : Positive) return Boolean is
            use type Landin.IR.Value_Id;
            Id : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Value);
            Op : constant Landin.IR.Opcode :=
              Landin.IR.Op_Of (Of_Unit, Item, Id);
         begin
            if Has_Assembly or else Result.Value (Value).Address_Required
              or else Landin.IR.Result_Of (Of_Unit, Item, Id)
                not in Landin.Types.Integer_Name
              or else Lasts (Value) /= Starts (Value) + 1
              or else Op not in Landin.IR.Load | Landin.IR.Load_Datum
                | Landin.IR.Load_Element | Landin.IR.Load_Field
                | Landin.IR.Load_Indirect | Landin.IR.Add
                | Landin.IR.Subtract | Landin.IR.Wrapping_Add
                | Landin.IR.Wrapping_Subtract | Landin.IR.Bitwise_And
                | Landin.IR.Bitwise_Xor | Landin.IR.Bitwise_Or
                | Landin.IR.Rotate_Left | Landin.IR.Complement
              or else (Op in Landin.IR.Load_Element | Landin.IR.Load_Field
                       and then Packed_Part (Of_Unit, Item, Id))
            then
               return False;
            end if;
            declare
               User : constant Landin.IR.Value_Id :=
                 Landin.IR.Value_Id (Sequence (Lasts (Value)));
               User_Op : constant Landin.IR.Opcode :=
                 Landin.IR.Op_Of (Of_Unit, Item, User);
               Kind : constant Landin.Types.Type_Kind :=
                 Landin.IR.Result_Of (Of_Unit, Item, User);
               Reads : Natural := 0;
            begin
               if Landin.IR.Block_Of (Of_Unit, Item, User)
                 /= Landin.IR.Block_Of (Of_Unit, Item, Id)
               then
                  return False;
               end if;
               for Position in 1 .. Landin.IR.Operand_Count
                 (Of_Unit, Item, User)
               loop
                  if Landin.IR.Nth_Operand (Of_Unit, Item, User, Position)
                    = Id
                  then
                     Reads := Reads + 1;
                     --  A store's value, a unary operation's one operand.
                     if User_Op in Landin.IR.Store | Landin.IR.Rotate_Left
                       | Landin.IR.Complement
                       and then Position /= 1
                     then
                        return False;
                     end if;
                  end if;
               end loop;
               return Reads = 1
                 and then
                   (case User_Op is
                       when Landin.IR.Store => True,
                       when Landin.IR.Add | Landin.IR.Subtract
                          | Landin.IR.Wrapping_Add
                          | Landin.IR.Wrapping_Subtract
                          | Landin.IR.Bitwise_And | Landin.IR.Bitwise_Xor
                          | Landin.IR.Bitwise_Or | Landin.IR.Rotate_Left
                          | Landin.IR.Complement =>
                          Kind in Landin.Types.Integer_Name,
                       --  The forms selection does with `imul`.
                       when Landin.IR.Multiply =>
                          Kind in Landin.Types.Integer_Name
                          and then (Landin.Types.Is_Signed
                                      (Landin.Types.Integer_Name (Kind))
                                    or else Landin.IR.Is_Unchecked
                                      (Of_Unit, Item, User))
                          and then Size_Of (Kind, Facts)
                            /= Landin.Targets.Byte_1,
                       when Landin.IR.Wrapping_Multiply =>
                          Kind in Landin.Types.Integer_Name
                          and then Size_Of (Kind, Facts)
                            /= Landin.Targets.Byte_1,
                       when others => False);
            end;
         end Forwardable;

         --  D2574: D2156 for a float load.  Its one use, the first
         --  operation after it that selection emits anything for, reads it
         --  through a memory operand, as Takes_Memory says, before it
         --  writes any register.  Only constants with an immediate and
         --  loads read in place may lie between, and neither emits an
         --  instruction, so the registers the load's memory operand names
         --  still hold.
         --  `cumulative[at]` compared with a float in a loop then costs
         --  no `movsd` of its own.
         function Float_Forwardable (Value : Positive) return Boolean is
            use type Landin.IR.Value_Id;
            Id : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Value);
            Op : constant Landin.IR.Opcode :=
              Landin.IR.Op_Of (Of_Unit, Item, Id);
            Vector : constant Boolean :=
              Op = Landin.IR.Load_Indirect
              and then Landin.IR.Is_Vector (Of_Unit, Item, Id);
         begin
            if Has_Assembly or else Result.Value (Value).Address_Required
              or else (not Vector and then Landin.IR.Result_Of
                         (Of_Unit, Item, Id) not in Landin.Types.Float_Name)
              or else Lasts (Value) <= Starts (Value)
              or else Op not in Landin.IR.Load | Landin.IR.Load_Datum
                | Landin.IR.Load_Element | Landin.IR.Load_Field
                | Landin.IR.Load_Indirect
              or else (Op = Landin.IR.Load
                       and then Result.Slot (Slot_Read (Value)).Kind /= Stack)
              or else (Op in Landin.IR.Load_Element | Landin.IR.Load_Field
                       and then Packed_Part (Of_Unit, Item, Id))
            then
               return False;
            end if;
            declare
               User : constant Landin.IR.Value_Id :=
                 Landin.IR.Value_Id (Sequence (Lasts (Value)));
               Reads : Natural := 0;
               Read_At : Natural := 0;
            begin
               if Landin.IR.Block_Of (Of_Unit, Item, User)
                 /= Landin.IR.Block_Of (Of_Unit, Item, Id)
               then
                  return False;
               end if;
               for Position in Starts (Value) + 1 .. Lasts (Value) - 1 loop
                  declare
                     Between : constant Positive := Sequence (Position);
                     Between_Op : constant Landin.IR.Opcode :=
                       Landin.IR.Op_Of
                         (Of_Unit, Item, Landin.IR.Value_Id (Between));
                  begin
                     if not ((Between_Op = Landin.IR.Number
                              and then Result.Value (Between).Kind = Absent)
                             or else Read_In_Place (Between))
                     then
                        return False;
                     end if;
                  end;
               end loop;
               for Position in 1 .. Landin.IR.Operand_Count
                 (Of_Unit, Item, User)
               loop
                  if Landin.IR.Nth_Operand (Of_Unit, Item, User, Position)
                    = Id
                  then
                     Reads := Reads + 1;
                     Read_At := Position;
                  end if;
               end loop;
               --  A packed FMA may first move the addend, but never
               --  writes a register in the factor's address. Only one
               --  factor can pass the intervening-instructions test.
               if Vector then
                  return Reads = 1 and then Read_At in 1 | 2
                    and then Landin.IR.Op_Of (Of_Unit, Item, User)
                      = Landin.IR.Lanewise
                    and then Landin.IR.Lane_Op_Of (Of_Unit, Item, User)
                      = Landin.IR.Fused_Multiply_Add;
               end if;
               return Reads = 1
                 and then Takes_Memory (Of_Unit, Item, User, Read_At);
            end;
         end Float_Forwardable;

         --  D4706: whether Register holds the right operand of a float
         --  operation Float_Binary selects, which it computes where its
         --  result lives only after moving the left one there: the result
         --  is not offered that register, which would send it through
         --  %xmm0 and back.
         --  D4703: whether no block from a slot's first use to its last,
         --  in layout order, lies in a loop deeper than its references.
         function Within_Depth (Slot : Positive) return Boolean;
         function Within_Depth (Slot : Positive) return Boolean is
         begin
            if Last_Use (Slot) - First_Use (Slot) > 4096 then
               return False;
            end if;
            for Position in First_Use (Slot) .. Last_Use (Slot) loop
               if Depth (Positive (Landin.IR.Block_Of
                   (Of_Unit, Item, Landin.IR.Value_Id (Sequence (Position)))))
                 > Ref_Depth (Slot)
               then
                  return False;
               end if;
            end loop;
            return True;
         end Within_Depth;

         --  D4714: whether Value is an unchecked integer narrowing whose
         --  operand a general register holds, and nothing up to the
         --  narrowing's last use, a few operations on in its block,
         --  writes that register: no store to a slot held there, no
         --  interval placed there opening, nothing touching it as
         --  scratch.  The narrow value is then the register's low part,
         --  which D2369's narrowing moves nothing into, and values made
         --  meanwhile see the register busy.
         function Narrows_In_Place (Value : Positive) return Boolean;
         function Narrows_In_Place (Value : Positive) return Boolean is
            Id : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Value);
         begin
            if Has_Assembly
              or else Landin.IR.Op_Of (Of_Unit, Item, Id)
                /= Landin.IR.Conversion
              or else not Landin.IR.Is_Unchecked (Of_Unit, Item, Id)
              or else Result.Value (Value).Address_Required
              or else Lasts (Value) <= Starts (Value)
              or else Lasts (Value) - Starts (Value) > 8
              or else Landin.IR.Block_Of
                (Of_Unit, Item,
                 Landin.IR.Value_Id (Sequence (Lasts (Value))))
                /= Landin.IR.Block_Of (Of_Unit, Item, Id)
              or else Landin.IR.Result_Of (Of_Unit, Item, Id)
                not in Landin.Types.Integer_Name
            then
               return False;
            end if;
            declare
               Source : constant Landin.IR.Value_Id :=
                 Landin.IR.Nth_Operand (Of_Unit, Item, Id, 1);
               Register : constant Register_Id :=
                 Result.Value (Positive (Source)).Register;
            begin
               if Landin.IR.Result_Of (Of_Unit, Item, Source)
                   not in Landin.Types.Integer_Name
                 or else Result.Value (Positive (Source)).Kind /= GP
                 or else Size_Of
                   (Landin.IR.Result_Of (Of_Unit, Item, Id), Facts)
                   >= Size_Of
                     (Landin.IR.Result_Of (Of_Unit, Item, Source), Facts)
                 or else not Reserved_After
                   (Upcoming (Register), Lasts (Value))
                 or else (Register in Caller_Saved
                          and then not Untouched
                            (Register, Starts (Value), Lasts (Value)))
               then
                  return False;
               end if;
               for Position in Starts (Value) + 1 .. Lasts (Value) - 1 loop
                  declare
                     Between : constant Landin.IR.Value_Id :=
                       Landin.IR.Value_Id (Sequence (Position));
                  begin
                     if Landin.IR.Op_Of (Of_Unit, Item, Between)
                       = Landin.IR.Store
                       and then Result.Slot (Positive (Landin.IR.Slot_Of
                         (Of_Unit, Item, Between))).Kind = GP
                       and then Result.Slot (Positive (Landin.IR.Slot_Of
                         (Of_Unit, Item, Between))).Register = Register
                     then
                        return False;
                     end if;
                     --  D5558: nor is a value of a rewrite chain computed
                     --  there, whose register is its slot's: marked when
                     --  the chain began, it reads no Busy_Until.
                     if Chained (Positive (Between)) /= 0
                       and then Result.Slot
                         (Chained (Positive (Between))).Kind = GP
                       and then Result.Slot
                         (Chained (Positive (Between))).Register = Register
                     then
                        return False;
                     end if;
                  end;
               end loop;
               return True;
            end;
         end Narrows_In_Place;

         --  D4715: whether a parameter slot of four bytes is held, all
         --  through its interval, in a general register the entry moves it
         --  into with a 32-bit move, which zero-extends it, and nothing in
         --  the routine stores it: its register's upper half stays zero.
         function Parameter_Extended (Slot : Positive) return Boolean is
           (Parameter_Slot (Slot) and then not C_Entry
            and then not Has_Assembly
            and then Stores (Slot) = 0
            and then Result.Slot (Slot).Kind = GP
            and then Result.Slot (Slot).Size = Landin.Targets.Byte_4
            and then Result.Slot (Slot).Register in Caller_Saved
              | Saved_Register
            and then
              (Result.Slot (Slot).Register not in Caller_Saved
               or else Arriving (Result.Slot (Slot).Register) /= Slot));

         --  D4715: whether Value widens a load of such a parameter, read in
         --  its register, to an unsigned integer of eight bytes while the
         --  parameter still holds that register: the wide value is the
         --  register as it is, which D2249's widening moves nothing into.
         function Widens_In_Place (Value : Positive) return Boolean;
         function Widens_In_Place (Value : Positive) return Boolean is
            Id : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Value);
         begin
            if Landin.IR.Op_Of (Of_Unit, Item, Id) /= Landin.IR.Conversion
              or else Result.Value (Value).Address_Required
              or else Landin.IR.Result_Of (Of_Unit, Item, Id)
                not in Landin.Types.Integer_Name
              or else Landin.Types.Is_Signed (Landin.Types.Integer_Name
                (Landin.IR.Result_Of (Of_Unit, Item, Id)))
              or else Size_Of (Landin.IR.Result_Of (Of_Unit, Item, Id), Facts)
                /= Landin.Targets.Byte_8
            then
               return False;
            end if;
            declare
               Source : constant Positive := Positive
                 (Landin.IR.Nth_Operand (Of_Unit, Item, Id, 1));
               Kind : constant Landin.Types.Type_Kind :=
                 Landin.IR.Result_Of
                   (Of_Unit, Item, Landin.IR.Value_Id (Source));
            begin
               if Landin.IR.Op_Of
                   (Of_Unit, Item, Landin.IR.Value_Id (Source))
                   /= Landin.IR.Load
                 or else Kind not in Landin.Types.Integer_Name
                 or else Landin.Types.Is_Signed
                   (Landin.Types.Integer_Name (Kind))
               then
                  return False;
               end if;
               declare
                  Slot : constant Positive := Slot_Read (Source);
               begin
                  return Parameter_Extended (Slot)
                    and then Result.Value (Source).Kind = GP
                    and then Result.Value (Source).Register
                      = Result.Slot (Slot).Register
                    and then Interval_Slots (Slot) /= 0
                    and then Lasts (Value) <= Spans (Slot).Last;
               end;
            end;
         end Widens_In_Place;

         function Holds_Right
           (Value : Positive; Register : SSE_Register) return Boolean;
         function Holds_Right
           (Value : Positive; Register : SSE_Register) return Boolean
         is
            Id : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Value);
         begin
            if Landin.IR.Op_Of (Of_Unit, Item, Id) not in Landin.IR.Add
                 | Landin.IR.Subtract | Landin.IR.Multiply | Landin.IR.Divide
              or else Landin.IR.Result_Of (Of_Unit, Item, Id)
                not in Landin.Types.Float_Name
            then
               return False;
            end if;
            declare
               Right : Location renames Result.Value
                 (Positive (Landin.IR.Nth_Operand (Of_Unit, Item, Id, 2)));
               Left : Location renames Result.Value
                 (Positive (Landin.IR.Nth_Operand (Of_Unit, Item, Id, 1)));
            begin
               return Right.Kind = SSE and then Right.Float_Register = Register
                 and then not (Left.Kind = SSE
                               and then Left.Float_Register = Register);
            end;
         end Holds_Right;

         --  D5276: when no XMM register is free for the float value Index,
         --  the register the scan gave a float value still live past
         --  Index's last read, the one whose last read lies furthest, as
         --  linear scan spills the interval that ends last.  That value
         --  then lives in a frame home of its own throughout, which costs
         --  its definition a store and its reads a memory operand, where
         --  Index in the frame would cost a store and a reload in the
         --  middle of the chain that reads it.  Only a register the scan
         --  chose for the value itself is taken back, not one a slot's
         --  span holds or one given for a slot's sake, and never from a
         --  value read in a deeper loop than Index.
         procedure Take_Back_SSE (Index, Position : Positive);
         procedure Take_Back_SSE (Index, Position : Positive) is
            Victim : Natural := 0;
            Chosen : SSE_Register := SSE_Register'First;
            No_Call : constant Boolean :=
              Calls_Through (Lasts (Index))
                = (if Position = 1 then 0
                   else Calls_Through (Position - 1));
         begin
            for Register in SSE_Register loop
               declare
                  Held : constant Natural := SSE_Holder (Register);
               begin
                  if Held /= 0
                    and then (Register in High_SSE or else No_Call)
                    and then Result.Value (Held).Kind = SSE
                    and then Result.Value (Held).Float_Register = Register
                    and then SSE_Busy_Until (Register) = Lasts (Held)
                    and then SSE_Span_Until (Register) < Position
                    and then Starts (Held) < Position
                    and then Lasts (Held) > Lasts (Index)
                    and then Landin.IR.Result_Of
                      (Of_Unit, Item, Landin.IR.Value_Id (Held))
                        in Landin.Types.Float_Name
                    and then Use_Depth (Held) <= Use_Depth (Index)
                    and then Reserved_After
                      (Upcoming_SSE (Register), Lasts (Index))
                    and then not Second_Operand_In (Index, Register)
                    and then not Holds_Right (Index, Register)
                    and then (Victim = 0
                              or else Lasts (Held) > Lasts (Victim))
                  then
                     Victim := Held;
                     Chosen := Register;
                  end if;
               end;
            end loop;
            if Victim /= 0 then
               declare
                  Spilled : Location renames Result.Value (Victim);
                  Taker : Location renames Result.Value (Index);
               begin
                  Spilled.Kind := Stack;
                  Result.Spill_Homes := Result.Spill_Homes + 1;
                  Spilled.Home := Result.Spill_Homes;
                  Next_Release (Victim) := Releases (Lasts (Victim) + 1);
                  Releases (Lasts (Victim) + 1) := Victim;
                  Taker.Kind := SSE;
                  Taker.Float_Register := Chosen;
               end;
               SSE_Busy_Until (Chosen) := Lasts (Index);
               SSE_Holder (Chosen) := Index;
            end if;
         end Take_Back_SSE;

         procedure Pin (Place : Landin.IR.Storage) is
         begin
            case Place.Kind is
               when Landin.IR.Frame_Slot =>
                  Eligible (Positive (Place.Slot)) := False;
               when Landin.IR.Runtime_Address =>
                  Eligible (Positive (Place.Address)) := False;
               when Landin.IR.Module_Datum => null;
            end case;
         end Pin;

         --  One load or store of a slot, or read of the address it holds.
         procedure Count_Use
           (Of_Slot : Landin.IR.Slot_Id; Value : Landin.IR.Value_Id)
         is
            Slot : constant Positive := Positive (Of_Slot);
            At_Position : constant Positive := Starts (Positive (Value));
            Block : constant Landin.IR.Block_Id :=
              Landin.IR.Block_Of (Of_Unit, Item, Value);
            --  Each level counts eight of the one outside it, up to four,
            --  and a sum saturates at its bound.
            Step : constant Natural :=
              (if Weighted then 8 ** Natural'Min (Depth (Positive (Block)), 4)
               else 1);
         begin
            if First_Use (Slot) = 0 or else At_Position < First_Use (Slot) then
               First_Use (Slot) := At_Position;
            end if;
            Last_Use (Slot) := Natural'Max (Last_Use (Slot), At_Position);
            Uses (Slot) := Uses (Slot) + 1;
            if Weighted then
               Ref_Depth (Slot) := Natural'Max
                 (Ref_Depth (Slot), Depth (Positive (Block)));
            end if;
            Weights (Slot) :=
              (if Weights (Slot) > Natural'Last - Step
               then Natural'Last else Weights (Slot) + Step);
            if First_Block (Slot) = Landin.IR.No_Block then
               First_Block (Slot) := Block;
            elsif First_Block (Slot) /= Block then
               Across_Blocks (Slot) := True;
            end if;
         end Count_Use;

         --  An operation reaching storage needs a frame slot's cell, and
         --  reads only the address an address slot holds.
         procedure Reach
           (Place : Landin.IR.Storage; Value : Landin.IR.Value_Id) is
         begin
            if Place.Kind = Landin.IR.Runtime_Address then
               Count_Use (Place.Address, Value);
            else
               Pin (Place);
            end if;
         end Reach;

         procedure Pin_Value (Value : Landin.IR.Value_Id) is
         begin
            if Result.Value (Positive (Value)).Kind /= Absent then
               Result.Value (Positive (Value)).Address_Required := True;
            end if;
         end Pin_Value;

         --  Each eligible slot read or written twice, and each parameter
         --  read once, may hold a register over its whole interval, and
         --  ten GP and six XMM registers are offered: the heaviest slot
         --  first, ties to the earlier, and each to the first register
         --  whose intervals so far it does not meet.  A caller-saved
         --  register comes first, which costs no save, and only where
         --  nothing in the interval touches it; a parameter tries the one
         --  it arrives in first, where the entry then moves nothing, and
         --  takes another only when no parameter arrives in that.  Slots
         --  with disjoint intervals share a register; the rest of every
         --  register is the scan's.  An XMM interval holds across no call.
         procedure Place_Intervals is
            Count : Natural := 0;
            Interval_Order : constant array (1 .. 10) of General_Register :=
              [RSI, RDI, R8, R9, R10, R11, RBX, R12, R13, R14];

            function Before (Left, Right : Positive) return Boolean is
              (Weights (Interval_Slots (Left))
                 > Weights (Interval_Slots (Right))
               or else
                 (Weights (Interval_Slots (Left))
                    = Weights (Interval_Slots (Right))
                  and then Interval_Slots (Left) < Interval_Slots (Right)));

            procedure Swap (Left, Right : Positive);
            procedure Swap (Left, Right : Positive) is
               Held : constant Natural := Interval_Slots (Left);
            begin
               Interval_Slots (Left) := Interval_Slots (Right);
               Interval_Slots (Right) := Held;
            end Swap;

            procedure Sort is new Ada.Containers.Generic_Sort
              (Positive, Before, Swap);

            function Meets
              (Taken : Reservations.Map;
               Span : Landin.IR.Liveness.Interval) return Boolean;
            function Meets
              (Taken : Reservations.Map;
               Span : Landin.IR.Liveness.Interval) return Boolean
            is
               Below : constant Reservations.Cursor :=
                 Taken.Floor (Span.Last);
            begin
               return Reservations.Has_Element (Below)
                 and then Spans (Reservations.Element (Below)).Last
                   >= Span.First;
            end Meets;

            --  Whether slot Index may hold Register over Span.
            function Takes
              (Register : General_Register; Index : Positive;
               Span : Landin.IR.Liveness.Interval) return Boolean
            is
              (not Meets (Placed (Register), Span)
               and then
                 (if Register in Caller_Saved
                  then Untouched (Register, Span.First, Span.Last)
                    and then (not Parameter_Slot (Index)
                              or else Arriving (Register) in 0 | Index)
                  else Saves and then not Permanent (Register)));
         begin
            for Index in 1 .. Slot_Count loop
               if not Has_Assembly and then Eligible (Index)
                 and then Uses (Index) = 0 and then not Parameter_Slot (Index)
                 and then Landin.IR.Liveness.Unused_Local
                   (Of_Unit, Item, Landin.IR.Slot_Id (Index), Spans (Index))
               then
                  Result.Slot (Index).Kind := Absent;
                  Result.Slot (Index).Home := 0;
               elsif Eligible (Index) and then not Deferred (Index)
                 and then Uses (Index)
                   >= (if Parameter_Slot (Index) then 1 else 2)
                 and then not Landin.IR.Liveness.Is_Empty (Spans (Index))
                 and then
                   (if SSE_Slot (Index)
                    then Allocate_SSE
                      and then not Interval_Crosses_Call (Spans (Index))
                    else Allocate_GP)
               then
                  Count := Count + 1;
                  Interval_Slots (Count) := Index;
               end if;
            end loop;
            Sort (1, Count);
            for Position in 1 .. Count loop
               declare
                  Index : constant Positive := Interval_Slots (Position);
                  Span : constant Landin.IR.Liveness.Interval :=
                    Spans (Index);
                  Slot : Location renames Result.Slot (Index);
               begin
                  if SSE_Slot (Index)
                  then
                     for Register in XMM8 .. XMM13 loop
                        if not Meets (Placed_SSE (Register), Span) then
                           Placed_SSE (Register).Insert (Span.First, Index);
                           Slot.Kind := SSE;
                           Slot.Float_Register := Register;
                           Result.Used_SSE (Register) := True;
                           exit;
                        end if;
                     end loop;
                     --  D2159: then XMM1..XMM7, where no call lies in the
                     --  interval at all, its last position included: no
                     --  value read there is a C call's argument.
                     for Register in Low_SSE loop
                        exit when Slot.Kind = SSE
                          or else Calls_Through
                            (Natural'Max (Span.Last, 1))
                            /= (if Span.First <= 1 then 0
                                else Calls_Through (Span.First - 1));
                        if not Meets (Placed_SSE (Register), Span) then
                           Placed_SSE (Register).Insert (Span.First, Index);
                           Slot.Kind := SSE;
                           Slot.Float_Register := Register;
                           Result.Used_SSE (Register) := True;
                        end if;
                     end loop;
                  else
                     for Register in Arriving'Range loop
                        if Arriving (Register) = Index
                          and then Takes (Register, Index, Span)
                        then
                           Slot.Kind := GP;
                           Slot.Register := Register;
                        end if;
                     end loop;
                     --  A register a parameter still to be placed
                     --  arrives in is the last offered to anything else.
                     for Pass in 1 .. 2 loop
                        for Register of Interval_Order loop
                           exit when Slot.Kind = GP;
                           if (Pass = 2 or else Register not in Caller_Saved
                               or else Arriving (Register) in 0 | Index
                               or else not Eligible (Arriving (Register)))
                             and then Takes (Register, Index, Span)
                           then
                              Slot.Kind := GP;
                              Slot.Register := Register;
                           end if;
                        end loop;
                     end loop;
                     if Slot.Kind = GP then
                        Placed (Slot.Register).Insert (Span.First, Index);
                        if Slot.Register in Saved_Register then
                           Result.Used (Slot.Register) := True;
                        end if;
                     end if;
                  end if;
                  if Slot.Kind /= Stack then
                     Slot.Home := 0;
                     Eligible (Index) := False;
                     if Span.First > 0 or else Span.Last < Value_Count then
                        Slot.From :=
                          (if Span.First = 0 then Landin.IR.No_Value
                           else Landin.IR.Value_Id (Sequence (Span.First)));
                        Slot.Through :=
                          Landin.IR.Value_Id (Sequence (Span.Last));
                     end if;
                  end if;
               end;
            end loop;
            --  Interval_Slots now answers which slots were placed.
            Interval_Slots := [others => 0];
            for Register in General_Register loop
               for Cursor in Placed (Register).Iterate loop
                  Interval_Slots (Reservations.Element (Cursor)) := 1;
               end loop;
               Upcoming (Register) := Placed (Register).First;
            end loop;
            for Register in SSE_Register loop
               for Cursor in Placed_SSE (Register).Iterate loop
                  Interval_Slots (Reservations.Element (Cursor)) := 1;
               end loop;
               Upcoming_SSE (Register) := Placed_SSE (Register).First;
            end loop;
         end Place_Intervals;

         --  The placed intervals opening at Position take their registers
         --  through their last position.
         procedure Open (Position : Natural) is
         begin
            for Register in General_Register loop
               if Reservations.Has_Element (Upcoming (Register))
                 and then Reservations.Key (Upcoming (Register)) = Position
               then
                  Busy_Until (Register) := Spans
                    (Reservations.Element (Upcoming (Register))).Last;
                  Variable_Held (Register) := Described
                    (Reservations.Element (Upcoming (Register)));
                  Reservations.Next (Upcoming (Register));
               end if;
            end loop;
            for Register in SSE_Register loop
               if Reservations.Has_Element (Upcoming_SSE (Register))
                 and then Reservations.Key (Upcoming_SSE (Register))
                   = Position
               then
                  SSE_Busy_Until (Register) := Spans
                    (Reservations.Element (Upcoming_SSE (Register))).Last;
                  Reservations.Next (Upcoming_SSE (Register));
               end if;
            end loop;
         end Open;
      begin
         for Index in 1 .. Slot_Count loop
            declare
               Slot : constant Landin.IR.Slot_Id := Landin.IR.Slot_Id (Index);
               Kind : constant Landin.Types.Type_Kind :=
                 (if Landin.IR.Is_Aggregate (Of_Unit, Item, Slot)
                    or else Landin.IR.Is_Array (Of_Unit, Item, Slot)
                  then Landin.Types.No_Value
                  else Landin.IR.Type_Of (Of_Unit, Item, Slot));
            begin
               Result.Slot (Index).Kind := Stack;
               Result.Slot (Index).Home := Index;
               if Kind in Landin.Types.Scalar_Name then
                  Result.Slot (Index).Size := Size_Of (Kind, Facts);
                  Eligible (Index) := True;
               elsif Landin.IR.Is_Vector_Slot (Of_Unit, Item, Slot)
                 and then not Landin.IR.Is_Address (Of_Unit, Item, Slot)
               then
                  --  D4560: held whole in a register while only whole
                  --  loads and stores name it.
                  Result.Slot (Index).Size :=
                    Slot_Vector_Size (Of_Unit, Item, Slot, Facts);
                  Eligible (Index) := True;
               end if;
            end;
         end loop;
         for Index in 1 .. Landin.IR.Parameter_Count (Of_Unit, Item) loop
            declare
               Slot : constant Positive := Positive
                 (Landin.IR.Nth_Parameter (Of_Unit, Item, Index));
            begin
               Parameter_Slot (Slot) := True;
               --  D4560: an array parameter arrives in its frame cell.
               if Landin.IR.Is_Array
                 (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
               then
                  Eligible (Slot) := False;
               end if;
               --  The internal convention's first, second, fifth and
               --  sixth argument registers; an aggregate's address
               --  arrives in one as well.
               case Index is
                  when 1 => Arriving (RDI) := Slot;
                  when 2 => Arriving (RSI) := Slot;
                  when 5 => Arriving (R8) := Slot;
                  when 6 => Arriving (R9) := Slot;
                  when others => null;
               end case;
               Entry_Copies := Entry_Copies
                 or else Landin.IR.Is_Aggregate
                   (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
                 or else Landin.IR.Is_Array
                   (Of_Unit, Item, Landin.IR.Slot_Id (Slot));
               Entry_Clears := Entry_Clears
                 or else Landin.IR.In_Place_Home
                   (Of_Unit, Item, Landin.IR.Slot_Id (Slot))
                   /= Landin.IR.No_Slot;
            end;
         end loop;
         if Landin.IR.Result_Slot (Of_Unit, Item) /= Landin.IR.No_Slot
           and then Landin.IR.Is_Array
             (Of_Unit, Item, Landin.IR.Result_Slot (Of_Unit, Item))
         then
            Eligible (Positive (Landin.IR.Result_Slot (Of_Unit, Item))) :=
              False;
         end if;
         --  C entry copies use addresses, including scalar entries.  Hidden
         --  destinations/results are implicit uses, never promoted; a
         --  scalar named result is a slot like any other.
         if C_Entry then
            for Index in 1 .. Landin.IR.Parameter_Count (Of_Unit, Item) loop
               Eligible (Positive
                 (Landin.IR.Nth_Parameter (Of_Unit, Item, Index))) := False;
            end loop;
            if Landin.IR.Result_Slot (Of_Unit, Item) /= Landin.IR.No_Slot
            then
               Eligible
                 (Positive (Landin.IR.Result_Slot (Of_Unit, Item))) := False;
            end if;
         end if;
         --  A source alias is described through its storage's location
         --  wherever the alias is in scope, so that location must hold
         --  throughout the routine.  D4702: one naming a whole scalar
         --  slot, a copied parameter read in its caller's slot (D4701), is
         --  described as that slot is, through its register where the
         --  plan holds one.  D4718: nor does one reached through an
         --  address its carrier is given each time round, a `for`
         --  element of a slice, which no location describes, since the
         --  carrier must have been refilled where a debugger stops
         --  (Landin.Backend.Debug_Locations): its carrier may hold a
         --  register.
         for Index in 1 .. Landin.IR.Source_Alias_Count (Of_Unit, Item) loop
            if not Landin.IR.Names_Scalar_Slot (Of_Unit, Item, Index)
              and then not Landin.IR.Carried_Each_Time
                (Of_Unit, Item, Index)
            then
               Pin (Landin.IR.Nth_Source_Alias (Of_Unit, Item, Index).Place);
            end if;
         end loop;
         for Block_Index in 1 .. Landin.IR.Block_Count (Of_Unit, Item) loop
            declare
               Block : constant Landin.IR.Block_Id :=
                 Landin.IR.Block_Id (Block_Index);
            begin
               for Position in 1 .. Landin.IR.Length
                 (Of_Unit, Item, Block)
               loop
                  declare
                     Value : constant Landin.IR.Value_Id :=
                       Landin.IR.Nth_Value (Of_Unit, Item, Block, Position);
                     Index : constant Positive := Positive (Value);
                     Kind : constant Landin.Types.Type_Kind :=
                       Landin.IR.Result_Of (Of_Unit, Item, Value);
                     Op : constant Landin.IR.Opcode :=
                       Landin.IR.Op_Of (Of_Unit, Item, Value);
                  begin
                     Tick := Tick + 1;
                     Sequence (Tick) := Index;
                     Starts (Index) := Tick;
                     Lasts (Index) := Tick;
                     if Weighted then
                        Use_Depth (Index) := Depth (Block_Index);
                     end if;
                     if Op in Landin.IR.Call | Landin.IR.Indirect_Call
                       or else Is_Switch (Of_Unit, Item, Value)
                     then
                        Calls := Calls + 1;
                     end if;
                     Calls_Through (Tick) := Calls;
                     Argument_Uses (Tick + 1) := Argument_Uses (Tick)
                       + Boolean'Pos (Touches (Of_Unit, Item, Value, RSI));
                     Wide_Uses (Tick + 1) := Wide_Uses (Tick)
                       + Boolean'Pos (Touches (Of_Unit, Item, Value, R8));
                     R10_Uses (Tick + 1) := R10_Uses (Tick)
                       + Boolean'Pos (Touches (Of_Unit, Item, Value, R10));
                     R11_Uses (Tick + 1) := R11_Uses (Tick)
                       + Boolean'Pos (Touches (Of_Unit, Item, Value, R11));
                     if Kind in Landin.Types.Scalar_Name then
                        Result.Value (Index).Kind := Stack;
                        Result.Value (Index).Size := Size_Of (Kind, Facts);
                        Traffic := Traffic + 1;
                     elsif Kind = Landin.Types.Fixed_Array then
                        Result.Value (Index).Kind := Stack;
                        Result.Value (Index).Size :=
                          Vector_Size (Of_Unit, Item, Value, Facts);
                        Traffic := Traffic + 1;
                     end if;
                  end;
               end loop;
            end;
         end loop;
         Omit_Immediates (Of_Unit, Item, Facts, Result.Value);
         for Index in 1 .. Value_Count loop
            declare
               Value : constant Landin.IR.Value_Id :=
                 Landin.IR.Value_Id (Index);
               Op : constant Landin.IR.Opcode :=
                 Landin.IR.Op_Of (Of_Unit, Item, Value);
            begin
               Float_Eligible (Index) :=
                 (Landin.IR.Result_Of (Of_Unit, Item, Value)
                    = Landin.Types.Fixed_Array
                  and then Op in Landin.IR.Load | Landin.IR.Broadcast
                    | Landin.IR.Lanewise | Landin.IR.Insert_Lane
                    | Landin.IR.Load_Indirect)
                 or else
                 (Landin.IR.Result_Of (Of_Unit, Item, Value)
                   in Landin.Types.Float_Name
                 and then Op in Landin.IR.Number | Landin.IR.Load
                   | Landin.IR.Load_Element | Landin.IR.Load_Field
                   | Landin.IR.Load_Indirect | Landin.IR.Load_Datum
                   | Landin.IR.Add | Landin.IR.Subtract
                   | Landin.IR.Multiply | Landin.IR.Divide
                   | Landin.IR.Square_Root | Landin.IR.Extract_Lane
                   | Landin.IR.Fused_Multiply_Add | Landin.IR.Bit_Cast
                   | Landin.IR.Negation | Landin.IR.Half_Conversion
                   | Landin.IR.Conversion | Landin.IR.Call
                   | Landin.IR.Indirect_Call);
            end;
         end loop;
         for Index in 1 .. Value_Count loop
            declare
               Value : constant Landin.IR.Value_Id :=
                 Landin.IR.Value_Id (Index);
               Op : constant Landin.IR.Opcode :=
                 Landin.IR.Op_Of (Of_Unit, Item, Value);
            begin
               if Op = Landin.IR.Assembly then
                  --  Assembly text may name any XMM register.  Keep this
                  --  bank, and slot spans, out of routines that have any.
                  Allocate_SSE := False;
                  Has_Assembly := True;
               end if;
               for Position in 1 .. Landin.IR.Operand_Count
                 (Of_Unit, Item, Value)
               loop
                  declare
                     Operand : constant Positive :=
                       Positive (Landin.IR.Nth_Operand
                         (Of_Unit, Item, Value, Position));
                  begin
                     Lasts (Operand) := Natural'Max
                       (Lasts (Operand), Starts (Index));
                     if Weighted then
                        Use_Depth (Operand) := Natural'Max
                          (Use_Depth (Operand),
                           Depth (Positive
                             (Landin.IR.Block_Of (Of_Unit, Item, Value))));
                     end if;
                     Traffic := Traffic + 1;
                     --  D4710: a square root reads its operand in an
                     --  XMM register as well as in memory (D3195).
                     if Op not in Landin.IR.Store | Landin.IR.Leave
                       | Landin.IR.Add | Landin.IR.Subtract
                       | Landin.IR.Multiply | Landin.IR.Divide
                       | Landin.IR.Square_Root | Landin.IR.Half_Conversion
                       | Landin.IR.Fused_Multiply_Add | Landin.IR.Bit_Cast
                       | Landin.IR.Negation
                       | Landin.IR.Equal_To | Landin.IR.Not_Equal_To
                       | Landin.IR.Less_Than | Landin.IR.Less_Or_Equal
                       | Landin.IR.Greater_Than
                       | Landin.IR.Greater_Or_Equal
                       | Landin.IR.Broadcast | Landin.IR.Lanewise
                       | Landin.IR.Extract_Lane | Landin.IR.Insert_Lane
                       | Landin.IR.Any_Lane
                       and then not Stores_Operand (Op, Position)
                     then
                        Float_Eligible (Operand) := False;
                     end if;
                  end;
               end loop;
               --  The emitter rereads the receiver through Evidence_Function.
               --  This transitive use is not an ordinary operand of Self.
               if Op = Landin.IR.Evidence_Self then
                  declare
                     Projection : constant Landin.IR.Value_Id :=
                       Landin.IR.Nth_Operand (Of_Unit, Item, Value, 1);
                     Receiver : constant Positive := Positive
                       (Landin.IR.Nth_Operand (Of_Unit, Item, Projection, 1));
                  begin
                     Lasts (Receiver) := Natural'Max
                       (Lasts (Receiver), Starts (Index));
                  end;
               end if;
               case Op is
                  when Landin.IR.Load | Landin.IR.Store =>
                     Count_Use (Landin.IR.Slot_Of (Of_Unit, Item, Value),
                                Value);
                     if Op = Landin.IR.Store then
                        Stores (Positive (Landin.IR.Slot_Of
                          (Of_Unit, Item, Value))) :=
                          Stores (Positive (Landin.IR.Slot_Of
                            (Of_Unit, Item, Value))) + 1;
                     end if;
                  when Landin.IR.Load_Field | Landin.IR.Store_Field
                     | Landin.IR.Load_Element | Landin.IR.Store_Element =>
                     if Landin.IR.Reaches_A_Slot (Of_Unit, Item, Value) then
                        Reach
                          ((if Landin.IR.Is_Address
                              (Of_Unit, Item,
                               Landin.IR.Slot_Of (Of_Unit, Item, Value))
                            then (Kind => Landin.IR.Runtime_Address,
                                  Address => Landin.IR.Slot_Of
                                    (Of_Unit, Item, Value))
                            else (Kind => Landin.IR.Frame_Slot,
                                  Slot => Landin.IR.Slot_Of
                                    (Of_Unit, Item, Value))),
                           Value);
                     end if;
                  when Landin.IR.Copy_Array | Landin.IR.Copy_Variant =>
                     Reach (Landin.IR.Source_Of (Of_Unit, Item, Value), Value);
                     Reach (Landin.IR.Destination_Of (Of_Unit, Item, Value),
                            Value);
                  when Landin.IR.Load_Variant_Tag
                     | Landin.IR.Load_Variant_Field =>
                     Reach (Landin.IR.Source_Of (Of_Unit, Item, Value), Value);
                  when Landin.IR.Storage_Address | Landin.IR.Place_Address
                     | Landin.IR.Clear_Array | Landin.IR.Fill_Array
                     | Landin.IR.Select_Variant
                     | Landin.IR.Store_Variant_Field =>
                     Reach (Landin.IR.Destination_Of (Of_Unit, Item, Value),
                            Value);
                  when Landin.IR.Call | Landin.IR.Indirect_Call =>
                     declare
                        Signature : constant Landin.IR.Signature_Id :=
                          (if Op = Landin.IR.Indirect_Call
                           then Landin.IR.Call_Signature (Of_Unit, Item, Value)
                           else Landin.IR.Signature_Of
                             (Of_Unit, Landin.IR.Callee_Of
                                (Of_Unit, Item, Value)));
                        Failure : constant Landin.IR.Slot_Id :=
                          Landin.IR.Failure_Slot_Of (Of_Unit, Item, Value);
                     begin
                        if Failure /= Landin.IR.No_Slot then
                           Eligible (Positive (Failure)) := False;
                        end if;
                        if Signature /= Landin.IR.No_Signature
                          and then Landin.IR.Signature_Uses_C_ABI
                            (Of_Unit, Signature)
                        then
                           declare
                              Plan : constant Landin.Backend.C_ABI.Plan :=
                                Landin.Backend.C_ABI.Call_Plan
                                  (Of_Unit, Item, Value, Facts);
                              Offset : constant Natural :=
                                (if Op = Landin.IR.Indirect_Call then 1
                                 else 0);
                              Hidden : constant Natural :=
                                (if Plan.Result.Shape.Aggregate then 1
                                 else 0);
                           begin
                              --  The result is addressed by C result
                              --  marshalling.  Keep the indirect target,
                              --  hidden destination and aggregate carriers
                              --  in their existing homes.  Scalar arguments
                              --  are read as values, including stack-bound
                              --  and floating-point arguments.
                              Pin_Value (Value);
                              for Position in 1 .. Offset + Hidden loop
                                 Pin_Value (Landin.IR.Nth_Operand
                                   (Of_Unit, Item, Value, Position));
                              end loop;
                              for Position in Plan.Arguments'Range loop
                                 if Plan.Arguments (Position).Shape.Aggregate
                                 then
                                    Pin_Value (Landin.IR.Nth_Operand
                                      (Of_Unit, Item, Value,
                                       Position + Offset + Hidden));
                                 end if;
                              end loop;
                           end;
                        end if;
                     end;
                  when Landin.IR.Leave =>
                     if C_Entry then
                        for Position in 1 .. Landin.IR.Operand_Count
                          (Of_Unit, Item, Value)
                        loop
                           Pin_Value (Landin.IR.Nth_Operand
                             (Of_Unit, Item, Value, Position));
                        end loop;
                     end if;
                  when others => null;
               end case;
            end;
         end loop;
         Saves := Traffic >= 12;
         --  A comparison whose one use is the branch right after it leaves
         --  its verdict in the flags, which selection branches on: it
         --  needs no location.
         for Index in 1 .. Value_Count loop
            if Landin.IR.Op_Of (Of_Unit, Item, Landin.IR.Value_Id (Index))
                 in Landin.IR.Equal_To | Landin.IR.Not_Equal_To
                  | Landin.IR.Less_Than | Landin.IR.Less_Or_Equal
                  | Landin.IR.Greater_Than | Landin.IR.Greater_Or_Equal
              and then Lasts (Index) = Starts (Index) + 1
              and then Landin.IR.Op_Of
                (Of_Unit, Item, Landin.IR.Value_Id (Sequence (Lasts (Index))))
                = Landin.IR.Branch
              and then Landin.IR.Block_Of
                (Of_Unit, Item, Landin.IR.Value_Id (Sequence (Lasts (Index))))
                = Landin.IR.Block_Of
                  (Of_Unit, Item, Landin.IR.Value_Id (Index))
            then
               Result.Value (Index).Kind := Absent;
            end if;
            --  So does one whose one use is the choice right after it.
            if Lasts (Index) = Starts (Index) + 1
              and then Flags_Choice
                (Of_Unit, Item, Landin.IR.Value_Id (Index))
            then
               Result.Value (Index).Kind := Absent;
            end if;
         end loop;
         --  Size holds a source variable it gives a register there
         --  throughout, as it holds one in its frame cell, for debuggers.
         --  So does a routine with assembly, whose text names registers.
         for Index in 1 .. Slot_Count loop
            if not Landin.IR.Liveness.Is_Empty (Spans (Index))
              and then
                (Has_Assembly
                 or else
                   (not Weighted
                    and then Landin.IR.Declares
                      (Of_Unit, Item, Landin.IR.Slot_Id (Index))
                      /= Landin.IR.No_Declaration))
            then
               Spans (Index) := (0, Value_Count);
            end if;
         end loop;
         --  A slot loaded and stored in one block only, which that block
         --  stores before anything reads it, is dead on entering the block
         --  and after its last use there.  Like a value it needs a register
         --  only in between, from the scan below.  A source variable then
         --  has no home outside that span, so size, which debuggers rely
         --  on, keeps every such variable in its frame cell.  One stored
         --  once, with a value that outlives its last use, is that value
         --  over its span: the scan gives it the value's register, which
         --  nothing else writes meanwhile, and the store moves nothing.
         --  One stored once with a value that dies there is left to the
         --  scan too, which offers it that register first.
         --  D4703: so is one used in several blocks whose live interval
         --  lies wholly between its first store and its last load, in the
         --  order the blocks are laid out: every position it is live at
         --  is inside the span, which the scan holds the register over,
         --  so no path reaches a load from outside it.  A copied body's
         --  parameter stored before the jump into the copy and read in
         --  the copy's block is the case.  A span reaching into a loop
         --  deeper than any of the slot's own references is left to the
         --  placement's weighing, which would not hold a register there
         --  for a slot that loop never reads.
         if not Has_Assembly then
            for Index in 1 .. Slot_Count loop
               if Eligible (Index)
                 and then
                   (not Across_Blocks (Index)
                    or else
                      (Weighted
                       and then not Landin.IR.Liveness.Is_Empty
                         (Spans (Index))
                       and then Spans (Index).First >= First_Use (Index)
                       and then Spans (Index).Last <= Last_Use (Index)
                       and then Within_Depth (Index)))
                 and then not Parameter_Slot (Index)
                 and then First_Use (Index) /= 0
                 and then Landin.IR.Op_Of
                   (Of_Unit, Item,
                    Landin.IR.Value_Id (Sequence (First_Use (Index))))
                   = Landin.IR.Store
                 and then
                   (Options.Optimize = Landin.Optimization.Speed
                    or else Landin.IR.Declares
                      (Of_Unit, Item, Landin.IR.Slot_Id (Index))
                      = Landin.IR.No_Declaration)
               then
                  Opening (First_Use (Index)) := Index;
                  declare
                     Stored : constant Positive := Positive
                       (Landin.IR.Nth_Operand
                          (Of_Unit, Item,
                           Landin.IR.Value_Id (Sequence (First_Use (Index))),
                           1));
                  begin
                     --  D3738: a float slot too, in the value's XMM
                     --  register.
                     Alias (Index) := Stores (Index) = 1
                       and then Lasts (Stored) >= Last_Use (Index);
                     Deferred (Index) := Alias (Index)
                       or else (Stores (Index) = 1
                                and then Lasts (Stored) = First_Use (Index));
                  end;
               end if;
            end loop;
         end if;
         Place_Intervals;
         --  A slot placed for its whole interval opens no span.
         for Index in 1 .. Slot_Count loop
            if Result.Slot (Index).Kind /= Stack
              and then First_Use (Index) /= 0
              and then Opening (First_Use (Index)) = Index
            then
               Opening (First_Use (Index)) := 0;
            end if;
         end loop;
         --  A register is free again at its value's last use, so that use
         --  may define into it.  Selection reads every operand before it
         --  writes the result, except on a path that reads none after, and
         --  except where it computes the result where that lives: there it
         --  moves the left operand in first and never writes the register
         --  of an operand it has still to read.  A left operand dying here
         --  hands its register on, so that move disappears.
         --  The next store to each loaded slot in the load's own block,
         --  and the next load of it there.
         declare
            Stamp_Data, Next_Data, Load_Stamp_Data, Next_Load_Data :
              Count_Buffers.Buffer (Slot_Count);
            Stamp : Counts renames Stamp_Data.Data.all;
            Next_Store : Counts renames Next_Data.Data.all;
            Load_Stamp : Counts renames Load_Stamp_Data.Data.all;
            Next_Load : Counts renames Next_Load_Data.Data.all;
         begin
            for Position in reverse 1 .. Value_Count loop
               declare
                  Value : constant Landin.IR.Value_Id :=
                    Landin.IR.Value_Id (Sequence (Position));
                  Block : constant Positive := Positive
                    (Landin.IR.Block_Of (Of_Unit, Item, Value));
                  Op : constant Landin.IR.Opcode :=
                    Landin.IR.Op_Of (Of_Unit, Item, Value);
               begin
                  if Op in Landin.IR.Load | Landin.IR.Store then
                     declare
                        Slot : constant Positive := Positive
                          (Landin.IR.Slot_Of (Of_Unit, Item, Value));
                     begin
                        if Op = Landin.IR.Store then
                           Written_After (Positive (Value)) :=
                             (if Stamp (Slot) = Block then Next_Store (Slot)
                              else Natural'Last);
                           Stamp (Slot) := Block;
                           Next_Store (Slot) := Position;
                        else
                           Written_After (Positive (Value)) :=
                             (if Stamp (Slot) = Block then Next_Store (Slot)
                              else Natural'Last);
                           Loaded_After (Positive (Value)) :=
                             (if Load_Stamp (Slot) = Block
                              then Next_Load (Slot) else Natural'Last);
                           Load_Stamp (Slot) := Block;
                           Next_Load (Slot) := Position;
                        end if;
                     end;
                  end if;
               end;
            end loop;
         end;
         Open (0);
         for Position in 1 .. Value_Count loop
            declare
               Index : constant Positive := Positive (Sequence (Position));
               Value : constant Landin.IR.Value_Id :=
                 Landin.IR.Value_Id (Index);
               Place : Location renames Result.Value (Index);
               Released : Natural := Releases (Position);
               Left : constant Natural := Inherited (Value);
               Into : Natural := 0;
            begin
               while Released /= 0 loop
                  declare
                     Old : Location renames Result.Value (Released);
                  begin
                     Next_Free (Old.Home) := Free_Homes (Old.Size);
                     Free_Homes (Old.Size) := Old.Home;
                     Released := Next_Release (Released);
                  end;
               end loop;
               Open (Position);
               --  The store opening a slot's span defines no value, so the
               --  span takes the first register free here, which may be the
               --  stored value's own.
               if Opening (Position) /= 0 then
                  declare
                     Slot : Location renames Result.Slot (Opening (Position));
                     Last : constant Positive := Last_Use (Opening (Position));
                  begin
                     if SSE_Slot (Opening (Position))
                     then
                        if Allocate_SSE and then not Crosses_Call
                          (Position, Last)
                        then
                           --  D3738: the stored value's own register first,
                           --  as for an integer, so the store moves nothing;
                           --  then XMM1..XMM7 too where no call lies in the
                           --  span, as D2159 offers them.
                           declare
                              Stored : Location renames Result.Value
                                (Positive (Landin.IR.Nth_Operand
                                   (Of_Unit, Item, Value, 1)));
                           begin
                              if Stored.Kind = SSE
                                and then (Alias (Opening (Position))
                                          or else Clear
                                            (Stored.Float_Register,
                                             Position, Last))
                              then
                                 Slot.Kind := SSE;
                                 Slot.Float_Register := Stored.Float_Register;
                              end if;
                           end;
                           for Register in SSE_Register loop
                              exit when Slot.Kind = SSE
                                or else (Register in Low_SSE
                                  and then Calls_Through (Last)
                                    /= (if Position = 1 then 0
                                        else Calls_Through (Position - 1)));
                              if Clear (Register, Position, Last) then
                                 Slot.Kind := SSE;
                                 Slot.Float_Register := Register;
                              end if;
                           end loop;
                           if Slot.Kind = SSE then
                              SSE_Busy_Until (Slot.Float_Register) :=
                                Natural'Max
                                  (SSE_Busy_Until (Slot.Float_Register), Last);
                              Result.Used_SSE (Slot.Float_Register) := True;
                              SSE_Span_Until (Slot.Float_Register) :=
                                Natural'Max
                                  (SSE_Span_Until (Slot.Float_Register),
                                   Last);
                           end if;
                        end if;
                     elsif Allocate_GP then
                        --  The stored value's own register first, so the
                        --  store moves nothing.  A debugger describes a
                        --  source variable in a caller-saved register until
                        --  something touches it, as Touches says.
                        declare
                           Stored : Location renames Result.Value
                             (Positive (Landin.IR.Nth_Operand
                                (Of_Unit, Item, Value, 1)));
                        begin
                           if Stored.Kind = GP
                             and then (Alias (Opening (Position))
                                       or else Clear
                                         (Stored.Register, Position, Last))
                           then
                              Slot.Kind := GP;
                              Slot.Register := Stored.Register;
                           end if;
                           for Register of Value_Order loop
                              exit when Slot.Kind = GP;
                              if Clear (Register, Position, Last) then
                                 Slot.Kind := GP;
                                 Slot.Register := Register;
                              end if;
                           end loop;
                           if Slot.Kind = GP then
                              Busy_Until (Slot.Register) := Natural'Max
                                (Busy_Until (Slot.Register), Last);
                              Variable_Held (Slot.Register) :=
                                Described (Opening (Position));
                              if Slot.Register in Saved_Register then
                                 Result.Used (Slot.Register) := True;
                              end if;
                           end if;
                        end;
                     end if;
                     if Slot.Kind /= Stack then
                        Slot.Home := 0;
                        Slot.From := Value;
                        Slot.Through := Landin.IR.Value_Id (Sequence (Last));
                     end if;
                  end;
               end if;
               if Place.Kind /= Absent then
                  Into := Stored_Into (Index);
                  --  D2156: a load forwarded to this operation as its right
                  --  operand is read through the registers its own
                  --  operands hold, so this value takes none of them,
                  --  which would have to be read into another first.
                  Named := [others => False];
                  if Landin.IR.Operand_Count (Of_Unit, Item, Value) >= 2
                    and then Result.Value (Positive (Landin.IR.Nth_Operand
                      (Of_Unit, Item, Value, 2))).Forwarded
                  then
                     declare
                        Load : constant Landin.IR.Value_Id :=
                          Landin.IR.Nth_Operand (Of_Unit, Item, Value, 2);
                     begin
                        for Which in 1 .. Landin.IR.Operand_Count
                          (Of_Unit, Item, Load)
                        loop
                           declare
                              Held : Location renames Result.Value
                                (Positive (Landin.IR.Nth_Operand
                                   (Of_Unit, Item, Load, Which)));
                           begin
                              if Held.Kind = GP then
                                 Named (Held.Register) := True;
                                 Busy_Until (Held.Register) := Natural'Max
                                   (Busy_Until (Held.Register), Position + 1);
                              end if;
                           end;
                        end loop;
                     end;
                  end if;
                  if Read_In_Place (Index) then
                     declare
                        Held : Location renames
                          Result.Slot (Slot_Read (Index));
                     begin
                        Place.Kind := Held.Kind;
                        Place.Register := Held.Register;
                        Place.Float_Register := Held.Float_Register;
                        Read_Until (Slot_Read (Index)) := Natural'Max
                          (Read_Until (Slot_Read (Index)), Lasts (Index));
                     end;
                  end if;
                  if Place.Kind = Stack and then Allocate_GP
                    and then Folds (Index)
                  then
                     Place.Kind := Absent;
                     Place.Forwarded := True;
                  end if;
                  if Place.Kind = Stack
                    and then Allocate_GP and then not Place.Address_Required
                    and then not Is_SSE
                      (Landin.IR.Result_Of (Of_Unit, Item, Value))
                  then
                     if Chained (Index) /= 0
                       or else Rewrites (Index, Left) /= 0
                     then
                        --  The slot's register, which the slot itself
                        --  holds on through the store; D4716's last value
                        --  holds it on through its own last use, which
                        --  may come after the slot's interval ends.
                        Place.Kind := GP;
                        Place.Register :=
                          Result.Slot (Chained (Index)).Register;
                        Busy_Until (Place.Register) := Natural'Max
                          (Busy_Until (Place.Register), Lasts (Index));
                     elsif Widens_In_Place (Index) then
                        --  D4715: the parameter's own register.
                        Place.Kind := GP;
                        Place.Register := Result.Value
                          (Positive (Landin.IR.Nth_Operand
                             (Of_Unit, Item, Value, 1))).Register;
                     elsif Narrows_In_Place (Index) then
                        --  D4714: the low part of the operand's register,
                        --  which D2369's narrowing moves nothing into.
                        Place.Kind := GP;
                        Place.Register := Result.Value
                          (Positive (Landin.IR.Nth_Operand
                             (Of_Unit, Item, Value, 1))).Register;
                        Busy_Until (Place.Register) := Natural'Max
                          (Busy_Until (Place.Register), Lasts (Index));
                     elsif Overwrites (Index) /= 0
                       and then Result.Slot (Overwrites (Index)).Kind = GP
                       and then not Named
                         (Result.Slot (Overwrites (Index)).Register)
                       --  No other value still holds the register: one
                       --  stored into the slot earlier may be read after
                       --  this one begins, not through the slot.
                       and then Value_Until
                         (Result.Slot (Overwrites (Index)).Register)
                         <= Position
                     then
                        --  The slot's register, whose interval holds on
                        --  through the store, so the store moves nothing:
                        --  ahead of the left operand's, which it would.
                        Place.Kind := GP;
                        Place.Register :=
                          Result.Slot (Overwrites (Index)).Register;
                     elsif Opens_At_Store (Index, Position) /= 0
                       and then Result.Slot
                         (Opens_At_Store (Index, Position)).Kind = GP
                     then
                        Place.Kind := GP;
                        Place.Register :=
                          Result.Slot (Opens_At_Store (Index, Position))
                            .Register;
                        Busy_Until (Place.Register) := Natural'Max
                          (Busy_Until (Place.Register), Lasts (Index));
                     elsif Left /= 0 and then Result.Value (Left).Kind = GP
                       and then (not Holds_Variable (Left)
                                 or else Landin.IR.Op_Of (Of_Unit, Item, Value)
                                   = Landin.IR.Pointer_Address
                                 or else Widens (Index))
                       and then Clear (Result.Value (Left).Register,
                                       Position, Lasts (Index))
                     then
                        Place.Kind := GP;
                        Place.Register := Result.Value (Left).Register;
                        Busy_Until (Place.Register) := Lasts (Index);
                     elsif Into /= 0 and then Result.Slot (Into).Kind = GP
                       and then Clear (Result.Slot (Into).Register,
                                       Position, Lasts (Index))
                     then
                        Place.Kind := GP;
                        Place.Register := Result.Slot (Into).Register;
                        Busy_Until (Place.Register) := Lasts (Index);
                     elsif Released_By (Index) /= 0
                       and then Result.Slot (Released_By (Index)).Kind = GP
                       and then Clear (Result.Slot (Released_By (Index))
                                         .Register, Position, Lasts (Index))
                     then
                        --  The slot's register, which this load frees.
                        Place.Kind := GP;
                        Place.Register :=
                          Result.Slot (Released_By (Index)).Register;
                        Busy_Until (Place.Register) := Lasts (Index);
                     end if;
                     --  A caller-saved register first, which costs no
                     --  save, and one still holding a variable last.
                     for Pass in 1 .. 2 loop
                        for Register of Value_Order loop
                           exit when Place.Kind = GP;
                           if (Pass = 2 or else not Variable_Held (Register))
                             and then Clear (Register, Position, Lasts (Index))
                           then
                              Place.Kind := GP;
                              Place.Register := Register;
                              Busy_Until (Register) := Lasts (Index);
                              if Register in Saved_Register then
                                 Result.Used (Register) := True;
                              end if;
                           end if;
                        end loop;
                     end loop;
                     if Place.Kind = GP and then not Read_In_Place (Index)
                       and then Chained (Index) = 0
                     then
                        Variable_Held (Place.Register) := False;
                     end if;
                  end if;
                  if Place.Kind = Stack and then Allocate_SSE
                    and then Float_Forwardable (Index)
                  then
                     Place.Kind := Absent;
                     Place.Forwarded := True;
                  end if;
                  if Place.Kind = Stack
                    and then Allocate_SSE and then Float_Eligible (Index)
                    and then not Place.Address_Required
                    and then not Crosses_Call (Position, Lasts (Index))
                  then
                     if Overwrites (Index) /= 0
                       and then Result.Slot (Overwrites (Index)).Kind = SSE
                       and then SSE_Value_Until
                         (Result.Slot (Overwrites (Index)).Float_Register)
                         <= Position
                     then
                        --  D2157: the slot's register, as for an integer.
                        Place.Kind := SSE;
                        Place.Float_Register :=
                          Result.Slot (Overwrites (Index)).Float_Register;
                     elsif Opens_At_Store (Index, Position) /= 0
                       and then Result.Slot
                         (Opens_At_Store (Index, Position)).Kind = SSE
                     then
                        --  D4712: the register of the slot its store
                        --  opens, as D2654 gives an integer.
                        Place.Kind := SSE;
                        Place.Float_Register := Result.Slot
                          (Opens_At_Store (Index, Position)).Float_Register;
                        SSE_Busy_Until (Place.Float_Register) := Natural'Max
                          (SSE_Busy_Until (Place.Float_Register),
                           Lasts (Index));
                     elsif Released_By (Index) /= 0
                       and then Result.Slot (Released_By (Index)).Kind = SSE
                       and then Clear (Result.Slot (Released_By (Index))
                                         .Float_Register,
                                       Position, Lasts (Index))
                     then
                        --  D4712: the register of the slot this load
                        --  reads for the last time, as for an integer.
                        Place.Kind := SSE;
                        Place.Float_Register := Result.Slot
                          (Released_By (Index)).Float_Register;
                        SSE_Busy_Until (Place.Float_Register) :=
                          Lasts (Index);
                     elsif Left /= 0 and then Result.Value (Left).Kind = SSE
                       and then Clear (Result.Value (Left).Float_Register,
                                       Position, Lasts (Index))
                       and then
                         (Result.Value (Left).Float_Register in High_SSE
                          or else Calls_Through (Lasts (Index))
                            = (if Position = 1 then 0
                               else Calls_Through (Position - 1)))
                     then
                        Place.Kind := SSE;
                        Place.Float_Register :=
                          Result.Value (Left).Float_Register;
                        SSE_Busy_Until (Place.Float_Register) :=
                          Lasts (Index);
                     elsif Into /= 0 and then Result.Slot (Into).Kind = SSE
                       and then Clear (Result.Slot (Into).Float_Register,
                                       Position, Lasts (Index))
                     then
                        Place.Kind := SSE;
                        Place.Float_Register :=
                          Result.Slot (Into).Float_Register;
                        SSE_Busy_Until (Place.Float_Register) :=
                          Lasts (Index);
                     end if;
                     for Register in High_SSE loop
                        exit when Place.Kind = SSE;
                        if Clear (Register, Position, Lasts (Index))
                          and then not Second_Operand_In (Index, Register)
                          and then not Holds_Right (Index, Register)
                        then
                           Place.Kind := SSE;
                           Place.Float_Register := Register;
                           SSE_Busy_Until (Register) := Lasts (Index);
                           Result.Used_SSE (Register) := True;
                           SSE_Holder (Register) := Index;
                           exit;
                        end if;
                     end loop;
                     --  D3737: then XMM1..XMM7, as D2159 offers them to a
                     --  slot, where no call lies from the value's
                     --  operation through its last use: only a C call's
                     --  setup writes those registers.
                     for Register in Low_SSE loop
                        exit when Place.Kind = SSE
                          or else Calls_Through (Lasts (Index))
                            /= (if Position = 1 then 0
                                else Calls_Through (Position - 1));
                        if Clear (Register, Position, Lasts (Index))
                          and then not Second_Operand_In (Index, Register)
                          and then not Holds_Right (Index, Register)
                        then
                           Place.Kind := SSE;
                           Place.Float_Register := Register;
                           SSE_Busy_Until (Register) := Lasts (Index);
                           Result.Used_SSE (Register) := True;
                           SSE_Holder (Register) := Index;
                        end if;
                     end loop;
                     if Place.Kind = SSE then
                        if SSE_Holder (Place.Float_Register) /= Index then
                           SSE_Holder (Place.Float_Register) := 0;
                        end if;
                     elsif Landin.IR.Result_Of (Of_Unit, Item, Value)
                         in Landin.Types.Float_Name
                       and then Lasts (Index) > Position
                     then
                        Take_Back_SSE (Index, Position);
                     end if;
                  end if;
                  if Place.Kind = GP then
                     Value_Until (Place.Register) := Natural'Max
                       (Value_Until (Place.Register), Lasts (Index));
                  elsif Place.Kind = SSE then
                     SSE_Value_Until (Place.Float_Register) := Natural'Max
                       (SSE_Value_Until (Place.Float_Register), Lasts (Index));
                  end if;
                  if Place.Kind = Stack and then Allocate_GP
                    and then Forwardable (Index)
                  then
                     Place.Kind := Absent;
                     Place.Forwarded := True;
                  end if;
                  if Place.Kind = Stack then
                     if Options.Optimize /= Landin.Optimization.None
                       and then Free_Homes (Place.Size) /= 0
                     then
                        Place.Home := Free_Homes (Place.Size);
                        Free_Homes (Place.Size) := Next_Free (Place.Home);
                     else
                        Result.Spill_Homes := Result.Spill_Homes + 1;
                        Place.Home := Result.Spill_Homes;
                     end if;
                     Next_Release (Index) := Releases (Lasts (Index) + 1);
                     Releases (Lasts (Index) + 1) := Index;
                  end if;
               end if;
            end;
         end loop;
         --  D2654: which byte and halfword slots hold only zero-extended
         --  values in their registers.
         for Slot in 1 .. Slot_Count loop
            Result.Slot (Slot).Zero_Extended :=
              Allocate_GP and then not Has_Assembly
              and then Result.Slot (Slot).Kind = GP
              and then
                ((Result.Slot (Slot).Size
                    in Landin.Targets.Byte_1 | Landin.Targets.Byte_2
                  and then not Parameter_Slot (Slot))
                 or else Parameter_Extended (Slot));
         end loop;
         for Index in 1 .. Value_Count loop
            declare
               Id : constant Landin.IR.Value_Id := Landin.IR.Value_Id (Index);
            begin
               if Landin.IR.Op_Of (Of_Unit, Item, Id) = Landin.IR.Store then
                  declare
                     Slot : constant Positive :=
                       Positive (Landin.IR.Slot_Of (Of_Unit, Item, Id));
                     Stored : constant Landin.IR.Value_Id :=
                       Landin.IR.Nth_Operand (Of_Unit, Item, Id, 1);
                     At_Place : Location renames
                       Result.Value (Positive (Stored));
                  begin
                     if Result.Slot (Slot).Zero_Extended
                       and then not
                         ((Landin.IR.Op_Of (Of_Unit, Item, Stored)
                             in Landin.IR.Load_Indirect
                              | Landin.IR.Load_Element | Landin.IR.Number
                           and then not Packed_Part (Of_Unit, Item, Stored))
                          or else (At_Place.Kind = GP
                                   and then At_Place.Register
                                     /= Result.Slot (Slot).Register))
                     then
                        Result.Slot (Slot).Zero_Extended := False;
                     end if;
                  end;
               end if;
            end;
         end loop;
      end;
      return Result;
   end Make;

   function Frame_For
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Facts : Landin.Targets.Target_Facts;
      Of_Plan : Plan;
      Options : Landin.Optimization.Options;
      Maximum : Landin.Targets.Byte_Count :=
        Landin.Targets.Byte_Count'Last) return Frame
   is
   begin
      if Options.Optimize = Landin.Optimization.None
        and then Save_Count (Of_Plan) = 0
      then
         return Laid_Out (Of_Unit, Item, Facts, Maximum);
      end if;
      declare
         Slot_Data : Mask_Buffers.Buffer (Of_Plan.Slots);
         Value_Data : Value_Buffers.Buffer (Of_Plan.Values);
         Spill_Data : Extent_Buffers.Buffer (Of_Plan.Spill_Homes);
         Slots : Home_Mask renames Slot_Data.Data.all;
         Values : Spill_Assignments renames Value_Data.Data.all;
         Spills : Landin.Targets.Layouts.Field_Extent_Array renames
           Spill_Data.Data.all;
         Saves : constant Landin.Targets.Layouts.Field_Extent_Array
           (1 .. Save_Count (Of_Plan)) :=
             [others => (Size => 8, Alignment => 8)];
      begin
         for Index in Slots'Range loop
            Slots (Index) := Of_Plan.Slot (Index).Kind = Stack;
         end loop;
         for Index in Values'Range loop
            declare
               Place : Location renames Of_Plan.Value (Index);
            begin
               Values (Index) := Place.Home;
               if Place.Kind = Stack then
                  Spills (Place.Home) :=
                    (Size => Landin.Targets.Byte_Count
                       (Landin.Targets.Bytes (Place.Size)),
                     Alignment =>
                       Landin.Targets.Alignment_Of (Facts, Place.Size));
               end if;
            end;
         end loop;
         return Laid_Out
           (Of_Unit, Item, Facts, Slots, Values, Spills, Saves, Maximum);
      end;
   end Frame_For;

end Landin.Backend.X86_64.Allocation;
