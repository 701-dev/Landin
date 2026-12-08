with Landin.IR.Effects;
with Landin.IR.Rewriting;
with Landin.IR.Scratch_Arrays;

package body Landin.IR.Bit_Casts is
   package Counts is new Scratch_Arrays (Natural, 0);

   use type Landin.Optimization.Objective;
   use type Landin.Targets.Architecture;

   --  Whether a value of type From may be read as one of type To.
   function Pair (From, To : Landin.Types.Type_Kind) return Boolean
     is ((From = Landin.Types.F64 and then To = Landin.Types.U64)
         or else (From = Landin.Types.U64 and then To = Landin.Types.F64)
         or else (From = Landin.Types.F32 and then To = Landin.Types.U32)
         or else (From = Landin.Types.U32 and then To = Landin.Types.F32));

   procedure Apply
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective)
   is
      Keep : Rewriting.Keep_Vectors.Vector :=
        Rewriting.Keep_Vectors.To_Vector (True, Into.Code.Length);
      Additions : Rewriting.Addition_Vectors.Vector;
      Changed : Boolean := False;

      procedure Rewrite (Item : Item_Id);

      procedure Rewrite (Item : Item_Id) is
         Held : constant Item_Record := Into.Items.Element (Positive (Item));
         Last : constant Natural := Held.Values.Count;
         Slots : constant Natural := Held.Slots.Count;
         Uses_Owner : constant Counts.Owner := Counts.Create (Last);
         Uses : Counts.Elements renames Uses_Owner.Data.all;
         --  Per slot: its loads, its stores, and whether an address is
         --  taken of it.
         Loads_Owner : constant Counts.Owner := Counts.Create (Slots);
         Loads : Counts.Elements renames Loads_Owner.Data.all;
         Stores_Owner : constant Counts.Owner := Counts.Create (Slots);
         Stores : Counts.Elements renames Stores_Owner.Data.all;
         Taken_Owner : constant Counts.Owner := Counts.Create (Slots);
         Taken : Counts.Elements renames Taken_Owner.Data.all;
         Added : Natural := 0;

         function Code_At (Value : Value_Id) return Instruction
           is (Into.Code.Element (Held.Values.First + Positive (Value)));

         function Slot_At (Slot : Slot_Id) return Slot_Record
           is (Into.Slots.Element (Held.Slots.First + Positive (Slot)));

         function Operand (Value : Value_Id; Index : Positive)
           return Value_Id
           is (Into.Operands.Element (Code_At (Value).First_Arg + Index));

         function Whole (Code : Instruction) return Boolean
           is (Code.Element_Field = 0 and then Code.Nested.Count = 0
               and then Code.Below_Element.Count = 0
               and then Code.Source_Nested.Count = 0
               and then Code.Assembly_Run.Count = 0
               and then Code.Lanes = 0);

         function Address_Slot (Code : Instruction) return Slot_Id
           is (if Code.Op = Place_Address
                 and then Code.Destination.Kind = Frame_Slot
               then Code.Destination.Slot
               elsif Code.Op = Storage_Address
                 and then Code.Destination.Kind = Frame_Slot
               then Code.Destination.Slot
               else No_Slot);

         procedure Drop (Value : Value_Id);
         procedure Drop (Value : Value_Id) is
         begin
            Keep (Held.Values.First + Positive (Value)) := False;
         end Drop;

         --  The load through an address slot at L, if it reads the whole
         --  scalar slot whose address that slot holds, as its bits.
         procedure Try (L : Value_Id);
         procedure Try (L : Value_Id) is
            Read : constant Instruction := Code_At (L);
            A : constant Value_Id := Operand (L, 1);
            Address : constant Slot_Id := Read.Slot;
            Store_Address : Value_Id := No_Value;
            Pointer, Checked, Place : Value_Id;
            Target : Slot_Id;
            type Steps is array (1 .. 4) of Value_Id;
            Converted : Steps := [others => No_Value];
            Conversions : Natural := 0;
         begin
            if Read.Args /= 1 or else not Whole (Read)
              or else Address = No_Slot
              or else Code_At (A).Op /= Load
              or else Code_At (A).Slot /= Address
              or else Code_At (A).In_Block /= Read.In_Block
              or else Uses (Positive (A)) /= 1
              or else Loads (Positive (Address)) /= 1
              or else Stores (Positive (Address)) /= 1
              or else Taken (Positive (Address)) /= 0
            then
               return;
            end if;
            --  The one store of the address, in this block before A.
            for V in reverse 1 .. Natural (A) - 1 loop
               exit when Code_At (Value_Id (V)).In_Block /= Read.In_Block;
               if Code_At (Value_Id (V)).Op = Store
                 and then Code_At (Value_Id (V)).Slot = Address
               then
                  Store_Address := Value_Id (V);
                  exit;
               end if;
            end loop;
            if Store_Address = No_Value then
               return;
            end if;
            Pointer := Operand (Store_Address, 1);
            if Code_At (Pointer).Op /= Pointer_Address
              or else Uses (Positive (Pointer)) /= 1
            then
               return;
            end if;
            Checked := Operand (Pointer, 1);
            --  The null check, then unchecked conversions among usize.
            Place := Checked;
            if Code_At (Place).Op = Range_Check then
               Place := Operand (Place, 1);
            end if;
            while Code_At (Place).Op = Conversion
              and then Code_At (Place).Unchecked
              and then Code_At (Place).Result = Landin.Types.Usize
              and then Code_At (Operand (Place, 1)).Result = Landin.Types.Usize
              and then Uses (Positive (Place)) = 1
            loop
               if Conversions = Steps'Last then
                  return;
               end if;
               Conversions := Conversions + 1;
               Converted (Conversions) := Place;
               Place := Operand (Place, 1);
            end loop;
            if Code_At (Place).Op /= Place_Address
              or else not Whole (Code_At (Place))
              or else Code_At (Place).Destination.Kind /= Frame_Slot
              or else Code_At (Place).In_Block /= Read.In_Block
              or else Uses (Positive (Place)) /= 1
            then
               return;
            end if;
            Target := Code_At (Place).Destination.Slot;
            if Slot_At (Target).Aggregate or else Slot_At (Target).Array_Shape
              or else Slot_At (Target).Addressed
              or else not Pair (Slot_At (Target).Of_Type, Read.Result)
            then
               return;
            end if;
            --  The checked address goes to the pointer and to declared
            --  bindings nothing reads, as `view` is: only a debugger would
            --  see them, and only while the target slot has an address.
            if Checked /= Place
              and then Code_At (Checked).Op /= Range_Check
            then
               return;
            end if;
            declare
               Seen : Natural := 1;
            begin
               for V in Natural (Checked) + 1 .. Natural (L) - 1 loop
                  declare
                     Code : constant Instruction := Code_At (Value_Id (V));
                  begin
                     if Code.Op = Store and then Code.Args = 1
                       and then Into.Operands.Element (Code.First_Arg + 1)
                         = Checked
                     then
                        if Code.Slot = Address
                          or else Loads (Positive (Code.Slot)) /= 0
                          or else Taken (Positive (Code.Slot)) /= 0
                          or else Slot_At (Code.Slot).Aggregate
                        then
                           return;
                        end if;
                        Seen := Seen + 1;
                     end if;
                  end;
               end loop;
               if Seen /= Uses (Positive (Checked)) then
                  return;
               end if;
            end;
            --  Nothing between the address and the load writes the target
            --  slot or memory, or calls.
            for V in Natural (Place) + 1 .. Natural (L) - 1 loop
               declare
                  Code : constant Instruction := Code_At (Value_Id (V));
                  Effect : constant Effects.Effect_Set :=
                    Effects.Of_Code (Code.Op);
               begin
                  if Code.In_Block /= Read.In_Block
                    or else (Code.Op = Store and then Code.Slot = Target)
                    or else (Code.Op /= Store and then Effect.Writes)
                    or else Effect.Calls or else Effect.Control
                    or else Code.Assembly_Run.Count /= 0
                  then
                     return;
                  end if;
               end;
            end loop;
            --  The chain goes; the load reads the slot and casts.
            for V in Natural (Place) .. Natural (L) - 1 loop
               declare
                  Code : constant Instruction := Code_At (Value_Id (V));
               begin
                  if Value_Id (V) = Place or else Value_Id (V) = A
                    or else Value_Id (V) = Store_Address
                    or else Value_Id (V) = Pointer
                    or else Value_Id (V) = Checked
                    or else (for some Step of Converted =>
                               Step = Value_Id (V))
                    or else (Code.Op = Store and then Code.Args = 1
                             and then Into.Operands.Element
                               (Code.First_Arg + 1) = Checked)
                  then
                     Drop (Value_Id (V));
                  end if;
               end;
            end loop;
            declare
               Made : Rewriting.Addition;
               Cast : constant Instruction :=
                 Instruction'(Op => Bit_Cast, Result => Read.Result,
                              Site => Read.Site, In_Block => Read.In_Block,
                              First_Arg => Read.First_Arg, Args => 1,
                              others => <>);
            begin
               Made.Before := Held.Values.First + Positive (L);
               Made.Code := Instruction'
                 (Op => Load, Result => Slot_At (Target).Of_Type,
                  Site => Read.Site, In_Block => Read.In_Block,
                  Slot => Target, others => <>);
               Additions.Append (Made);
               Added := Added + 1;
               Into.Code.Replace_Element
                 (Held.Values.First + Positive (L), Cast);
               Into.Operands.Replace_Element
                 (Cast.First_Arg + 1, Value_Id (Last + Added));
               Changed := True;
            end;
         end Try;
      begin
         for V in 1 .. Last loop
            declare
               Code : constant Instruction := Code_At (Value_Id (V));
               Slot : constant Slot_Id := Address_Slot (Code);
            begin
               for A in 1 .. Code.Args loop
                  declare
                     Used : constant Value_Id :=
                       Into.Operands.Element (Code.First_Arg + A);
                  begin
                     if Used /= No_Value and then Natural (Used) <= Last then
                        Uses (Positive (Used)) := Uses (Positive (Used)) + 1;
                     end if;
                  end;
               end loop;
               if Code.Op = Load and then Code.Slot /= No_Slot then
                  Loads (Positive (Code.Slot)) :=
                    Loads (Positive (Code.Slot)) + 1;
               elsif Code.Op = Store and then Code.Slot /= No_Slot then
                  Stores (Positive (Code.Slot)) :=
                    Stores (Positive (Code.Slot)) + 1;
               end if;
               if Slot /= No_Slot then
                  Taken (Positive (Slot)) := Taken (Positive (Slot)) + 1;
               end if;
            end;
         end loop;
         for V in 1 .. Last loop
            if Code_At (Value_Id (V)).Op = Load_Indirect
              and then Code_At (Value_Id (V)).Result
                in Landin.Types.Scalar_Name
            then
               Try (Value_Id (V));
            end if;
         end loop;
      end Rewrite;
   begin
      if Objective = Landin.Optimization.None
        or else Landin.Targets.Architecture_Of (Facts)
          not in Landin.Targets.X86_64 | Landin.Targets.Arm64
               | Landin.Targets.RV64
      then
         return;
      end if;
      for I in 1 .. Item_Count (Into) loop
         if Kind_Of (Into, Item_Id (I)) = Routine
           and then not Is_External (Into, Item_Id (I))
         then
            Rewrite (Item_Id (I));
         end if;
      end loop;
      if Changed then
         Rewriting.Compact (Into, Keep, Additions);
      end if;
   end Apply;
end Landin.IR.Bit_Casts;
