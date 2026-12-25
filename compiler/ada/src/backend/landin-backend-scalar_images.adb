with Landin.Backend.Work_Arrays;

package body Landin.Backend.Scalar_Images is
   use type Landin.Targets.Bit_Width;
   use type Landin.IR.Opcode;
   use type Landin.Types.Folded;
   use type Landin.Types.Type_Kind;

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


   --  The value a datum's block describes.  [1460] says nothing runs
   --  before the entry point, so this walk is a fold and not an
   --  interpreter: it reaches the block's own Leave and answers with
   --  what that carries.

   --  Only a cache miss needs the value and slot scratch buffers.
   function Evaluate (Of_Unit : IR.Unit; Item : IR.Item_Id)
     return Landin.Types.Folded;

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
     (Count);
   Fold_State_Data : Fold_State_Buffers.Buffer
     (Count);
   Fold_Of : Item_Folds renames Fold_Data.Data.all;
   Fold_At : Fold_States renames Fold_State_Data.Data.all;

   function Evaluate (Of_Unit : IR.Unit; Item : IR.Item_Id)
     return Landin.Types.Folded
   is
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
                         (Of_Unit, Landin.IR.Datum_Of (Of_Unit, Item, Value));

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
   end Evaluate;

   function Folded
     (Of_Unit : IR.Unit; Item : IR.Item_Id) return Landin.Types.Folded is
   begin
      --  D177 resolves every module bool through the shared static-image
      --  folder.  In particular, a short-circuit Branch is routine CFG
      --  and never reaches the datum-emission walk or its scratch arrays.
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

      return Evaluate (Of_Unit, Item);
   end Folded;

end Landin.Backend.Scalar_Images;
