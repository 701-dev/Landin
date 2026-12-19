with Ada.Containers.Vectors;
with Landin.IR.Rewriting;
with Landin.IR.Verifier;
with Landin.Source.Names;

package body Landin.IR.Distinct_Scalars is
   use type Landin.Machine.Convention;
   use type Landin.Source.Names.Name_Id;

   subtype Code_Ref is Code_Vectors.Constant_Reference_Type;

   package Flag_Vectors is new Ada.Containers.Vectors (Positive, Boolean);
   package Index_Vectors is new Ada.Containers.Vectors (Positive, Natural);
   package Kind_Vectors is new Ada.Containers.Vectors
     (Positive, Landin.Types.Scalar_Name, Landin.Types."=");
   package Shape_Vectors is new Ada.Containers.Vectors
     (Positive, Field_Shape);
   package Value_Maps is new Ada.Containers.Vectors (Positive, Value_Id);
   package Slot_Lists is new Ada.Containers.Vectors (Positive, Slot_Id);

   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective)
   is
      use type Landin.Optimization.Objective;
      --  At speed, Landin.IR.In_Place reads a local filled only by whole
      --  copies from memory where the bytes lie (D4760), which a field
      --  store would defeat: there only a copy out of a frame slot, which
      --  scalar replacement can then split, becomes a load and a store.
      From_Memory : constant Boolean :=
        Objective /= Landin.Optimization.Speed;
      Nominals : constant Natural := Nominal_Type_Count (Into);
      --  By nominal position: whether the type moves, its base, and the
      --  whole shape an address of it reaches.
      Moves : Flag_Vectors.Vector;
      Base : Kind_Vectors.Vector;
      Whole : Shape_Vectors.Vector;
      --  By position in Into.Signature_Parts: the nominal position of a
      --  parameter that moved, else zero.
      Part_Moved : Index_Vectors.Vector;
      --  By signature: the nominal position of its moved single result,
      --  else zero; whether its calls passed a hidden result address
      --  before this pass; whether anything in it moved.
      Result_Moved : Index_Vectors.Vector;
      Old_Hidden, Changed : Flag_Vectors.Vector;
      --  Each moved parameter's or result's whole slot and the scalar slot
      --  that now carries it, by item.
      Pair_Item : Index_Vectors.Vector;
      Pair_Whole, Pair_Piece : Slot_Lists.Vector;

      function Position_Of (Nominal : Nominal_Type_Id) return Natural
        is (if Nominal = No_Nominal_Type
              or else not Nominal_Identities.Holds (Into, Nominal)
            then 0 else Nominal_Identities.Position (Into, Nominal));

      function Sig (Id : Signature_Id) return Signature_Record
        is (Into.Signatures.Element (Positive (Id)));

      --  Whether a part names Nominal's type as a value or result.
      function Names (Part : Signature_Part) return Natural
        is (if Part.Kind = Landin.Types.Aggregate
            then Position_Of (Part.Nominal) else 0);

      --  Every type the signature names by value stops moving.
      procedure Keep_All (Id : Signature_Id);
      procedure Keep_All (Id : Signature_Id) is
         Held : constant Signature_Record := Sig (Id);
      begin
         for P in 1 .. Held.Parameters.Count loop
            if Names (Into.Signature_Parts.Element
                        (Held.Parameters.First + P)) /= 0
            then
               Moves (Names (Into.Signature_Parts.Element
                               (Held.Parameters.First + P))) := False;
            end if;
         end loop;
         for R in 1 .. Held.Results.Count loop
            if Names (Into.Signature_Parts.Element
                        (Held.Results.First + R)) /= 0
            then
               Moves (Names (Into.Signature_Parts.Element
                               (Held.Results.First + R))) := False;
            end if;
         end loop;
      end Keep_All;

      procedure Choose_Types;
      procedure Choose_Types is
      begin
         Moves.Append (False, Ada.Containers.Count_Type (Nominals));
         Base.Append (Landin.Types.Bool, Ada.Containers.Count_Type (Nominals));
         Whole.Append ((others => <>), Ada.Containers.Count_Type (Nominals));
         for P in 1 .. Nominals loop
            declare
               Id : constant Nominal_Type_Id := Nth_Nominal_Type (Into, P);
            begin
               if Position_Of (Id) = P
                 and then Is_Distinct (Into, Id)
                 and then Nominal_Field_Count (Into, Id) = 1
               then
                  declare
                     Field : constant Field_Shape :=
                       Nth_Nominal_Field (Into, Id, 1);
                  begin
                     if Field.Kind = Scalar_Field_Shape
                       and then Field.Packing.Bits = 0
                       and then Field.Atoms = No_Atom_Set
                       and then Field.Signature = No_Signature
                       and then Field.Pointee = No_Pointee
                     then
                        Moves (P) := True;
                        Base (P) := Field.Element;
                     end if;
                  end;
               end if;
            end;
         end loop;

         --  An erased receiver travels as its object's address.
         for E in 1 .. Evidence_Count (Into) loop
            declare
               Shape : constant Field_Shape :=
                 Evidence_Represented (Into, Evidence_Id (E));
            begin
               if Evidence_Is_Erased (Into, Evidence_Id (E))
                 and then Position_Of (Shape.Nominal) /= 0
               then
                  Moves (Position_Of (Shape.Nominal)) := False;
               end if;
            end;
         end loop;

         --  A transport something outside the program may rely on.
         for S in 1 .. Natural (Into.Signatures.Length) loop
            declare
               Held : constant Signature_Record :=
                 Into.Signatures.Element (S);
            begin
               if not Held.C_ABI
                 and then (Held.Machine /= Landin.Machine.Ordinary
                           or else Held.Variadic)
               then
                  Keep_All (Signature_Id (S));
               end if;
            end;
         end loop;
         for I in 1 .. Natural (Into.Items.Length) loop
            declare
               Held : constant Item_Record := Into.Items.Element (I);
            begin
               if Held.Kind = Routine
                 and then Held.Signature /= No_Signature
                 and then not Sig (Held.Signature).C_ABI
                 and then (Held.External
                           or else Held.Link_Name
                             /= Landin.Source.Names.No_Name)
               then
                  Keep_All (Held.Signature);
               end if;
            end;
         end loop;

         for P in 1 .. Nominals loop
            if Moves (P) then
               declare
                  Id : constant Nominal_Type_Id := Nth_Nominal_Type (Into, P);
                  Fields : constant Field_Shape_Array (1 .. 1) :=
                    [1 => Nth_Nominal_Field (Into, Id, 1)];
                  First : constant Natural := Add_Shape_Run (Into, Fields);
               begin
                  Whole (P) :=
                    (Kind           => Aggregate_Field_Shape,
                     Element        => Landin.Types.Bool,
                     Length         => 1,
                     Cases          => 1,
                     Payloads_First => First,
                     Nominal        => Id,
                     others         => <>);
               end;
            end if;
         end loop;
      end Choose_Types;

      --  Rewrite every Landin signature's moving parts in place.
      procedure Move_Signatures;
      procedure Move_Signatures is
      begin
         Part_Moved.Append (0, Into.Signature_Parts.Length);
         for S in 1 .. Natural (Into.Signatures.Length) loop
            declare
               Held : constant Signature_Record :=
                 Into.Signatures.Element (S);
               Result : constant Signature_Part :=
                 (if Held.Results.Count = 1
                  then Into.Signature_Parts.Element (Held.Results.First + 1)
                  else (others => <>));
               Moved : Boolean := False;
            begin
               Old_Hidden.Append
                 (Held.Results.Count > 1
                  or else (Held.Results.Count = 1
                           and then Result.Kind in Landin.Types.Aggregate
                                                 | Landin.Types.Fixed_Array));
               Result_Moved.Append (0);
               if not Held.C_ABI then
                  for P in 1 .. Held.Parameters.Count loop
                     declare
                        At_Part : constant Positive :=
                          Held.Parameters.First + P;
                        Part : Signature_Part :=
                          Into.Signature_Parts.Element (At_Part);
                     begin
                        if Part.Convention = In_Value
                          and then Names (Part) /= 0
                          and then Moves (Names (Part))
                        then
                           Part_Moved (At_Part) := Names (Part);
                           Part.Kind := Base (Names (Part));
                           Part.Nominal := No_Nominal_Type;
                           Into.Signature_Parts.Replace_Element
                             (At_Part, Part);
                           Moved := True;
                        end if;
                     end;
                  end loop;
                  if Held.Results.Count = 1
                    and then Held.Errors = No_Atom_Set
                    and then Names (Result) /= 0
                    and then Moves (Names (Result))
                  then
                     declare
                        Part : Signature_Part := Result;
                     begin
                        Part.Kind := Base (Names (Result));
                        Part.Nominal := No_Nominal_Type;
                        Into.Signature_Parts.Replace_Element
                          (Held.Results.First + 1, Part);
                        Result_Moved (S) := Names (Result);
                        Moved := True;
                     end;
                  end if;
               end if;
               Changed.Append (Moved);
            end;
         end loop;
      end Move_Signatures;

      --  Copy every item into fresh slot, parameter, code and operand
      --  runs, adding each moved routine's glue and each call's.
      procedure Rebuild;
      procedure Rebuild is
         Slots : Slot_Vectors.Vector;
         Params : Slot_Ref_Vectors.Vector;
         Code : Code_Vectors.Vector;
         Args : Value_Ref_Vectors.Vector;
         Assembled : Assembly_Operand_Vectors.Vector;
      begin
         Slots.Reserve_Capacity (Into.Slots.Length);
         Params.Reserve_Capacity (Into.Parameters.Length);
         Code.Reserve_Capacity (Into.Code.Length);
         Args.Reserve_Capacity (Into.Operands.Length);
         Assembled.Reserve_Capacity (Into.Assembly_Operands.Length);
         for I in 1 .. Natural (Into.Items.Length) loop
            declare
               Old : constant Item_Record := Into.Items.Element (I);
               Held : Item_Record := Old;
               Map : Value_Maps.Vector;
               Own : constant Signature_Id := Old.Signature;
               Moved_Own : constant Boolean :=
                 Old.Kind = Routine and then not Old.External
                 and then Own /= No_Signature
                 and then Changed (Positive (Own));
               Own_Held : constant Signature_Record :=
                 (if Own /= No_Signature then Sig (Own)
                  else (others => <>));
               Hidden : constant Natural :=
                 (if Moved_Own and then Old_Hidden (Positive (Own))
                  then 1 else 0);
               --  Old parameter slot by position, and its new scalar.
               Entry_From, Entry_To : Slot_Lists.Vector;
               Entry_Type : Kind_Vectors.Vector;
               Result_Whole, Result_Slot : Slot_Id := No_Slot;
               Result_Type : Landin.Types.Scalar_Name := Landin.Types.Bool;
               --  By old slot: the frame slot an address slot only ever
               --  holds the whole address of, else No_Slot.
               Home : Slot_Lists.Vector;
               Entry_Value : constant Natural :=
                 (if Old.Kind = Routine and then Old.Blocks.Count > 0
                    and then Into.Blocks
                      (Old.Blocks.First + Positive (First_Block)).Values > 0
                  then Into.Blocks
                      (Old.Blocks.First + Positive (First_Block)).First_Value
                    - Old.Values.First + 1
                  else 0);

               function New_Slot (Made : Slot_Record) return Slot_Id;
               function New_Slot (Made : Slot_Record) return Slot_Id is
               begin
                  Slots.Append (Made);
                  return Slot_Id (Natural (Slots.Length) - Held.Slots.First);
               end New_Slot;

               function Append
                 (Made : Instruction; Operands : Value_Ref_Vectors.Vector)
                  return Value_Id;
               function Append
                 (Made : Instruction; Operands : Value_Ref_Vectors.Vector)
                  return Value_Id
               is
                  At_Block : constant Positive :=
                    Old.Blocks.First + Positive (Made.In_Block);
                  First_Arg : constant Natural := Natural (Args.Length);
                  First_Asm : constant Natural := Natural (Assembled.Length);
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

               function None return Value_Ref_Vectors.Vector
                 is (Value_Ref_Vectors.Empty_Vector);

               function One (Value : Value_Id) return Value_Ref_Vectors.Vector
                 is (Value_Ref_Vectors.To_Vector (Value, 1));

               Operands : Value_Ref_Vectors.Vector;
               Passed : Value_Ref_Vectors.Vector;

               procedure Discard (Value : Value_Id) is null;

               function Made_At (Value : Value_Id) return Code_Ref
                 is (Code.Constant_Reference
                       (Held.Values.First + Positive (Value)));

               function Zero
                 (Of_Type : Landin.Types.Scalar_Name; Like : Instruction)
                  return Value_Id
                 is (Append
                       ((if Of_Type = Landin.Types.Bool
                         then Instruction'
                           (Op => Truth, Result => Of_Type,
                            Site => Like.Site, In_Block => Like.In_Block,
                            Truth => False, others => <>)
                         else Instruction'
                           (Op => Number, Result => Of_Type,
                            Site => Like.Site, In_Block => Like.In_Block,
                            Number => 0, others => <>)),
                        None));

               --  An address slot of the moving type at Nominal, holding
               --  Address, made just before Like.
               function Through
                 (Nominal : Positive; Address : Value_Id; Like : Instruction)
                  return Slot_Id;
               function Through
                 (Nominal : Positive; Address : Value_Id; Like : Instruction)
                  return Slot_Id
               is
                  Witness : constant Slot_Id :=
                    New_Slot
                      (Slot_Record'(Of_Type   => Landin.Types.Usize,
                                    Element   => Whole (Nominal),
                                    Addressed => True,
                                    Site      => Like.Site,
                                    others    => <>));
               begin
                  Discard (Append
                    (Instruction'(Op => Store, Site => Like.Site,
                                  In_Block => Like.In_Block,
                                  Slot => Witness, others => <>),
                     One (Address)));
                  return Witness;
               end Through;

               --  The moving type a whole frame slot holds, by nominal
               --  position, else zero.
               function Slot_Type (Slot : Slot_Id) return Natural;
               function Slot_Type (Slot : Slot_Id) return Natural is
               begin
                  if Slot = No_Slot or else Natural (Slot) > Old.Slots.Count
                  then
                     return 0;
                  end if;
                  declare
                     Held_Slot : constant Slot_Record :=
                       Slots.Element (Held.Slots.First + Positive (Slot));
                  begin
                     if Held_Slot.Aggregate and then not Held_Slot.Addressed
                       and then not Held_Slot.Array_Shape
                       and then Held_Slot.Fields.Count = 1
                       and then Position_Of (Held_Slot.Nominal) /= 0
                       and then Moves (Position_Of (Held_Slot.Nominal))
                     then
                        return Position_Of (Held_Slot.Nominal);
                     end if;
                     return 0;
                  end;
               end Slot_Type;

               --  The moving type an aligned address slot reaches whole.
               function Address_Type (Slot : Slot_Id) return Natural;
               function Address_Type (Slot : Slot_Id) return Natural is
               begin
                  if Slot = No_Slot or else Natural (Slot) > Old.Slots.Count
                  then
                     return 0;
                  end if;
                  declare
                     Held_Slot : constant Slot_Record :=
                       Slots.Element (Held.Slots.First + Positive (Slot));
                  begin
                     if Held_Slot.Addressed and then not Held_Slot.Unaligned
                       and then Held_Slot.Element.Kind = Aggregate_Field_Shape
                       and then Position_Of (Held_Slot.Element.Nominal) /= 0
                       and then Moves (Position_Of (Held_Slot.Element.Nominal))
                     then
                        return Position_Of (Held_Slot.Element.Nominal);
                     end if;
                     return 0;
                  end;
               end Address_Type;

               --  The frame slot a new value addresses whole: a whole
               --  storage address, or a load of an address slot that only
               --  ever holds one.
               function Addressed_Slot (Value : Value_Id) return Slot_Id;
               function Addressed_Slot (Value : Value_Id) return Slot_Id is
                  Made : constant Code_Ref := Made_At (Value);
               begin
                  if Made.Op = Storage_Address
                    and then Made.Destination.Kind = Frame_Slot
                    and then Made.Element_Field = 0
                    and then Made.Nested.Count = 0
                    and then not Made.Indexed_Address
                    and then Slot_Type (Made.Destination.Slot) /= 0
                  then
                     return Made.Destination.Slot;
                  elsif Made.Op = Load and then Made.Slot /= No_Slot
                    and then Natural (Made.Slot) <= Old.Slots.Count
                  then
                     return Home (Positive (Made.Slot));
                  end if;
                  return No_Slot;
               end Addressed_Slot;

               --  The scalar a by-address argument carried: a zero carrier
               --  stays zero, and an address is read through.
               function Read_Argument
                 (Nominal : Positive; Argument : Value_Id;
                  Like : Instruction) return Value_Id;
               function Read_Argument
                 (Nominal : Positive; Argument : Value_Id;
                  Like : Instruction) return Value_Id
               is
                  Is_Num : constant Boolean := Made_At (Argument).Op = Number;
                  Home_Slot : constant Slot_Id := Addressed_Slot (Argument);
               begin
                  if Is_Num then
                     return Zero (Base (Nominal), Like);
                  end if;
                  return Append
                    (Instruction'(Op => Load_Field,
                                  Result => Base (Nominal),
                                  Site => Like.Site,
                                  In_Block => Like.In_Block,
                                  Slot =>
                                    (if Home_Slot /= No_Slot then Home_Slot
                                     else Through (Nominal, Argument, Like)),
                                  Part => 1, others => <>),
                     None);
               end Read_Argument;

               --  Where a whole copy or clear of a moving type reads or
               --  writes it as a field: the frame slot, the slot its
               --  address slot only ever holds, or the address slot.
               function Field_Slot (Place : Storage) return Slot_Id
                 is (if Place.Kind = Frame_Slot then Place.Slot
                     elsif Home (Positive (Place.Address)) /= No_Slot
                     then Home (Positive (Place.Address))
                     else Place.Address);

               --  The moving type of a whole place, else zero.
               function Place_Type (Place : Storage) return Natural
                 is (case Place.Kind is
                        when Frame_Slot => Slot_Type (Place.Slot),
                        when Runtime_Address => Address_Type (Place.Address),
                        when Module_Datum => 0);

               function Whole_Place (Code : Instruction) return Boolean
                 is (Code.Source_Field = 0
                     and then Code.Source_Nested.Count = 0
                     and then Code.Element_Field = 0
                     and then Code.Nested.Count = 0
                     and then Code.Variant_Case = 0
                     and then Code.Variant_Payload_Field = 0
                     and then Code.Args = 0);
               procedure Find_Homes;
               procedure Find_Homes is
                  Mixed : Flag_Vectors.Vector;

                  procedure Mix (Slot : Slot_Id);
                  procedure Mix (Slot : Slot_Id) is
                  begin
                     if Slot /= No_Slot
                       and then Natural (Slot) <= Old.Slots.Count
                     then
                        Mixed (Positive (Slot)) := True;
                     end if;
                  end Mix;
               begin
                  Home.Append
                    (No_Slot, Ada.Containers.Count_Type (Old.Slots.Count));
                  Mixed.Append
                    (False, Ada.Containers.Count_Type (Old.Slots.Count));
                  for P in 1 .. Old.Parameters.Count loop
                     Mix (Into.Parameters.Element (Old.Parameters.First + P));
                  end loop;
                  for V in 1 .. Old.Values.Count loop
                     declare
                        Was : constant Code_Ref :=
                          Into.Code.Constant_Reference (Old.Values.First + V);
                     begin
                        for A in 1 .. Was.Assembly_Run.Count loop
                           Mix (Into.Assembly_Operands
                                  (Was.Assembly_Run.First + A).Output);
                        end loop;
                        if Was.Op = Store and then Was.Args = 1
                          and then Address_Type (Was.Slot) /= 0
                        then
                           declare
                              Stored : constant Code_Ref :=
                                Into.Code.Constant_Reference
                                  (Old.Values.First + Positive
                                     (Into.Operands.Element
                                        (Was.First_Arg + 1)));
                              Target : constant Slot_Id :=
                                (if Stored.Op = Storage_Address
                                   and then Stored.Destination.Kind
                                     = Frame_Slot
                                   and then Stored.Element_Field = 0
                                   and then Stored.Nested.Count = 0
                                   and then not Stored.Indexed_Address
                                   and then Slot_Type
                                     (Stored.Destination.Slot)
                                     = Address_Type (Was.Slot)
                                 then Stored.Destination.Slot
                                 else No_Slot);
                           begin
                              if Target = No_Slot
                                or else (Home (Positive (Was.Slot))
                                           /= No_Slot
                                         and then Home (Positive (Was.Slot))
                                           /= Target)
                              then
                                 Mix (Was.Slot);
                              else
                                 Home (Positive (Was.Slot)) := Target;
                              end if;
                           end;
                        end if;
                     end;
                  end loop;
                  for S in 1 .. Old.Slots.Count loop
                     if Mixed (S) then
                        Home (S) := No_Slot;
                     end if;
                  end loop;
               end Find_Homes;
            begin
               Held.Slots := (First => Natural (Slots.Length), Count => 0);
               for S in 1 .. Old.Slots.Count loop
                  Slots.Append (Into.Slots.Element (Old.Slots.First + S));
               end loop;
               Find_Homes;

               --  The routine's own glue: a scalar slot for each moved
               --  parameter and for a moved result.
               Held.Parameters :=
                 (First => Natural (Params.Length), Count => 0);
               for P in 1 .. Old.Parameters.Count loop
                  declare
                     Slot : constant Slot_Id :=
                       Into.Parameters.Element (Old.Parameters.First + P);
                     Index : constant Integer := P - Hidden;
                  begin
                     if Moved_Own and then Hidden = 1 and then P = 1
                       and then Result_Moved (Positive (Own)) /= 0
                     then
                        --  The hidden result address is no longer passed.
                        declare
                           At_Slot : constant Positive :=
                             Held.Slots.First + Positive (Slot);
                           Was : Slot_Record := Slots.Element (At_Slot);
                        begin
                           Was.Declaration := No_Declaration;
                           Slots.Replace_Element (At_Slot, Was);
                        end;
                     elsif Moved_Own and then Index >= 1
                       and then Index <= Own_Held.Parameters.Count
                       and then Part_Moved
                         (Own_Held.Parameters.First + Index) /= 0
                     then
                        declare
                           Was : constant Slot_Record :=
                             Slots.Element
                               (Held.Slots.First + Positive (Slot));
                           Of_Type : constant Landin.Types.Scalar_Name :=
                             Base (Part_Moved
                               (Own_Held.Parameters.First + Index));
                           Made : constant Slot_Id :=
                             New_Slot (Slot_Record'(Of_Type => Of_Type,
                                                    Site => Was.Site,
                                                    others => <>));
                        begin
                           Entry_From.Append (Slot);
                           Entry_To.Append (Made);
                           Pair_Item.Append (I);
                           Pair_Whole.Append (Slot);
                           Pair_Piece.Append (Made);
                           Entry_Type.Append (Of_Type);
                           Params.Append (Made);
                           Held.Parameters.Count :=
                             Held.Parameters.Count + 1;
                        end;
                     else
                        Params.Append (Slot);
                        Held.Parameters.Count := Held.Parameters.Count + 1;
                     end if;
                  end;
               end loop;
               if Moved_Own and then Result_Moved (Positive (Own)) /= 0 then
                  Result_Whole := Old.Returns_To;
                  Result_Type := Base (Result_Moved (Positive (Own)));
                  Result_Slot := New_Slot
                    (Slot_Record'(Of_Type => Result_Type,
                                  Site => Slots.Element
                                    (Held.Slots.First
                                       + Positive (Result_Whole)).Site,
                                  others => <>));
                  Held.Returns_To := Result_Slot;
                  Pair_Item.Append (I);
                  Pair_Whole.Append (Result_Whole);
                  Pair_Piece.Append (Result_Slot);
                  Held.Result := Result_Type;
                  Held.Nominal := No_Nominal_Type;
                  Held.Fields := (others => <>);
               end if;

               Held.Values := (First => Natural (Code.Length), Count => 0);
               for B in 1 .. Old.Blocks.Count loop
                  Into.Blocks (Old.Blocks.First + B).First_Value := 0;
                  Into.Blocks (Old.Blocks.First + B).Values := 0;
               end loop;
               Map.Append (No_Value, Ada.Containers.Count_Type
                 (Old.Values.Count));
               for V in 1 .. Old.Values.Count loop
                  declare
                     Was : constant Code_Ref :=
                       Into.Code.Constant_Reference (Old.Values.First + V);
                  begin
                     Operands.Clear;
                     if V = Entry_Value then
                        for E in 1 .. Natural (Entry_From.Length) loop
                           declare
                              Value : constant Value_Id := Append
                                (Instruction'(Op => Load,
                                              Result => Entry_Type (E),
                                              Site => Was.Site,
                                              In_Block => First_Block,
                                              Slot => Entry_To (E),
                                              others => <>), None);
                           begin
                              Discard (Append
                                (Instruction'(Op => Store_Field,
                                              Site => Was.Site,
                                              In_Block => First_Block,
                                              Slot => Entry_From (E),
                                              Part => 1, others => <>),
                                 One (Value)));
                           end;
                        end loop;
                     end if;
                     for A in 1 .. Was.Args loop
                        declare
                           Before : constant Value_Id :=
                             Into.Operands.Element (Was.First_Arg + A);
                        begin
                           if Map (Positive (Before)) = No_Value then
                              raise Landin.Compiler_Defect with
                                "distinct transport lost an operand";
                           end if;
                           Operands.Append (Map (Positive (Before)));
                        end;
                     end loop;

                     if Was.Op in Call | Indirect_Call
                       and then Was.Signature /= No_Signature
                       and then Changed (Positive (Was.Signature))
                     then
                        declare
                           Called : constant Signature_Record :=
                             Sig (Was.Signature);
                           Offset : constant Natural :=
                             (if Was.Op = Indirect_Call then 1 else 0);
                           Had_Hidden : constant Natural :=
                             (if Old_Hidden (Positive (Was.Signature))
                              then 1 else 0);
                           Result_Position : constant Natural :=
                             Result_Moved (Positive (Was.Signature));
                           Moved_Result : constant Boolean :=
                             Result_Position /= 0;
                           Destination : Value_Id := No_Value;
                           Now : Instruction := Was.Element.all;
                        begin
                           Passed.Clear;
                           for A in 1 .. Offset loop
                              Passed.Append (Operands (A));
                           end loop;
                           if Had_Hidden = 1 then
                              if Moved_Result then
                                 Destination := Operands (Offset + 1);
                              else
                                 Passed.Append (Operands (Offset + 1));
                              end if;
                           end if;
                           for P in 1 .. Called.Parameters.Count loop
                              declare
                                 Argument : constant Value_Id :=
                                   Operands (Offset + Had_Hidden + P);
                                 At_Part : constant Positive :=
                                   Called.Parameters.First + P;
                              begin
                                 if Part_Moved (At_Part) /= 0 then
                                    Passed.Append
                                      (Read_Argument
                                         (Part_Moved (At_Part), Argument,
                                          Was));
                                 else
                                    Passed.Append (Argument);
                                 end if;
                              end;
                           end loop;
                           for A in Offset + Had_Hidden
                                      + Called.Parameters.Count + 1
                                    .. Was.Args
                           loop
                              Passed.Append (Operands (A));
                           end loop;
                           if Moved_Result then
                              Now.Result := Base (Result_Position);
                           end if;
                           Map (V) := Append (Now, Passed);
                           if Moved_Result
                             and then Made_At (Destination).Op /= Number
                           then
                              Discard (Append
                                (Instruction'
                                   (Op => Store_Field, Site => Was.Site,
                                    In_Block => Was.In_Block,
                                    Slot =>
                                      (if Addressed_Slot (Destination)
                                            /= No_Slot
                                       then Addressed_Slot (Destination)
                                       else Through
                                         (Result_Position, Destination, Was)),
                                    Part => 1, others => <>),
                                 One (Map (V))));
                           end if;
                        end;
                     elsif Was.Op = Copy_Array and then Whole_Place (Was)
                       and then (From_Memory
                                 or else Was.Source.Kind = Frame_Slot
                                 or else (Was.Source.Kind = Runtime_Address
                                          and then Home (Positive
                                            (Was.Source.Address)) /= No_Slot))
                       and then Place_Type (Was.Source) /= 0
                       and then Place_Type (Was.Source)
                         = Place_Type (Was.Destination)
                     then
                        declare
                           Value : constant Value_Id := Append
                             (Instruction'(Op => Load_Field,
                                           Result => Base
                                             (Place_Type (Was.Source)),
                                           Site => Was.Site,
                                           In_Block => Was.In_Block,
                                           Slot => Field_Slot (Was.Source),
                                           Part => 1, others => <>), None);
                        begin
                           Discard (Append
                             (Instruction'(Op => Store_Field,
                                           Site => Was.Site,
                                           In_Block => Was.In_Block,
                                           Slot => Field_Slot
                                             (Was.Destination),
                                           Part => 1, others => <>),
                              One (Value)));
                        end;
                     elsif Was.Op = Clear_Array and then Whole_Place (Was)
                       and then Place_Type (Was.Destination) /= 0
                     then
                        Discard (Append
                          (Instruction'(Op => Store_Field,
                                        Site => Was.Site,
                                        In_Block => Was.In_Block,
                                        Slot => Field_Slot (Was.Destination),
                                        Part => 1, others => <>),
                           One (Zero
                             (Base (Place_Type (Was.Destination)), Was))));
                     elsif Was.Op = Leave and then Result_Slot /= No_Slot then
                        declare
                           Value : constant Value_Id := Append
                             (Instruction'(Op => Load_Field,
                                           Result => Result_Type,
                                           Site => Was.Site,
                                           In_Block => Was.In_Block,
                                           Slot => Result_Whole,
                                           Part => 1, others => <>), None);
                        begin
                           Discard (Append
                             (Instruction'(Op => Store, Site => Was.Site,
                                           In_Block => Was.In_Block,
                                           Slot => Result_Slot,
                                           others => <>), One (Value)));
                           Map (V) := Append (Was.Element.all, One (Value));
                        end;
                     else
                        Map (V) := Append (Was.Element.all, Operands);
                     end if;
                  end;
               end loop;
               Held.Slots.Count := Natural (Slots.Length) - Held.Slots.First;
               Into.Items.Replace_Element (I, Held);
            end;
         end loop;
         Into.Slots.Move (Slots);
         Into.Parameters.Move (Params);
         Into.Code.Move (Code);
         Into.Operands.Move (Args);
         Into.Assembly_Operands.Move (Assembled);
      end Rebuild;

      --  Drop the address temporaries the copies no longer read: a
      --  compiler address slot nothing but stores names, the stores, and
      --  the unused addresses and address loads they leave.  Scalar
      --  replacement then sees the slots those addresses named whole.
      procedure Sweep;
      procedure Sweep is
         Keep : Rewriting.Keep_Vectors.Vector;
         Dropped : Boolean := False;
      begin
         Keep.Append (True, Into.Code.Length);
         for I in 1 .. Natural (Into.Items.Length) loop
            declare
               Held : constant Item_Record := Into.Items.Element (I);
               Uses : Index_Vectors.Vector;
               Refs : Index_Vectors.Vector;
               Candidate : Flag_Vectors.Vector;

               procedure Ref (Slot : Slot_Id; By : Integer := 1);
               procedure Ref (Slot : Slot_Id; By : Integer := 1) is
               begin
                  if Slot /= No_Slot
                    and then Natural (Slot) <= Held.Slots.Count
                  then
                     Refs (Positive (Slot)) := Refs (Positive (Slot)) + By;
                  end if;
               end Ref;

               procedure Bar (Slot : Slot_Id);
               procedure Bar (Slot : Slot_Id) is
               begin
                  if Slot /= No_Slot
                    and then Natural (Slot) <= Held.Slots.Count
                  then
                     Candidate (Positive (Slot)) := False;
                  end if;
               end Bar;

               procedure Ref_Place (Place : Storage);
               procedure Ref_Place (Place : Storage) is
               begin
                  case Place.Kind is
                     when Frame_Slot => Ref (Place.Slot);
                     when Runtime_Address => Ref (Place.Address);
                     when Module_Datum => null;
                  end case;
               end Ref_Place;
            begin
               if Held.Kind = Routine and then Held.Values.Count > 0 then
                  Uses.Append (0, Ada.Containers.Count_Type
                    (Held.Values.Count));
                  Refs.Append (0, Ada.Containers.Count_Type
                    (Held.Slots.Count));
                  for S in 1 .. Held.Slots.Count loop
                     declare
                        Slot : constant Slot_Record :=
                          Into.Slots.Element (Held.Slots.First + S);
                     begin
                        Candidate.Append
                          (Slot.Addressed
                           and then Slot.Declaration = No_Declaration
                           and then Slot.Home = No_Slot
                           and then Slot.Origin = No_Slot
                           and then Slot.Inlined = 0);
                     end;
                  end loop;
                  for P in 1 .. Held.Parameters.Count loop
                     Bar (Into.Parameters.Element (Held.Parameters.First + P));
                  end loop;
                  Bar (Held.Returns_To);
                  for A in 1 .. Held.Aliases.Count loop
                     declare
                        Place : constant Storage :=
                          Into.Aliases.Element
                            (Held.Aliases.First + A).Info.Place;
                     begin
                        case Place.Kind is
                           when Frame_Slot => Bar (Place.Slot);
                           when Runtime_Address => Bar (Place.Address);
                           when Module_Datum => null;
                        end case;
                     end;
                  end loop;
                  for V in 1 .. Held.Values.Count loop
                     declare
                        Code : constant Code_Ref :=
                          Into.Code.Constant_Reference (Held.Values.First + V);
                     begin
                        for A in 1 .. Code.Args loop
                           declare
                              Operand : constant Positive := Positive
                                (Into.Operands.Element (Code.First_Arg + A));
                           begin
                              Uses (Operand) := Uses (Operand) + 1;
                           end;
                        end loop;
                        if Code.Op /= Store then
                           Ref (Code.Slot);
                        end if;
                        Ref_Place (Code.Source);
                        Ref_Place (Code.Destination);
                        for A in 1 .. Code.Assembly_Run.Count loop
                           Bar (Into.Assembly_Operands
                                  (Code.Assembly_Run.First + A).Output);
                        end loop;
                     end;
                  end loop;
                  for V in reverse 1 .. Held.Values.Count loop
                     declare
                        Code : constant Code_Ref :=
                          Into.Code.Constant_Reference (Held.Values.First + V);
                        Dead : Boolean := False;
                     begin
                        if Code.Op = Store and then Code.Slot /= No_Slot
                          and then Natural (Code.Slot) <= Held.Slots.Count
                        then
                           Dead := Candidate (Positive (Code.Slot))
                             and then Refs (Positive (Code.Slot)) = 0;
                        elsif Code.Op = Storage_Address
                          and then not Code.Indexed_Address
                        then
                           Dead := Uses (V) = 0;
                        elsif Code.Op = Load and then Code.Slot /= No_Slot
                          and then Natural (Code.Slot) <= Held.Slots.Count
                        then
                           Dead := Uses (V) = 0
                             and then Into.Slots.Element
                               (Held.Slots.First + Positive (Code.Slot))
                                 .Addressed;
                           if Dead then
                              Ref (Code.Slot, -1);
                           end if;
                        end if;
                        if Dead then
                           Dropped := True;
                           Keep (Held.Values.First + V) := False;
                           for A in 1 .. Code.Args loop
                              declare
                                 Operand : constant Positive := Positive
                                   (Into.Operands.Element
                                      (Code.First_Arg + A));
                              begin
                                 Uses (Operand) := Uses (Operand) - 1;
                              end;
                           end loop;
                        end if;
                     end;
                  end loop;
               end if;
            end;
         end loop;
         if Dropped then
            Rewriting.Compact (Into, Keep);
         end if;
      end Sweep;

      --  A moved parameter's or result's whole slot that nothing but its
      --  own field loads and stores names is carried by its scalar alone:
      --  those become loads and stores of the scalar, the entry store and
      --  the result's last store, which only copy the scalar to itself, go,
      --  and the whole slot keeps its declaration and nominal and is
      --  described by the scalar as its one piece, as scalar replacement
      --  describes a slot it split.
      procedure Fold;
      procedure Fold is
         Keep : Rewriting.Keep_Vectors.Vector;
         Dropped : Boolean := False;
         --  By slot of the unit: a moved part's scalar.
         Is_Piece : Flag_Vectors.Vector;
      begin
         Keep.Append (True, Into.Code.Length);
         for P in 1 .. Natural (Pair_Item.Length) loop
            declare
               Item : constant Positive := Pair_Item (P);
               Held : constant Item_Record := Into.Items.Element (Item);
               Whole_Slot : constant Slot_Id := Pair_Whole (P);
               Piece : constant Slot_Id := Pair_Piece (P);
               Barred : Boolean := False;

               function Names (Place : Storage) return Boolean
                 is (case Place.Kind is
                        when Frame_Slot => Place.Slot = Whole_Slot,
                        when Runtime_Address => Place.Address = Whole_Slot,
                        when Module_Datum => False);
            begin
               for A in 1 .. Held.Aliases.Count loop
                  Barred := Barred or else Names
                    (Into.Aliases.Element (Held.Aliases.First + A).Info.Place);
               end loop;
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Code_Ref :=
                       Into.Code.Constant_Reference (Held.Values.First + V);
                  begin
                     if Code.Slot = Whole_Slot
                       and then not (Code.Op in Load_Field | Store_Field
                                     and then Code.Nested.Count = 0
                                     and then Code.Part = 1)
                     then
                        Barred := True;
                     end if;
                     Barred := Barred or else Names (Code.Source)
                       or else Names (Code.Destination);
                     for A in 1 .. Code.Assembly_Run.Count loop
                        Barred := Barred or else Into.Assembly_Operands
                          (Code.Assembly_Run.First + A).Output = Whole_Slot;
                     end loop;
                  end;
               end loop;
               if not Barred then
                  for V in 1 .. Held.Values.Count loop
                     declare
                        At_Code : constant Positive := Held.Values.First + V;
                        Code : constant Code_Vectors.Reference_Type :=
                          Into.Code.Reference (At_Code);
                     begin
                        if Code.Slot = Whole_Slot then
                           Code.Op :=
                             (if Code.Op = Load_Field then Load else Store);
                           Code.Slot := Piece;
                        end if;
                     end;
                  end loop;
                  --  A store of the piece's own load copies it to itself.
                  for V in 1 .. Held.Values.Count loop
                     declare
                        At_Code : constant Positive := Held.Values.First + V;
                        Code : constant Code_Ref :=
                          Into.Code.Constant_Reference (At_Code);
                     begin
                        if Code.Op = Store and then Code.Slot = Piece
                          and then Code.Args = 1
                        then
                           declare
                              Stored : constant Positive :=
                                Held.Values.First + Positive
                                  (Into.Operands.Element (Code.First_Arg + 1));
                              Source : constant Code_Ref :=
                                Into.Code.Constant_Reference (Stored);
                           begin
                              if Source.Op = Load and then Source.Slot = Piece
                                and then Source.In_Block = Code.In_Block
                              then
                                 Keep (At_Code) := False;
                                 Dropped := True;
                              end if;
                           end;
                        end if;
                     end;
                  end loop;
                  declare
                     At_Slot : constant Positive :=
                       Held.Slots.First + Positive (Whole_Slot);
                     Was : Slot_Record := Into.Slots.Element (At_Slot);
                  begin
                     Was.First_Piece := Piece;
                     Into.Slots.Replace_Element (At_Slot, Was);
                  end;
               end if;
            end;
         end loop;
         --  A load of a piece that only a dropped store used goes too.
         if Dropped then
            Is_Piece.Append (False, Into.Slots.Length);
            for P in 1 .. Natural (Pair_Item.Length) loop
               Is_Piece (Into.Items.Element (Pair_Item (P)).Slots.First
                         + Positive (Pair_Piece (P))) := True;
            end loop;
            for I in 1 .. Natural (Into.Items.Length) loop
               declare
                  Held : constant Item_Record := Into.Items.Element (I);
                  Uses : Index_Vectors.Vector;
               begin
                  Uses.Append (0, Ada.Containers.Count_Type
                    (Held.Values.Count));
                  for V in 1 .. Held.Values.Count loop
                     if Keep (Held.Values.First + V) then
                        declare
                           Code : constant Code_Ref :=
                             Into.Code.Constant_Reference
                               (Held.Values.First + V);
                        begin
                           for A in 1 .. Code.Args loop
                              declare
                                 Operand : constant Positive := Positive
                                   (Into.Operands.Element
                                      (Code.First_Arg + A));
                              begin
                                 Uses (Operand) := Uses (Operand) + 1;
                              end;
                           end loop;
                        end;
                     end if;
                  end loop;
                  for V in 1 .. Held.Values.Count loop
                     if Keep (Held.Values.First + V) and then Uses (V) = 0 then
                        declare
                           Code : constant Code_Ref :=
                             Into.Code.Constant_Reference
                               (Held.Values.First + V);
                        begin
                           if Code.Op = Load
                             and then Code.Slot /= No_Slot
                             and then Is_Piece
                               (Held.Slots.First + Positive (Code.Slot))
                           then
                              Keep (Held.Values.First + V) := False;
                           end if;
                        end;
                     end if;
                  end loop;
               end;
            end loop;
            Rewriting.Compact (Into, Keep);
         end if;
      end Fold;
   begin
      Choose_Types;
      if not (for some M of Moves => M) then
         return;
      end if;
      Move_Signatures;
      Rebuild;
      Sweep;
      Fold;
      Verifier.Verify_Pass (Into, Facts);
   end Run_On_Verified;

end Landin.IR.Distinct_Scalars;
