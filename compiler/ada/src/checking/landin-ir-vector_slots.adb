with Ada.Containers.Ordered_Maps;
with Ada.Containers.Ordered_Sets;

with Landin.IR.Rewriting;
with Landin.IR.Verifier;

package body Landin.IR.Vector_Slots is

   use type Landin.Optimization.Objective;
   use type Landin.Types.Magnitude;

   package Literal_Maps is new Ada.Containers.Ordered_Maps
     (Key_Type => Positive, Element_Type => Positive);
   package Slot_Sets is new Ada.Containers.Ordered_Sets (Slot_Id);

   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective;
      Lanes_Only : Boolean := False)
   is
      Keep : Rewriting.Keep_Vectors.Vector;
      Additions : Rewriting.Addition_Vectors.Vector;
      Changed : Boolean := False;
   begin
      if Objective = Landin.Optimization.None then
         return;
      end if;
      Keep.Append (True, Into.Code.Length);
      for I in 1 .. Item_Count (Into) loop
         declare
            Item : constant Item_Id := Item_Id (I);
            Held : constant Item_Record := Into.Items (I);
            Added : Natural := 0;

            function Code_At (V : Positive) return Instruction
              is (Into.Code (Held.Values.First + V));

            function Operand (Code : Instruction; A : Positive)
              return Value_Id
              is (Into.Operands (Code.First_Arg + A));

            --  Whether Place is a whole array slot in this item's frame.
            function Whole_Slot
              (Place : Storage; Field : Natural; Steps : Run) return Boolean
              is (Place.Kind = Frame_Slot and then Field = 0
                  and then Steps.Count = 0
                  and then Is_Array (Into, Item, Place.Slot));

            function Vector_Shaped (Slot : Slot_Id) return Boolean
              is (Slot_Array_Element_Shape (Into, Item, Slot).Kind
                    = Scalar_Field_Shape
                  and then Slot_Array_Element_Shape (Into, Item, Slot)
                    .Packing.Bits = 0);

            function Same_Vector (Left, Right : Slot_Id) return Boolean
              is (Vector_Shaped (Left) and then Vector_Shaped (Right)
                  and then Slot_Array_Element (Into, Item, Left)
                    = Slot_Array_Element (Into, Item, Right)
                  and then Slot_Array_Length (Into, Item, Left)
                    = Slot_Array_Length (Into, Item, Right));

            --  The whole copy V, between two slots of one vector shape.
            function Vector_Copy (Code : Instruction) return Boolean
              is (Code.Op = Copy_Array
                  and then Whole_Slot
                    (Code.Source, Code.Source_Field, Code.Source_Nested)
                  and then Whole_Slot
                    (Code.Destination, Code.Element_Field, Code.Nested)
                  and then Code.Variant_Case = 0
                  and then Same_Vector
                    (Code.Source.Slot, Code.Destination.Slot));

            --  Whether the address slot Address reaches, aligned as its
            --  elements are, a whole array of Slot's vector shape: the
            --  other end of a whole copy that one vector access can move.
            function Reaches_Vector
              (Address : Slot_Id; Slot : Slot_Id) return Boolean;
            function Reaches_Vector
              (Address : Slot_Id; Slot : Slot_Id) return Boolean is
            begin
               if Address = No_Slot
                 or else not Is_Address (Into, Item, Address)
                 or else Is_Unaligned_Address (Into, Item, Address)
               then
                  return False;
               end if;
               declare
                  Shape : constant Field_Shape :=
                    Address_Shape (Into, Item, Address);
               begin
                  if Shape.Kind /= Array_Field_Shape
                    or else Shape.Packing.Bits /= 0
                    or else Shape.Length
                      /= Slot_Array_Length (Into, Item, Slot)
                  then
                     return False;
                  end if;
                  declare
                     Child : constant Field_Shape :=
                       Array_Element_Shape (Into, Shape);
                  begin
                     return Child.Kind = Scalar_Field_Shape
                       and then Child.Packing.Bits = 0
                       and then Child.Element
                         = Slot_Array_Element (Into, Item, Slot);
                  end;
               end;
            end Reaches_Vector;

            --  The whole copy V between an address and a vector slot,
            --  in either direction: core/mem's load and store of an
            --  array through a view of a slice (D4982).
            function Indirect_Vector_Copy (Code : Instruction) return Boolean
              is (Code.Op = Copy_Array
                  and then Code.Variant_Case = 0
                  and then Code.Source_Field = 0
                  and then Code.Source_Nested.Count = 0
                  and then Code.Element_Field = 0
                  and then Code.Nested.Count = 0
                  and then
                    ((Code.Source.Kind = Runtime_Address
                      and then Whole_Slot
                        (Code.Destination, Code.Element_Field, Code.Nested)
                      and then Is_Vector_Slot
                        (Into, Item, Code.Destination.Slot)
                      and then Vector_Shaped (Code.Destination.Slot)
                      and then Reaches_Vector
                        (Code.Source.Address, Code.Destination.Slot))
                     or else
                     (Code.Destination.Kind = Runtime_Address
                      and then Whole_Slot
                        (Code.Source, Code.Source_Field, Code.Source_Nested)
                      and then Is_Vector_Slot (Into, Item, Code.Source.Slot)
                      and then Vector_Shaped (Code.Source.Slot)
                      and then Reaches_Vector
                        (Code.Destination.Address, Code.Source.Slot))));

            procedure Add (Before : Positive; Code : Instruction;
                           First, Second : Value_Id := No_Value);
            procedure Add (Before : Positive; Code : Instruction;
                           First, Second : Value_Id := No_Value) is
            begin
               Additions.Append
                 (Rewriting.Addition'
                    (Before => Held.Values.First + Before,
                     Code => Code,
                     Operands => [First, Second]));
               Added := Added + 1;
            end Add;

            --  The value the latest addition defines.
            function Latest return Value_Id
              is (Value_Id (Held.Values.Count + Added));

            --  Rewrite instruction V as Code with operands Values.
            procedure Replace (V : Positive; Code : Instruction;
                               Values : Value_Id_Array);
            procedure Replace (V : Positive; Code : Instruction;
                               Values : Value_Id_Array) is
               Made : Instruction := Code;
            begin
               Made.First_Arg := Natural (Into.Operands.Length);
               Made.Args := Values'Length;
               for Each of Values loop
                  Into.Operands.Append (Each);
               end loop;
               Into.Code (Held.Values.First + V) := Made;
               Changed := True;
            end Replace;

            function Whole_Load (Slot : Slot_Id; Site : Instruction)
              return Instruction
              is (Instruction'
                    (Op => Load, Result => Landin.Types.Fixed_Array,
                     Site => Site.Site, In_Block => Site.In_Block,
                     Slot => Slot,
                     Lanes => Natural (Slot_Array_Length (Into, Item, Slot)),
                     Lane_Type => Slot_Array_Element (Into, Item, Slot),
                     others => <>));

            function Whole_Store (Slot : Slot_Id; Site : Instruction)
              return Instruction
              is (Instruction'
                    (Op => Store, Site => Site.Site,
                     In_Block => Site.In_Block, Slot => Slot,
                     Lanes => Natural (Slot_Array_Length (Into, Item, Slot)),
                     Lane_Type => Slot_Array_Element (Into, Item, Slot),
                     others => <>));

            function Broadcast_Of (Slot : Slot_Id; Site : Instruction)
              return Instruction
              is (Instruction'
                    (Op => Broadcast, Result => Landin.Types.Fixed_Array,
                     Site => Site.Site, In_Block => Site.In_Block,
                     Lanes => Natural (Slot_Array_Length (Into, Item, Slot)),
                     Lane_Type => Slot_Array_Element (Into, Item, Slot),
                     Args => 1, others => <>));

            type Position_Array is array (Positive range <>) of Natural;

            --  The frame slots whose address something in the routine
            --  takes, which a pointer, a slice or a callee may then read
            --  or write.
            Addressed : Slot_Sets.Set;

            --  Whether Code may read or write storage through an address,
            --  and so a slot whose address is taken: a call, an indirect
            --  access, an assembly run, or a storage operation at a
            --  runtime address.
            function Through_Address (Code : Instruction) return Boolean
              is (Code.Op in Call | Indirect_Call | Load_Indirect
                    | Store_Indirect | Memory_Access | Assembly
                  or else Code.Assembly_Run.Count > 0
                  or else Code.Source.Kind = Runtime_Address
                  or else Code.Destination.Kind = Runtime_Address);

            --  Whether the Store_Field V of a slot's first element is
            --  followed in its block by one store of each other element
            --  before any other instruction names the slot: an array
            --  literal written whole, the stores at Parts.  The stores
            --  become one at the last element's place, so nothing between
            --  may see the slot: for a slot whose address is taken, no
            --  call and no access through an address either (D5579).
            function Whole_Literal
              (V : Positive; Lanes : Natural; Parts : out Position_Array)
               return Boolean;
            function Whole_Literal
              (V : Positive; Lanes : Natural; Parts : out Position_Array)
               return Boolean
            is
               First : constant Instruction := Code_At (V);
               Slot : constant Slot_Id := First.Slot;
               Next_Part : Positive := 2;
            begin
               Parts := [others => 0];
               Parts (1) := V;
               for W in V + 1 .. Held.Values.Count loop
                  declare
                     Code : constant Instruction := Code_At (W);
                  begin
                     exit when Code.In_Block /= First.In_Block;
                     if Code.Op = Store_Field and then Code.Slot = Slot
                       and then Code.Nested.Count = 0
                       and then Natural (Code.Part) = Next_Part
                     then
                        Parts (Next_Part) := W;
                        if Next_Part = Lanes then
                           return True;
                        end if;
                        Next_Part := Next_Part + 1;
                     elsif Code.Slot = Slot
                       or else (Code.Source.Kind = Frame_Slot
                                and then Code.Source.Slot = Slot)
                       or else (Code.Destination.Kind = Frame_Slot
                                and then Code.Destination.Slot = Slot)
                       or else Code.Assembly_Run.Count > 0
                       or else (Addressed.Contains (Slot)
                                and then Through_Address (Code))
                     then
                        return False;
                     end if;
                  end;
               end loop;
               return False;
            end Whole_Literal;

            --  For each instruction, the first element's store of the
            --  whole literal whose last element's store it is, or the
            --  literal's own store it belongs to.
            Literals : Literal_Maps.Map;
            function Literal_Of (V : Positive) return Natural
              is (if Literals.Contains (V) then Literals (V) else 0);

            Marked_More : Boolean := not Lanes_Only;
         begin
            if Held.Kind = Routine then
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Instruction := Code_At (V);
                  begin
                     if Code.Op in Storage_Address | Place_Address
                       and then Code.Destination.Kind = Frame_Slot
                       and then Code.Destination.Slot /= No_Slot
                     then
                        Addressed.Include (Code.Destination.Slot);
                     end if;
                  end;
               end loop;
               --  Marks spread across whole copies and lane broadcasts.
               while Marked_More loop
                  Marked_More := False;
                  for V in 1 .. Held.Values.Count loop
                     declare
                        Code : constant Instruction := Code_At (V);
                     begin
                        --  A broadcast from a lane of another array
                        --  of the same shape also connects two vectors.
                        if Code.Op = Fill_Array and then Code.Part = 1
                          and then Whole_Slot
                            (Code.Destination, Code.Element_Field, Code.Nested)
                          and then Is_Vector_Slot
                            (Into, Item, Code.Destination.Slot)
                        then
                           declare
                              Read : constant Instruction :=
                                Code_At (Positive (Operand (Code, 1)));
                           begin
                              if Read.Op in Load_Field | Load_Element
                                and then Read.Slot /= No_Slot
                                and then Is_Array (Into, Item, Read.Slot)
                                and then not Is_Address (Into, Item, Read.Slot)
                                and then not Is_Vector_Slot
                                  (Into, Item, Read.Slot)
                                and then Same_Vector
                                  (Read.Slot, Code.Destination.Slot)
                              then
                                 Mark_Vector_Slot (Into, Item, Read.Slot);
                                 Marked_More := True;
                              end if;
                           end;
                        elsif Vector_Copy (Code)
                          and then Is_Vector_Slot
                            (Into, Item, Code.Source.Slot)
                             /= Is_Vector_Slot
                               (Into, Item, Code.Destination.Slot)
                        then
                           Mark_Vector_Slot (Into, Item, Code.Source.Slot);
                           Mark_Vector_Slot
                             (Into, Item, Code.Destination.Slot);
                           Marked_More := True;
                        end if;
                     end;
                  end loop;
               end loop;

               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Instruction := Code_At (V);
                  begin
                     if Lanes_Only and then Code.Op /= Load_Element then
                        null;
                     elsif Vector_Copy (Code)
                       and then Is_Vector_Slot (Into, Item, Code.Source.Slot)
                     then
                        Add (V, Whole_Load (Code.Source.Slot, Code));
                        Replace (V, Whole_Store (Code.Destination.Slot, Code),
                                 [Latest]);
                     elsif Indirect_Vector_Copy (Code) then
                        declare
                           Loading : constant Boolean :=
                             Code.Source.Kind = Runtime_Address;
                           Slot : constant Slot_Id :=
                             (if Loading then Code.Destination.Slot
                              else Code.Source.Slot);
                           Address_Slot : constant Slot_Id :=
                             (if Loading then Code.Source.Address
                              else Code.Destination.Address);
                           Lanes : constant Natural :=
                             Natural (Slot_Array_Length (Into, Item, Slot));
                           Lane : constant Landin.Types.Scalar_Name :=
                             Slot_Array_Element (Into, Item, Slot);
                           Address : Value_Id;
                        begin
                           Add (V, Instruction'
                                  (Op => Load, Result => Landin.Types.Usize,
                                   Site => Code.Site,
                                   In_Block => Code.In_Block,
                                   Slot => Address_Slot, others => <>));
                           Address := Latest;
                           if Loading then
                              Add (V, Instruction'
                                     (Op => Load_Indirect,
                                      Result => Landin.Types.Fixed_Array,
                                      Site => Code.Site,
                                      In_Block => Code.In_Block,
                                      Lanes => Lanes, Lane_Type => Lane,
                                      Args => 1, others => <>),
                                   Address);
                              Replace (V, Whole_Store (Slot, Code), [Latest]);
                           else
                              Add (V, Whole_Load (Slot, Code));
                              Replace
                                (V, Instruction'
                                   (Op => Store_Indirect,
                                    Site => Code.Site,
                                    In_Block => Code.In_Block,
                                    Lanes => Lanes, Lane_Type => Lane,
                                    others => <>),
                                 [Address, Latest]);
                           end if;
                        end;
                     elsif Code.Op in Clear_Array | Fill_Array
                       and then Whole_Slot
                         (Code.Destination, Code.Element_Field, Code.Nested)
                       and then Code.Variant_Case = 0
                       and then Is_Vector_Slot
                         (Into, Item, Code.Destination.Slot)
                       and then Vector_Shaped (Code.Destination.Slot)
                       and then (Code.Op = Clear_Array or else Code.Part = 1)
                     then
                        declare
                           Slot : constant Slot_Id := Code.Destination.Slot;
                           Fill : Value_Id;
                        begin
                           if Code.Op = Clear_Array then
                              --  [0540]'s zero image: a zero in every lane,
                              --  a float's being +0.0.
                              Add (V, Instruction'
                                     (Op => Number,
                                      Result =>
                                        Slot_Array_Element (Into, Item, Slot),
                                      Site => Code.Site,
                                      In_Block => Code.In_Block,
                                      Number => 0, others => <>));
                              Fill := Latest;
                           else
                              Fill := Operand (Code, 1);
                           end if;
                           Add (V, Broadcast_Of (Slot, Code), Fill);
                           Replace (V, Whole_Store (Slot, Code), [Latest]);
                        end;
                     elsif Code.Op in Load_Field | Store_Field
                       and then Code.Slot /= No_Slot
                       and then Is_Array (Into, Item, Code.Slot)
                       and then Is_Vector_Slot (Into, Item, Code.Slot)
                       and then Vector_Shaped (Code.Slot)
                       and then Code.Nested.Count = 0
                       and then Element_Total (Code.Part)
                         <= Slot_Array_Length (Into, Item, Code.Slot)
                     then
                        --  An element at a constant position, which the
                        --  lowering names as a field.
                        declare
                           Lanes : constant Natural :=
                             Natural (Slot_Array_Length
                               (Into, Item, Code.Slot));
                           Lane : constant Landin.Types.Magnitude :=
                             Landin.Types.Magnitude (Code.Part) - 1;
                           Parts : Position_Array (1 .. Lanes);
                        begin
                           if Literal_Of (V) /= 0 and then Literal_Of (V) < V
                           then
                              --  A whole literal's last element: the first
                              --  element's value in every lane, which
                              --  stands for the old contents nothing reads,
                              --  each other element put in its lane, and
                              --  the whole stored once.
                              declare
                                 Found : constant Boolean :=
                                   Whole_Literal
                                     (Literal_Of (V), Lanes, Parts);
                              begin
                                 pragma Assert (Found);
                                 Add (V, Broadcast_Of (Code.Slot, Code),
                                      Operand (Code_At (Parts (1)), 1));
                                 for Part in 2 .. Lanes loop
                                    Add (V, Instruction'
                                           (Op => Insert_Lane,
                                            Result =>
                                              Landin.Types.Fixed_Array,
                                            Site => Code.Site,
                                            In_Block => Code.In_Block,
                                            Lanes => Lanes,
                                            Lane_Type => Slot_Array_Element
                                              (Into, Item, Code.Slot),
                                            Number =>
                                              Landin.Types.Magnitude
                                                (Part - 1),
                                            Args => 2,
                                            others => <>),
                                         Latest,
                                         Operand (Code_At (Parts (Part)), 1));
                                 end loop;
                                 Replace
                                   (V, Whole_Store (Code.Slot, Code),
                                    [Latest]);
                              end;
                           elsif Literal_Of (V) /= 0 then
                              --  An earlier element's store of a whole
                              --  literal, which its last one makes.
                              Keep (Held.Values.First + V) := False;
                              Changed := True;
                           elsif Code.Op = Store_Field and then Code.Part = 1
                             and then Lanes > 1
                             and then Whole_Literal (V, Lanes, Parts)
                           then
                              for Part in 1 .. Lanes - 1 loop
                                 Literals.Include (Parts (Part), Parts (Part));
                              end loop;
                              Literals.Include (Parts (Lanes), V);
                              Keep (Held.Values.First + V) := False;
                              Changed := True;
                           elsif Code.Op = Load_Field then
                              Add (V, Whole_Load (Code.Slot, Code));
                              Replace
                                (V, Instruction'
                                   (Op => Extract_Lane,
                                    Result => Code.Result,
                                    Site => Code.Site,
                                    In_Block => Code.In_Block,
                                    Lanes => Lanes,
                                    Lane_Type => Slot_Array_Element
                                      (Into, Item, Code.Slot),
                                    Number => Lane,
                                    others => <>),
                                 [Latest]);
                           else
                              Add (V, Whole_Load (Code.Slot, Code));
                              Add (V, Instruction'
                                     (Op => Insert_Lane,
                                      Result => Landin.Types.Fixed_Array,
                                      Site => Code.Site,
                                      In_Block => Code.In_Block,
                                      Lanes => Lanes,
                                      Lane_Type => Slot_Array_Element
                                        (Into, Item, Code.Slot),
                                      Number => Lane,
                                      Args => 2,
                                      others => <>),
                                   Latest, Operand (Code, 1));
                              Replace
                                (V, Whole_Store (Code.Slot, Code), [Latest]);
                           end if;
                        end;
                     elsif Code.Op = Load_Element
                       and then Code.Slot /= No_Slot
                       and then Is_Array (Into, Item, Code.Slot)
                       and then Is_Vector_Slot (Into, Item, Code.Slot)
                       and then Vector_Shaped (Code.Slot)
                       and then Code.Element_Field = 0
                       and then Code.Nested.Count = 0
                       and then Code.Below_Element.Count = 0
                       and then Code.Variant_Case = 0
                     then
                        declare
                           Index : constant Instruction :=
                             Code_At (Positive (Operand (Code, 1)));
                           Lanes : constant Natural :=
                             Natural (Slot_Array_Length
                               (Into, Item, Code.Slot));
                        begin
                           if Index.Op = Number and then not Index.Negated
                             and then Index.Number
                               < Landin.Types.Magnitude (Lanes)
                           then
                              Add (V, Whole_Load (Code.Slot, Code));
                              Replace
                                (V, Instruction'
                                   (Op => Extract_Lane,
                                    Result => Code.Result,
                                    Site => Code.Site,
                                    In_Block => Code.In_Block,
                                    Lanes => Lanes,
                                    Lane_Type => Slot_Array_Element
                                      (Into, Item, Code.Slot),
                                    Number => Index.Number,
                                    others => <>),
                                 [Latest]);
                           end if;
                        end;
                     end if;
                  end;
               end loop;
            end if;
         end;
      end loop;
      if Changed then
         Rewriting.Compact (Into, Keep, Additions);
         Landin.IR.Verifier.Verify_Pass (Into, Facts);
      end if;
   end Run_On_Verified;

end Landin.IR.Vector_Slots;
