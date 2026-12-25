with Ada.Containers.Generic_Array_Sort;
with Ada.Containers.Vectors;
with Interfaces;
with Landin.IR.Bit_Casts;
with Landin.IR.Control_Flow;
with Landin.IR.Dominance;
with Landin.IR.Effects;
with Landin.IR.Identities;
with Landin.IR.Rewriting;
with Landin.IR.Scalar_Replacement;
with Landin.IR.Scratch_Arrays;
with Landin.IR.Shape_Measurement;
with Landin.IR.Vector_Slots;
with Landin.IR.Verifier;
with Landin.Source.Names;
with Landin.Targets.Layouts;

package body Landin.IR.Simplification is
   use type Interfaces.Unsigned_64;
   use type Landin.Optimization.Objective;
   subtype Bits is Interfaces.Unsigned_64;
   subtype Integer_Value is Landin.Types.Folded;
   subtype Code_Ref is Code_Vectors.Constant_Reference_Type;

   package Flags is new Scratch_Arrays (Boolean, False);

   --  D5920: a field read stored in an eligible slot, which a later block
   --  on one way on from it may read from the slot instead.
   type Carried_Read is record
      Read : Value_Id := No_Value;
      Slot : Slot_Id := No_Slot;
   end record;
   Carried_Limit : constant := 8;
   type Carried_Array is array (1 .. Carried_Limit) of Carried_Read;
   type Carried_State is record
      Count : Natural := 0;
      Reads : Carried_Array;
   end record;
   package Carried_States is new Scratch_Arrays
     (Carried_State, (others => <>));
   package Values is new Scratch_Arrays (Value_Id, No_Value);
   package Indices is new Scratch_Arrays (Positive, 1);
   package Numbers is new Scratch_Arrays (Integer_Value, 0);

   --  A module datum's static value, worked out once on demand.
   type Datum_State is (Unseen, Running, Static, Dynamic);
   package Datum_States is new Scratch_Arrays (Datum_State, Unseen);
   package Counts is new Scratch_Arrays (Natural, 0);

   --  What the proof of a check knows a value to equal besides itself: a
   --  constant, one part of a slot nothing in the routine writes, or the
   --  content an eligible slot had when the current block was entered.
   type Term_Kind is (No_Term, Constant_Term, Fixed_Term, Entry_Term);

   type Term is record
      Kind : Term_Kind := No_Term;
      Number : Integer_Value := 0;
      Slot : Slot_Id := No_Slot;
      Part : Natural := 0;
   end record;

   --  A slot's content is below, or above, Limit; strictly or not.  The
   --  limit may be a value no term names, which still bounds the content
   --  by its type.
   type Bound is record
      Present : Boolean := False;
      Limit : Term;
      Strict : Boolean := False;
   end record;

   --  Left < Right, or Left <= Right, on the edge into a block.
   type Relation is record
      Present : Boolean := False;
      Left, Right : Term;
      Strict : Boolean := False;
   end record;

   type Edge_Relations is record
      First, Second : Relation;
   end record;

   package Terms is new Scratch_Arrays (Term, (others => <>));
   package Bounds is new Scratch_Arrays (Bound, (others => <>));
   package Edges is new Scratch_Arrays (Edge_Relations, (others => <>));

   type Relation_Array is array (Positive range <>) of Relation;
   type Storage_Array is array (Positive range <>) of Storage;
   package Highs is new Scratch_Arrays
     (Integer_Value, Integer_Value'Last);
   package Lows is new Scratch_Arrays
     (Integer_Value, Integer_Value'First);
   package Slot_Lists is new Scratch_Arrays (Slot_Id, No_Slot);
   procedure Sort is new Ada.Containers.Generic_Array_Sort
     (Positive, Natural, Counts.Elements);

   function Same_Term (Left, Right : Term) return Boolean
     is (Left.Kind /= No_Term and then Left = Right);

   --  The slot a term says a value holds, whose bounds a fact can carry.
   function Subject (Of_Term : Term) return Slot_Id
     is (if Of_Term.Kind = Entry_Term
           or else (Of_Term.Kind = Fixed_Term and then Of_Term.Part = 0)
         then Of_Term.Slot else No_Slot);

   function Lowest
     (Kind : Landin.Types.Integer_Name; Facts : Landin.Targets.Target_Facts)
      return Integer_Value;
   function Highest
     (Kind : Landin.Types.Integer_Name; Facts : Landin.Targets.Target_Facts)
      return Integer_Value;

   function Pattern (Value : Integer_Value) return Bits
     is (if Value < 0 then 0 - Bits (-Value) else Bits (Value));

   function Mask (Width : Positive) return Bits
     is (if Width = 64 then Bits'Last else 2 ** Width - 1);

   function Signed_Value
     (Value : Bits; Width : Positive; Signed : Boolean) return Integer_Value;

   function Signed_Value
     (Value : Bits; Width : Positive; Signed : Boolean) return Integer_Value
   is
      Kept : constant Bits := Value and Mask (Width);
   begin
      if Signed and then (Kept and 2 ** (Width - 1)) /= 0 then
         return -Integer_Value (((not Kept) and Mask (Width)) + 1);
      else
         return Integer_Value (Kept);
      end if;
   end Signed_Value;

   --  D4740: the least and greatest of Left Op Right, Op an addition, a
   --  subtraction or a multiplication, over operands within Left_Low ..
   --  Left_High and Right_Low .. Right_High.  Exact is False when a corner
   --  lies beyond what the host's Integer_Value holds; nothing is known
   --  then.
   procedure Span
     (Op : Opcode;
      Left_Low, Left_High, Right_Low, Right_High : Integer_Value;
      Low, High : out Integer_Value;
      Exact : out Boolean);

   procedure Span
     (Op : Opcode;
      Left_Low, Left_High, Right_Low, Right_High : Integer_Value;
      Low, High : out Integer_Value;
      Exact : out Boolean)
   is
      Most : constant Integer_Value := Integer_Value'Last;

      --  A + B, or False when it lies beyond the host's range.
      function Sum (A, B : Integer_Value; Result : out Integer_Value)
        return Boolean;
      function Sum (A, B : Integer_Value; Result : out Integer_Value)
        return Boolean is
      begin
         if (B > 0 and then A > Most - B)
           or else (B < 0 and then A < -Most - B)
         then
            Result := 0;
            return False;
         end if;
         Result := A + B;
         return True;
      end Sum;

      function Product (A, B : Integer_Value; Result : out Integer_Value)
        return Boolean;
      function Product (A, B : Integer_Value; Result : out Integer_Value)
        return Boolean is
      begin
         if A /= 0 and then B /= 0 and then abs A > Most / abs B then
            Result := 0;
            return False;
         end if;
         Result := A * B;
         return True;
      end Product;

      Corners : array (1 .. 4) of Integer_Value := [others => 0];
   begin
      Low := 0;
      High := 0;
      Exact := False;
      if Left_Low > Left_High or else Right_Low > Right_High then
         return;
      end if;
      case Op is
         when Add =>
            Exact := Sum (Left_Low, Right_Low, Low)
              and then Sum (Left_High, Right_High, High);
         when Subtract =>
            Exact := Sum (Left_Low, -Right_High, Low)
              and then Sum (Left_High, -Right_Low, High);
         when Multiply =>
            Exact := Product (Left_Low, Right_Low, Corners (1))
              and then Product (Left_Low, Right_High, Corners (2))
              and then Product (Left_High, Right_Low, Corners (3))
              and then Product (Left_High, Right_High, Corners (4));
            if Exact then
               Low := Corners (1);
               High := Corners (1);
               for Corner of Corners (2 .. 4) loop
                  Low := Integer_Value'Min (Low, Corner);
                  High := Integer_Value'Max (High, Corner);
               end loop;
            end if;
         when others =>
            null;
      end case;
      if not Exact then
         Low := 0;
         High := 0;
      end if;
   end Span;

   --  The value numbering table of a routine: a power of two at least
   --  twice its values, so that probing always finds a free entry.
   function Table_Size (Count : Natural) return Positive;

   function Table_Size (Count : Natural) return Positive is
      Size : Positive := 2;
   begin
      while Size < 2 * Count loop
         Size := 2 * Size;
      end loop;
      return Size;
   end Table_Size;

   --  [1890]'s answer for one integer operation, or one comparison, over
   --  operands already known; Kind is the operands' type.  A checked
   --  operation whose answer its result type cannot hold is not known: it
   --  traps at runtime, and that trap stays.
   procedure Compute
     (Code : Instruction; Kind : Landin.Types.Integer_Name;
      A, B : Integer_Value; Facts : Landin.Targets.Target_Facts;
      Known, Is_Boolean, Truth_Result : out Boolean;
      Result : out Integer_Value);

   procedure Compute
     (Code : Instruction; Kind : Landin.Types.Integer_Name;
      A, B : Integer_Value; Facts : Landin.Targets.Target_Facts;
      Known, Is_Boolean, Truth_Result : out Boolean;
      Result : out Integer_Value)
   is
      Into_Kind : Landin.Types.Integer_Name := Kind;
      Width : Positive;
      Right : Integer_Value := B;
   begin
      Known := False;
      Is_Boolean := False;
      Truth_Result := False;
      Result := 0;
      if Code.Op in Comparison_Kind then
         Is_Boolean := True;
         Known := True;
         Truth_Result :=
           (case Code.Op is
               when Equal_To => A = B,
               when Not_Equal_To => A /= B,
               when Less_Than => A < B,
               when Less_Or_Equal => A <= B,
               when Greater_Than => A > B,
               when Greater_Or_Equal => A >= B,
               when others => False);
         return;
      elsif Code.Result not in Landin.Types.Integer_Name then
         return;
      end if;
      Into_Kind := Landin.Types.Integer_Name (Code.Result);
      Width := Positive (Landin.Types.Width (Into_Kind, Facts));
      case Code.Op is
         when Add | Subtract =>
            if Code.Op = Subtract then
               Right := -Right;
            end if;
            if Code.Unchecked then
               Result := Signed_Value
                 (Pattern (A) + Pattern (Right), Width,
                  Landin.Types.Is_Signed (Into_Kind));
               Known := True;
            elsif (Right >= 0 and then A <= Integer_Value'Last - Right)
              or else (Right < 0
                and then A >= Integer_Value'First - Right)
            then
               Result := A + Right;
               Known := True;
            end if;
         when Multiply =>
            if Code.Unchecked then
               Result := Signed_Value
                 (Pattern (A) * Pattern (B), Width,
                  Landin.Types.Is_Signed (Into_Kind));
               Known := True;
            elsif B = 0 or else
              abs A <= Integer_Value'Last / abs B
            then
               Result := A * B;
               Known := True;
            end if;
         when Negation =>
            Result := -A;
            if Code.Unchecked then
               Result := Signed_Value
                 (Pattern (Result), Width,
                  Landin.Types.Is_Signed (Into_Kind));
            end if;
            Known := True;
         when Divide | Remainder =>
            if B /= 0 then
               Result := (if Code.Op = Divide then A / B
                          else A rem B);
               Known := True;
            end if;
         when Wrapping_Add | Wrapping_Subtract
            | Wrapping_Multiply | Bitwise_And | Bitwise_Xor
            | Bitwise_Or | Complement =>
            declare
               X : constant Bits := Pattern (A);
               Y : constant Bits := Pattern (B);
               Z : constant Bits :=
                 (case Code.Op is
                     when Wrapping_Add => X + Y,
                     when Wrapping_Subtract => X - Y,
                     when Wrapping_Multiply => X * Y,
                     when Bitwise_And => X and Y,
                     when Bitwise_Xor => X xor Y,
                     when Bitwise_Or => X or Y,
                     when Complement => not X,
                     when others => 0);
            begin
               Result := Signed_Value
                 (Z, Width, Landin.Types.Is_Signed (Into_Kind));
               Known := True;
            end;
         when Shift_Left | Shift_Right =>
            if B >= 0 then
               if B >= Integer_Value (Width) then
                  Result := 0;
               elsif Code.Op = Shift_Left then
                  Result := Signed_Value
                    (Interfaces.Shift_Left
                       (Pattern (A), Natural (B)), Width,
                     Landin.Types.Is_Signed (Into_Kind));
               else
                  declare
                     X : Bits := Interfaces.Shift_Right
                       (Pattern (A), Natural (B));
                  begin
                     if A < 0 and then B > 0 then
                        X := X or not Interfaces.Shift_Right
                          (Bits'Last, Natural (B));
                     end if;
                     Result := Signed_Value
                       (X, Width, Landin.Types.Is_Signed (Into_Kind));
                  end;
               end if;
               Known := True;
            end if;
         when Rotate_Left =>
            if B in 1 .. Integer_Value (Width) - 1 then
               declare
                  X : constant Bits := Pattern (A) and Mask (Width);
               begin
                  Result := Signed_Value
                    (Interfaces.Shift_Left (X, Natural (B))
                       or Interfaces.Shift_Right (X, Width - Natural (B)),
                     Width, Landin.Types.Is_Signed (Into_Kind));
                  Known := True;
               end;
            end if;
         when Multiply_High =>
            --  D4820: the 128-bit product's high word, from 32-bit halves;
            --  D7941: a u32 pair's, the 64-bit product's, whole.
            if Width = 32 then
               Result := Signed_Value
                 (Interfaces.Shift_Right
                    ((Pattern (A) and Mask (32)) * (Pattern (B) and Mask (32)),
                     32),
                  Width, Landin.Types.Is_Signed (Into_Kind));
               Known := True;
            end if;
            declare
               X : constant Bits := Pattern (A) and Mask (Width);
               Y : constant Bits := Pattern (B) and Mask (Width);
               Low_Half : constant Bits := 16#FFFF_FFFF#;
               X0 : constant Bits := X and Low_Half;
               X1 : constant Bits := Interfaces.Shift_Right (X, 32);
               Y0 : constant Bits := Y and Low_Half;
               Y1 : constant Bits := Interfaces.Shift_Right (Y, 32);
               T : constant Bits :=
                 X1 * Y0 + Interfaces.Shift_Right (X0 * Y0, 32);
               W : constant Bits := (T and Low_Half) + X0 * Y1;
            begin
               if Width = 64 then
                  Result := Signed_Value
                    (X1 * Y1 + Interfaces.Shift_Right (T, 32)
                       + Interfaces.Shift_Right (W, 32),
                     Width, Landin.Types.Is_Signed (Into_Kind));
                  Known := True;
               end if;
            end;
         when Conversion =>
            Result := A;
            if Code.Unchecked then
               Result := Signed_Value
                 (Pattern (A), Width,
                  Landin.Types.Is_Signed (Into_Kind));
            end if;
            Known := True;
         when Range_Check =>
            Result := A;
            Known := A >= Code.Lower_Bound
              and then A <= Code.Upper_Bound;
         when others => null;
      end case;
      Known := Known and then Landin.Types.Holds (Result, Into_Kind, Facts);
   end Compute;

   function Lowest
     (Kind : Landin.Types.Integer_Name; Facts : Landin.Targets.Target_Facts)
      return Integer_Value
   is
      Width : constant Positive :=
        Positive (Landin.Types.Width (Kind, Facts));
   begin
      return (if Landin.Types.Is_Signed (Kind)
              then -Integer_Value (Mask (Width - 1)) - 1 else 0);
   end Lowest;

   function Highest
     (Kind : Landin.Types.Integer_Name; Facts : Landin.Targets.Target_Facts)
      return Integer_Value
   is
      Width : constant Positive :=
        Positive (Landin.Types.Width (Kind, Facts));
   begin
      return Integer_Value
        (Mask (if Landin.Types.Is_Signed (Kind) then Width - 1 else Width));
   end Highest;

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
      Objective : Landin.Optimization.Objective;
      Keep_Locals : Boolean := False) is
   begin
      Run_On_Verified
        (Into, Facts, Landin.Targets.Levels.Default_Level (Facts),
         Objective, Keep_Locals);
   end Run_On_Verified;

   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Level : Landin.Targets.Levels.Feature_Level;
      Objective : Landin.Optimization.Objective;
      Keep_Locals : Boolean := False)
   is
      use type Landin.Source.Names.Name_Id;
      package Levels renames Landin.Targets.Levels;
      Arch : constant Landin.Targets.Architecture :=
        Landin.Targets.Architecture_Of (Facts);
      Selects_Rotate : constant Boolean :=
        (case Arch is
           when Landin.Targets.X86_64 | Landin.Targets.Arm64
              | Landin.Targets.Cortex_M0 => True,
           when Landin.Targets.RV32 | Landin.Targets.RV64 =>
              Levels.Has (Level, Levels.Zbb)
              or else Levels.Has (Level, Levels.Zbkb)
              or else Levels.Has (Level, Levels.Zkn),
           when others => False);

      --  [0370]'s answer from the target facts a backend measures with,
      --  through the same neutral layout.
      function Measured
        (Code : Instruction; Result : out Integer_Value) return Boolean;

      function Measured
        (Code : Instruction; Result : out Integer_Value) return Boolean is
      begin
         if Code.Aggregate_Measurement then
            declare
               Fields : Field_Shape_Array (1 .. Code.Measurement_Field_Total);
            begin
               for Index in Fields'Range loop
                  Fields (Index) := Into.Measurement_Fields.Element
                    (Code.First_Measurement_Field + Index);
               end loop;
               declare
                  Placed : constant Landin.Targets.Layouts.Plan :=
                    Shape_Measurement.Fields_Layout
                      (Into, Fields, Code.Measurement_Layout, Facts,
                       Landin.Targets.Maximum_Object_Size (Facts));
               begin
                  if Code.Op = Measure_Offset then
                     --  D411: the path's first field in the run, then the
                     --  offsets of the fields below it.
                     declare
                        First : constant Positive := Positive
                          (Into.Paths.Element (Code.Nested.First + 1).Field);
                        Reached : Field_Shape := Fields (First);
                        Total : Landin.Targets.Byte_Count :=
                          Placed.Offsets (First);
                        Cache : Shape_Measurement.Layout_Cache;
                     begin
                        for Step in 2 .. Code.Nested.Count loop
                           declare
                              Field : constant Positive := Positive
                                (Into.Paths.Element
                                   (Code.Nested.First + Step).Field);
                           begin
                              Total := Landin.Targets."+"
                                (Total,
                                 Shape_Measurement
                                   .Cached_Aggregate_Field_Offset
                                     (Cache, Into, Reached, Field, Facts,
                                      Landin.Targets.Maximum_Object_Size
                                        (Facts)));
                              Reached := Nth_Aggregate_Field
                                (Into, Reached, Field);
                           end;
                        end loop;
                        Result := Integer_Value (Total);
                     end;
                  else
                     Result := (if Code.Op = Measure_Size
                                then Integer_Value (Placed.Size)
                                else Integer_Value (Placed.Alignment));
                  end if;
               end;
            end;
         else
            declare
               Held : constant Landin.Targets.Scalar_Size :=
                 Landin.Types.Storage_Size (Code.Measured, Facts);
            begin
               Result := (if Code.Op = Measure_Size
                          then Integer_Value (Landin.Targets.Bytes (Held))
                          else Integer_Value
                            (Landin.Targets.Alignment_Of (Facts, Held)));
            end;
         end if;
         return True;
      end Measured;

      Datum_At_Owner : constant Datum_States.Owner :=
        Datum_States.Create (Item_Count (Into));
      Datum_At : Datum_States.Elements renames Datum_At_Owner.Data.all;
      Datum_Value_Owner : constant Numbers.Owner :=
        Numbers.Create (Item_Count (Into));
      Datum_Value : Numbers.Elements renames Datum_Value_Owner.Data.all;

      procedure Settle (Datum : Item_Id);
      procedure Evaluate (Datum : Item_Id);

      --  A datum's static image as every backend emits it: one block of
      --  constants, measurements, other data's images, its own temporary
      --  slots and integer arithmetic, left by its Leave.  Anything else,
      --  and any cycle, leaves the datum unknown.  Every datum it reads
      --  has already settled, or is in a cycle and still running.
      procedure Settle (Datum : Item_Id) is
         Held : constant Item_Record := Into.Items.Element (Positive (Datum));
         Value_Owner : constant Numbers.Owner :=
           Numbers.Create (Held.Values.Count);
         Known_Owner : constant Flags.Owner :=
           Flags.Create (Held.Values.Count);
         Slot_Owner : constant Numbers.Owner :=
           Numbers.Create (Held.Slots.Count);
         Slot_Known_Owner : constant Flags.Owner :=
           Flags.Create (Held.Slots.Count);
         Value : Numbers.Elements renames Value_Owner.Data.all;
         Known : Flags.Elements renames Known_Owner.Data.all;
         Slot : Numbers.Elements renames Slot_Owner.Data.all;
         Slot_Known : Flags.Elements renames Slot_Known_Owner.Data.all;
         Answer : Datum_State := Dynamic;
      begin
         if Held.Kind /= IR.Datum or else Held.External
           or else Held.Has_Image
         then
            null;
         elsif Held.Has_Bool_Image then
            Datum_Value (Positive (Datum)) := Held.Bool_Image;
            Answer := Static;
         elsif Held.Result in Landin.Types.Integer_Name
           and then Held.Blocks.Count = 1
         then
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Code_Ref :=
                    Into.Code.Constant_Reference (Held.Values.First + V);

                  function Argument (Position : Positive) return Positive
                    is (Positive (Into.Operands.Element
                          (Code.First_Arg + Position)));
               begin
                  case Code.Op is
                     when Number =>
                        Known (V) := Code.Result in Landin.Types.Integer_Name;
                        Value (V) := (if Code.Negated
                                      then -Integer_Value (Code.Number)
                                      else Integer_Value (Code.Number));
                     when Measurement_Kind =>
                        Known (V) := Measured (Code, Value (V));
                     when Load_Datum =>
                        Known (V) :=
                          Datum_At (Positive (Code.Named)) = Static
                          and then Code.Result in Landin.Types.Integer_Name;
                        Value (V) := Datum_Value (Positive (Code.Named));
                     when Load =>
                        Known (V) := Slot_Known (Positive (Code.Slot));
                        Value (V) := Slot (Positive (Code.Slot));
                     when Store =>
                        Slot_Known (Positive (Code.Slot)) :=
                          Known (Argument (1));
                        Slot (Positive (Code.Slot)) := Value (Argument (1));
                     when Unary_Kind | Binary_Kind | Conversion
                        | Range_Check =>
                        if Code.Args in 1 .. 2
                          and then Known (Argument (1))
                          and then (Code.Args = 1
                                    or else Known (Argument (Code.Args)))
                          and then Into.Code.Constant_Reference
                            (Held.Values.First + Argument (1)).Result
                            in Landin.Types.Integer_Name
                        then
                           declare
                              Is_Boolean, Truth : Boolean;
                           begin
                              Compute
                                (Code, Landin.Types.Integer_Name
                                   (Into.Code.Constant_Reference
                                      (Held.Values.First
                                       + Argument (1)).Result),
                                 Value (Argument (1)),
                                 Value (Argument (Code.Args)), Facts,
                                 Known (V), Is_Boolean, Truth, Value (V));
                              Known (V) := Known (V) and then not Is_Boolean;
                           end;
                        end if;
                     when Leave =>
                        if Code.Args = 1 and then Known (Argument (1))
                          and then Landin.Types.Holds
                            (Value (Argument (1)),
                             Landin.Types.Integer_Name (Held.Result), Facts)
                        then
                           Datum_Value (Positive (Datum)) :=
                             Value (Argument (1));
                           Answer := Static;
                        end if;
                        exit;
                     when others =>
                        exit;
                  end case;
               end;
            end loop;
         end if;
         Datum_At (Positive (Datum)) := Answer;
      end Settle;

      --  Settle a datum after every datum it reads, without recursion: a
      --  module may chain thousands of values.  A datum is running from
      --  when the data it reads are pushed above it until it settles.
      procedure Evaluate (Datum : Item_Id) is
         Pending : Item_Ref_Vectors.Vector;
      begin
         Pending.Append (Datum);
         while not Pending.Is_Empty loop
            declare
               Top : constant Item_Id := Pending.Last_Element;
               Held : constant Item_Record :=
                 Into.Items.Element (Positive (Top));
            begin
               case Datum_At (Positive (Top)) is
                  when Unseen =>
                     Datum_At (Positive (Top)) := Running;
                     if Held.Kind = IR.Datum then
                        for V in 1 .. Held.Values.Count loop
                           declare
                              Code : constant Code_Ref :=
                                Into.Code.Constant_Reference
                                  (Held.Values.First + V);
                           begin
                              if Code.Op = Load_Datum
                                and then Datum_At (Positive (Code.Named))
                                  = Unseen
                              then
                                 Pending.Append (Code.Named);
                              end if;
                           end;
                        end loop;
                     end if;
                  when Running =>
                     Pending.Delete_Last;
                     Settle (Top);
                  when Static | Dynamic =>
                     Pending.Delete_Last;
               end case;
            end;
         end loop;
      end Evaluate;

      --  A load of a module binding [1940] that is not `mut` reads the
      --  static image every backend writes for it, and nothing writes it
      --  afterwards: the checker admits no writable reference to it.  Not
      --  one that is defined outside the program, has its own link name
      --  or is placed where a linker or the hardware may say otherwise.
      function Folded_Datum
        (Datum : Item_Id; Result : out Integer_Value) return Boolean;

      function Folded_Datum
        (Datum : Item_Id; Result : out Integer_Value) return Boolean
      is
         Held : constant Item_Record := Into.Items.Element (Positive (Datum));
      begin
         Result := 0;
         if Held.Kind /= IR.Datum or else not Held.Immutable
           or else Held.External
           or else Held.Link_Name /= Landin.Source.Names.No_Name
           or else Held.Placement.Keep
           or else Held.Placement.Vector /= 0
           or else Held.Placement.Vector_Present
           or else Held.Placement.Section /= Landin.Source.Names.No_Name
           or else Held.Pointee /= No_Pointee
           or else Held.Signature /= No_Signature
           or else Held.Atom_Set /= No_Atom_Set
           or else Held.Result not in Landin.Types.Integer_Name
             | Landin.Types.Bool
         then
            return False;
         end if;
         if Datum_At (Positive (Datum)) = Unseen then
            Evaluate (Datum);
         end if;
         Result := Datum_Value (Positive (Datum));
         return Datum_At (Positive (Datum)) = Static;
      end Folded_Datum;

      --  D4745: for each routine, the parameter whose argument it returns
      --  only when true, or zero: its first block branches on that
      --  parameter, which nothing stores, or on its negation, and no way
      --  from the side that it is false reaches a Leave or a Fail.  That
      --  is `panic.require`, whose false side stops the program.  Worked
      --  out for every routine before any is simplified.
      Required_Owner : constant Counts.Owner :=
        Counts.Create (Item_Count (Into));
      Required : Counts.Elements renames Required_Owner.Data.all;

      procedure Find_Required (Item : Item_Id);
      procedure Find_Required (Item : Item_Id) is
         Held : constant Item_Record := Into.Items.Element (Positive (Item));

         function Code_At (Value : Value_Id) return Code_Ref
           is (Into.Code.Constant_Reference
                 (Held.Values.First + Positive (Value)));

         function Operand
           (Code : Instruction; Position : Positive) return Value_Id
           is (Into.Operands.Element (Code.First_Arg + Position));

         First : Block_Record;
         Last, Test : Instruction;
         Stopping : Block_Id;
         Parameter : Natural := 0;
      begin
         if Held.Blocks.Count = 0 then
            return;
         end if;
         First := Into.Blocks.Element (Held.Blocks.First + 1);
         if First.Values = 0 then
            return;
         end if;
         Last := Code_At (Value_Id (First.First_Value - Held.Values.First
                                    + First.Values));
         if Last.Op /= Branch or else Last.Args /= 1
           or else Last.Target = Last.Alternative
         then
            return;
         end if;
         Test := Code_At (Operand (Last, 1));
         Stopping := Last.Alternative;
         if Test.Op = Logical_Not and then Test.Args = 1 then
            Test := Code_At (Operand (Test, 1));
            Stopping := Last.Target;
         end if;
         if Test.Op /= Load or else Test.Slot = No_Slot
           or else Test.In_Block /= First_Block
         then
            return;
         end if;
         for P in 1 .. Parameter_Count (Into, Item) loop
            if Nth_Parameter (Into, Item, P) = Test.Slot then
               Parameter := P;
            end if;
         end loop;
         if Parameter = 0 then
            return;
         end if;
         for V in 1 .. Held.Values.Count loop
            if Code_At (Value_Id (V)).Slot = Test.Slot
              and then Code_At (Value_Id (V)).Op /= Load
            then
               return;
            end if;
         end loop;
         declare
            Graph : constant Control_Flow.Graph :=
              Control_Flow.Make (Into, Item);
            Seen_Owner : constant Flags.Owner :=
              Flags.Create (Held.Blocks.Count);
            Seen : Flags.Elements renames Seen_Owner.Data.all;
            Work_Owner : constant Counts.Owner :=
              Counts.Create (Held.Blocks.Count);
            Work : Counts.Elements renames Work_Owner.Data.all;
            Top : Natural := 1;
         begin
            Work (1) := Positive (Stopping);
            Seen (Positive (Stopping)) := True;
            while Top > 0 loop
               declare
                  Block : constant Positive := Work (Top);
                  Shape : constant Block_Record :=
                    Into.Blocks.Element (Held.Blocks.First + Block);
                  Next : Block_Id;
               begin
                  Top := Top - 1;
                  if Block = Positive (First_Block) or else Shape.Values = 0
                    or else Code_At (Value_Id (Shape.First_Value
                                               - Held.Values.First
                                               + Shape.Values)).Op
                      in Leave | Fail
                  then
                     return;
                  end if;
                  for Index in 1 .. 2 loop
                     Next := Control_Flow.Successor
                       (Graph, Block_Id (Block), Index);
                     if Next /= No_Block and then not Seen (Positive (Next))
                     then
                        Seen (Positive (Next)) := True;
                        Top := Top + 1;
                        Work (Top) := Positive (Next);
                     end if;
                  end loop;
               end;
            end loop;
         end;
         Required (Positive (Item)) := Parameter;
      end Find_Required;

      --  Folding can make a run-time index a constant lane. Only
      --  routines with such a read need forwarding again after it
      --  becomes a whole load and an extraction.
      Revisit_Owner : constant Flags.Owner := Flags.Create (Item_Count (Into));
      Revisit : Flags.Elements renames Revisit_Owner.Data.all;

      procedure Simplify
        (Item : Item_Id; Keep : in out Rewriting.Keep_Vectors.Vector);

      procedure Simplify
        (Item : Item_Id; Keep : in out Rewriting.Keep_Vectors.Vector) is
         Held : constant Item_Record := Into.Items.Element (Positive (Item));
         Alias_Owner : constant Values.Owner :=
           Values.Create (Held.Values.Count);
         Alias : Values.Elements renames Alias_Owner.Data.all;
         Needed_Owner : constant Flags.Owner :=
           Flags.Create (Held.Values.Count);
         Needed : Flags.Elements renames Needed_Owner.Data.all;
         Required_Proof_Owner : constant Flags.Owner :=
           Flags.Create (Held.Values.Count);
         Required_Proof : Flags.Elements renames Required_Proof_Owner.Data.all;
         Eligible_Owner : constant Flags.Owner :=
           Flags.Create (Held.Slots.Count);
         Eligible : Flags.Elements renames Eligible_Owner.Data.all;
         Loaded_Owner : constant Flags.Owner :=
           Flags.Create (Held.Slots.Count);
         Loaded : Flags.Elements renames Loaded_Owner.Data.all;
         --  A slot a declaration names, or a piece scalar replacement split
         --  such a slot into: its stores are its variable's home for the
         --  debugger.
         Watched_Owner : constant Flags.Owner :=
           Flags.Create (Held.Slots.Count);
         Watched : Flags.Elements renames Watched_Owner.Data.all;
         Pending_Owner : constant Values.Owner :=
           Values.Create (Held.Slots.Count);
         Pending : Values.Elements renames Pending_Owner.Data.all;
         Pending_Tracked_Owner : constant Flags.Owner :=
           Flags.Create (Held.Slots.Count);
         Pending_Tracked : Flags.Elements renames
           Pending_Tracked_Owner.Data.all;
         Pending_Slots_Owner : constant Indices.Owner :=
           Indices.Create (Held.Slots.Count);
         Pending_Slots : Indices.Elements renames Pending_Slots_Owner.Data.all;
         Stored_Owner : constant Values.Owner :=
           Values.Create (Held.Slots.Count);
         Stored : Values.Elements renames Stored_Owner.Data.all;
         Remembered_Owner : constant Indices.Owner :=
           Indices.Create (Held.Slots.Count);
         Remembered : Indices.Elements renames Remembered_Owner.Data.all;
         First_Load_Owner : constant Values.Owner :=
           Values.Create (Held.Slots.Count);
         First_Load : Values.Elements renames First_Load_Owner.Data.all;
         Class_Owner : constant Values.Owner :=
           Values.Create (Held.Values.Count);
         Class : Values.Elements renames Class_Owner.Data.all;
         Last_Write_Owner : constant Values.Owner :=
           Values.Create (Held.Slots.Count);
         Last_Write : Values.Elements renames Last_Write_Owner.Data.all;
         Exposed_Owner : constant Flags.Owner :=
           Flags.Create (Held.Slots.Count);
         Exposed : Flags.Elements renames Exposed_Owner.Data.all;
         Table_Owner : constant Values.Owner :=
           Values.Create (Table_Size (Held.Values.Count));
         Table : Values.Elements renames Table_Owner.Data.all;
         Filled_Owner : constant Indices.Owner :=
           Indices.Create (Held.Values.Count);
         Filled : Indices.Elements renames Filled_Owner.Data.all;
         Filled_Count : Natural := 0;
         Pending_Count : Natural := 0;
         Remembered_Count : Natural := 0;
         Last_Block : Block_Id := No_Block;
         --  D4717: the last store through an address slot in this block
         --  that nothing has since written memory or called after.
         Indirect_Store : Value_Id := No_Value;

         procedure Forget_Pending;
         procedure Forget_Stores;
         procedure Remember
           (Slot : Slot_Id; Value : Value_Id; Is_Load : Boolean := False);

         procedure Forget_Pending is
         begin
            for Index in 1 .. Pending_Count loop
               Pending (Pending_Slots (Index)) := No_Value;
               Pending_Tracked (Pending_Slots (Index)) := False;
            end loop;
            Pending_Count := 0;
         end Forget_Pending;

         procedure Forget_Stores is
         begin
            for Index in 1 .. Remembered_Count loop
               Stored (Remembered (Index)) := No_Value;
               First_Load (Remembered (Index)) := No_Value;
            end loop;
            Remembered_Count := 0;
         end Forget_Stores;

         --  A store makes its operand the slot's value.  A load that had
         --  nothing to forward is only the first of its class: a later
         --  load of the slot is numbered the same, but keeps its own value
         --  so that no value lives longer than the code asked for.
         procedure Remember
           (Slot : Slot_Id; Value : Value_Id; Is_Load : Boolean := False) is
         begin
            if Stored (Positive (Slot)) = No_Value
              and then First_Load (Positive (Slot)) = No_Value
            then
               Remembered_Count := Remembered_Count + 1;
               Remembered (Remembered_Count) := Positive (Slot);
            end if;
            if Is_Load then
               First_Load (Positive (Slot)) := Value;
            else
               Stored (Positive (Slot)) := Value;
               First_Load (Positive (Slot)) := No_Value;
            end if;
         end Remember;

         function Code_At (Value : Value_Id) return Code_Ref
           is (Into.Code.Constant_Reference
                 (Held.Values.First + Positive (Value)));

         procedure Pin (Place : Storage);
         procedure Pin (Place : Storage) is
         begin
            case Place.Kind is
               when Frame_Slot =>
                  if Place.Slot /= No_Slot then
                     Eligible (Positive (Place.Slot)) := False;
                  end if;
               when Runtime_Address =>
                  if Place.Address /= No_Slot then
                     Eligible (Positive (Place.Address)) := False;
                  end if;
               when Module_Datum => null;
            end case;
         end Pin;

         function Plain (Code : Instruction) return Boolean
           is (Code.Pointee = No_Pointee
               and then Code.Signature = No_Signature
               and then Code.Atom_Set = No_Atom_Set);

         function Integer_Constant (Value : Value_Id) return Boolean
           is (Code_At (Value).Op = Number
               and then Code_At (Value).Result in Landin.Types.Integer_Name
               and then Plain (Code_At (Value)));

         function Numeric (Value : Value_Id) return Integer_Value
           is (if Code_At (Value).Negated
               then -Integer_Value (Code_At (Value).Number)
               else Integer_Value (Code_At (Value).Number));

         procedure Fold (Code : in out Instruction);
         procedure Fold (Code : in out Instruction) is
            Left, Right : Value_Id := No_Value;
            A, B, Result : Integer_Value := 0;
            Known : Boolean := False;
            Boolean_Result : Boolean := False;
            Is_Boolean : Boolean := False;
         begin
            if Code.Op in Measurement_Kind
              and then Plain (Code)
              and then Code.Result in Landin.Types.Integer_Name
            then
               Known := Measured (Code, Result)
                 and then Landin.Types.Holds
                   (Result, Landin.Types.Integer_Name (Code.Result), Facts);
            elsif Code.Op = Load_Datum and then Plain (Code) then
               Known := Folded_Datum (Code.Named, Result);
               Is_Boolean := Code.Result = Landin.Types.Bool;
               Boolean_Result := Result /= 0;
            end if;
            if not Plain (Code) or else Code.Args = 0 then
               null;
            else
               Left := Into.Operands.Element (Code.First_Arg + 1);
               if Code.Args = 2 then
                  Right := Into.Operands.Element (Code.First_Arg + 2);
               end if;
            end if;
            if Left = No_Value then
               null;
            elsif Code.Op = Logical_Not and then Code_At (Left).Op = Truth
            then
               Known := True;
               Is_Boolean := True;
               Boolean_Result := not Code_At (Left).Truth;
            elsif Code.Op in Equal_To | Not_Equal_To
              and then Right /= No_Value
              and then Code_At (Left).Op = Truth
              and then Code_At (Right).Op = Truth
            then
               A := Boolean'Pos (Code_At (Left).Truth);
               B := Boolean'Pos (Code_At (Right).Truth);
               Is_Boolean := True;
               Known := True;
               Boolean_Result := (A = B) = (Code.Op = Equal_To);
            elsif Code.Op = Conversion and then Code.Args = 1
              and then Code_At (Left).Op = Truth
              and then Code.Result in Landin.Types.Integer_Name
            then
               --  D7883, D7901: a known comparison as an integer, as the
               --  words of a wide operation take their carries and masks.
               Known := True;
               Result := Boolean'Pos (Code_At (Left).Truth);
            elsif Code.Op in Shift_Left | Shift_Right
              and then Right /= No_Value
              and then Integer_Constant (Right)
              and then Code.Result in Landin.Types.Integer_Name
              and then Numeric (Right) >= Integer_Value
                (Landin.Types.Width
                   (Landin.Types.Integer_Name (Code.Result), Facts))
            then
               --  [0320]: an amount at or beyond the width leaves zero,
               --  whatever is shifted (D7883).
               Known := True;
               Result := 0;
            elsif Integer_Constant (Left)
              and then (Code.Op in Unary_Kind | Binary_Kind
                        | Conversion | Range_Check)
              and then (Code.Args = 1 or else Integer_Constant (Right))
            then
               A := Numeric (Left);
               if Right /= No_Value then
                  B := Numeric (Right);
               end if;
               Compute
                 (Code, Landin.Types.Integer_Name (Code_At (Left).Result),
                  A, B, Facts, Known, Is_Boolean, Boolean_Result, Result);
            end if;
            if Known then
               --  Replacement keeps the operation's source site, not the
               --  literal's site. Removed checks were proved, never assumed.
               Code := (Op => (if Is_Boolean then Truth else Number),
                        Result => Code.Result, Site => Code.Site,
                        In_Block => Code.In_Block,
                        Number => Landin.Types.Magnitude (abs Result),
                        Negated => Result < 0, Truth => Boolean_Result,
                        others => <>);
            end if;
         end Fold;

         function Operand
           (Code : Instruction; Position : Positive) return Value_Id
           is (Into.Operands.Element (Code.First_Arg + Position));

         function Zero (Value : Value_Id) return Boolean
           is (Integer_Constant (Value) and then Numeric (Value) = 0);

         function One (Value : Value_Id) return Boolean
           is (Integer_Constant (Value) and then Numeric (Value) = 1);

         --  Every bit of its type set: `x & m` is x (D7883).
         function All_Ones (Value : Value_Id) return Boolean
           is (Integer_Constant (Value)
               and then (Pattern (Numeric (Value))
                         and Mask (Positive (Landin.Types.Width
                           (Landin.Types.Integer_Name (Code_At (Value).Result),
                            Facts))))
                 = Mask (Positive (Landin.Types.Width
                     (Landin.Types.Integer_Name (Code_At (Value).Result),
                      Facts))));

         --  Integer identities.  None holds for a float: x + 0.0 is not x
         --  when x is -0.0, and x == x is false for a NaN.  An identity
         --  that drops a checked operation drops a check that cannot fail.
         procedure Apply_Identity
           (Code : in out Instruction; Same_As : out Value_Id);

         procedure Apply_Identity
           (Code : in out Instruction; Same_As : out Value_Id)
         is
            Left, Right : Value_Id;
         begin
            Same_As := No_Value;
            if not Plain (Code) or else Code.Args /= 2 then
               return;
            end if;
            Left := Operand (Code, 1);
            Right := Operand (Code, 2);
            if Code.Op in Comparison_Kind then
               if Class (Positive (Left)) = Class (Positive (Right))
                 and then Code_At (Left).Result
                   not in Landin.Types.Float_Name
               then
                  Code := (Op => Truth, Result => Code.Result,
                           Site => Code.Site, In_Block => Code.In_Block,
                           Truth => Code.Op in Equal_To | Less_Or_Equal
                             | Greater_Or_Equal,
                           others => <>);
               end if;
               return;
            elsif Code.Result not in Landin.Types.Integer_Name then
               return;
            end if;
            case Code.Op is
               when Add | Wrapping_Add | Bitwise_Xor =>
                  Same_As := (if Zero (Right) then Left
                              elsif Zero (Left) then Right else No_Value);
               when Bitwise_Or =>
                  Same_As :=
                    (if Zero (Right)
                       or else Class (Positive (Left))
                         = Class (Positive (Right))
                     then Left elsif Zero (Left) then Right else No_Value);
               when Subtract | Wrapping_Subtract | Shift_Left | Shift_Right =>
                  Same_As := (if Zero (Right) then Left else No_Value);
               --  D7901: a zero operand is the answer of a product, a high
               --  product or a conjunction, as a widened word's zero high
               --  half is of the cross products made from it.
               when Multiply | Wrapping_Multiply =>
                  --  A zero factor is the product, and a checked product
                  --  by zero cannot overflow (D7882).
                  Same_As := (if One (Right) then Left
                              elsif One (Left) then Right
                              elsif Zero (Right) then Right
                              elsif Zero (Left) then Left else No_Value);
               when Multiply_High =>
                  Same_As := (if Zero (Left) then Left
                              elsif Zero (Right) then Right else No_Value);
               when Divide =>
                  Same_As := (if One (Right) then Left else No_Value);
               when Bitwise_And =>
                  Same_As :=
                    (if Class (Positive (Left)) = Class (Positive (Right))
                     then Left
                     elsif Zero (Right) or else All_Ones (Left) then Right
                     elsif Zero (Left) or else All_Ones (Right) then Left
                     else No_Value);
               when others => null;
            end case;
            if Same_As /= No_Value
              and then (Code_At (Same_As).Result /= Code.Result
                        or else not Plain (Code_At (Same_As)))
            then
               Same_As := No_Value;
            end if;
         end Apply_Identity;

         --  D2247: a commutative integer operation with a constant left
         --  operand and a varying right one takes them the other way
         --  round, so that the constant is where selection writes an
         --  immediate and two products of one value by one constant are
         --  numbered as one whichever way the source wrote them.  A float
         --  keeps its order: which NaN an operation returns can depend on
         --  it.  Overflow is the same either way round, and so is its trap.
         procedure Commute (Code : Instruction);
         procedure Commute (Code : Instruction) is
         begin
            if Plain (Code) and then Code.Args = 2
              and then Code.Op in Add | Wrapping_Add | Multiply
                | Wrapping_Multiply | Bitwise_And | Bitwise_Or | Bitwise_Xor
                | Equal_To | Not_Equal_To
              and then Integer_Constant (Operand (Code, 1))
              and then not Integer_Constant (Operand (Code, 2))
              and then Code_At (Operand (Code, 2)).Result
                in Landin.Types.Integer_Name
            then
               declare
                  Left : constant Value_Id := Operand (Code, 1);
               begin
                  Into.Operands.Replace_Element
                    (Code.First_Arg + 1, Operand (Code, 2));
                  Into.Operands.Replace_Element (Code.First_Arg + 2, Left);
               end;
            end if;
         end Commute;

         --  `(x << n) | (x >> (w - n))`, or the two shifts the other way
         --  round, or joined by `^` or `+%`, which agree with `|` on bits
         --  no two of them share: x rotated left by n, for an unsigned x
         --  of 32 or 64 bits and a constant n in 1 .. w - 1, on a target
         --  whose backend selects a rotate.  The shifts are left to
         --  removal when nothing else reads them.
         procedure Form_Rotate (Code : in out Instruction);
         procedure Form_Rotate (Code : in out Instruction) is
            Width : Natural;
            Left, Right, Turned : Value_Id;
         begin
            if not Selects_Rotate
              or else Code.Op not in Bitwise_Or | Bitwise_Xor | Wrapping_Add
              or else not Plain (Code) or else Code.Args /= 2
              or else Code.Result not in Landin.Types.Integer_Name
              or else Landin.Types.Is_Signed
                (Landin.Types.Integer_Name (Code.Result))
            then
               return;
            end if;
            Width := Natural (Landin.Types.Width
              (Landin.Types.Integer_Name (Code.Result), Facts));
            if Width not in 32 | 64
              or else (Arch in Landin.Targets.RV32 and then Width = 64)
            then
               return;
            end if;
            Left := Operand (Code, 1);
            Right := Operand (Code, 2);
            if Code_At (Left).Op = Shift_Right then
               Turned := Left;
               Left := Right;
               Right := Turned;
            end if;
            declare
               Up : constant Code_Ref := Code_At (Left);
               Down : constant Code_Ref := Code_At (Right);
            begin
               if Up.Op /= Shift_Left or else Down.Op /= Shift_Right
                 or else not Plain (Up) or else not Plain (Down)
                 or else Up.Args /= 2 or else Down.Args /= 2
                 or else Up.Result /= Code.Result
                 or else Down.Result /= Code.Result
                 or else Class (Positive (Operand (Up, 1)))
                   /= Class (Positive (Operand (Down, 1)))
                 or else not Integer_Constant (Operand (Up, 2))
                 or else not Integer_Constant (Operand (Down, 2))
                 or else Numeric (Operand (Up, 2)) not in
                   1 .. Integer_Value (Width) - 1
                 or else Numeric (Operand (Up, 2))
                   + Numeric (Operand (Down, 2)) /= Integer_Value (Width)
               then
                  return;
               end if;
               Into.Operands.Replace_Element
                 (Code.First_Arg + 1, Operand (Up, 1));
               Into.Operands.Replace_Element
                 (Code.First_Arg + 2, Operand (Up, 2));
               Code.Op := Rotate_Left;
            end;
         end Form_Rotate;

         --  D4820: the high word of a u64 product formed from the four
         --  products of 32-bit halves, `x1 * y1 + (t >> 32) + (w >> 32)`
         --  with `t = x1 * y0 + ((x0 * y0) >> 32)` and `w = (t & m) + x0
         --  * y1`, where `x0 = x & m`, `x1 = x >> 32` and m is 2**32 - 1,
         --  the sums and products in any order and checked or wrapping:
         --  no step of it can overflow, so the whole is exactly the 128-bit
         --  product's high word, one Multiply_High of x and y on a target
         --  whose backend selects one instruction for it.  The steps are
         --  left to removal when nothing else reads them.  D7941: the
         --  same expression one width down, u32 operands split at 16 bits,
         --  is the 64-bit product's high word, RV32's `mulhu`.
         procedure Form_High_Product (Code : in out Instruction);
         procedure Form_High_Product (Code : in out Instruction) is
            Narrow : constant Boolean :=
              Code.Result = Landin.Types.U32;
            Word : constant Landin.Types.Type_Kind :=
              (if Narrow then Landin.Types.U32 else Landin.Types.U64);
            Half_Bits : constant Integer_Value := (if Narrow then 16 else 32);
            Low_Mask : constant Integer_Value :=
              (if Narrow then 16#FFFF# else 16#FFFF_FFFF#);
            type Step_List is array (1 .. 6) of Value_Id;

            function Wide (Value : Value_Id) return Boolean
              is (Plain (Code_At (Value)) and then Code_At (Value).Args = 2
                  and then Code_At (Value).Result = Word);

            function Sum (Value : Value_Id) return Boolean
              is (Wide (Value)
                  and then Code_At (Value).Op in Add | Wrapping_Add);

            function Product (Value : Value_Id) return Boolean
              is (Wide (Value)
                  and then Code_At (Value).Op in Multiply | Wrapping_Multiply);

            function Constant_Is
              (Value : Value_Id; Number : Integer_Value) return Boolean
              is (Integer_Constant (Value) and then Numeric (Value) = Number);

            --  `v >> 32` (or 16), and v.
            function Upper (Value : Value_Id) return Value_Id
              is (if Wide (Value) and then Code_At (Value).Op = Shift_Right
                    and then Constant_Is
                      (Operand (Code_At (Value), 2), Half_Bits)
                  then Operand (Code_At (Value), 1) else No_Value);

            --  `v & m`, and v.
            function Lower (Value : Value_Id) return Value_Id;
            function Lower (Value : Value_Id) return Value_Id is
            begin
               if Wide (Value) and then Code_At (Value).Op = Bitwise_And then
                  for Position in 1 .. 2 loop
                     if Constant_Is
                          (Operand (Code_At (Value), 3 - Position), Low_Mask)
                     then
                        return Operand (Code_At (Value), Position);
                     end if;
                  end loop;
               end if;
               return No_Value;
            end Lower;

            function Same (Left, Right : Value_Id) return Boolean
              is (Left /= No_Value and then Right /= No_Value
                  and then Class (Positive (Left)) = Class (Positive (Right)));

            --  A product of a half of u and a half of v, the upper one when
            --  Upper_Left or Upper_Right says so: u and v, or No_Value.
            procedure Halves
              (Value : Value_Id; Upper_Left, Upper_Right : Boolean;
               U, V : out Value_Id);
            procedure Halves
              (Value : Value_Id; Upper_Left, Upper_Right : Boolean;
               U, V : out Value_Id)
            is
               function Half (Of_Value : Value_Id; Is_Upper : Boolean)
                 return Value_Id
                 is (if Is_Upper then Upper (Of_Value) else Lower (Of_Value));
            begin
               U := No_Value;
               V := No_Value;
               if not Product (Value) then
                  return;
               end if;
               for Position in 1 .. 2 loop
                  declare
                     P : constant Value_Id :=
                       Half (Operand (Code_At (Value), Position), Upper_Left);
                     Q : constant Value_Id :=
                       Half (Operand (Code_At (Value), 3 - Position),
                             Upper_Right);
                  begin
                     if P /= No_Value and then Q /= No_Value then
                        U := P;
                        V := Q;
                        return;
                     end if;
                  end;
               end loop;
            end Halves;

            --  D5920: a step D4820 replaced is a product of two 32-bit
            --  halves, or such a product plus a 32-bit half, so it cannot
            --  wrap whatever its check says: proved, it is the demand's to
            --  remove when the high product was all that read it.
            procedure Cannot_Trap (Step : Value_Id);
            procedure Cannot_Trap (Step : Value_Id) is
               Made : Instruction := Code_At (Step);
            begin
               if Made.Op in Add | Multiply and then not Made.Unchecked then
                  Made.Unchecked := True;
                  Into.Code.Replace_Element
                    (Held.Values.First + Positive (Step), Made);
               end if;
            end Cannot_Trap;

            --  The three terms in this order: x1 * y1, t >> 32, w >> 32.
            function Matches (Top, Middle, Carry : Value_Id) return Boolean;
            function Matches (Top, Middle, Carry : Value_Id) return Boolean
            is
               T : constant Value_Id := Upper (Middle);
               W : constant Value_Id := Upper (Carry);
               X, Y, U, V, U2, V2, C, D : Value_Id;
               Low_Product, Cross, Other_Cross : Value_Id := No_Value;
            begin
               if T = No_Value or else W = No_Value
                 or else not Sum (T) or else not Sum (W)
               then
                  return False;
               end if;
               Halves (Top, True, True, X, Y);
               if X = No_Value then
                  return False;
               end if;
               --  t: x1 * y0 + ((x0 * y0) >> 32), in either order.
               for Position in 1 .. 2 loop
                  if Upper (Operand (Code_At (T), Position)) /= No_Value then
                     Low_Product := Upper (Operand (Code_At (T), Position));
                     Cross := Operand (Code_At (T), 3 - Position);
                     exit;
                  end if;
               end loop;
               --  w: (t & m) + x0 * y1, in either order.
               for Position in 1 .. 2 loop
                  if Same (Lower (Operand (Code_At (W), Position)), T) then
                     Other_Cross := Operand (Code_At (W), 3 - Position);
                     exit;
                  end if;
               end loop;
               if Low_Product = No_Value or else Other_Cross = No_Value then
                  return False;
               end if;
               Halves (Low_Product, False, False, C, D);
               Halves (Cross, True, False, U, V);
               Halves (Other_Cross, False, True, U2, V2);
               if C = No_Value or else U = No_Value or else U2 = No_Value
                 or else not Same (U, U2) or else not Same (V, V2)
                 or else not ((Same (C, X) and then Same (D, Y))
                              or else (Same (C, Y) and then Same (D, X)))
                 or else not ((Same (U, X) and then Same (V, Y))
                              or else (Same (U, Y) and then Same (V, X)))
               then
                  return False;
               end if;
               for Step of Step_List'(Top, T, W, Low_Product, Cross,
                                      Other_Cross)
               loop
                  Cannot_Trap (Step);
               end loop;
               Into.Operands.Replace_Element (Code.First_Arg + 1, X);
               Into.Operands.Replace_Element (Code.First_Arg + 2, Y);
               Code.Op := Multiply_High;
               Code.Unchecked := False;
               return True;
            end Matches;
         begin
            if (if Narrow
                then Landin.Targets.Architecture_Of (Facts)
                       not in Landin.Targets.RV32
                else Landin.Targets.Architecture_Of (Facts)
                       not in Landin.Targets.X86_64 | Landin.Targets.Arm64
                            | Landin.Targets.RV64
                     or else Code.Result /= Landin.Types.U64)
              or else Code.Op not in Add | Wrapping_Add
              or else not Plain (Code) or else Code.Args /= 2
            then
               return;
            end if;
            for Position in 1 .. 2 loop
               declare
                  Inner : constant Value_Id := Operand (Code, Position);
                  Outer : constant Value_Id := Operand (Code, 3 - Position);
               begin
                  if Sum (Inner) then
                     declare
                        A : constant Value_Id := Operand (Code_At (Inner), 1);
                        B : constant Value_Id := Operand (Code_At (Inner), 2);
                     begin
                        if Matches (A, B, Outer) or else Matches (B, A, Outer)
                          or else Matches (A, Outer, B)
                          or else Matches (B, Outer, A)
                          or else Matches (Outer, A, B)
                          or else Matches (Outer, B, A)
                        then
                           Cannot_Trap (Inner);
                           return;
                        end if;
                     end;
                  end if;
               end;
            end loop;
         end Form_High_Product;

         --  D4717: a load through an address slot right after a store
         --  through it, from an address of the same class, reaching the
         --  same part, with nothing between that writes memory or calls,
         --  reads the value the store wrote: `seed = next(seed)` through
         --  an `inout` parameter, read again at once.  Firmware too
         --  since D5920 moved every firmware image.
         function Stored_Through (Code : Instruction) return Value_Id;
         function Stored_Through (Code : Instruction) return Value_Id is
         begin
            if Indirect_Store = No_Value or else not Plain (Code)
              or else Code.Args /= 1
            then
               return No_Value;
            end if;
            declare
               Writer : constant Code_Ref := Code_At (Indirect_Store);
               Stored : constant Value_Id := Operand (Writer, 2);
               Before : constant Value_Id := Operand (Writer, 1);
               After : constant Value_Id := Operand (Code, 1);

               --  Both addresses loads of the address slot itself, with
               --  no store to it between them.
               function Same_Load return Boolean is
                 (Code_At (Before).Op = Load
                  and then Code_At (After).Op = Load
                  and then Code_At (Before).Slot = Code.Slot
                  and then Code_At (After).Slot = Code.Slot
                  and then Code_At (Before).In_Block = Code.In_Block
                  and then Code_At (After).In_Block = Code.In_Block
                  and then Before < After
                  and then
                    (for all W in Before + 1 .. After - 1 =>
                       not (Code_At (W).Op = Store
                            and then Code_At (W).Slot = Code.Slot)));
            begin
               if Writer.Slot = Code.Slot
                 and then (Class (Positive (Before)) = Class (Positive (After))
                           or else Same_Load)
                 and then Writer.Element_Field = Code.Element_Field
                 and then Writer.Nested.Count = 0
                 and then Code.Nested.Count = 0
                 and then Writer.Below_Element.Count = 0
                 and then Code.Below_Element.Count = 0
                 and then Code_At (Stored).Result = Code.Result
                 and then Plain (Code_At (Stored))
               then
                  return Stored;
               end if;
            end;
            return No_Value;
         end Stored_Through;

         --  D4704: an unchecked narrowing of `x & mask` to an integer of
         --  w bits, where mask's low w bits are all ones, is the narrowing
         --  of x: it keeps only those w bits, which the mask leaves as
         --  they are.  `u32(product & 0xffffffff)` then stores the
         --  product's low half without forming the mask first.  On every
         --  target, as D4717's forwarding.
         procedure Unmask (Code : Instruction);
         procedure Unmask (Code : Instruction) is
         begin
            if Code.Op /= Conversion or else not Code.Unchecked
              or else not Plain (Code) or else Code.Args /= 1
              or else Code.Result not in Landin.Types.Integer_Name
            then
               return;
            end if;
            declare
               Masked : constant Code_Ref := Code_At (Operand (Code, 1));
               Into_Width : constant Positive := Positive
                 (Landin.Types.Width
                    (Landin.Types.Integer_Name (Code.Result), Facts));
            begin
               if Masked.Op /= Bitwise_And or else not Plain (Masked)
                 or else Masked.Args /= 2
                 or else Masked.Result not in Landin.Types.Integer_Name
                 or else Into_Width > 32
                 or else Positive (Landin.Types.Width
                   (Landin.Types.Integer_Name (Masked.Result), Facts))
                   <= Into_Width
               then
                  return;
               end if;
               for Which in 1 .. 2 loop
                  declare
                     Mask : constant Value_Id := Operand (Masked, Which);
                  begin
                     if Integer_Constant (Mask)
                       and then Numeric (Mask) mod 2 ** Into_Width
                         = 2 ** Into_Width - 1
                     then
                        Into.Operands.Replace_Element
                          (Code.First_Arg + 1, Operand (Masked, 3 - Which));
                        return;
                     end if;
                  end;
               end loop;
            end;
         end Unmask;

         --  A storage reached through an address slot is the same place
         --  only while that slot keeps its address, which only a direct
         --  write changes when nothing else can reach the slot.
         function Stable (Place : Storage) return Boolean
           is (Place.Kind /= Runtime_Address
               or else not Exposed (Positive (Place.Address)));

         function Unchanged (Place : Storage; Since : Value_Id) return Boolean
           is (Place.Kind /= Runtime_Address
               or else Last_Write (Positive (Place.Address)) < Since);

         --  The pure computations, checked ones among them, that value
         --  numbering may share.  Memory reads are not among them; loads
         --  of an eligible slot only lend their operands a class.  An
         --  address is shared only for a whole place or one indexed
         --  element of it, whose bounds are its static shape's.  D4560's
         --  broadcast is pure too: the kernel that multiplies two arrays
         --  by one element of another broadcasts it once.
         function Numbered (Code : Instruction) return Boolean
           is (Code.Op in Unary_Kind | Binary_Kind | Conversion | Range_Check
                 | Bit_Cast | Fused_Multiply_Add
                 | Storage_Address | Place_Address | Pointer_Address
                 | Slice_Address | Broadcast
               and then Code.Assembly_Run.Count = 0
               and then Code.Source_Nested.Count = 0
               and then Code.Below_Element.Count = 0
               and then Code.Nested.Count = 0
               and then Code.Element_Field = 0
               and then Code.Variant_Case = 0
               and then Stable (Code.Source)
               and then Stable (Code.Destination));

         --  Everything an operation computes from, apart from where it is
         --  written and which values it reads: those are compared through
         --  their classes.  The unchecked flag stays in: an operation whose
         --  check was removed by [1120] proves nothing for a checked one.
         function Normal (Code : Instruction) return Instruction
           is (Code with delta Site => Landin.Provenance.No_Origin,
                 In_Block => No_Block, First_Arg => 0,
                 Assembly_Run => (others => <>),
                 Source_Nested => (others => <>),
                 Below_Element => (others => <>),
                 Nested => (others => <>));

         function Same (Earlier : Value_Id; Code : Instruction)
           return Boolean;

         function Same (Earlier : Value_Id; Code : Instruction)
           return Boolean
         is
            Prior : constant Code_Ref := Code_At (Earlier);
         begin
            if Normal (Prior) /= Normal (Code)
              or else not Unchanged (Prior.Source, Earlier)
              or else not Unchanged (Prior.Destination, Earlier)
            then
               return False;
            end if;
            for A in 1 .. Code.Args loop
               if Class (Positive (Operand (Prior, A)))
                 /= Class (Positive (Operand (Code, A)))
               then
                  return False;
               end if;
            end loop;
            return True;
         end Same;

         function Hash (Code : Instruction) return Bits;

         function Hash (Code : Instruction) return Bits is
            --  Every field that tells two operations apart is mixed in,
            --  so that distinct operations rarely share a chain and the
            --  table stays linear in a block of near-identical checks.
            Result : Bits := Bits (Opcode'Pos (Code.Op)) * 16#9E37_79B9#
              + Bits (Landin.Types.Type_Kind'Pos (Code.Result))
              + Bits (Code.Number) + Bits (Code.Pointee)
              + Pattern (Code.Lower_Bound) * 7
              + Pattern (Code.Upper_Bound) * 13
              + Bits (Boolean'Pos (Code.Unchecked));
         begin
            for A in 1 .. Code.Args loop
               Result := Result * 31
                 + Bits (Class (Positive (Operand (Code, A))));
            end loop;
            if Code.Destination.Kind = Frame_Slot then
               Result := Result * 31 + Bits (Code.Destination.Slot);
            elsif Code.Destination.Kind = Runtime_Address then
               Result := Result * 31 + Bits (Code.Destination.Address);
            end if;
            --  Where an operation reads and which part of it: a routine
            --  taking the address of each of a record's many fields made
            --  operations that differ only here, one chain long.
            if Code.Source.Kind = Frame_Slot then
               Result := Result * 31 + Bits (Code.Source.Slot);
            elsif Code.Source.Kind = Runtime_Address then
               Result := Result * 31 + Bits (Code.Source.Address);
            end if;
            Result := Result * 31 + Bits (Code.Slot);
            Result := Result * 31 + Bits (Code.Source_Field);
            Result := Result * 31 + Bits (Code.Element_Field);
            Result := Result * 31 + Bits (Code.Nested.First);
            Result := Result * 31 + Bits (Code.Source_Nested.First);
            return Result;
         end Hash;

         --  [1960]: an operation that would have failed stopped the
         --  program where it stood, so a later identical one in the same
         --  block cannot fail and has the earlier one's value.  That is a
         --  proof, not an unchecked assumption: the replaced operation is
         --  gone, and no flag says its check was waived.
         function Earlier_Same (V : Positive; Code : Instruction)
           return Value_Id;

         function Earlier_Same (V : Positive; Code : Instruction)
           return Value_Id
         is
            Mask : constant Bits := Bits (Table'Length - 1);
            Index : Bits := Hash (Code) and Mask;
         begin
            while Table (Natural (Index) + 1) /= No_Value loop
               if Same (Table (Natural (Index) + 1), Code) then
                  return Table (Natural (Index) + 1);
               end if;
               Index := (Index + 1) and Mask;
            end loop;
            Table (Natural (Index) + 1) := Value_Id (V);
            Filled_Count := Filled_Count + 1;
            Filled (Filled_Count) := Natural (Index) + 1;
            return No_Value;
         end Earlier_Same;

         function Removable
           (Value : Value_Id; Code : Instruction) return Boolean;

         function Removable
           (Value : Value_Id; Code : Instruction) return Boolean is
            Effect : constant Effects.Effect_Set := Effects.Of_Code (Code.Op);
         begin
            --  D4717: a load of an address slot reads the address it
            --  holds and nothing else, so one nothing uses goes too, as
            --  the load D4717 forwards past leaves.
            if Code.Op = Load then
               return Eligible (Positive (Code.Slot))
                 or else
                   (Into.Slots.Element
                      (Held.Slots.First + Positive (Code.Slot)).Addressed
                    and then not Into.Slots.Element
                      (Held.Slots.First + Positive (Code.Slot)).Aggregate
                    and then not Into.Slots.Element
                      (Held.Slots.First + Positive (Code.Slot)).Array_Shape);
            end if;
            --  A shift traps only on a negative amount, which an unsigned
            --  amount or a constant one past zero cannot be ([1950]).
            if Code.Op in Shift_Left | Shift_Right and then Plain (Code)
              and then Code.Args = 2
              and then Code.Result in Landin.Types.Integer_Name
              and then (not Landin.Types.Is_Signed
                          (Landin.Types.Integer_Name (Code.Result))
                        or else (Integer_Constant (Operand (Code, 2))
                                 and then Numeric (Operand (Code, 2)) >= 0))
            then
               return True;
            end if;
            --  D5920: a field, a pointer's referent or a module value read
            --  from memory has no effect but the reading, unless the
            --  backend checks the codes of an atom set as it loads it.
            if Code.Op in Load_Field | Load_Indirect | Load_Datum then
               return Code.Atom_Set = No_Atom_Set;
            end if;
            --  D5920: an operation whose one edge D187 removes, proved or
            --  waived, cannot trap: a sum the walk below proved, and the
            --  steps D4820 replaced by one high product.  So can an
            --  address whose index is static, which has no edge at all.
            if Code.Op in Add | Subtract | Multiply | Negation | Conversion
                 | Slice_Address | Storage_Address
              and then Effect.Traps and then not Effect.Reads
              and then not Effect.Writes and then not Effect.Calls
              and then (Code.Unchecked
                        or else (Code.Op = Storage_Address
                                 and then not Code.Indexed_Address))
              and then (Code.Op in Slice_Address | Storage_Address
                        or else Check_Is_Removable (Into, Item, Value))
            then
               return True;
            end if;
            --  An operation with no effect at all is a value, whatever it
            --  carries: a verified function, code or evidence address, an
            --  atom.  Demand still keeps every live use.
            return not Effect.Reads and then not Effect.Writes
              and then not Effect.Calls and then not Effect.Traps
              and then not Effect.Control and then not Effect.Adjacency;
         end Removable;

         --  D2148: an eligible slot whose one store writes an integer,
         --  bool or atom constant holds that constant wherever the
         --  store's block strictly dominates: every path there passed the
         --  store, and nothing else writes the slot.  Each such load
         --  becomes a copy of the constant, so `for t in 0..<64`'s end is
         --  64 in the loop's test rather than a slot carried round it,
         --  and the bounds proofs below see a constant term.  A load in
         --  the store's own block is forwarding's.  A float is left in its
         --  slot, where a register can hold it across a loop, rather than
         --  reloaded from the constant pool at every use.  Work: two scans
         --  and, only when a candidate exists, the dominator tree.
         Store_Total_Owner : constant Counts.Owner :=
           Counts.Create (Held.Slots.Count);
         Store_Total : Counts.Elements renames Store_Total_Owner.Data.all;
         Store_At_Owner : constant Values.Owner :=
           Values.Create (Held.Slots.Count);
         Store_At : Values.Elements renames Store_At_Owner.Data.all;

         --  D4543: the same for a copy's slot whose one store writes a
         --  value the sweep below folds to a constant, as a copy's
         --  parameter is given one its caller only computes.  A routine's
         --  own slots are D2148's alone: a loop's end folded from a module
         --  value stays in its register rather than being made again in
         --  the loop, which RISC-V's compares cannot take.  The constant,
         --  kept as the sweep reaches the store, is copied to each load the
         --  sweep reaches later in a block the store's strictly dominates.
         --  So a constant passes through a chain of copies, each fold
         --  feeding the next, in one sweep.  The dominator tree is built
         --  the first time a load asks; the sweep's folded branches only
         --  remove edges, so what it says still holds.
         Late_Owner : constant Values.Owner :=
           Values.Create (Held.Slots.Count);
         Late : Values.Elements renames Late_Owner.Data.all;
         Late_Tree : Dominance.Tree;
         Late_Built : Boolean := False;

         procedure Propagate_Constants;
         procedure Propagate_Constants is
            Source_Owner : constant Values.Owner :=
              Values.Create (Held.Slots.Count);
            Source : Values.Elements renames Source_Owner.Data.all;
            Any : Boolean := False;
         begin
            for V in Alias'Range loop
               declare
                  Code : constant Code_Ref := Code_At (Value_Id (V));
               begin
                  if Code.Op = Store and then Eligible (Positive (Code.Slot))
                  then
                     Store_Total (Positive (Code.Slot)) :=
                       Store_Total (Positive (Code.Slot)) + 1;
                     Store_At (Positive (Code.Slot)) := Value_Id (V);
                  end if;
               end;
            end loop;
            for S in Source'Range loop
               if Store_Total (S) = 1 then
                  declare
                     Stored_Value : constant Code_Ref := Code_At
                       (Into.Operands.Element
                          (Code_At (Store_At (S)).First_Arg + 1));
                  begin
                     if Stored_Value.Op in Number | Truth | Atom
                       and then Plain (Stored_Value)
                       and then Stored_Value.Result
                         not in Landin.Types.Float_Name
                     then
                        Source (S) := Into.Operands.Element
                          (Code_At (Store_At (S)).First_Arg + 1);
                        Any := True;
                     end if;
                  end;
               end if;
            end loop;
            if not Any or else Held.Blocks.Count < 2 then
               return;
            end if;
            declare
               Graph : constant Control_Flow.Graph :=
                 Control_Flow.Make (Into, Item);
               Tree : Dominance.Tree;
            begin
               Dominance.Build (Tree, Graph);
               for V in Alias'Range loop
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     if Code.Op = Load
                       and then Source (Positive (Code.Slot)) /= No_Value
                       and then Dominance.Strictly_Dominates
                         (Tree,
                          Code_At (Store_At (Positive (Code.Slot))).In_Block,
                          Code.In_Block)
                     then
                        declare
                           Made : Instruction :=
                             Code_At (Source (Positive (Code.Slot)));
                        begin
                           Made.In_Block := Code.In_Block;
                           Made.Site := Code.Site;
                           Into.Code.Replace_Element
                             (Held.Values.First + V, Made);
                        end;
                     end if;
                  end;
               end loop;
            end;
         end Propagate_Constants;

         --  D5920: a field read through a slot and stored in an eligible
         --  slot T is still in T where a later block reads the same field
         --  again, when the way from the store runs through blocks each
         --  entered only from the one swept before it, and nothing on it
         --  writes memory, calls or stores to T.  The later read becomes
         --  a load of T: `mem.get`'s `index >= length(store)` stores the
         --  length it compared, and the range check of `store.prefix
         --  [index]` in the block its false edge enters then compares the
         --  same slot, which the proof below follows.  Work: one scan of
         --  the terminators, and a short list kept along such a run.
         Sole_From_Owner : constant Counts.Owner :=
           Counts.Create (Held.Blocks.Count);
         Sole_From : Counts.Elements renames Sole_From_Owner.Data.all;
         Ways_In_Owner : constant Counts.Owner :=
           Counts.Create (Held.Blocks.Count);
         Ways_In : Counts.Elements renames Ways_In_Owner.Data.all;
         Carried_State_Owner : constant Carried_States.Owner :=
           Carried_States.Create (Held.Blocks.Count);
         --  What each block swept so far left carried at its end.
         Carried_At_Exit : Carried_States.Elements renames
           Carried_State_Owner.Data.all;
         Swept_Owner : constant Flags.Owner :=
           Flags.Create (Held.Blocks.Count);
         Swept : Flags.Elements renames Swept_Owner.Data.all;
         Carried : Carried_Array;
         Carried_Count : Natural := 0;
         --  The last instruction swept that writes memory or calls: a read
         --  before it says nothing of memory after it.
         Last_Barrier : Value_Id := No_Value;

         procedure Way_Into (From : Block_Id; Into_Block : Block_Id);
         procedure Way_Into (From : Block_Id; Into_Block : Block_Id) is
         begin
            if Into_Block /= No_Block then
               Ways_In (Positive (Into_Block)) :=
                 Ways_In (Positive (Into_Block)) + 1;
               Sole_From (Positive (Into_Block)) := Natural (From);
            end if;
         end Way_Into;

         --  The same field of the same slot, by the same path.
         function Same_Read (Earlier : Value_Id; Code : Instruction)
           return Boolean;
         function Same_Read (Earlier : Value_Id; Code : Instruction)
           return Boolean
         is
            Prior : constant Code_Ref := Code_At (Earlier);
         begin
            if Prior.Op /= Code.Op or else Prior.Slot /= Code.Slot
              or else Prior.Part /= Code.Part
              or else Prior.Result /= Code.Result
              or else Prior.Pointee /= Code.Pointee
              or else Prior.Signature /= Code.Signature
              or else Prior.Atom_Set /= Code.Atom_Set
              or else Prior.Element_Field /= Code.Element_Field
              or else Prior.Nested.Count /= Code.Nested.Count
            then
               return False;
            end if;
            for Step in 1 .. Code.Nested.Count loop
               if Into.Paths.Element (Prior.Nested.First + Step)
                 /= Into.Paths.Element (Code.Nested.First + Step)
               then
                  return False;
               end if;
            end loop;
            return True;
         end Same_Read;

         function Carriable (Code : Instruction) return Boolean
           is (Code.Op = Load_Field and then Code.Args = 0
               and then Code.Slot /= No_Slot
               and then Code.Lanes = 0
               and then Code.Source_Nested.Count = 0
               and then Code.Below_Element.Count = 0
               and then Code.Assembly_Run.Count = 0
               and then Code.Variant_Case = 0
               and then Code.Variant_Payload_Field = 0
               and then Code.Result in Landin.Types.Scalar_Name);

         procedure Drop_Carried (Slot : Slot_Id);
         procedure Drop_Carried (Slot : Slot_Id) is
            Kept_Count : Natural := 0;
         begin
            for Index in 1 .. Carried_Count loop
               if Carried (Index).Slot /= Slot then
                  Kept_Count := Kept_Count + 1;
                  Carried (Kept_Count) := Carried (Index);
               end if;
            end loop;
            Carried_Count := Kept_Count;
         end Drop_Carried;
      begin
         for S in Eligible'Range loop
            declare
               Slot : constant Slot_Record := Into.Slots.Element
                 (Held.Slots.First + S);
            begin
               --  A forwarded load is the stored value itself: a float
               --  keeps its exact bits, NaN payload and signed zero, and a
               --  pointer its pointee, which the verifier already held to
               --  agree with the slot's when the value was stored.
               --  D4560: a vector slot read and written only whole is
               --  one value too.  D5920: so is a function value, which
               --  keeps its signature, and an atom, which its own load
               --  checked against its set, so the load of the slot it was
               --  stored in need not check it again.
               Eligible (S) :=
                 not Slot.Aggregate
                 and then (not Slot.Array_Shape or else Slot.Vector)
                 and then not Slot.Addressed;
            end;
         end loop;
         for V in Alias'Range loop
            Alias (V) := Value_Id (V);
            declare
               Code : constant Code_Ref := Code_At (Value_Id (V));
            begin
               Pin (Code.Source);
               Pin (Code.Destination);
               if Code.Source.Kind = Frame_Slot
                 and then Code.Source.Slot /= No_Slot
               then
                  Exposed (Positive (Code.Source.Slot)) := True;
               end if;
               if Code.Destination.Kind = Frame_Slot
                 and then Code.Destination.Slot /= No_Slot
               then
                  Exposed (Positive (Code.Destination.Slot)) := True;
               end if;
               if Code.Op = Range_Check and then Code.Pointee /= No_Pointee
               then
                  --  A raw-pointer check proves its carrier using the
                  --  preceding integer-to-usize conversion, not just its
                  --  bits. Keep that structural witness intact.
                  Required_Proof (Positive
                    (Into.Operands.Element (Code.First_Arg + 1))) := True;
               end if;
               if Code.Slot /= No_Slot and then Code.Op not in Load | Store
               then
                  Eligible (Positive (Code.Slot)) := False;
               end if;
               --  [1630]: a block writes its output slots itself, so no
               --  store before it may stand in for a load after it.
               for A in 1 .. Code.Assembly_Run.Count loop
                  declare
                     Output : constant Slot_Id :=
                       Into.Assembly_Operands.Element
                         (Code.Assembly_Run.First + A).Output;
                  begin
                     if Output /= No_Slot then
                        Eligible (Positive (Output)) := False;
                     end if;
                  end;
               end loop;
            end;
         end loop;
         --  An eligible slot is a scalar whose address nothing takes:
         --  every instruction that names it any other way than as a load
         --  or store target, as a source or destination storage, or as an
         --  assembly output made it ineligible above.  So only its own
         --  loads and stores reach it, and a call, an indirect or element
         --  store or a memory event can neither read nor write it.  An
         --  assembly block remains a barrier for every slot: its text is
         --  opaque, and [1630] keeps it ordered against all memory.
         Propagate_Constants;
         --
         --  A plain local store has no observer before the next store to
         --  that slot in this block.  A load of it, the block boundary or
         --  an assembly block ends the proof, and so does a call: while
         --  the callee runs, a debugger shows this frame's variables.  Its
         --  value preparation remains subject to the backward demand
         --  pass, which keeps any calls or traps.
         for V in Alias'Range loop
            declare
               Code : constant Code_Ref := Code_At (Value_Id (V));
            begin
               if Code.In_Block /= Last_Block then
                  Forget_Pending;
                  Last_Block := Code.In_Block;
               end if;
               if Code.Op = Store and then Eligible (Positive (Code.Slot))
               then
                  if Pending (Positive (Code.Slot)) /= No_Value then
                     Keep (Held.Values.First
                           + Positive (Pending (Positive (Code.Slot)))) :=
                       False;
                  elsif not Pending_Tracked (Positive (Code.Slot)) then
                     Pending_Count := Pending_Count + 1;
                     Pending_Slots (Pending_Count) := Positive (Code.Slot);
                     Pending_Tracked (Positive (Code.Slot)) := True;
                  end if;
                  Pending (Positive (Code.Slot)) := Value_Id (V);
               elsif Code.Op = Load and then Eligible (Positive (Code.Slot))
               then
                  Pending (Positive (Code.Slot)) := No_Value;
               elsif Effects.Of_Code (Code.Op).Calls then
                  Forget_Pending;
               end if;
            end;
         end loop;
         for B in 1 .. Held.Blocks.Count loop
            declare
               Last : constant Code_Ref := Code_At
                 (Value_Id (Into.Blocks.Element (Held.Blocks.First + B)
                    .First_Value - Held.Values.First
                    + Into.Blocks.Element (Held.Blocks.First + B).Values));
            begin
               if Into.Blocks.Element (Held.Blocks.First + B).Values > 0 then
                  if Last.Op in Jump | Branch then
                     Way_Into (Block_Id (B), Last.Target);
                  end if;
                  if Last.Op = Branch and then Last.Alternative /= Last.Target
                  then
                     Way_Into (Block_Id (B), Last.Alternative);
                  end if;
               end if;
            end;
         end loop;
         Last_Block := No_Block;
         for V in Alias'Range loop
            declare
               Code : Instruction := Code_At (Value_Id (V));
            begin
               if Code.In_Block /= Last_Block then
                  Forget_Stores;
                  for Index in 1 .. Filled_Count loop
                     Table (Filled (Index)) := No_Value;
                  end loop;
                  Filled_Count := 0;
                  --  Blocks are swept in the order of their values, so the
                  --  one way in may come from any block swept before.
                  if Last_Block /= No_Block then
                     Carried_At_Exit (Positive (Last_Block)) :=
                       (Count => Carried_Count, Reads => Carried);
                     Swept (Positive (Last_Block)) := True;
                  end if;
                  Carried_Count := 0;
                  if Code.In_Block /= Block_Id (1)
                    and then Ways_In (Positive (Code.In_Block)) = 1
                    and then Swept (Sole_From (Positive (Code.In_Block)))
                  then
                     Carried := Carried_At_Exit
                       (Sole_From (Positive (Code.In_Block))).Reads;
                     Carried_Count := Carried_At_Exit
                       (Sole_From (Positive (Code.In_Block))).Count;
                  end if;
                  Last_Block := Code.In_Block;
                  Indirect_Store := No_Value;
               end if;
               Class (V) := Value_Id (V);
               for A in 1 .. Code.Args loop
                  Into.Operands.Replace_Element
                    (Code.First_Arg + A, Alias (Positive
                       (Into.Operands.Element (Code.First_Arg + A))));
               end loop;
               if Code.Op = Load_Element and then Code.Slot /= No_Slot
                 and then Is_Vector_Slot (Into, Item, Code.Slot)
                 and then Integer_Constant (Operand (Code, 1))
                 and then Numeric (Operand (Code, 1)) in 0 ..
                   Integer_Value
                     (Slot_Array_Length (Into, Item, Code.Slot)) - 1
               then
                  Revisit (Positive (Item)) := True;
               end if;
               if Carriable (Code) then
                  for Index in 1 .. Carried_Count loop
                     --  Within its own block the earlier read is the
                     --  value itself, which only stretches it across code
                     --  that may have no register left for it.
                     if Code_At (Carried (Index).Read).In_Block
                         /= Code.In_Block
                       and then Same_Read (Carried (Index).Read, Code)
                     then
                        declare
                           T : constant Slot_Id := Carried (Index).Slot;
                        begin
                           Code := Instruction'
                             (Op => Load,
                              Result => Type_Of (Into, Item, T),
                              Site => Code.Site,
                              In_Block => Code.In_Block,
                              Slot => T,
                              Pointee => Pointee_Of (Into, Item, T),
                              Signature => Signature_Of (Into, Item, T),
                              Atom_Set => Atom_Set_Of (Into, Item, T),
                              others => <>);
                        end;
                        Into.Code.Replace_Element
                          (Held.Values.First + V, Code);
                        exit;
                     end if;
                  end loop;
               end if;
               if Code.Op = Load and then Eligible (Positive (Code.Slot))
                 and then Stored (Positive (Code.Slot)) = No_Value
                 and then Late (Positive (Code.Slot)) /= No_Value
               then
                  if not Late_Built then
                     declare
                        Graph : constant Control_Flow.Graph :=
                          Control_Flow.Make (Into, Item);
                     begin
                        Dominance.Build (Late_Tree, Graph);
                     end;
                     Late_Built := True;
                  end if;
                  if Dominance.Strictly_Dominates
                    (Late_Tree,
                     Code_At (Store_At (Positive (Code.Slot))).In_Block,
                     Code.In_Block)
                  then
                     declare
                        Made : Instruction :=
                          Code_At (Late (Positive (Code.Slot)));
                     begin
                        Made.In_Block := Code.In_Block;
                        Made.Site := Code.Site;
                        Code := Made;
                     end;
                  end if;
               end if;
               if Code.Op = Load and then Eligible (Positive (Code.Slot))
                 and then Stored (Positive (Code.Slot)) /= No_Value
               then
                  Alias (V) := Stored (Positive (Code.Slot));
                  Keep (Held.Values.First + V) := False;
               elsif Code.Op = Load and then Eligible (Positive (Code.Slot))
                 and then First_Load (Positive (Code.Slot)) /= No_Value
               then
                  Class (V) := Class
                    (Positive (First_Load (Positive (Code.Slot))));
               else
                  if not Required_Proof (V) then
                     Commute (Code);
                     Fold (Code);
                     declare
                        Same_As : Value_Id;
                     begin
                        Apply_Identity (Code, Same_As);
                        if Same_As = No_Value then
                           Form_Rotate (Code);
                           Form_High_Product (Code);
                           Unmask (Code);
                        end if;
                        if Same_As = No_Value
                          and then Code.Op = Load_Indirect
                        then
                           Same_As := Stored_Through (Code);
                        end if;
                        if Same_As = No_Value and then Numbered (Code) then
                           Same_As := Earlier_Same (V, Code);
                        elsif Same_As = No_Value
                          and then Code.Op = Number and then Plain (Code)
                          and then Code.Result in Landin.Types.Integer_Name
                        then
                           --  D2248: equal integer constants are one class,
                           --  so the operations reading them are numbered
                           --  as one, while each constant keeps its own
                           --  value and is made where it is read.
                           declare
                              First : constant Value_Id :=
                                Earlier_Same (V, Code);
                           begin
                              if First /= No_Value then
                                 Class (V) := Class (Positive (First));
                              end if;
                           end;
                        end if;
                        if Same_As /= No_Value then
                           Alias (V) := Same_As;
                           Keep (Held.Values.First + V) := False;
                        end if;
                     end;
                  end if;
                  if Code.Op = Branch then
                     declare
                        Condition : constant Code_Ref := Code_At
                          (Into.Operands.Element (Code.First_Arg + 1));
                     begin
                        if Condition.Op = Truth then
                           Code.Target := (if Condition.Truth then Code.Target
                                           else Code.Alternative);
                           Code.Op := Jump;
                           Code.Args := 0;
                           Code.Alternative := No_Block;
                        end if;
                     end;
                  end if;
                  Into.Code.Replace_Element (Held.Values.First + V, Code);
               end if;
               --  For the same reason the slot's value survives every
               --  instruction but its own stores and an assembly block.  A
               --  load that found nothing to forward lends its class to
               --  any later load of the slot in this block until then.
               if Code.Op = Store and then Eligible (Positive (Code.Slot))
               then
                  Remember
                    (Code.Slot, Into.Operands.Element (Code.First_Arg + 1));
                  if Store_Total (Positive (Code.Slot)) = 1
                    and then Held.Blocks.Count > 1
                    and then Into.Slots.Element
                      (Held.Slots.First + Positive (Code.Slot)).Inlined
                      /= 0
                  then
                     declare
                        Given : constant Value_Id :=
                          Into.Operands.Element (Code.First_Arg + 1);
                        Stored_Value : constant Code_Ref :=
                          Code_At (Given);
                     begin
                        if Stored_Value.Op in Number | Truth | Atom
                          and then Plain (Stored_Value)
                          and then Stored_Value.Result
                            not in Landin.Types.Float_Name
                        then
                           Late (Positive (Code.Slot)) := Given;
                        end if;
                     end;
                  end if;
               elsif Code.Op = Load and then Eligible (Positive (Code.Slot))
                 and then First_Load (Positive (Code.Slot)) = No_Value
                 and then Alias (V) = Value_Id (V)
               then
                  Remember (Code.Slot, Value_Id (V), Is_Load => True);
               elsif Code.Op = Assembly then
                  Forget_Stores;
               end if;
               if Code.Op = Store and then Eligible (Positive (Code.Slot))
               then
                  Drop_Carried (Code.Slot);
                  declare
                     Given : constant Value_Id :=
                       Into.Operands.Element (Code.First_Arg + 1);
                  begin
                     --  A store dropped above, overwritten later in its
                     --  block, leaves nothing in the slot to read.
                     if Keep (Held.Values.First + V)
                       and then Carriable (Code_At (Given))
                       and then Given > Last_Barrier
                       and then Carried_Count < Carried_Limit
                     then
                        Carried_Count := Carried_Count + 1;
                        Carried (Carried_Count) :=
                          (Read => Given, Slot => Code.Slot);
                     end if;
                  end;
               elsif Effects.Of_Code (Code.Op).Writes
                 or else Effects.Of_Code (Code.Op).Calls
               then
                  Carried_Count := 0;
                  Last_Barrier := Value_Id (V);
               end if;
               if Code.Op = Store_Indirect and then Plain (Code)
                 and then Code.Args = 2
               then
                  Indirect_Store := Value_Id (V);
               elsif Indirect_Store /= No_Value
                 and then (Effects.Of_Code (Code.Op).Writes
                           or else Effects.Of_Code (Code.Op).Calls)
                 and then not
                   (Code.Op = Store and then Eligible (Positive (Code.Slot))
                    and then Code.Slot /= Code_At (Indirect_Store).Slot)
               then
                  Indirect_Store := No_Value;
               end if;
               if Effects.Of_Code (Code.Op).Writes
                 and then Code.Slot /= No_Slot
               then
                  Last_Write (Positive (Code.Slot)) := Value_Id (V);
               end if;
               for A in 1 .. Code.Assembly_Run.Count loop
                  declare
                     Output : constant Slot_Id :=
                       Into.Assembly_Operands.Element
                         (Code.Assembly_Run.First + A).Output;
                  begin
                     if Output /= No_Slot then
                        Last_Write (Positive (Output)) := Value_Id (V);
                     end if;
                  end;
               end loop;
            end;
         end loop;
         --  An eligible slot is read only by its loads.  Once forwarding
         --  has replaced the last of them, a compiler temporary's stores
         --  have no observer: lowering's carried left operand is the
         --  common case.  With full debug information a declared slot keeps
         --  its stores as the variable's home for the debugger.  So do the
         --  pieces scalar replacement split a declared slot into.
         for V in Alias'Range loop
            if Keep (Held.Values.First + V)
              and then Code_At (Value_Id (V)).Op = Load
            then
               Loaded (Positive (Code_At (Value_Id (V)).Slot)) := True;
            end if;
         end loop;
         for S in 1 .. Held.Slots.Count loop
            exit when not Keep_Locals;
            declare
               First : constant Slot_Id :=
                 First_Piece (Into, Item, Slot_Id (S));
            begin
               if Into.Slots.Element (Held.Slots.First + S).Declaration
                 /= No_Declaration
               then
                  Watched (S) := True;
               end if;
               if First /= No_Slot
                 and then Declares (Into, Item, Slot_Id (S)) /= No_Declaration
               then
                  for Part in 1 .. Natural
                    (Slot_Part_Count (Into, Item, Slot_Id (S)))
                  loop
                     Watched (Positive (First) + Part - 1) := True;
                  end loop;
               end if;
            end;
         end loop;
         for V in Alias'Range loop
            declare
               Code : constant Code_Ref := Code_At (Value_Id (V));
            begin
               if Code.Op = Store and then Eligible (Positive (Code.Slot))
                 and then not Loaded (Positive (Code.Slot))
                 and then not Watched (Positive (Code.Slot))
                 and then Code.Slot /= Result_Slot (Into, Item)
               then
                  Keep (Held.Values.First + V) := False;
               end if;
            end;
         end loop;
         --  D211 removes a check only when it cannot fail, and [1960]
         --  says one that failed stopped the program where it stood.  So
         --  a check whose operands a comparison on the way here, a type's
         --  range or an earlier passed check in this block already bound
         --  is proved, and its edge is not emitted: the instruction keeps
         --  its operation and says Unchecked, which every backend reads
         --  as no edge.  Nothing here reads that flag as a fact; a check
         --  [1120] waived proves nothing.
         --
         --  A comparison's answer reaches the block its branch selects
         --  when that block has no other way in.  It bounds the content
         --  of the slots it compared, and holds below that block in the
         --  dominator tree for as long as no path from the block to a use
         --  stores to them.  A store's block X and successor Y can carry a
         --  change to every block whose subtree holds both, the deepest of
         --  which is Y when Y dominates X and Y's immediate dominator
         --  otherwise; a fact whose block dominates no such block for its
         --  slots holds in its whole subtree.  One that does holds only in
         --  its own block, before that block stores to them.
         --
         --  Work: the dominator tree's O(E log V), one sort of the stores'
         --  blocks, and one walk of the routine in which each fact costs a
         --  binary search.
         declare
            Graph : constant Control_Flow.Graph :=
              Control_Flow.Make (Into, Item);
            Tree : Dominance.Tree;
            Block_Total : constant Natural := Held.Blocks.Count;
            Slot_Total : constant Natural := Held.Slots.Count;
            Value_Total : constant Natural := Held.Values.Count;
            Frozen_Owner : constant Flags.Owner := Flags.Create (Slot_Total);
            Frozen : Flags.Elements renames Frozen_Owner.Data.all;
            Store_Total_Owner : constant Counts.Owner :=
              Counts.Create (Slot_Total);
            Store_Total : Counts.Elements renames Store_Total_Owner.Data.all;
            Store_Block_Owner : constant Counts.Owner :=
              Counts.Create (Slot_Total);
            Store_Block : Counts.Elements renames Store_Block_Owner.Data.all;
            Store_Value_Owner : constant Values.Owner :=
              Values.Create (Slot_Total);
            Store_Value : Values.Elements renames Store_Value_Owner.Data.all;
            --  D2109: the x of a checked x - k, k a constant above zero,
            --  that is the one value stored into an eligible slot.
            Single_Under_Owner : constant Values.Owner :=
              Values.Create (Slot_Total);
            Single_Under : Values.Elements renames
              Single_Under_Owner.Data.all;
            Single_Term_Owner : constant Terms.Owner :=
              Terms.Create (Slot_Total);
            Single_Term : Terms.Elements renames Single_Term_Owner.Data.all;
            Single_Upper_Owner : constant Highs.Owner :=
              Highs.Create (Slot_Total);
            Single_Upper : Highs.Elements renames
              Single_Upper_Owner.Data.all;
            Bad_First_Owner : constant Counts.Owner :=
              Counts.Create (Slot_Total + 1);
            Bad_First : Counts.Elements renames Bad_First_Owner.Data.all;
            Incoming_Owner : constant Counts.Owner :=
              Counts.Create (Block_Total);
            Incoming : Counts.Elements renames Incoming_Owner.Data.all;
            Edge_Owner : constant Edges.Owner := Edges.Create (Block_Total);
            Edge : Edges.Elements renames Edge_Owner.Data.all;
            Upper_Fact_Owner : constant Bounds.Owner :=
              Bounds.Create (Slot_Total);
            Upper_Fact : Bounds.Elements renames Upper_Fact_Owner.Data.all;
            Lower_Fact_Owner : constant Bounds.Owner :=
              Bounds.Create (Slot_Total);
            Lower_Fact : Bounds.Elements renames Lower_Fact_Owner.Data.all;
            Value_Term_Owner : constant Terms.Owner :=
              Terms.Create (Value_Total);
            Value_Term : Terms.Elements renames Value_Term_Owner.Data.all;
            Value_Upper_Owner : constant Highs.Owner :=
              Highs.Create (Value_Total);
            Value_Upper : Highs.Elements renames Value_Upper_Owner.Data.all;
            --  A checked x - k, for a constant k above zero, that did not
            --  trap is below x.
            Under_Owner : constant Values.Owner :=
              Values.Create (Value_Total);
            Under : Values.Elements renames Under_Owner.Data.all;
            Stored_Here_Owner : constant Flags.Owner :=
              Flags.Create (Slot_Total);
            Stored_Here : Flags.Elements renames Stored_Here_Owner.Data.all;
            Stored_List_Owner : constant Counts.Owner :=
              Counts.Create (Slot_Total);
            Stored_List : Counts.Elements renames Stored_List_Owner.Data.all;
            Stored_Count : Natural := 0;
            --  The value the last store in the block being walked wrote
            --  to each slot Stored_List names.
            Last_Stored_Owner : constant Values.Owner :=
              Values.Create (Slot_Total);
            Last_Stored : Values.Elements renames Last_Stored_Owner.Data.all;
            --  The least static length an index has passed in this block.
            Checked_Below_Owner : constant Numbers.Owner :=
              Numbers.Create (Value_Total);
            Checked_Below : Numbers.Elements renames
              Checked_Below_Owner.Data.all;
            Checked_List_Owner : constant Counts.Owner :=
              Counts.Create (Value_Total);
            Checked_List : Counts.Elements renames
              Checked_List_Owner.Data.all;
            Checked_Count : Natural := 0;
            --  D2207: the least a value can be by what produced it, and the
            --  counted slot that bound rests on, if any.
            Value_Lower_Owner : constant Lows.Owner :=
              Lows.Create (Value_Total);
            Value_Lower : Lows.Elements renames Value_Lower_Owner.Data.all;
            Lower_Source_Owner : constant Slot_Lists.Owner :=
              Slot_Lists.Create (Value_Total);
            Lower_Source : Slot_Lists.Elements renames
              Lower_Source_Owner.Data.all;
            --  D2207: an eligible slot stored twice, once with a first value
            --  and once with its own content plus a constant k >= 0, is
            --  counted: it is never below its first value's least, provided
            --  the step does not wrap.  Proofs resting on that are applied
            --  once the walk has seen the step and shown it cannot wrap.
            First_Store_Owner : constant Values.Owner :=
              Values.Create (Slot_Total);
            First_Store : Values.Elements renames First_Store_Owner.Data.all;
            Step_Store_Owner : constant Values.Owner :=
              Values.Create (Slot_Total);
            Step_Store : Values.Elements renames Step_Store_Owner.Data.all;
            Counted_Owner : constant Flags.Owner := Flags.Create (Slot_Total);
            Counted : Flags.Elements renames Counted_Owner.Data.all;
            Counted_Low_Owner : constant Lows.Owner :=
              Lows.Create (Slot_Total);
            Counted_Low : Lows.Elements renames Counted_Low_Owner.Data.all;
            Started_Owner : constant Flags.Owner := Flags.Create (Slot_Total);
            Started : Flags.Elements renames Started_Owner.Data.all;
            Step_Holds_Owner : constant Flags.Owner :=
              Flags.Create (Slot_Total);
            Step_Holds : Flags.Elements renames Step_Holds_Owner.Data.all;
            --  D2491: a counted slot whose step is its own content less a
            --  constant counts down: it is never above its first value,
            --  which Down_Term names when a term the whole routine holds
            --  does, a constant or a part nothing writes.
            Down_Owner : constant Flags.Owner := Flags.Create (Slot_Total);
            Down : Flags.Elements renames Down_Owner.Data.all;
            Down_Term_Owner : constant Terms.Owner :=
              Terms.Create (Slot_Total);
            Down_Term : Terms.Elements renames Down_Term_Owner.Data.all;
            --  D2817: a counted slot B that some other counted slot A
            --  bounds, B <= A, wherever a load of B precedes B's step in
            --  the step's block.  Both are first stored in one block F,
            --  B's first value is a constant at most A's, A steps by at
            --  least B's step, and every way from B's step back to it
            --  passes F or A's step: `index` counted by a condition inside
            --  `for at in 0..<n` never passes `at`.  The bound rests on A's
            --  step not wrapping, which the walk learns at that step.
            Partner_Owner : constant Slot_Lists.Owner :=
              Slot_Lists.Create (Slot_Total);
            Partner : Slot_Lists.Elements renames Partner_Owner.Data.all;
            --  The counted slot whose least the current question rested on,
            --  and whether it rested on two.
            Consulted : Slot_Id := No_Slot;
            Consulted_Two : Boolean := False;
            type Pending_Proof is record
               Value : Value_Id := No_Value;
               Slot : Slot_Id := No_Slot;
            end record;
            package Pending_Vectors is new Ada.Containers.Vectors
              (Index_Type => Positive, Element_Type => Pending_Proof);
            Pending : Pending_Vectors.Vector;
            --  D4740: a parameter's content is its argument until a store,
            --  so what the routine stores into it says nothing of it.
            Parameter_Owner : constant Flags.Owner :=
              Flags.Create (Slot_Total);
            Parameter : Flags.Elements renames Parameter_Owner.Data.all;
            --  D4740: the most an eligible slot stored once, or a part of a
            --  frozen slot, can hold because it is a slice's length.
            Slot_Length_Owner : constant Highs.Owner :=
              Highs.Create (Slot_Total);
            Slot_Length : Highs.Elements renames Slot_Length_Owner.Data.all;
            type Fixed_Length is record
               Slot : Slot_Id := No_Slot;
               Part : Natural := 0;
               Most : Integer_Value := Integer_Value'Last;
            end record;
            package Fixed_Length_Vectors is new Ada.Containers.Vectors
              (Index_Type => Positive, Element_Type => Fixed_Length);
            Fixed_Lengths : Fixed_Length_Vectors.Vector;
            --  D4741: the least and greatest of the values every store of
            --  an eligible slot that is no parameter wrote, over the stores
            --  the walk has seen; a load reads one of them once it has seen
            --  them all.
            Stores_Seen_Owner : constant Counts.Owner :=
              Counts.Create (Slot_Total);
            Stores_Seen : Counts.Elements renames Stores_Seen_Owner.Data.all;
            Stored_High_Owner : constant Lows.Owner :=
              Lows.Create (Slot_Total);
            Stored_High : Lows.Elements renames Stored_High_Owner.Data.all;
            Stored_Low_Owner : constant Highs.Owner :=
              Highs.Create (Slot_Total);
            Stored_Low : Highs.Elements renames Stored_Low_Owner.Data.all;
            --  D4741: the same from what each stored value is made of
            --  alone, before the walk, for a load the walk reaches before
            --  some store: an `if` expression's join before its arms.
            Shaped_High_Owner : constant Lows.Owner :=
              Lows.Create (Slot_Total);
            Shaped_High : Lows.Elements renames Shaped_High_Owner.Data.all;
            Shaped_Low_Owner : constant Highs.Owner :=
              Highs.Create (Slot_Total);
            Shaped_Low : Highs.Elements renames Shaped_Low_Owner.Data.all;

            type Undo_Entry is record
               Slot : Slot_Id := No_Slot;
               Upper : Boolean := False;
               Previous : Bound;
            end record;
            package Undo_Vectors is new Ada.Containers.Vectors
              (Index_Type => Positive, Element_Type => Undo_Entry);
            type Scope_Entry is record
               Last : Natural := 0;
               Mark : Natural := 0;
            end record;
            package Scope_Vectors is new Ada.Containers.Vectors
              (Index_Type => Positive, Element_Type => Scope_Entry);
            Undo : Undo_Vectors.Vector;
            Scopes : Scope_Vectors.Vector;
            --  D4745: the facts a call that returns only when its argument
            --  is true left in this block, on terms that name one value
            --  through the routine, which hold in the block's subtree.
            package Relation_Vectors is new Ada.Containers.Vectors
              (Index_Type => Positive, Element_Type => Relation);
            Call_Facts : Relation_Vectors.Vector;

            function Code_In (Block : Positive; Index : Positive)
              return Value_Id
              is (Value_Id (Into.Blocks.Element
                    (Held.Blocks.First + Block).First_Value
                  - Held.Values.First + Index));

            function Length_Of (Block : Positive) return Natural
              is (Into.Blocks.Element (Held.Blocks.First + Block).Values);

            function Slot_Of (Slot : Slot_Id) return Slot_Record
              is (Into.Slots.Element (Held.Slots.First + Positive (Slot)));

            procedure Undo_To (Mark : Natural);
            procedure Undo_To (Mark : Natural) is
            begin
               while Natural (Undo.Length) > Mark loop
                  declare
                     Last : constant Undo_Entry := Undo.Last_Element;
                  begin
                     if Last.Upper then
                        Upper_Fact (Positive (Last.Slot)) := Last.Previous;
                     else
                        Lower_Fact (Positive (Last.Slot)) := Last.Previous;
                     end if;
                     Undo.Delete_Last;
                  end;
               end loop;
            end Undo_To;

            procedure Set
              (Slot : Slot_Id; Upper : Boolean; Value : Bound);
            procedure Set
              (Slot : Slot_Id; Upper : Boolean; Value : Bound) is
            begin
               Undo.Append
                 (Undo_Entry'(Slot => Slot, Upper => Upper,
                              Previous =>
                                (if Upper then Upper_Fact (Positive (Slot))
                                 else Lower_Fact (Positive (Slot)))));
               if Upper then
                  Upper_Fact (Positive (Slot)) := Value;
               else
                  Lower_Fact (Positive (Slot)) := Value;
               end if;
            end Set;

            --  Each store reaches at most two positions, one a successor.
            Bad_Owner : constant Counts.Owner :=
              Counts.Create (2 * Value_Total);
            Bad : Counts.Elements renames Bad_Owner.Data.all;

            --  Whether no store to this slot can reach a use below Block
            --  without passing Block again.
            function Holds_Below (Slot : Slot_Id; Block : Block_Id)
              return Boolean;
            function Holds_Below (Slot : Slot_Id; Block : Block_Id)
              return Boolean
            is
               Low : Positive := Bad_First (Positive (Slot));
               High : Natural := Bad_First (Positive (Slot) + 1) - 1;
               From : constant Natural := Dominance.Position (Tree, Block);
               Upto : constant Natural := Dominance.Last_Below (Tree, Block);
            begin
               --  The first recorded position at or after From.
               while Low <= High loop
                  declare
                     Middle : constant Positive := (Low + High) / 2;
                  begin
                     if Bad (Middle) < From then
                        Low := Middle + 1;
                     else
                        High := Middle - 1;
                     end if;
                  end;
               end loop;
               return Low >= Bad_First (Positive (Slot) + 1)
                 or else Bad (Low) > Upto;
            end Holds_Below;

            function Holds_Below (Fact : Relation; Block : Block_Id)
              return Boolean
              is ((Fact.Left.Kind /= Entry_Term
                   or else Holds_Below (Fact.Left.Slot, Block))
                  and then (Fact.Right.Kind /= Entry_Term
                    or else Holds_Below (Fact.Right.Slot, Block)));

            procedure Assume (Fact : Relation);
            procedure Assume (Fact : Relation) is
            begin
               if not Fact.Present then
                  return;
               end if;
               if Subject (Fact.Left) /= No_Slot then
                  Set (Subject (Fact.Left), True,
                       (Present => True, Limit => Fact.Right,
                        Strict => Fact.Strict));
               end if;
               if Subject (Fact.Right) /= No_Slot then
                  Set (Subject (Fact.Right), False,
                       (Present => True, Limit => Fact.Left,
                        Strict => Fact.Strict));
               end if;
            end Assume;

            function Kind_Of (Value : Value_Id) return Landin.Types.Type_Kind
              is (Code_At (Value).Result);

            function Unsigned (Value : Value_Id) return Boolean
              is (Kind_Of (Value) in Landin.Types.Integer_Name
                  and then not Landin.Types.Is_Signed
                    (Landin.Types.Integer_Name (Kind_Of (Value))));

            function Type_Low (Value : Value_Id) return Integer_Value
              is (Lowest (Landin.Types.Integer_Name (Kind_Of (Value)), Facts));

            function Type_High (Value : Value_Id) return Integer_Value
              is (Highest
                    (Landin.Types.Integer_Name (Kind_Of (Value)), Facts));

            --  D4741: the least and greatest an integer value can be by
            --  what it is made of alone, a few steps down: a constant, a
            --  conversion, a negation or a mask; any other value by its
            --  type.
            procedure Shaped
              (Value : Value_Id; Depth : Natural;
               Low, High : out Integer_Value);
            procedure Shaped
              (Value : Value_Id; Depth : Natural;
               Low, High : out Integer_Value)
            is
               Code : constant Code_Ref := Code_At (Value);
               Below_Low, Below_High : Integer_Value;
            begin
               Low := Type_Low (Value);
               High := Type_High (Value);
               if Depth = 0 then
                  return;
               end if;
               case Code.Op is
                  when Number =>
                     if Plain (Code) then
                        Low := Numeric (Value);
                        High := Low;
                     end if;
                  when Conversion =>
                     if Kind_Of (Operand (Code, 1))
                       in Landin.Types.Integer_Name
                     then
                        Shaped (Operand (Code, 1), Depth - 1,
                                Below_Low, Below_High);
                        if not Code.Unchecked
                          or else (Below_Low >= Low
                                   and then Below_High <= High)
                        then
                           Low := Integer_Value'Max (Low, Below_Low);
                           High := Integer_Value'Min (High, Below_High);
                        end if;
                     end if;
                  when Negation =>
                     if Code.Args = 1 then
                        Shaped (Operand (Code, 1), Depth - 1,
                                Below_Low, Below_High);
                        if not Code.Unchecked
                          or else (-Below_High >= Low
                                   and then -Below_Low <= High)
                        then
                           Low := Integer_Value'Max (Low, -Below_High);
                           High := Integer_Value'Min (High, -Below_Low);
                        end if;
                     end if;
                  when Bitwise_And =>
                     if Code.Args = 2 and then Low = 0 then
                        Shaped (Operand (Code, 1), Depth - 1,
                                Below_Low, Below_High);
                        High := Integer_Value'Min (High, Below_High);
                        Shaped (Operand (Code, 2), Depth - 1,
                                Below_Low, Below_High);
                        High := Integer_Value'Min (High, Below_High);
                     end if;
                  when others =>
                     null;
               end case;
            end Shaped;

            --  Whether an eligible slot holds the one value its one store
            --  wrote wherever Block is: no parameter, whose argument it
            --  holds before any store, and the store strictly dominates.
            function Settled (Slot : Slot_Id; Block : Block_Id)
              return Boolean
              is (not Parameter (Positive (Slot))
                  and then Store_Total (Positive (Slot)) = 1
                  and then Dominance.Strictly_Dominates
                    (Tree, Block_Id (Store_Block (Positive (Slot))), Block));

            --  D4740: the most the value a term names can be in Block, or
            --  Otherwise when nothing is known: a constant, a part of a
            --  frozen slot that is a slice's length, or the one value an
            --  eligible slot stored once holds where that store has run.
            function Term_High
              (Of_Term : Term; Block : Block_Id; Otherwise : Integer_Value)
              return Integer_Value;
            function Term_High
              (Of_Term : Term; Block : Block_Id; Otherwise : Integer_Value)
              return Integer_Value is
            begin
               case Of_Term.Kind is
                  when Constant_Term =>
                     return Of_Term.Number;
                  when Fixed_Term =>
                     for Known of Fixed_Lengths loop
                        if Known.Slot = Of_Term.Slot
                          and then Known.Part = Of_Term.Part
                        then
                           return Integer_Value'Min (Otherwise, Known.Most);
                        end if;
                     end loop;
                     return Otherwise;
                  when Entry_Term =>
                     if Settled (Of_Term.Slot, Block) then
                        return Integer_Value'Min
                          (Otherwise,
                           Integer_Value'Min
                             (Single_Upper (Positive (Of_Term.Slot)),
                              Slot_Length (Positive (Of_Term.Slot))));
                     end if;
                     return Otherwise;
                  when No_Term =>
                     return Otherwise;
               end case;
            end Term_High;

            --  The greatest and least a value can be: its type's range
            --  narrowed by what produced it and by the facts on its slot.
            --  A contradictory comparison can enter an impossible branch.
            --  Keep its numeric bounds inside the type rather than forming
            --  a negative unsigned upper bound or stepping past u64'Last.
            --  This pass need not prove that the branch is unreachable.
            function Upper_Of (Value : Value_Id) return Integer_Value;
            function Upper_Of (Value : Value_Id) return Integer_Value is
               Result : Integer_Value := Value_Upper (Positive (Value));
               Slot : constant Slot_Id :=
                 Subject (Value_Term (Positive (Value)));
            begin
               if Slot /= No_Slot and then Upper_Fact (Positive (Slot)).Present
               then
                  declare
                     Fact : constant Bound := Upper_Fact (Positive (Slot));
                     Limit : constant Integer_Value :=
                       Term_High (Fact.Limit, Code_At (Value).In_Block,
                                  Type_High (Value));
                  begin
                     Result := Integer_Value'Min
                       (Result,
                        (if Fact.Strict and then Limit > Type_Low (Value)
                         then Limit - 1 else Limit));
                  end;
               end if;
               --  D2816: an index this block's bounds check has passed is
               --  below the length it was checked against, and so is every
               --  value of its class, the same index loaded again: `line
               --  [width] = c` then `inc width` cannot carry.
               if Unsigned (Value) then
                  declare
                     Checked : constant Integer_Value :=
                       Checked_Below (Positive (Class (Positive (Value))));
                  begin
                     if Checked > 0 then
                        Result := Integer_Value'Min (Result, Checked - 1);
                     end if;
                  end;
               end if;
               return Integer_Value'Max (Type_Low (Value), Result);
            end Upper_Of;

            --  Counted False leaves out a least that rests on a counted
            --  slot's step, which holds only once the walk has seen it.
            function Lower_Of
              (Value : Value_Id; Counted : Boolean := True)
              return Integer_Value;
            function Lower_Of
              (Value : Value_Id; Counted : Boolean := True)
              return Integer_Value is
               Produced : constant Integer_Value :=
                 Value_Lower (Positive (Value));
               Result : Integer_Value :=
                 (if Value_Term (Positive (Value)).Kind = Constant_Term
                  then Value_Term (Positive (Value)).Number
                  else Type_Low (Value));
               Slot : constant Slot_Id :=
                 Subject (Value_Term (Positive (Value)));
            begin
               if Slot /= No_Slot and then Lower_Fact (Positive (Slot)).Present
               then
                  declare
                     Fact : constant Bound := Lower_Fact (Positive (Slot));
                     Limit : constant Integer_Value :=
                       (if Fact.Limit.Kind = Constant_Term
                        then Fact.Limit.Number else Type_Low (Value));
                  begin
                     Result := Integer_Value'Max
                       (Result,
                        (if Fact.Strict and then Limit < Type_High (Value)
                         then Limit + 1 else Limit));
                  end;
               end if;
               if Produced > Result
                 and then (Counted
                           or else Lower_Source (Positive (Value)) = No_Slot)
               then
                  Result := Produced;
                  declare
                     Source : constant Slot_Id :=
                       Lower_Source (Positive (Value));
                  begin
                     if Source = No_Slot then
                        null;
                     elsif Consulted = No_Slot then
                        Consulted := Source;
                     elsif Consulted /= Source then
                        Consulted_Two := True;
                     end if;
                  end;
               end if;
               return Integer_Value'Min (Type_High (Value), Result);
            end Lower_Of;

            --  Left < Right: a fact naming Right, or two bounds apart.
            --  Block is the block the question is asked in.
            function Below (Left, Right : Value_Id; Block : Positive)
              return Boolean;
            function Below (Left, Right : Value_Id; Block : Positive)
              return Boolean
            is
               Slot : constant Slot_Id :=
                 Subject (Value_Term (Positive (Left)));
            begin
               if Slot /= No_Slot and then Upper_Fact (Positive (Slot)).Present
                 and then Upper_Fact (Positive (Slot)).Strict
                 and then Same_Term (Upper_Fact (Positive (Slot)).Limit,
                                     Value_Term (Positive (Right)))
               then
                  return True;
               end if;
               --  D2109: Left is at most a slot's content, and the slot's
               --  one store, which strictly dominates Block, wrote a checked
               --  x - k that did not trap, with x Right's fixed term: `for
               --  at in a..<lenof s - 1` indexing s[at].  A fact on the
               --  slot that held across the store would have been dropped,
               --  since the store lies below the comparison (Holds_Below),
               --  so the content the fact names is the one stored.
               if Slot /= No_Slot and then Upper_Fact (Positive (Slot)).Present
                 and then Upper_Fact (Positive (Slot)).Limit.Kind = Entry_Term
               then
                  declare
                     Limit_Slot : constant Positive :=
                       Positive (Upper_Fact (Positive (Slot)).Limit.Slot);
                     Above : constant Value_Id := Single_Under (Limit_Slot);
                  begin
                     if Above /= No_Value
                       and then Store_Total (Limit_Slot) = 1
                       and then Dominance.Strictly_Dominates
                         (Tree, Block_Id (Store_Block (Limit_Slot)),
                          Block_Id (Block))
                       and then Value_Term (Positive (Above)).Kind
                         in Constant_Term | Fixed_Term
                       and then Same_Term (Value_Term (Positive (Above)),
                                           Value_Term (Positive (Right)))
                     then
                        return True;
                     end if;
                  end;
               end if;
               declare
                  Above : constant Value_Id := Under (Positive (Left));
               begin
                  if Above /= No_Value
                    and then (Class (Positive (Above))
                                = Class (Positive (Right))
                              or else Same_Term
                                (Value_Term (Positive (Above)),
                                 Value_Term (Positive (Right))))
                  then
                     return True;
                  end if;
                  --  D2491: Left is below a load of a slot counting down
                  --  from Right, `while at > 0 do dec at` reading s[at]
                  --  from `at = lenof s`: the load is at most the first
                  --  value wherever the first store strictly dominates it,
                  --  provided the step cannot wrap, which the walk learns
                  --  at the step.
                  if Above /= No_Value and then Code_At (Above).Op = Load
                    and then Code_At (Above).Slot /= No_Slot
                  then
                     declare
                        S : constant Positive :=
                          Positive (Code_At (Above).Slot);
                     begin
                        if Counted (S) and then Down (S) and then Started (S)
                          and then Same_Term
                            (Down_Term (S), Value_Term (Positive (Right)))
                          and then Dominance.Strictly_Dominates
                            (Tree, Code_At (First_Store (S)).In_Block,
                             Code_At (Above).In_Block)
                        then
                           if Consulted = No_Slot then
                              Consulted := Slot_Id (S);
                           elsif Consulted /= Slot_Id (S) then
                              Consulted_Two := True;
                           end if;
                           return True;
                        end if;
                     end;
                  end if;
               end;
               return Upper_Of (Left) < Lower_Of (Right);
            end Below;

            --  D2817: the most Value can be by its partner's content, when
            --  it is a load of a slot B that Partner bounds and precedes
            --  B's step in that step's block, which is Block; otherwise
            --  its type's greatest.  The answer rests on the partner.
            function Partner_High (Value : Value_Id; Block : Positive)
              return Integer_Value;
            function Partner_High (Value : Value_Id; Block : Positive)
              return Integer_Value
            is
               Code : constant Code_Ref := Code_At (Value);
               B : Positive;
               A : Slot_Id;
            begin
               if Code.Op /= Load or else Code.Slot = No_Slot
                 or else Code.Result not in Landin.Types.Integer_Name
               then
                  return Type_High (Value);
               end if;
               B := Positive (Code.Slot);
               A := Partner (B);
               if A = No_Slot or else Code.In_Block /= Block_Id (Block)
                 or else Code_At (Step_Store (B)).In_Block /= Code.In_Block
                 or else Value > Step_Store (B)
                 or else Stored_Here (Positive (A))
               then
                  return Type_High (Value);
               end if;
               if Consulted = No_Slot then
                  Consulted := A;
               elsif Consulted /= A then
                  Consulted_Two := True;
               end if;
               declare
                  Fact : constant Bound := Upper_Fact (Positive (A));
                  Limit : constant Integer_Value :=
                    (if Fact.Present and then Fact.Limit.Kind = Constant_Term
                     then Fact.Limit.Number else Type_High (Value));
               begin
                  if not Fact.Present then
                     return Type_High (Value);
                  end if;
                  return Integer_Value'Max
                    (Type_Low (Value),
                     Integer_Value'Min
                       (Type_High (Value),
                        (if Fact.Strict and then Limit > Type_Low (Value)
                         then Limit - 1 else Limit)));
               end;
            end Partner_High;

            --  D4742: an unsigned Y is at most X: it is X, or X masked,
            --  shifted right, divided or reduced, none of which makes an
            --  unsigned value larger, to a few steps.
            function Not_Above (Y, X : Value_Id; Depth : Natural)
              return Boolean;
            function Not_Above (Y, X : Value_Id; Depth : Natural)
              return Boolean
            is
               Code : constant Code_Ref := Code_At (Y);
            begin
               if Class (Positive (Y)) = Class (Positive (X))
                 or else Same_Term (Value_Term (Positive (Y)),
                                    Value_Term (Positive (X)))
               then
                  return True;
               elsif Depth = 0 or else Code.Args /= 2
                 or else Kind_Of (Y) /= Kind_Of (X) or else not Unsigned (Y)
               then
                  return False;
               end if;
               case Code.Op is
                  when Bitwise_And =>
                     return Not_Above (Operand (Code, 1), X, Depth - 1)
                       or else Not_Above (Operand (Code, 2), X, Depth - 1);
                  when Shift_Right | Divide | Remainder =>
                     return Not_Above (Operand (Code, 1), X, Depth - 1);
                  when others =>
                     return False;
               end case;
            end Not_Above;

            --  D4740: the least and greatest an integer +, -, * or unary -
            --  can give over its operands' bounds, whether the host held
            --  them (Exact), and whether they lie within its type, so that
            --  the operation cannot overflow (Fits).  Counted as Lower_Of.
            procedure Operation_Bounds
              (Code : Instruction; V : Value_Id; Counted : Boolean;
               Low, High : out Integer_Value; Exact, Fits : out Boolean);
            procedure Operation_Bounds
              (Code : Instruction; V : Value_Id; Counted : Boolean;
               Low, High : out Integer_Value; Exact, Fits : out Boolean)
            is
               function Integer (X : Value_Id) return Boolean
                 is (Kind_Of (X) in Landin.Types.Integer_Name);
            begin
               Low := 0;
               High := 0;
               Exact := False;
               Fits := False;
               if Code.Result not in Landin.Types.Integer_Name then
                  return;
               elsif Code.Op = Negation and then Code.Args = 1
                 and then Integer (Operand (Code, 1))
               then
                  Low := -Upper_Of (Operand (Code, 1));
                  High := -Lower_Of (Operand (Code, 1), Counted);
                  Exact := True;
               elsif Code.Op in Add | Subtract | Multiply
                 and then Code.Args = 2
                 and then Integer (Operand (Code, 1))
                 and then Integer (Operand (Code, 2))
               then
                  declare
                     Left_Low : constant Integer_Value :=
                       Lower_Of (Operand (Code, 1), Counted);
                     Right_Low : constant Integer_Value :=
                       Lower_Of (Operand (Code, 2), Counted);
                  begin
                     Span (Code.Op,
                           Left_Low, Upper_Of (Operand (Code, 1)),
                           Right_Low, Upper_Of (Operand (Code, 2)),
                           Low, High, Exact);
                  end;
               else
                  return;
               end if;
               Fits := Exact and then Low >= Type_Low (V)
                 and then High <= Type_High (V);
               if not Fits and then Code.Op = Subtract and then Unsigned (V)
                 and then Not_Above (Operand (Code, 2), Operand (Code, 1), 4)
               then
                  Low := 0;
                  High := Upper_Of (Operand (Code, 1));
                  Exact := True;
                  Fits := True;
               end if;
            end Operation_Bounds;

            --  [0520]'s static length of the array an element operation
            --  indexes, or zero when it reaches through a field, a path or
            --  a variant case, which this proof does not follow.
            function Static_Length (Code : Instruction) return Integer_Value;
            function Static_Length (Code : Instruction) return Integer_Value
            is
               function Of_Slot (Slot : Slot_Id) return Integer_Value
                 is (if Slot_Of (Slot).Addressed
                     then (if Slot_Of (Slot).Element.Kind = Array_Field_Shape
                           then Integer_Value (Slot_Of (Slot).Element.Length)
                           else 0)
                     elsif Slot_Of (Slot).Array_Shape
                     then Integer_Value (Slot_Of (Slot).Length)
                     else 0);

               function Of_Datum (Datum : Item_Id) return Integer_Value
                 is (if Into.Items.Element (Positive (Datum)).Result
                       = Landin.Types.Fixed_Array
                     then Integer_Value
                       (Into.Items.Element (Positive (Datum)).Length)
                     else 0);
            begin
               if Code.Element_Field /= 0 or else Code.Nested.Count /= 0
                 or else Code.Variant_Case /= 0
                 or else Code.Variant_Payload_Field /= 0
               then
                  return 0;
               end if;
               case Code.Op is
                  when Load_Element | Store_Element =>
                     return (if Code.Slot /= No_Slot then Of_Slot (Code.Slot)
                             else Of_Datum (Code.Named));
                  when Storage_Address =>
                     if not Code.Indexed_Address then
                        return 0;
                     end if;
                     case Code.Destination.Kind is
                        when Frame_Slot =>
                           return Of_Slot (Code.Destination.Slot);
                        when Runtime_Address =>
                           return Of_Slot (Code.Destination.Address);
                        when Module_Datum =>
                           return Of_Datum (Code.Destination.Datum);
                     end case;
                  when others =>
                     return 0;
               end case;
            end Static_Length;

            --  The relations a comparison Op of Left and Right says when it
            --  Holds, or when it does not; Unsigned_Zero when the operands
            --  are unsigned, so that a value other than zero is above it.
            function Relations_Of
              (Op : Opcode; Holds : Boolean; Left, Right : Term;
               Unsigned_Zero : Boolean) return Edge_Relations;
            function Relations_Of
              (Op : Opcode; Holds : Boolean; Left, Right : Term;
               Unsigned_Zero : Boolean) return Edge_Relations
            is
               Zero : constant Term :=
                 (Kind => Constant_Term, Number => 0, others => <>);
               Facts_Here : Edge_Relations;
               --  Not holding, a < b is b <= a, and so on.
               Effective : constant Opcode :=
                 (if Holds then Op
                  else (case Op is
                           when Less_Than => Greater_Or_Equal,
                           when Less_Or_Equal => Greater_Than,
                           when Greater_Than => Less_Or_Equal,
                           when Greater_Or_Equal => Less_Than,
                           when Equal_To => Not_Equal_To,
                           when others => Equal_To));

               function Fact (Left, Right : Term; Strict : Boolean)
                 return Relation
                 is ((Present => True, Left => Left, Right => Right,
                      Strict => Strict));
            begin
               case Effective is
                  when Less_Than =>
                     Facts_Here.First := Fact (Left, Right, True);
                  when Less_Or_Equal =>
                     Facts_Here.First := Fact (Left, Right, False);
                  when Greater_Than =>
                     Facts_Here.First := Fact (Right, Left, True);
                  when Greater_Or_Equal =>
                     Facts_Here.First := Fact (Right, Left, False);
                  when Equal_To =>
                     Facts_Here.First := Fact (Left, Right, False);
                     Facts_Here.Second := Fact (Right, Left, False);
                  when others =>
                     --  Unsigned, a value other than zero is above it.
                     if Unsigned_Zero and then Same_Term (Right, Zero) then
                        Facts_Here.First := Fact (Zero, Left, True);
                     elsif Unsigned_Zero and then Same_Term (Left, Zero) then
                        Facts_Here.First := Fact (Zero, Right, True);
                     end if;
               end case;
               return Facts_Here;
            end Relations_Of;

            --  The relations a plain integer comparison Test says when it
            --  Holds, over its operands' terms as Current gives them.
            function Comparison_Relations
              (Test : Instruction; Holds : Boolean;
               Current : not null access function (Of_Term : Term)
                 return Term)
              return Edge_Relations;
            function Comparison_Relations
              (Test : Instruction; Holds : Boolean;
               Current : not null access function (Of_Term : Term)
                 return Term)
              return Edge_Relations
            is
               A, B : Value_Id;
            begin
               if Test.Op not in Comparison_Kind or else not Plain (Test)
                 or else Test.Args /= 2
               then
                  return (others => <>);
               end if;
               A := Operand (Test, 1);
               B := Operand (Test, 2);
               if Kind_Of (A) not in Landin.Types.Integer_Name
                 or else Kind_Of (B) /= Kind_Of (A)
               then
                  return (others => <>);
               end if;
               return Relations_Of
                 (Test.Op, Holds,
                  Current (Value_Term (Positive (A))),
                  Current (Value_Term (Positive (B))),
                  Unsigned (A));
            end Comparison_Relations;

            --  The relations the branch ending Block proves on one edge.
            procedure Note_Edges (Block : Positive);
            procedure Note_Edges (Block : Positive) is
               Last : constant Code_Ref :=
                 Code_At (Code_In (Block, Length_Of (Block)));

               --  A term a store in this block has overtaken says nothing
               --  about the slot's content on the way out.
               function Current (Of_Term : Term) return Term
                 is (if Of_Term.Kind = Entry_Term
                       and then Stored_Here (Positive (Of_Term.Slot))
                     then (others => <>) else Of_Term);

               --  D5920: a value this block stored last into an eligible
               --  slot is that slot's content on the way out, which the
               --  block entered next names, though the value itself is a
               --  read no term follows: `n: usize = lenof h.items` then
               --  `if i < n`, the load of n forwarded to the read.
               function Leaving (Value : Value_Id) return Term;
               function Leaving (Value : Value_Id) return Term is
                  Here : constant Term :=
                    Current (Value_Term (Positive (Value)));
               begin
                  if Here.Kind = No_Term then
                     for Index_At in 1 .. Stored_Count loop
                        if Last_Stored (Stored_List (Index_At)) = Value then
                           return (Kind => Entry_Term,
                                   Slot => Slot_Id (Stored_List (Index_At)),
                                   others => <>);
                        end if;
                     end loop;
                  end if;
                  return Here;
               end Leaving;

               function Leaving_Relations (Test : Instruction; Holds : Boolean)
                 return Edge_Relations;
               function Leaving_Relations (Test : Instruction; Holds : Boolean)
                 return Edge_Relations
               is
                  A, B : Value_Id;
               begin
                  if Test.Op not in Comparison_Kind or else not Plain (Test)
                    or else Test.Args /= 2
                  then
                     return (others => <>);
                  end if;
                  A := Operand (Test, 1);
                  B := Operand (Test, 2);
                  if Kind_Of (A) not in Landin.Types.Integer_Name
                    or else Kind_Of (B) /= Kind_Of (A)
                  then
                     return (others => <>);
                  end if;
                  return Relations_Of
                    (Test.Op, Holds, Leaving (A), Leaving (B), Unsigned (A));
               end Leaving_Relations;

               procedure Record_Edge (Target : Block_Id; Holds : Boolean);
               procedure Record_Edge (Target : Block_Id; Holds : Boolean) is
               begin
                  --  The entry is also entered from the caller.
                  if Incoming (Positive (Target)) /= 1
                    or else Target = First_Block
                  then
                     return;
                  end if;
                  Edge (Positive (Target)) := Leaving_Relations
                    (Code_At (Operand (Last, 1)), Holds);
               end Record_Edge;
            begin
               if Last.Op /= Branch or else Last.Target = Last.Alternative
               then
                  return;
               end if;
               Record_Edge (Last.Target, True);
               Record_Edge (Last.Alternative, False);
            end Note_Edges;

            --  D4745: what a call of a routine that returns only when one
            --  argument is true says once it has returned, in Block.  An
            --  argument that is a comparison says its relation.  One that
            --  is a bool slot loaded before any store to it in Block says
            --  what the one way into Block that can leave it true says:
            --  `require(a and b)` stores a's answer, branches on it, and
            --  stores b's only where a held, so the way past a's false
            --  edge carries false and the other carries a and b.
            procedure Note_Requirement (Block : Positive; Argument : Value_Id);
            procedure Note_Requirement (Block : Positive; Argument : Value_Id)
            is
               function As_Is (Of_Term : Term) return Term is (Of_Term);

               --  Only a term that names one value through the routine
               --  says anything after the paths have met.
               function Fixed (Of_Term : Term) return Term
                 is (if Of_Term.Kind in Constant_Term | Fixed_Term
                     then Of_Term else (others => <>));

               procedure Take (Facts_Here : Edge_Relations);
               procedure Take (Facts_Here : Edge_Relations) is
               begin
                  for Fact of Relation_Array'(Facts_Here.First,
                                              Facts_Here.Second)
                  loop
                     if Fact.Present and then Fact.Left.Kind /= No_Term
                       and then Fact.Right.Kind /= No_Term
                     then
                        Assume (Fact);
                        if Fact.Left.Kind in Constant_Term | Fixed_Term
                          and then Fact.Right.Kind in Constant_Term
                                                    | Fixed_Term
                        then
                           Call_Facts.Append (Fact);
                        end if;
                     end if;
                  end loop;
               end Take;

               Code : constant Code_Ref := Code_At (Argument);
               Way : Block_Id := No_Block;
               Way_Value : Value_Id := No_Value;
               Edge_At : Natural;
            begin
               if Code.Op in Comparison_Kind then
                  Take (Comparison_Relations (Code, True, As_Is'Access));
                  return;
               end if;
               if Code.Op /= Load or else Code.Slot = No_Slot
                 or else not Eligible (Positive (Code.Slot))
                 or else Code.In_Block /= Block_Id (Block)
                 or else Stored_Here (Positive (Code.Slot))
                 or else Code.Result /= Landin.Types.Bool
               then
                  return;
               end if;
               Edge_At := Control_Flow.First_Predecessor
                 (Graph, Block_Id (Block));
               while Edge_At /= 0 loop
                  declare
                     From : constant Block_Id :=
                       Control_Flow.Predecessor (Graph, Edge_At);
                     Ending : constant Code_Ref :=
                       Code_At (Code_In (Positive (From),
                                         Length_Of (Positive (From))));
                     Stored : Value_Id := No_Value;
                     False_Here : Boolean := False;
                  begin
                     --  The last store to the slot in that block.
                     for Position in reverse 1 .. Length_Of (Positive (From))
                     loop
                        declare
                           At_Value : constant Value_Id :=
                             Code_In (Positive (From), Position);
                        begin
                           if Keep (Held.Values.First + Positive (At_Value))
                             and then Code_At (At_Value).Op = Store
                             and then Code_At (At_Value).Slot = Code.Slot
                           then
                              Stored := Operand (Code_At (At_Value), 1);
                              exit;
                           end if;
                        end;
                     end loop;
                     if Stored = No_Value then
                        return;
                     end if;
                     --  False on this way: the constant false, or the
                     --  condition the block branched on toward Block when
                     --  it did not hold.
                     False_Here :=
                       (Code_At (Stored).Op = Truth
                        and then not Code_At (Stored).Truth)
                       or else (Ending.Op = Branch
                                and then Operand (Ending, 1) = Stored
                                and then Ending.Alternative = Block_Id (Block)
                                and then Ending.Target /= Block_Id (Block));
                     if not False_Here then
                        if Way /= No_Block then
                           return;
                        end if;
                        Way := From;
                        Way_Value := Stored;
                     end if;
                     Edge_At := Control_Flow.Next_Predecessor (Graph, Edge_At);
                  end;
               end loop;
               if Way = No_Block then
                  return;
               end if;
               Take (Comparison_Relations
                       (Code_At (Way_Value), True, Fixed'Access));
               --  What held on the one way into that block.
               if Incoming (Positive (Way)) = 1 and then Way /= First_Block
               then
                  declare
                     Into_Way : constant Edge_Relations :=
                       Edge (Positive (Way));
                  begin
                     Take ((First => (Into_Way.First.Present,
                                      Fixed (Into_Way.First.Left),
                                      Fixed (Into_Way.First.Right),
                                      Into_Way.First.Strict),
                            Second => (Into_Way.Second.Present,
                                       Fixed (Into_Way.Second.Left),
                                       Fixed (Into_Way.Second.Right),
                                       Into_Way.Second.Strict)));
                  end;
               end if;
            end Note_Requirement;

            --  One instruction of a block being walked: what it is known
            --  to be, then whether its check is proved.
            procedure Visit (Block : Positive; V : Value_Id);
            procedure Visit (Block : Positive; V : Value_Id) is
               Code : Instruction := Code_At (V);
               Waived : constant Boolean := Code.Unchecked;
               Here : Term;
               Upper : Integer_Value := 0;
               Lower : Integer_Value := Integer_Value'First;
               Source : Slot_Id := No_Slot;
               Proved : Boolean := False;

               --  The constant operand of a two-operand V and the other,
               --  for x + k, k + x, x - k, x * k and k * x.
               Varying : Value_Id := No_Value;
               Amount : Integer_Value := 0;
            begin
               Consulted := No_Slot;
               Consulted_Two := False;
               if Code.Result in Landin.Types.Integer_Name then
                  Upper := Type_High (V);
                  if Code.Op in Add | Subtract | Multiply
                    and then Code.Args = 2
                  then
                     if Value_Term (Positive (Operand (Code, 2))).Kind
                       = Constant_Term
                     then
                        Varying := Operand (Code, 1);
                        Amount := Value_Term
                          (Positive (Operand (Code, 2))).Number;
                     elsif Code.Op /= Subtract
                       and then Value_Term (Positive (Operand (Code, 1))).Kind
                         = Constant_Term
                     then
                        Varying := Operand (Code, 2);
                        Amount := Value_Term
                          (Positive (Operand (Code, 1))).Number;
                     end if;
                  end if;
               end if;
               case Code.Op is
                  when Number =>
                     if Plain (Code)
                       and then Code.Result in Landin.Types.Integer_Name
                     then
                        Here := (Kind => Constant_Term,
                                 Number => Numeric (V), others => <>);
                        Upper := Numeric (V);
                     end if;
                  when Load =>
                     if Frozen (Positive (Code.Slot)) then
                        Here := (Kind => Fixed_Term, Slot => Code.Slot,
                                 others => <>);
                     elsif Eligible (Positive (Code.Slot))
                       and then not Stored_Here (Positive (Code.Slot))
                     then
                        Here := (Kind => Entry_Term, Slot => Code.Slot,
                                 others => <>);
                        --  The one store in the routine ran before every
                        --  block it strictly dominates.
                        if Store_Total (Positive (Code.Slot)) = 1
                          and then Dominance.Strictly_Dominates
                            (Tree,
                             Block_Id (Store_Block (Positive (Code.Slot))),
                             Block_Id (Block))
                        then
                           if Single_Term (Positive (Code.Slot)).Kind
                             in Constant_Term | Fixed_Term
                           then
                              Here := Single_Term (Positive (Code.Slot));
                           elsif Single_Term (Positive (Code.Slot)).Kind
                             = Entry_Term
                           then
                              --  D2368: the one store copied another
                              --  eligible slot stored once, whose store
                              --  ran before the copy: both hold that one
                              --  value wherever the copy's store
                              --  dominates, as `for i in 0..<lenof s`
                              --  keeps its end.
                              declare
                                 Copied : constant Positive := Positive
                                   (Single_Term (Positive (Code.Slot)).Slot);
                              begin
                                 if Store_Total (Copied) = 1
                                   and then Dominance.Strictly_Dominates
                                     (Tree, Block_Id (Store_Block (Copied)),
                                      Block_Id (Store_Block
                                        (Positive (Code.Slot))))
                                 then
                                    Here :=
                                      Single_Term (Positive (Code.Slot));
                                 end if;
                              end;
                           end if;
                           if Code.Result in Landin.Types.Integer_Name then
                              Upper := Integer_Value'Min
                                (Upper, Single_Upper (Positive (Code.Slot)));
                           end if;
                        end if;
                     end if;
                     --  D2207: every value a counted slot holds below its
                     --  first store is at least that store's.
                     if Code.Slot /= No_Slot
                       and then Counted (Positive (Code.Slot))
                       and then not Down (Positive (Code.Slot))
                       and then Started (Positive (Code.Slot))
                       and then Code.Result in Landin.Types.Integer_Name
                       and then Dominance.Strictly_Dominates
                         (Tree,
                          Code_At (First_Store (Positive (Code.Slot)))
                            .In_Block,
                          Block_Id (Block))
                     then
                        Lower := Counted_Low (Positive (Code.Slot));
                        Source := Code.Slot;
                     end if;
                     if Code.Slot /= No_Slot
                       and then Code.Result in Landin.Types.Integer_Name
                     then
                        declare
                           S : constant Positive := Positive (Code.Slot);
                        begin
                           --  D4740: a slice's length, or a slot holding
                           --  one, is at most the largest count of its
                           --  elements.
                           Upper := Term_High (Here, Block_Id (Block), Upper);
                           if Settled (Code.Slot, Block_Id (Block)) then
                              Upper := Integer_Value'Min
                                (Upper, Slot_Length (S));
                           end if;
                           --  D4741: once every store of the slot is seen,
                           --  a load reads one of the values they wrote.
                           if Eligible (S) and then not Parameter (S)
                             and then Store_Total (S) > 0
                             and then Stores_Seen (S) = Store_Total (S)
                           then
                              Upper := Integer_Value'Min
                                (Upper, Stored_High (S));
                              if Stored_Low (S) > Lower then
                                 Lower := Stored_Low (S);
                                 Source := No_Slot;
                              end if;
                           end if;
                           if Eligible (S) and then not Parameter (S)
                             and then Store_Total (S) > 0
                           then
                              Upper := Integer_Value'Min
                                (Upper, Shaped_High (S));
                              if Shaped_Low (S) > Lower then
                                 Lower := Shaped_Low (S);
                                 Source := No_Slot;
                              end if;
                           end if;
                        end;
                     end if;
                  when Load_Field =>
                     if Code.Slot /= No_Slot
                       and then Frozen (Positive (Code.Slot))
                       and then Plain (Code)
                       and then Code.Nested.Count = 0
                       and then Code.Source_Nested.Count = 0
                     then
                        Here := (Kind => Fixed_Term, Slot => Code.Slot,
                                 Part => Natural (Code.Part), others => <>);
                        if Code.Result in Landin.Types.Integer_Name then
                           Upper := Term_High
                             (Here, Block_Id (Block), Upper);
                        end if;
                     end if;
                  when Conversion =>
                     --  D4743: an integer converted from one whose bounds
                     --  the result's type holds keeps its value and so its
                     --  bounds, widening a signed value as much as an
                     --  unsigned one; a checked conversion that did not
                     --  trap holds a value both ranges hold.
                     if Code.Result in Landin.Types.Integer_Name
                       and then Kind_Of (Operand (Code, 1))
                         in Landin.Types.Integer_Name
                     then
                        declare
                           High : constant Integer_Value :=
                             Upper_Of (Operand (Code, 1));
                           Low : constant Integer_Value :=
                             Lower_Of (Operand (Code, 1));
                        begin
                           if not Waived
                             or else (Low >= Type_Low (V)
                                      and then High <= Type_High (V))
                           then
                              Upper := Integer_Value'Min (Upper, High);
                              Lower := Low;
                           end if;
                        end;
                     end if;
                  when Bitwise_And | Remainder | Divide | Shift_Right =>
                     if Unsigned (V) and then Code.Args = 2 then
                        declare
                           Left : constant Value_Id := Operand (Code, 1);
                           Right : constant Value_Id := Operand (Code, 2);
                           Constant_Right : constant Boolean :=
                             Value_Term (Positive (Right)).Kind
                               = Constant_Term;
                           Count : constant Integer_Value :=
                             Value_Term (Positive (Right)).Number;
                        begin
                           --  None of these makes an unsigned value larger
                           --  than its left operand.
                           Upper := Integer_Value'Min
                             (Upper, Upper_Of (Left));
                           if Code.Op = Bitwise_And then
                              Upper := Integer_Value'Min
                                (Upper, Upper_Of (Right));
                           elsif Code.Op = Remainder and then Constant_Right
                             and then Count > 0
                           then
                              Upper := Integer_Value'Min (Upper, Count - 1);
                           elsif Code.Op = Divide and then Constant_Right
                             and then Count > 0
                           then
                              --  D4743: a quotient by a constant.
                              Upper := Integer_Value'Min
                                (Upper, Upper_Of (Left) / Count);
                           elsif Code.Op = Shift_Right and then Constant_Right
                             and then Count in 0 .. 63
                           then
                              Upper := Integer_Value
                                (Interfaces.Shift_Right
                                   (Bits (Upper), Natural (Count)));
                           end if;
                        end;
                     elsif Code.Op = Divide and then Code.Args = 2
                       and then Code.Result in Landin.Types.Integer_Name
                       and then Value_Term
                         (Positive (Operand (Code, 2))).Kind = Constant_Term
                       and then Value_Term
                         (Positive (Operand (Code, 2))).Number > 0
                     then
                        --  D4743: a signed quotient by a constant above
                        --  zero truncates toward zero and keeps the order.
                        declare
                           Count : constant Integer_Value := Value_Term
                             (Positive (Operand (Code, 2))).Number;
                        begin
                           Upper := Integer_Value'Min
                             (Upper, Upper_Of (Operand (Code, 1)) / Count);
                           Lower := Lower_Of (Operand (Code, 1)) / Count;
                        end;
                     end if;
                  when Add | Subtract | Multiply | Negation =>
                     --  D2207, D4740: a checked operation that did not
                     --  trap lies within its operands' bounds combined,
                     --  and so does one [1120] waived when those bounds
                     --  leave it no room to wrap.
                     --  The greatest never rests on a counted slot's
                     --  least; the least may, and says so through
                     --  Consulted.
                     declare
                        Low, High : Integer_Value;
                        Exact, Fits : Boolean;
                        Saved : constant Slot_Id := Consulted;
                        Saved_Two : constant Boolean := Consulted_Two;
                     begin
                        Operation_Bounds
                          (Code, V, False, Low, High, Exact, Fits);
                        if Exact and then (Fits or else not Waived) then
                           Upper := Integer_Value'Min (Upper, High);
                           Lower := Low;
                        end if;
                        Operation_Bounds
                          (Code, V, True, Low, High, Exact, Fits);
                        if Exact and then (Fits or else not Waived)
                          and then Low > Lower
                        then
                           Lower := Low;
                        else
                           Consulted := Saved;
                           Consulted_Two := Saved_Two;
                        end if;
                     end;
                  when Store =>
                     if Code.Slot /= No_Slot
                       and then Counted (Positive (Code.Slot))
                     then
                        if First_Store (Positive (Code.Slot)) = V then
                           --  The counted slot's least, when it rests on no
                           --  other counted slot.
                           Counted_Low (Positive (Code.Slot)) :=
                             Lower_Of (Operand (Code, 1));
                           Started (Positive (Code.Slot)) :=
                             Consulted = No_Slot;
                           Down_Term (Positive (Code.Slot)) :=
                             (if Value_Term (Positive (Operand (Code, 1)))
                                   .Kind in Constant_Term | Fixed_Term
                              then Value_Term (Positive (Operand (Code, 1)))
                              else (others => <>));
                        elsif Step_Store (Positive (Code.Slot)) = V then
                           --  The step x + k cannot wrap: it is checked, so
                           --  traps first, or x's bound leaves room for k.
                           declare
                              Step : constant Value_Id := Operand (Code, 1);
                              Step_Code : constant Code_Ref :=
                                Code_At (Step);
                              Count : constant Value_Id :=
                                (if Code_At (Operand (Step_Code, 1)).Op = Load
                                 then Operand (Step_Code, 1)
                                 else Operand (Step_Code, 2));
                              Other : constant Value_Id :=
                                (if Count = Operand (Step_Code, 1)
                                 then Operand (Step_Code, 2)
                                 else Operand (Step_Code, 1));
                           begin
                              Step_Holds (Positive (Code.Slot)) :=
                                not Step_Code.Unchecked
                                or else
                                  (if Down (Positive (Code.Slot))
                                   then Lower_Of (Count)
                                     >= Type_Low (Step) + Numeric (Other)
                                   else Upper_Of (Count)
                                     <= Type_High (Step) - Numeric (Other));
                           end;
                        end if;
                        Consulted := No_Slot;
                        Consulted_Two := False;
                     end if;
                     if Eligible (Positive (Code.Slot)) then
                        if not Stored_Here (Positive (Code.Slot)) then
                           Stored_Here (Positive (Code.Slot)) := True;
                           Stored_Count := Stored_Count + 1;
                           Stored_List (Stored_Count) := Positive (Code.Slot);
                        end if;
                        Last_Stored (Positive (Code.Slot)) :=
                          Operand (Code, 1);
                        if Store_Total (Positive (Code.Slot)) = 1 then
                           Single_Term (Positive (Code.Slot)) :=
                             Value_Term (Positive (Operand (Code, 1)));
                           Single_Under (Positive (Code.Slot)) :=
                             Under (Positive (Operand (Code, 1)));
                           if Kind_Of (Operand (Code, 1))
                             in Landin.Types.Integer_Name
                           then
                              Single_Upper (Positive (Code.Slot)) :=
                                Upper_Of (Operand (Code, 1));
                           end if;
                        end if;
                        --  D4741: the values every store wrote.
                        if not Parameter (Positive (Code.Slot))
                          and then Kind_Of (Operand (Code, 1))
                            in Landin.Types.Integer_Name
                        then
                           declare
                              S : constant Positive := Positive (Code.Slot);
                           begin
                              Stores_Seen (S) := Stores_Seen (S) + 1;
                              Stored_High (S) := Integer_Value'Max
                                (Stored_High (S),
                                 Upper_Of (Operand (Code, 1)));
                              Stored_Low (S) := Integer_Value'Min
                                (Stored_Low (S),
                                 Lower_Of (Operand (Code, 1),
                                           Counted => False));
                           end;
                        end if;
                     end if;
                  when Call =>
                     if Code.Named /= No_Item
                       and then Kind_Of (Into, Code.Named) = Routine
                       and then Required (Positive (Code.Named))
                         in 1 .. Code.Args
                       and then Code.Args
                         = Parameter_Count (Into, Code.Named)
                     then
                        Note_Requirement
                          (Block,
                           Operand (Code, Required (Positive (Code.Named))));
                     end if;
                  when others =>
                     null;
               end case;
               Value_Term (Positive (V)) := Here;
               if Code.Op = Subtract and then not Waived
                 and then Code.Result in Landin.Types.Integer_Name
                 and then Code.Args = 2
                 and then Value_Term (Positive (Operand (Code, 2))).Kind
                   = Constant_Term
                 and then Value_Term (Positive (Operand (Code, 2))).Number > 0
               then
                  Under (Positive (V)) := Operand (Code, 1);
               end if;
               Value_Upper (Positive (V)) := Upper;
               if Code.Result in Landin.Types.Integer_Name then
                  if Consulted_Two then
                     Lower := Integer_Value'First;
                  elsif Source = No_Slot then
                     Source := Consulted;
                  end if;
                  Value_Lower (Positive (V)) := Lower;
                  Lower_Source (Positive (V)) :=
                    (if Lower > Type_Low (V) then Source else No_Slot);
               end if;
               Consulted := No_Slot;
               Consulted_Two := False;
               if Waived or else not Check_Is_Removable (Into, Item, V) then
                  null;
               elsif Code.Op in Add | Subtract | Multiply | Negation then
                  --  D2207, D4740: the operands' bounds leave the result
                  --  within its type.
                  declare
                     Low, High : Integer_Value;
                     Exact : Boolean;
                     Saved : constant Slot_Id := Consulted;
                     Saved_Two : constant Boolean := Consulted_Two;
                  begin
                     Operation_Bounds
                       (Code, V, False, Low, High, Exact, Proved);
                     if not Proved then
                        Operation_Bounds
                          (Code, V, True, Low, High, Exact, Proved);
                        if not Proved then
                           Consulted := Saved;
                           Consulted_Two := Saved_Two;
                        end if;
                     end if;
                  end;
                  --  D2817: x + k, with k a constant of x's own type, below
                  --  the partner that bounds x.
                  if not Proved and then Varying /= No_Value
                    and then Code.Op in Add | Subtract
                  then
                     declare
                        Moved : constant Integer_Value :=
                          (if Code.Op = Subtract then -Amount else Amount);
                     begin
                        if Moved >= 0 then
                           Proved := Partner_High (Varying, Block)
                             <= Type_High (V) - Moved;
                        end if;
                     end;
                  end if;
               elsif Code.Op in Load_Element | Store_Element | Storage_Address
               then
                  declare
                     Length : constant Integer_Value := Static_Length (Code);
                     Index : constant Value_Id := Operand (Code, 1);
                     Key : constant Positive :=
                       Positive (Class (Positive (Index)));
                  begin
                     if Length > 0 and then Unsigned (Index) then
                        Proved := Upper_Of (Index) < Length
                          or else (Checked_Below (Key) > 0
                                   and then Checked_Below (Key) <= Length);
                        --  Past this check the index is below Length.
                        if Checked_Below (Key) = 0 then
                           Checked_Count := Checked_Count + 1;
                           Checked_List (Checked_Count) := Key;
                           Checked_Below (Key) := Length;
                        else
                           Checked_Below (Key) :=
                             Integer_Value'Min (Checked_Below (Key), Length);
                        end if;
                     end if;
                  end;
               elsif Code.Op = Conversion then
                  --  D2367: an integer converted from a value its bounds
                  --  already hold within the result's range, as
                  --  `u8(x & 0xff)`.
                  Proved := Upper_Of (Operand (Code, 1)) <= Type_High (V)
                    and then Lower_Of (Operand (Code, 1)) >= Type_Low (V);
               elsif Code.Op = Slice_Address and then Code.Args = 4
                 and then Code.Truth
                 and then Operand (Code, 3) = Operand (Code, 4)
               then
                  --  One element: lower and upper are one value, and the
                  --  inclusive upper edge asks that it be below the length.
                  Proved := Below
                    (Operand (Code, 3), Operand (Code, 2), Block);
               end if;
               if not Proved or else Consulted_Two then
                  null;
               elsif Consulted /= No_Slot then
                  --  D2207: applied once the counted slot's step is seen.
                  Pending.Append
                    (Pending_Proof'(Value => V, Slot => Consulted));
               else
                  Code.Unchecked := True;
                  Into.Code.Replace_Element (Held.Values.First + Positive (V),
                                             Code);
               end if;
               --  D4744: a shift by an amount its bounds keep at least zero
               --  and below the width needs no test of it.  A constant
               --  amount every backend already reads.
               if Code.Op in Shift_Left | Shift_Right and then Code.Args = 2
                 and then Code.Result in Landin.Types.Integer_Name
                 and then Code_At (Operand (Code, 2)).Op /= Number
                 and then Kind_Of (Operand (Code, 2))
                   in Landin.Types.Integer_Name
               then
                  Consulted := No_Slot;
                  Consulted_Two := False;
                  if Lower_Of (Operand (Code, 2), Counted => False) >= 0
                    and then Upper_Of (Operand (Code, 2))
                      < Integer_Value (Landin.Types.Width
                          (Landin.Types.Integer_Name (Code.Result), Facts))
                  then
                     Code := Code_At (V);
                     Code.Within_Width := True;
                     Into.Code.Replace_Element
                       (Held.Values.First + Positive (V), Code);
                  end if;
                  Consulted := No_Slot;
                  Consulted_Two := False;
               end if;
            end Visit;
         begin
            Dominance.Build (Tree, Graph);
            for B in 1 .. Block_Total loop
               declare
                  Edge_At : Natural := Control_Flow.First_Predecessor
                    (Graph, Block_Id (B));
               begin
                  while Edge_At /= 0 loop
                     Incoming (B) := Incoming (B) + 1;
                     Edge_At := Control_Flow.Next_Predecessor (Graph, Edge_At);
                  end loop;
               end;
            end loop;
            --  A slot is frozen when the routine only ever reads it whole
            --  or by part: a parameter nothing assigns, never addressed.
            for S in Frozen'Range loop
               Frozen (S) := not Slot_Of (Slot_Id (S)).Addressed;
            end loop;
            for V in 1 .. Value_Total loop
               if Keep (Held.Values.First + V) then
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     for Place of Storage_Array'(Code.Source, Code.Destination)
                     loop
                        case Place.Kind is
                           when Frame_Slot =>
                              if Place.Slot /= No_Slot then
                                 Frozen (Positive (Place.Slot)) := False;
                              end if;
                           when Runtime_Address =>
                              if Place.Address /= No_Slot then
                                 Frozen (Positive (Place.Address)) := False;
                              end if;
                           when Module_Datum =>
                              null;
                        end case;
                     end loop;
                     if Code.Slot /= No_Slot then
                        if Code.Op not in Load | Load_Field then
                           Frozen (Positive (Code.Slot)) := False;
                        end if;
                        if Code.Op = Store
                          and then Eligible (Positive (Code.Slot))
                        then
                           Store_Total (Positive (Code.Slot)) :=
                             Store_Total (Positive (Code.Slot)) + 1;
                           Store_Block (Positive (Code.Slot)) :=
                             Natural (Code.In_Block);
                           Store_Value (Positive (Code.Slot)) :=
                             Operand (Code, 1);
                        end if;
                     end if;
                     for A in 1 .. Code.Assembly_Run.Count loop
                        declare
                           Output : constant Slot_Id :=
                             Into.Assembly_Operands.Element
                               (Code.Assembly_Run.First + A).Output;
                        begin
                           if Output /= No_Slot then
                              Frozen (Positive (Output)) := False;
                           end if;
                        end;
                     end loop;
                  end;
               end if;
            end loop;
            for P in 1 .. Parameter_Count (Into, Item) loop
               Parameter (Positive (Nth_Parameter (Into, Item, P))) := True;
            end loop;
            if Result_Slot (Into, Item) /= No_Slot then
               Parameter (Positive (Result_Slot (Into, Item))) := True;
            end if;
            for V in 1 .. Value_Total loop
               if Keep (Held.Values.First + V)
                 and then Code_At (Value_Id (V)).Op = Store
                 and then Code_At (Value_Id (V)).Slot /= No_Slot
                 and then Eligible (Positive (Code_At (Value_Id (V)).Slot))
                 and then Kind_Of (Operand (Code_At (Value_Id (V)), 1))
                   in Landin.Types.Integer_Name
               then
                  declare
                     S : constant Positive :=
                       Positive (Code_At (Value_Id (V)).Slot);
                     Low, High : Integer_Value;
                  begin
                     Shaped (Operand (Code_At (Value_Id (V)), 1), 3,
                             Low, High);
                     Shaped_High (S) :=
                       Integer_Value'Max (Shaped_High (S), High);
                     Shaped_Low (S) :=
                       Integer_Value'Min (Shaped_Low (S), Low);
                  end;
               end if;
            end loop;
            --  D4740: a slice's elements lie in the address space, from a
            --  base above zero (D141), so its length times its element's
            --  size is at most the largest `usize`.  What a slice address
            --  takes as its length is one: a part of a frozen slot is
            --  that length everywhere, and so is an eligible slot stored
            --  once wherever its store has run.
            for V in 1 .. Value_Total loop
               if Keep (Held.Values.First + V)
                 and then Code_At (Value_Id (V)).Op = Slice_Address
                 and then Code_At (Value_Id (V)).Args >= 2
               then
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                     Element : constant Field_Shape := Code.Element_Shape;
                     Length : Value_Id := Operand (Code, 2);
                     Size : Integer_Value := 0;
                     Most : Integer_Value;
                  begin
                     if Element.Kind = Scalar_Field_Shape
                       and then Element.Packing.Bits = 0
                       and then Kind_Of (Length) in Landin.Types.Integer_Name
                     then
                        Size := Integer_Value
                          (Landin.Targets.Bytes
                             (Landin.Types.Storage_Size
                                (Element.Element, Facts)));
                     end if;
                     if Size > 1 then
                        Most := Type_High (Length) / Size;
                        for Step in 1 .. 4 loop
                           declare
                              Reached : constant Code_Ref :=
                                Code_At (Length);
                              Found : Natural := 0;
                              Part : Natural := 0;
                           begin
                              exit when Reached.Slot = No_Slot
                                or else Reached.Op not in Load | Load_Field;
                              if Frozen (Positive (Reached.Slot))
                                and then (Reached.Op = Load
                                          or else (Plain (Reached)
                                            and then Reached.Nested.Count = 0
                                            and then Reached.Source_Nested
                                              .Count = 0))
                              then
                                 Part := (if Reached.Op = Load then 0
                                          else Natural (Reached.Part));
                                 for Index in 1 .. Natural
                                   (Fixed_Lengths.Length)
                                 loop
                                    if Fixed_Lengths (Index).Slot
                                      = Reached.Slot
                                      and then Fixed_Lengths (Index).Part
                                        = Part
                                    then
                                       Found := Index;
                                    end if;
                                 end loop;
                                 if Found = 0 then
                                    Fixed_Lengths.Append
                                      (Fixed_Length'
                                         (Slot => Reached.Slot, Part => Part,
                                          Most => Most));
                                 else
                                    Fixed_Lengths (Found).Most :=
                                      Integer_Value'Min
                                        (Fixed_Lengths (Found).Most, Most);
                                 end if;
                                 exit;
                              end if;
                              exit when Reached.Op /= Load
                                or else not Eligible
                                  (Positive (Reached.Slot))
                                or else Parameter (Positive (Reached.Slot))
                                or else Store_Total
                                  (Positive (Reached.Slot)) /= 1;
                              Slot_Length (Positive (Reached.Slot)) :=
                                Integer_Value'Min
                                  (Slot_Length (Positive (Reached.Slot)),
                                   Most);
                              Length := Store_Value
                                (Positive (Reached.Slot));
                           end;
                        end loop;
                     end if;
                  end;
               end if;
            end loop;
            --  D2207: the counted slots, each stored by one first store
            --  and by one step, its own load plus a constant k >= 0, the
            --  first store's block strictly dominating the step's and the
            --  load's, so that every load the step adds to was stored by
            --  one or the other.
            for V in 1 .. Value_Total loop
               if Keep (Held.Values.First + V) then
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     if Code.Op = Store and then Code.Slot /= No_Slot
                       and then Eligible (Positive (Code.Slot))
                       and then Store_Total (Positive (Code.Slot)) = 2
                     then
                        declare
                           S : constant Positive := Positive (Code.Slot);
                           Step : constant Code_Ref :=
                             Code_At (Operand (Code, 1));

                           function Own_Load (X : Value_Id) return Boolean
                             is (Code_At (X).Op = Load
                                 and then Code_At (X).Slot = Code.Slot);

                           function Step_Constant (X : Value_Id)
                             return Boolean
                             is (Integer_Constant (X)
                                 and then Numeric (X) >= 0);
                        begin
                           if Step.Op = Add and then Step.Args = 2
                             and then Step.Result in Landin.Types.Integer_Name
                             and then ((Own_Load (Operand (Step, 1))
                                        and then Step_Constant
                                          (Operand (Step, 2)))
                                       or else (Own_Load (Operand (Step, 2))
                                         and then Step_Constant
                                           (Operand (Step, 1))))
                           then
                              --  Two steps leave Counted false.
                              Step_Store (S) := Value_Id (V);
                              Counted (S) := not Counted (S);
                           elsif Step.Op = Subtract and then Step.Args = 2
                             and then Step.Result in Landin.Types.Integer_Name
                             and then Own_Load (Operand (Step, 1))
                             and then Step_Constant (Operand (Step, 2))
                           then
                              --  D2491: x - k counts down.
                              Step_Store (S) := Value_Id (V);
                              Counted (S) := not Counted (S);
                              Down (S) := True;
                           else
                              First_Store (S) := Value_Id (V);
                           end if;
                        end;
                     end if;
                  end;
               end if;
            end loop;
            for S in 1 .. Slot_Total loop
               --  Counted now says the slot had exactly one step.
               if Counted (S) and then First_Store (S) /= No_Value then
                  declare
                     First_Block : constant Block_Id :=
                       Code_At (First_Store (S)).In_Block;
                     Step : constant Code_Ref :=
                       Code_At (Operand (Code_At (Step_Store (S)), 1));
                     Count : constant Value_Id :=
                       (if Code_At (Operand (Step, 1)).Op = Load
                        then Operand (Step, 1) else Operand (Step, 2));
                  begin
                     Counted (S) :=
                       Dominance.Position (Tree, First_Block) /= 0
                       and then Dominance.Strictly_Dominates
                         (Tree, First_Block,
                          Code_At (Step_Store (S)).In_Block)
                       and then Dominance.Strictly_Dominates
                         (Tree, First_Block, Code_At (Count).In_Block);
                  end;
               else
                  Counted (S) := False;
               end if;
            end loop;
            --  D2817: each upward counted slot's partner.  A search from
            --  B's step for a way back to it that avoids F and A's step
            --  stays below F, which dominates the whole way: one that left
            --  F's subtree would reach B's step without passing F.  The
            --  searches share one budget of visits, a small multiple of
            --  the routine's blocks, so the pairing stays linear.
            declare
               Seen_Owner : constant Flags.Owner :=
                 Flags.Create (Block_Total);
               Seen : Flags.Elements renames Seen_Owner.Data.all;
               Work_Owner : constant Counts.Owner :=
                 Counts.Create (Block_Total);
               Work : Counts.Elements renames Work_Owner.Data.all;
               Seen_List_Owner : constant Counts.Owner :=
                 Counts.Create (Block_Total);
               Seen_List : Counts.Elements renames Seen_List_Owner.Data.all;
               Ups_Owner : constant Counts.Owner := Counts.Create (Slot_Total);
               Ups : Counts.Elements renames Ups_Owner.Data.all;
               Up_Count : Natural := 0;
               Budget : Natural := 4 * (Block_Total + Slot_Total);

               function Step_Of (S : Positive) return Instruction
                 is (Code_At (Operand (Code_At (Step_Store (S)), 1)));

               function Step_Amount (S : Positive) return Integer_Value
                 is (if Integer_Constant (Operand (Step_Of (S), 2))
                     and then Code_At (Operand (Step_Of (S), 1)).Op = Load
                     then Numeric (Operand (Step_Of (S), 2))
                     else Numeric (Operand (Step_Of (S), 1)));

               function First_Value (S : Positive) return Value_Id
                 is (Operand (Code_At (First_Store (S)), 1));

               --  Whether some way from Step's block back to it avoids
               --  First and Other, or the budget ran out finding none.
               function Returns (Step, First, Other : Block_Id)
                 return Boolean;
               function Returns (Step, First, Other : Block_Id)
                 return Boolean
               is
                  Low : constant Natural := Dominance.Position (Tree, First);
                  High : constant Natural :=
                    Dominance.Last_Below (Tree, First);
                  Top : Natural := 0;
                  Marked : Natural := 0;
                  Found : Boolean := False;

                  procedure Reach (From : Block_Id);
                  procedure Reach (From : Block_Id) is
                     Target : Block_Id;
                     Place : Natural;
                  begin
                     for Next in 1 .. 2 loop
                        Target := Control_Flow.Successor (Graph, From, Next);
                        if Target = Step then
                           Found := True;
                        elsif Target /= No_Block and then Target /= First
                          and then Target /= Other
                          and then not Seen (Positive (Target))
                        then
                           Place := Dominance.Position (Tree, Target);
                           if Place in Low .. High and then Place /= 0 then
                              Seen (Positive (Target)) := True;
                              Marked := Marked + 1;
                              Seen_List (Marked) := Positive (Target);
                              Top := Top + 1;
                              Work (Top) := Positive (Target);
                           end if;
                        end if;
                     end loop;
                  end Reach;
               begin
                  Reach (Step);
                  while Top > 0 and then not Found loop
                     if Budget = 0 then
                        Found := True;
                     else
                        Budget := Budget - 1;
                        Top := Top - 1;
                        Reach (Block_Id (Work (Top + 1)));
                     end if;
                  end loop;
                  for Index_At in 1 .. Marked loop
                     Seen (Seen_List (Index_At)) := False;
                  end loop;
                  return Found;
               end Returns;
            begin
               for S in 1 .. Slot_Total loop
                  if Counted (S) and then not Down (S) then
                     Up_Count := Up_Count + 1;
                     Ups (Up_Count) := S;
                  end if;
               end loop;
               for B of Ups (1 .. Up_Count) loop
                  exit when Budget = 0;
                  if Integer_Constant (First_Value (B)) then
                     for A of Ups (1 .. Up_Count) loop
                        exit when Budget = 0;
                        Budget := Budget - 1;
                        declare
                           Base : constant Integer_Value :=
                             Numeric (First_Value (B));
                           Kind : constant Landin.Types.Type_Kind :=
                             Step_Of (B).Result;
                           F : constant Block_Id :=
                             Code_At (First_Store (B)).In_Block;
                        begin
                           if A /= B and then Step_Of (A).Result = Kind
                             and then Code_At (First_Store (A)).In_Block = F
                             and then Step_Amount (A) >= Step_Amount (B)
                             and then
                               (Base <= Lowest
                                  (Landin.Types.Integer_Name (Kind), Facts)
                                or else
                                  (Integer_Constant (First_Value (A))
                                   and then Base
                                     <= Numeric (First_Value (A))))
                             and then Code_At (Step_Store (A)).In_Block
                               /= Code_At (Step_Store (B)).In_Block
                             and then not Returns
                               (Code_At (Step_Store (B)).In_Block, F,
                                Code_At (Step_Store (A)).In_Block)
                           then
                              Partner (B) := Slot_Id (A);
                              exit;
                           end if;
                        end;
                     end loop;
                  end if;
               end loop;
            end;
            --  Each store's reach, as preorder positions grouped by slot
            --  and sorted within it.
            declare
               Filled_Owner : constant Counts.Owner :=
                 Counts.Create (Slot_Total + 1);
               Filled : Counts.Elements renames Filled_Owner.Data.all;
            begin
               --  Count each slot's positions, then place them.
               for V in 1 .. Value_Total loop
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     if Keep (Held.Values.First + V) and then Code.Op = Store
                       and then Eligible (Positive (Code.Slot))
                       and then Dominance.Position (Tree, Code.In_Block) /= 0
                     then
                        for Next in 1 .. 2 loop
                           if Control_Flow.Successor
                             (Graph, Code.In_Block, Next) /= No_Block
                           then
                              Filled (Positive (Code.Slot)) :=
                                Filled (Positive (Code.Slot)) + 1;
                           end if;
                        end loop;
                     end if;
                  end;
               end loop;
               Bad_First (1) := 1;
               for S in 1 .. Slot_Total loop
                  Bad_First (S + 1) := Bad_First (S) + Filled (S);
                  Filled (S) := Bad_First (S);
               end loop;
               for V in 1 .. Value_Total loop
                  declare
                     Code : constant Code_Ref := Code_At (Value_Id (V));
                  begin
                     if Keep (Held.Values.First + V) and then Code.Op = Store
                       and then Eligible (Positive (Code.Slot))
                       and then Dominance.Position (Tree, Code.In_Block) /= 0
                     then
                        for Next in 1 .. 2 loop
                           declare
                              Target : constant Block_Id :=
                                Control_Flow.Successor
                                  (Graph, Code.In_Block, Next);
                              Deepest : Block_Id;
                           begin
                              if Target /= No_Block then
                                 Deepest :=
                                   (if Dominance.Dominates
                                         (Tree, Target, Code.In_Block)
                                    then Target
                                    else Dominance.Immediate (Tree, Target));
                                 Bad (Filled (Positive (Code.Slot))) :=
                                     Dominance.Position (Tree, Deepest);
                                 Filled (Positive (Code.Slot)) :=
                                   Filled (Positive (Code.Slot)) + 1;
                              end if;
                           end;
                        end loop;
                     end if;
                  end;
               end loop;
               for S in 1 .. Slot_Total loop
                  if Bad_First (S + 1) > Bad_First (S) + 1 then
                     Sort (Bad (Bad_First (S) .. Bad_First (S + 1) - 1));
                  end if;
               end loop;
            end;
            for Index in 1 .. Dominance.Reached (Tree) loop
               declare
                  Block : constant Block_Id :=
                    Dominance.Block_At (Tree, Index);
                  Entered : Natural;
                  Facts_Here : constant Edge_Relations :=
                    Edge (Positive (Block));
                  Local : Natural;
               begin
                  --  Leave every subtree this block is not in.
                  while not Scopes.Is_Empty
                    and then Scopes.Last_Element.Last < Index
                  loop
                     Undo_To (Scopes.Last_Element.Mark);
                     Scopes.Delete_Last;
                  end loop;
                  Entered := Natural (Undo.Length);
                  for Fact of Relation_Array'(Facts_Here.First,
                                              Facts_Here.Second)
                  loop
                     if Holds_Below (Fact, Block) then
                        Assume (Fact);
                     end if;
                  end loop;
                  Local := Natural (Undo.Length);
                  for Fact of Relation_Array'(Facts_Here.First,
                                              Facts_Here.Second)
                  loop
                     if not Holds_Below (Fact, Block) then
                        Assume (Fact);
                     end if;
                  end loop;
                  for Position in 1 .. Length_Of (Positive (Block)) loop
                     declare
                        V : constant Value_Id :=
                          Code_In (Positive (Block), Position);
                     begin
                        if Keep (Held.Values.First + Positive (V)) then
                           Visit (Positive (Block), V);
                        end if;
                     end;
                  end loop;
                  Note_Edges (Positive (Block));
                  Undo_To (Local);
                  for Fact of Call_Facts loop
                     Assume (Fact);
                  end loop;
                  Call_Facts.Clear;
                  for Index_At in 1 .. Stored_Count loop
                     Stored_Here (Stored_List (Index_At)) := False;
                  end loop;
                  Stored_Count := 0;
                  for Index_At in 1 .. Checked_Count loop
                     Checked_Below (Checked_List (Index_At)) := 0;
                  end loop;
                  Checked_Count := 0;
                  Scopes.Append
                    (Scope_Entry'(Last => Dominance.Last_Below (Tree, Block),
                                  Mark => Entered));
               end;
            end loop;
            --  D2207: a proof resting on a counted slot's least holds once
            --  its step was seen not to wrap.
            for Proof of Pending loop
               if Step_Holds (Positive (Proof.Slot))
                 and then Started (Positive (Proof.Slot))
               then
                  declare
                     Code : Instruction := Code_At (Proof.Value);
                  begin
                     Code.Unchecked := True;
                     Into.Code.Replace_Element
                       (Held.Values.First + Positive (Proof.Value), Code);
                  end;
               end if;
            end loop;
         end;
         --  D5920: one demand, from the instructions an observer sees, over
         --  what copies, specialization and every rewrite above left.  A
         --  value is kept when a kept instruction reads it; a store to a
         --  slot eligible for removal, neither watched by the debugger nor
         --  a result, is kept only when a kept load reads the slot, and a
         --  load kept later keeps the slot's stores then.  So a function's
         --  or an evidence table's address stored for a copy's parameter
         --  that specialization made direct goes with its load, and so do
         --  the sums D4820 replaced, proved unchecked where it formed the
         --  high product.  Work: each value and each store once.
         declare
            Slot_Total : constant Natural := Held.Slots.Count;
            Temporary_Owner : constant Flags.Owner :=
              Flags.Create (Slot_Total);
            Temporary : Flags.Elements renames Temporary_Owner.Data.all;
            Read_Owner : constant Flags.Owner := Flags.Create (Slot_Total);
            Read : Flags.Elements renames Read_Owner.Data.all;
            First_Owner : constant Counts.Owner :=
              Counts.Create (Slot_Total + 1);
            First : Counts.Elements renames First_Owner.Data.all;
            Fill_Owner : constant Counts.Owner := Counts.Create (Slot_Total);
            Fill : Counts.Elements renames Fill_Owner.Data.all;
            Writers_Owner : constant Values.Owner :=
              Values.Create (Alias'Length);
            Writers : Values.Elements renames Writers_Owner.Data.all;
            Work_Owner : constant Values.Owner :=
              Values.Create (Alias'Length);
            Work : Values.Elements renames Work_Owner.Data.all;
            Top : Natural := 0;

            function Kept (V : Positive) return Boolean
              is (Keep (Held.Values.First + V));

            procedure Demand (V : Value_Id);
            procedure Demand (V : Value_Id) is
            begin
               if not Needed (Positive (V)) then
                  Needed (Positive (V)) := True;
                  Top := Top + 1;
                  Work (Top) := V;
               end if;
            end Demand;
         begin
            for S in 1 .. Slot_Total loop
               Temporary (S) := Eligible (S)
                 and then not Watched (S)
                 and then Slot_Id (S) /= Result_Slot (Into, Item);
            end loop;
            --  The stores of each temporary, by slot.
            for V in Alias'Range loop
               if Kept (V) and then Code_At (Value_Id (V)).Op = Store
                 and then Temporary (Positive (Code_At (Value_Id (V)).Slot))
               then
                  Fill (Positive (Code_At (Value_Id (V)).Slot)) :=
                    Fill (Positive (Code_At (Value_Id (V)).Slot)) + 1;
               end if;
            end loop;
            First (1) := 1;
            for S in 1 .. Slot_Total loop
               First (S + 1) := First (S) + Fill (S);
               Fill (S) := First (S);
            end loop;
            for V in Alias'Range loop
               declare
                  Code : constant Code_Ref := Code_At (Value_Id (V));
               begin
                  if Kept (V) then
                     if Code.Op = Store
                       and then Temporary (Positive (Code.Slot))
                     then
                        Writers (Fill (Positive (Code.Slot))) := Value_Id (V);
                        Fill (Positive (Code.Slot)) :=
                          Fill (Positive (Code.Slot)) + 1;
                     elsif not Removable (Value_Id (V), Code) then
                        Demand (Value_Id (V));
                     end if;
                  end if;
               end;
            end loop;
            while Top > 0 loop
               declare
                  V : constant Value_Id := Work (Top);
                  Code : constant Code_Ref := Code_At (V);
               begin
                  Top := Top - 1;
                  for A in 1 .. Code.Args loop
                     Demand (Into.Operands.Element (Code.First_Arg + A));
                  end loop;
                  if Code.Op = Load and then Temporary (Positive (Code.Slot))
                    and then not Read (Positive (Code.Slot))
                  then
                     Read (Positive (Code.Slot)) := True;
                     for Index in First (Positive (Code.Slot))
                       .. First (Positive (Code.Slot) + 1) - 1
                     loop
                        Demand (Writers (Index));
                     end loop;
                  end if;
               end;
            end loop;
            for V in Alias'Range loop
               if Kept (V) and then not Needed (V) then
                  Keep (Held.Values.First + V) := False;
               end if;
            end loop;
         end;
      end Simplify;
   begin
      if Objective = Landin.Optimization.None then
         return;
      end if;
      --  Verified below with this pass's own edits.
      Scalar_Replacement.Replace (Into, Facts, Keep_Locals, Objective);
      declare
         Keep : Rewriting.Keep_Vectors.Vector :=
           Rewriting.Keep_Vectors.To_Vector
             (True, Into.Code.Length);
      begin
         for I in 1 .. Item_Count (Into) loop
            if Kind_Of (Into, Item_Id (I)) = Routine
              and then not Is_External (Into, Item_Id (I))
            then
               Find_Required (Item_Id (I));
            end if;
         end loop;
         for I in 1 .. Item_Count (Into) loop
            if Kind_Of (Into, Item_Id (I)) = Routine
              and then not Is_External (Into, Item_Id (I))
            then
               Simplify (Item_Id (I), Keep);
            end if;
         end loop;
         Rewriting.Compact (Into, Keep);
      end;
      if (for some Again of Revisit => Again) then
         Verifier.Verify_Pass (Into, Facts);
         Vector_Slots.Run_On_Verified
           (Into, Facts, Objective, Lanes_Only => True);
         declare
            Keep : Rewriting.Keep_Vectors.Vector :=
              Rewriting.Keep_Vectors.To_Vector (True, Into.Code.Length);
         begin
            for I in Revisit'Range loop
               if Revisit (I) then
                  Simplify (Item_Id (I), Keep);
               end if;
            end loop;
            Rewriting.Compact (Into, Keep);
         end;
      end if;
      --  D5141: a float's bits read through its address, once forwarding
      --  has given the load through it the address itself.
      Bit_Casts.Apply (Into, Facts, Objective);
      --  D2447: identities that make an instruction, on what the
      --  simplification left.
      Identities.Apply (Into, Facts);
      Verifier.Verify_Pass (Into, Facts);
   end Run_On_Verified;
end Landin.IR.Simplification;
