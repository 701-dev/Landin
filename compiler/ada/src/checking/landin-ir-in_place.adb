with Ada.Containers.Vectors;
with Ada.Unchecked_Deallocation;
with Landin.IR.Control_Flow;
with Landin.IR.Dominance;
with Landin.IR.Effects;
with Landin.IR.Liveness;
with Landin.IR.Origins;
with Landin.IR.Rewriting;
with Landin.IR.Shape_Measurement;
with Landin.IR.Verifier;
with Landin.Machine;

package body Landin.IR.In_Place is
   use type Landin.Optimization.Objective;
   use type Landin.Machine.Convention;
   use type Ada.Containers.Count_Type;

   package Flag_Vectors is new Ada.Containers.Vectors (Positive, Boolean);
   package Count_Vectors is new Ada.Containers.Vectors (Positive, Natural);

   type Flag_Array is array (Positive range <>) of Boolean;
   type Flag_Access is access Flag_Array;
   procedure Free is new Ada.Unchecked_Deallocation (Flag_Array, Flag_Access);
   type Count_Array is array (Positive range <>) of Natural;

   --  Past this many blocks times tracked candidates and views, a routine's
   --  locals are judged by the linear test rather than the block walk.
   Walk_Bound : constant := 1_000_000;
   Many_Stores : constant := Natural'Last;
   type Count_Access is access Count_Array;
   procedure Free is new Ada.Unchecked_Deallocation
     (Count_Array, Count_Access);

   subtype Code_Ref is Code_Vectors.Constant_Reference_Type;

   function Code_Of
     (Into : aliased Unit; Held : Item_Record; Value : Value_Id)
      return Code_Ref
     is (Into.Code.Constant_Reference (Held.Values.First + Positive (Value)));

   function Slot_Of
     (Into : Unit; Held : Item_Record; Slot : Slot_Id) return Slot_Record
     is (Into.Slots.Element (Held.Slots.First + Positive (Slot)));

   function Operand
     (Into : Unit; Code : Instruction; Index : Positive) return Value_Id
     is (Into.Operands.Element (Code.First_Arg + Index));

   --  D106: an aggregate or multiple result arrives through a hidden first
   --  argument, after an indirect call's own address.  The verifier counts
   --  the same way.
   function Hidden_Count
     (Into : Unit; Signature : Signature_Id) return Natural
     is (if Signature_Result_Count (Into, Signature) > 1
           or else
             (Signature_Result_Count (Into, Signature) = 1
              and then Nth_Signature_Result (Into, Signature, 1).Kind
                         in Landin.Types.Aggregate
                          | Landin.Types.Fixed_Array)
         then 1 else 0);

   --  The address slots of one routine that only ever hold an address in
   --  its own frame: every store to one is the address of a frame slot,
   --  as lowering keeps a computed element or a destination it writes
   --  through.  A parameter's slot holds its caller's address instead.
   function Frame_Addresses
     (Into : Unit; Held : Item_Record) return Flag_Vectors.Vector;

   function Frame_Addresses
     (Into : Unit; Held : Item_Record) return Flag_Vectors.Vector
   is
      Count : constant Ada.Containers.Count_Type :=
        Ada.Containers.Count_Type (Held.Slots.Count);
      Stored : Flag_Vectors.Vector := Flag_Vectors.To_Vector (False, Count);
      Other : Flag_Vectors.Vector := Flag_Vectors.To_Vector (False, Count);
   begin
      for P in 1 .. Held.Parameters.Count loop
         Other (Positive (Into.Parameters.Element
           (Held.Parameters.First + P))) := True;
      end loop;
      for V in 1 .. Held.Values.Count loop
         declare
            Code : constant Code_Ref := Code_Of (Into, Held, Value_Id (V));
         begin
            if Code.Op = Store then
               declare
                  Value : constant Code_Ref :=
                    Code_Of (Into, Held, Operand (Into, Code, 1));
               begin
                  if Value.Op in Storage_Address | Place_Address
                    and then Value.Destination.Kind = Frame_Slot
                  then
                     Stored (Positive (Code.Slot)) := True;
                  else
                     Other (Positive (Code.Slot)) := True;
                  end if;
               end;
            elsif Code.Op = Assembly then
               for Which in 1 .. Code.Assembly_Run.Count loop
                  declare
                     Output : constant Slot_Id :=
                       Into.Assembly_Operands.Element
                         (Code.Assembly_Run.First + Which).Output;
                  begin
                     if Output /= No_Slot then
                        Other (Positive (Output)) := True;
                     end if;
                  end;
               end loop;
            end if;
         end;
      end loop;
      for S in 1 .. Held.Slots.Count loop
         Stored (S) := Stored (S) and then not Other (S)
           and then Into.Slots.Element (Held.Slots.First + S).Addressed;
      end loop;
      return Stored;
   end Frame_Addresses;

   --  Whether one instruction may write memory outside the frame of the
   --  routine that runs it, leaving aside what a direct callee's own body
   --  does, which is the summary's question.  Anything that writes and is
   --  not plainly in this frame answers yes; Framed is Frame_Addresses.
   function Writes_Outside
     (Into : Unit; Held : Item_Record; Framed : Flag_Vectors.Vector;
      Code : Instruction) return Boolean;

   function Writes_Outside
     (Into : Unit; Held : Item_Record; Framed : Flag_Vectors.Vector;
      Code : Instruction) return Boolean
   is
      function In_Frame (Place : Storage) return Boolean
        is (case Place.Kind is
               when Frame_Slot => True,
               when Runtime_Address => Framed (Positive (Place.Address)),
               when Module_Datum => False);
   begin
      if not Effects.Of_Code (Code.Op).Writes then
         return False;
      end if;
      case Code.Op is
         when Store =>
            return False;
         when Store_Field | Store_Element =>
            --  An address slot reaches through itself, a shaped slot is
            --  storage in the frame, and no slot is a module datum.
            return Code.Slot = No_Slot
              or else (Into.Slots.Element
                         (Held.Slots.First + Positive (Code.Slot)).Addressed
                       and then not Framed (Positive (Code.Slot)));
         when Copy_Array | Copy_Variant | Clear_Array | Fill_Array
            | Select_Variant | Store_Variant_Field =>
            return not In_Frame (Code.Destination);
         when Call =>
            --  Its failure status is a slot of this frame; its result is
            --  written where its hidden destination says.
            if Hidden_Count (Into, Code.Signature) = 1 then
               declare
                  Destination : constant Code_Ref :=
                    Code_Of (Into, Held, Operand (Into, Code, 1));
               begin
                  return not
                    ((Destination.Op = Storage_Address
                      and then In_Frame (Destination.Destination))
                     or else (Destination.Op = Load
                              and then Framed
                                (Positive (Destination.Slot))));
               end;
            end if;
            return False;
         when others =>
            return True;
      end case;
   end Writes_Outside;

   --  Whether operand Index of a call is a by-value aggregate
   --  source argument: not an indirect callee's address, not a
   --  hidden result destination and not an inout place.
   function By_Value
     (Into : Unit; Code : Instruction; Index : Positive) return Boolean;
   function By_Value
     (Into : Unit; Code : Instruction; Index : Positive) return Boolean
   is
      Offset : constant Natural :=
        (if Code.Op not in Call | Indirect_Call then 0
         else (if Code.Op = Indirect_Call then 1 else 0)
           + Hidden_Count (Into, Code.Signature));
   begin
      if Code.Op not in Call | Indirect_Call
        or else Index <= Offset
        or else Index - Offset
                  > Signature_Parameter_Count
                      (Into, Code.Signature)
      then
         return False;
      end if;
      declare
         Part : constant Signature_Part :=
           Nth_Signature_Parameter
             (Into, Code.Signature, Index - Offset);
      begin
         return Part.Convention /= Inout_Place
           and then Part.Kind
             in Landin.Types.Aggregate | Landin.Types.Fixed_Array;
      end;
   end By_Value;

   --  Every slot one instruction names, with whether it names it as the
   --  target of a plain Load or Store.
   generic
      with procedure Name (Slot : Slot_Id; Plain : Boolean);
   procedure Each_Slot (Into : Unit; Code : Instruction);

   procedure Each_Slot (Into : Unit; Code : Instruction) is
      procedure Name (Place : Storage);
      procedure Name (Place : Storage) is
      begin
         case Place.Kind is
            when Frame_Slot => Name (Place.Slot, False);
            when Runtime_Address => Name (Place.Address, False);
            when Module_Datum => null;
         end case;
      end Name;
   begin
      case Code.Op is
         when Load | Store =>
            Name (Code.Slot, True);
         when Load_Field | Store_Field | Load_Element | Store_Element
            | Call | Indirect_Call =>
            Name (Code.Slot, False);
         when Copy_Array | Copy_Variant =>
            Name (Code.Source);
            Name (Code.Destination);
         when Load_Variant_Tag | Load_Variant_Field =>
            Name (Code.Source);
         when Storage_Address | Place_Address | Clear_Array
            | Fill_Array | Select_Variant | Store_Variant_Field =>
            Name (Code.Destination);
         when Assembly =>
            for Which in 1 .. Code.Assembly_Run.Count loop
               Name (Into.Assembly_Operands.Element
                 (Code.Assembly_Run.First + Which).Output, False);
            end loop;
         when others =>
            null;
      end case;
   end Each_Slot;

   --  Lowering passes a slice or `any` argument through a fresh temporary
   --  copied from its storage.  When nothing between that copy and the
   --  call can write memory, the storage still holds the copied bytes when
   --  the callee receives its address, exactly as D94 passes a named
   --  aggregate: the call is given the storage itself and the copy goes.
   --  A temporary qualifies when the copy and its one address are all that
   --  name it, and that address is one by-value argument of a call later in
   --  the same block.
   procedure Forward
     (Into : in out Unit;
      Item : Item_Id;
      Keep : in out Rewriting.Keep_Vectors.Vector;
      Changed : in out Boolean);

   procedure Forward
     (Into : in out Unit;
      Item : Item_Id;
      Keep : in out Rewriting.Keep_Vectors.Vector;
      Changed : in out Boolean)
   is
      Held : constant Item_Record := Into.Items.Element (Positive (Item));
      Slots : constant Ada.Containers.Count_Type :=
        Ada.Containers.Count_Type (Held.Slots.Count);
      Values : constant Ada.Containers.Count_Type :=
        Ada.Containers.Count_Type (Held.Values.Count);
      --  How often each slot is named, and each value used.
      Named : Count_Vectors.Vector := Count_Vectors.To_Vector (0, Slots);
      Used : Count_Vectors.Vector := Count_Vectors.To_Vector (0, Values);
      --  The copy into each temporary still open in this block, and the
      --  address of that temporary once it is taken.
      Copy_Of : Count_Vectors.Vector := Count_Vectors.To_Vector (0, Slots);
      Address_Of : Count_Vectors.Vector :=
        Count_Vectors.To_Vector (0, Values);
      --  Where that address was taken: the value itself, or the address
      --  a load of a saved carrier stands for.
      Taken_At : Count_Vectors.Vector :=
        Count_Vectors.To_Vector (0, Values);
      --  A saved carrier: the address one store put in an address slot
      --  that one load reads back, as lowering keeps an argument across
      --  later ones.
      Saved : Count_Vectors.Vector := Count_Vectors.To_Vector (0, Slots);
      Open : Count_Vectors.Vector;

      procedure Name (Slot : Slot_Id; Plain : Boolean);
      procedure Name (Slot : Slot_Id; Plain : Boolean) is
         pragma Unreferenced (Plain);
      begin
         if Slot /= No_Slot then
            Named (Positive (Slot)) := Named (Positive (Slot)) + 1;
         end if;
      end Name;

      procedure Name_All is new Each_Slot (Name);

      procedure Close;
      procedure Close is
      begin
         for Slot of Open loop
            Copy_Of (Slot) := 0;
         end loop;
         Open.Clear;
      end Close;

      --  A copy into a temporary this rewrite may remove.
      function Opens (Code : Instruction) return Boolean
        is (Code.Op = Copy_Array
            and then Code.Destination.Kind = Frame_Slot
            and then Code.Destination.Slot /= No_Slot
            and then Code.Element_Field = 0
            and then Code.Nested.Count = 0
            and then Code.Variant_Case = 0
            and then Code.Variant_Payload_Field = 0
            and then Named (Positive (Code.Destination.Slot)) = 2
            and then not Is_Address (Into, Item, Code.Destination.Slot)
            and then Declares (Into, Item, Code.Destination.Slot)
                       = No_Declaration);
   begin
      for P in 1 .. Held.Parameters.Count loop
         Named (Positive (Into.Parameters.Element
           (Held.Parameters.First + P))) := 3;
      end loop;
      if Held.Returns_To /= No_Slot then
         Named (Positive (Held.Returns_To)) := 3;
      end if;
      for A in 1 .. Held.Aliases.Count loop
         declare
            Place : constant Storage :=
              Into.Aliases.Element (Held.Aliases.First + A).Info.Place;
         begin
            Name ((case Place.Kind is
                     when Frame_Slot => Place.Slot,
                     when Runtime_Address => Place.Address,
                     when Module_Datum => No_Slot), False);
         end;
      end loop;
      for V in 1 .. Held.Values.Count loop
         declare
            Code : constant Code_Ref := Code_Of (Into, Held, Value_Id (V));
         begin
            for Index in 1 .. Code.Args loop
               declare
                  Operand_Value : constant Positive :=
                    Positive (Operand (Into, Code, Index));
               begin
                  Used (Operand_Value) := Used (Operand_Value) + 1;
               end;
            end loop;
            Name_All (Into, Code);
         end;
      end loop;

      for B in 1 .. Held.Blocks.Count loop
         Close;
         for Position in 1 .. Length (Into, Item, Block_Id (B)) loop
            declare
               Value : constant Value_Id :=
                 Nth_Value (Into, Item, Block_Id (B), Position);
               Code : constant Code_Ref := Code_Of (Into, Held, Value);
            begin
               --  An address taken of an open temporary, and the call that
               --  receives it by value.
               if Code.Op = Storage_Address
                 and then Code.Destination.Kind = Frame_Slot
                 and then Code.Destination.Slot /= No_Slot
                 and then Copy_Of (Positive (Code.Destination.Slot)) /= 0
                 and then Code.Element_Field = 0
                 and then Code.Nested.Count = 0
                 and then not Code.Indexed_Address
                 and then Used (Positive (Value)) = 1
               then
                  Address_Of (Positive (Value)) :=
                    Natural (Code.Destination.Slot);
                  Taken_At (Positive (Value)) := Natural (Value);
               elsif Code.Op = Store
                 and then Address_Of (Positive (Operand (Into, Code, 1))) /= 0
                 and then Named (Positive (Code.Slot)) = 2
                 and then Is_Address (Into, Item, Code.Slot)
                 and then Declares (Into, Item, Code.Slot) = No_Declaration
               then
                  Saved (Positive (Code.Slot)) :=
                    Natural (Operand (Into, Code, 1));
               elsif Code.Op = Load
                 and then Saved (Positive (Code.Slot)) /= 0
                 and then Used (Positive (Value)) = 1
               then
                  Address_Of (Positive (Value)) :=
                    Address_Of (Saved (Positive (Code.Slot)));
                  Taken_At (Positive (Value)) :=
                    Taken_At (Saved (Positive (Code.Slot)));
               end if;
               if Code.Op in Call | Indirect_Call then
                  for Index in 1 .. Code.Args loop
                     declare
                        Argument : constant Value_Id :=
                          Operand (Into, Code, Index);
                        Slot : constant Natural :=
                          Address_Of (Positive (Argument));
                     begin
                        if Slot /= 0
                          and then Copy_Of (Slot) /= 0
                          and then By_Value (Into, Code, Index)
                        then
                           declare
                              Copy_At : constant Positive :=
                                Held.Values.First + Copy_Of (Slot);
                              Copy : constant Code_Ref :=
                                Into.Code.Constant_Reference (Copy_At);
                              Address_At : constant Positive :=
                                Held.Values.First
                                + Taken_At (Positive (Argument));
                              Address : Instruction :=
                                Into.Code.Constant_Reference (Address_At);
                           begin
                              Address.Destination := Copy.Source;
                              Address.Element_Field := Copy.Source_Field;
                              Address.Nested := Copy.Source_Nested;
                              Into.Code.Replace_Element (Address_At, Address);
                              Keep (Copy_At) := False;
                              Copy_Of (Slot) := 0;
                              Changed := True;
                           end;
                        end if;
                     end;
                  end loop;
               end if;

               --  Anything else that writes may change a copied source.
               --  A copy into another such temporary writes only that, and
               --  a scalar store only its own slot, which matters only to
               --  a source reached through it.
               if Opens (Code) then
                  Copy_Of (Positive (Code.Destination.Slot)) :=
                    Natural (Value);
                  Open.Append (Positive (Code.Destination.Slot));
               elsif Code.Op = Store then
                  declare
                     Reached : Boolean := False;
                  begin
                     for Slot of Open loop
                        if Copy_Of (Slot) /= 0 then
                           declare
                              Source : constant Storage :=
                                Into.Code.Constant_Reference
                                (Held.Values.First + Copy_Of (Slot)).Source;
                           begin
                              Reached := Reached
                                or else (Source.Kind = Runtime_Address
                                         and then Source.Address
                                                    = Code.Slot);
                           end;
                        end if;
                     end loop;
                     if Reached then
                        Close;
                     end if;
                  end;
               elsif Effects.Of_Code (Code.Op).Writes then
                  Close;
               end if;
            end;
         end loop;
      end loop;
   end Forward;

   --  Whether a copy moves one complete value: no field, path, element,
   --  variant case or payload on either side.
   function Whole (Code : Instruction) return Boolean
     is (Code.Op = Copy_Array
         and then Code.Source_Field = 0
         and then Code.Source_Nested.Count = 0
         and then Code.Below_Element.Count = 0
         and then Code.Element_Field = 0
         and then Code.Nested.Count = 0
         and then Code.Variant_Case = 0
         and then Code.Variant_Payload_Field = 0);

   --  The slots of one routine a rewrite of its storage must leave alone:
   --  its parameters, its result, a source alias's place, an assembly
   --  block's output and an in-place parameter's home.
   function Fixed_Slots
     (Into : Unit; Held : Item_Record) return Flag_Vectors.Vector;

   --  A source alias that names a frame slot moves with it, so such a
   --  place is not fixed.
   function Fixed_Slots
     (Into : Unit; Held : Item_Record) return Flag_Vectors.Vector
   is
      Fixed : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector
          (False, Ada.Containers.Count_Type (Held.Slots.Count));
      procedure Fix (Slot : Slot_Id);
      procedure Fix (Slot : Slot_Id) is
      begin
         if Slot /= No_Slot then
            Fixed (Positive (Slot)) := True;
         end if;
      end Fix;
   begin
      for P in 1 .. Held.Parameters.Count loop
         Fix (Into.Parameters.Element (Held.Parameters.First + P));
      end loop;
      Fix (Held.Returns_To);
      for A in 1 .. Held.Aliases.Count loop
         declare
            Place : constant Storage :=
              Into.Aliases.Element (Held.Aliases.First + A).Info.Place;
         begin
            if Place.Kind = Runtime_Address then
               Fix (Place.Address);
            end if;
         end;
      end loop;
      for S in 1 .. Held.Slots.Count loop
         Fix (Into.Slots.Element (Held.Slots.First + S).Home);
      end loop;
      for V in 1 .. Held.Values.Count loop
         declare
            Code : constant Code_Ref := Code_Of (Into, Held, Value_Id (V));
         begin
            if Code.Op = Assembly then
               for Which in 1 .. Code.Assembly_Run.Count loop
                  Fix (Into.Assembly_Operands.Element
                    (Code.Assembly_Run.First + Which).Output);
               end loop;
            end if;
         end;
      end loop;
      return Fixed;
   end Fixed_Slots;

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
      Items : constant Natural := Item_Count (Into);

      --  Whether a call to the routine may write memory outside its
      --  caller's frame: the least answer closed under direct calls.
      Outside : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Items));

      --  At speed, the by-value parameters no write during their call can
      --  reach (Landin.IR.Origins): one is read in place whatever its
      --  routine writes.
      Fenced : Origins.Flag_Vectors.Vector;
      --  The chosen parameters Fenced let through: by item and slot.
      Fenced_Items : Count_Vectors.Vector;
      Fenced_Slots : Count_Vectors.Vector;

      function Was_Fenced (Item : Item_Id; Slot : Slot_Id) return Boolean
        is (for some F in 1 .. Natural (Fenced_Items.Length) =>
              Fenced_Items (F) = Natural (Item)
              and then Fenced_Slots (F) = Natural (Slot));

      --  Whether Forward gave any call its argument's own storage, and
      --  whether any local is read where its copies read.
      Forwarded : Boolean := False;
      Read_Locals : Boolean := False;

      --  The parameters read in place, one entry per pair, in item order.
      Chosen_Items : Count_Vectors.Vector;
      Chosen_Slots : Count_Vectors.Vector;

      function Has_Body (Item : Item_Id) return Boolean
        is (Kind_Of (Into, Item) = Routine
            and then not Is_External (Into, Item));

      procedure Summarize;
      procedure Choose (Item : Item_Id);
      procedure Rewrite (Item : Item_Id; First, Last : Positive);
      procedure Rehome;

      procedure Summarize is
         Callees : Count_Vectors.Vector;
         Callers : Count_Vectors.Vector;
         First : Count_Vectors.Vector :=
           Count_Vectors.To_Vector
             (0, Ada.Containers.Count_Type (Items + 1));
         Edges : Count_Vectors.Vector;
         Work : Count_Vectors.Vector;
      begin
         for I in 1 .. Items loop
            declare
               Item : constant Item_Id := Item_Id (I);
            begin
               if Kind_Of (Into, Item) = Routine
                 and then not Has_Body (Item)
               then
                  Outside (I) := True;
               elsif Has_Body (Item) then
                  declare
                     Held : constant Item_Record := Into.Items.Element (I);
                     Framed : constant Flag_Vectors.Vector :=
                       Frame_Addresses (Into, Held);
                  begin
                     for V in 1 .. Held.Values.Count loop
                        declare
                           Code : constant Code_Ref :=
                             Code_Of (Into, Held, Value_Id (V));
                        begin
                           if Writes_Outside (Into, Held, Framed, Code) then
                              Outside (I) := True;
                           end if;
                           if Code.Op = Call then
                              if Has_Body (Code.Named) then
                                 Callees.Append (Positive (Code.Named));
                                 Callers.Append (I);
                              else
                                 Outside (I) := True;
                              end if;
                           end if;
                        end;
                     end loop;
                  end;
               end if;
            end;
         end loop;

         --  The callers of each routine, grouped by callee.
         for Callee of Callees loop
            First (Callee + 1) := First (Callee + 1) + 1;
         end loop;
         for I in 2 .. Items + 1 loop
            First (I) := First (I) + First (I - 1);
         end loop;
         Edges.Set_Length (Callees.Length);
         declare
            Next : Count_Vectors.Vector := First;
         begin
            for E in 1 .. Natural (Callees.Length) loop
               Next (Callees (E)) := Next (Callees (E)) + 1;
               Edges (Next (Callees (E))) := Callers (E);
            end loop;
         end;

         for I in 1 .. Items loop
            if Outside (I) then
               Work.Append (I);
            end if;
         end loop;
         while not Work.Is_Empty loop
            declare
               Callee : constant Positive := Work.Last_Element;
            begin
               Work.Delete_Last;
               for E in First (Callee) + 1 .. First (Callee + 1) loop
                  if not Outside (Edges (E)) then
                     Outside (Edges (E)) := True;
                     Work.Append (Edges (E));
                  end if;
               end loop;
            end;
         end loop;
      end Summarize;

      --  Whether a shaped parameter is wider than two words.  Copying a
      --  narrower one is two loads and two stores at entry, which a loop
      --  reading it through a carrier the routine keeps in memory repays
      --  with a dependent load on every iteration: a slice searched in a
      --  short hot loop measured slower read in place.  So a narrow
      --  parameter is read in place only outside loops, where the copy is
      --  the larger cost; a wider one saves a copy loop or a string move.
      function Wider_Than_Two_Words
        (Item : Item_Id; Slot : Slot_Id) return Boolean;

      function Wider_Than_Two_Words
        (Item : Item_Id; Slot : Slot_Id) return Boolean
      is
         use type Landin.Targets.Byte_Count;
         Word : constant Landin.Targets.Byte_Count :=
           Landin.Targets.Byte_Count
             (Landin.Targets.Pointer_Width (Facts)) / 8;
         Size : Landin.Targets.Byte_Count;
      begin
         if Is_Array (Into, Item, Slot) then
            Size := Shape_Measurement.Extent
              (Into, Whole_Slot_Array_Shape (Into, Item, Slot), Facts,
               Landin.Targets.Byte_Count'Last).Size;
         else
            declare
               Fields : Field_Shape_Array
                 (1 .. Slot_Field_Count (Into, Item, Slot));
            begin
               for Index in Fields'Range loop
                  Fields (Index) :=
                    Nth_Slot_Field_Shape (Into, Item, Slot, Index);
               end loop;
               Size := Shape_Measurement.Fields_Layout
                 (Into, Fields, Layout_Of (Into, Item, Slot), Facts,
                  Landin.Targets.Byte_Count'Last).Size;
            end;
         end if;
         return Size > 2 * Word;
      end Wider_Than_Two_Words;

      procedure Choose (Item : Item_Id) is
         Held : constant Item_Record := Into.Items.Element (Positive (Item));
         Signature : constant Signature_Id := Held.Signature;
         Candidate : Flag_Vectors.Vector :=
           Flag_Vectors.To_Vector
             (False, Ada.Containers.Count_Type (Held.Slots.Count));
         Narrow : Flag_Vectors.Vector :=
           Flag_Vectors.To_Vector
             (False, Ada.Containers.Count_Type (Held.Slots.Count));
         Any : Boolean := False;
         Any_Narrow : Boolean := False;
      begin
         if Signature /= No_Signature
           and then (Signature_Uses_C_ABI (Into, Signature)
                     or else Signature_Machine (Into, Signature)
                       /= Landin.Machine.Ordinary)
         then
            return;
         end if;

         --  A D94/D95 parameter has a shaped slot of its own.  A pointer
         --  union's code cell is read with a reserved zero only from a
         --  frame slot, so one stays where it is.
         for P in 1 .. Held.Parameters.Count loop
            declare
               Slot : constant Slot_Id :=
                 Into.Parameters.Element (Held.Parameters.First + P);
               Kept : constant Slot_Record := Slot_Of (Into, Held, Slot);
            begin
               if not Kept.Addressed
                 and then
                   ((Kept.Aggregate and then Kept.Fields.Count > 0)
                    or else Kept.Array_Shape)
               then
                  Candidate (Positive (Slot)) := True;
                  Narrow (Positive (Slot)) :=
                    not Wider_Than_Two_Words (Item, Slot);
                  Any_Narrow := Any_Narrow or else Narrow (Positive (Slot));
                  Any := True;
               end if;
            end;
         end loop;
         if not Any then
            return;
         end if;

         declare
            Blocks : constant Natural := Held.Blocks.Count;
            Graph : constant Control_Flow.Graph :=
              Control_Flow.Make (Into, Item);
            --  The first position in each block that may write outside
            --  this frame, or zero.
            First_Hazard : Count_Vectors.Vector :=
              Count_Vectors.To_Vector
                (0, Ada.Containers.Count_Type (Blocks));
            --  Whether such a write may already have happened when the
            --  block starts: the block follows one with a hazard.
            Tainted : Flag_Vectors.Vector :=
              Flag_Vectors.To_Vector
                (False, Ada.Containers.Count_Type (Blocks));
            Work : Count_Vectors.Vector;
            Framed : constant Flag_Vectors.Vector :=
              Frame_Addresses (Into, Held);
            Depths : constant Liveness.Count_Vectors.Vector :=
              (if Any_Narrow then Liveness.Loop_Depths (Graph)
               else Liveness.Count_Vectors.Empty_Vector);
            --  The parameter slot a Storage_Address value addresses.
            Carried : Count_Vectors.Vector :=
              Count_Vectors.To_Vector
                (0, Ada.Containers.Count_Type (Held.Values.Count));
            Lost : Flag_Vectors.Vector :=
              Flag_Vectors.To_Vector
                (False, Ada.Containers.Count_Type (Held.Slots.Count));
            --  A saved carrier: an address slot lowering keeps an argument
            --  in across later ones, holding only the address of the
            --  parameter it names.  Mixed when anything else is stored
            --  there or the slot is named some other way.
            Through : Count_Vectors.Vector :=
              Count_Vectors.To_Vector
                (0, Ada.Containers.Count_Type (Held.Slots.Count));
            Mixed : Flag_Vectors.Vector :=
              Flag_Vectors.To_Vector
                (False, Ada.Containers.Count_Type (Held.Slots.Count));

            procedure Name (Slot : Slot_Id; Plain : Boolean);
            procedure Name (Slot : Slot_Id; Plain : Boolean) is
            begin
               if Slot /= No_Slot and then not Plain then
                  Mixed (Positive (Slot)) := True;
               end if;
            end Name;

            procedure Name_All is new Each_Slot (Name);

            --  The address slot an instruction reads through, when reading
            --  is all it does there: D339's copies read a parameter their
            --  caller passed on through the carrier lowering kept it in.
            --  Only at speed, where those copies are, so that size keeps
            --  the choices it made.
            function Read_Through (Code : Instruction) return Slot_Id
              is (if Objective /= Landin.Optimization.Speed then No_Slot
                  else (case Code.Op is
                     when Load_Field | Load_Element =>
                       (if Code.Slot /= No_Slot
                          and then Is_Address (Into, Item, Code.Slot)
                        then Code.Slot else No_Slot),
                     when Load_Variant_Tag | Load_Variant_Field =>
                       (if Code.Source.Kind = Runtime_Address
                        then Code.Source.Address else No_Slot),
                     when Copy_Array | Copy_Variant =>
                       (if Code.Source.Kind = Runtime_Address
                          and then not (Code.Destination.Kind
                                          = Runtime_Address
                                        and then Code.Destination.Address
                                                   = Code.Source.Address)
                        then Code.Source.Address else No_Slot),
                     when Storage_Address =>
                       (if Code.Destination.Kind = Runtime_Address
                          and then not Code.Indexed_Address
                        then Code.Destination.Address else No_Slot),
                     when others => No_Slot));

            --  Name an instruction's slots, but not the carrier it only
            --  reads through: that reach is a read of what it carries.
            procedure Name_Except_Reads (Code : Instruction);
            procedure Name_Except_Reads (Code : Instruction) is
               Reached : constant Slot_Id := Read_Through (Code);
               Was : constant Boolean :=
                 (Reached /= No_Slot and then Mixed (Positive (Reached)));
            begin
               Name_All (Into, Code);
               if Reached /= No_Slot then
                  Mixed (Positive (Reached)) := Was;
               end if;
            end Name_Except_Reads;

            procedure Taint (Block : Block_Id);
            procedure Taint (Block : Block_Id) is
            begin
               if Block /= No_Block and then not Tainted (Positive (Block))
               then
                  Tainted (Positive (Block)) := True;
                  Work.Append (Positive (Block));
               end if;
            end Taint;

            function Watched (Slot : Slot_Id) return Boolean
              is (Slot /= No_Slot and then Candidate (Positive (Slot)));

            function Watched (Place : Storage) return Boolean
              is (Place.Kind = Frame_Slot and then Watched (Place.Slot));

            --  A read of Slot at Position of Block: lost when a write
            --  outside the frame may come first.
            procedure Read
              (Slot : Slot_Id; Block : Positive; Position : Positive);
            procedure Read
              (Slot : Slot_Id; Block : Positive; Position : Positive) is
            begin
               if (not Fenced.Is_Empty
                   and then Fenced (Held.Slots.First + Positive (Slot)))
                 and then not (Narrow (Positive (Slot))
                               and then Depths (Block) > 0)
               then
                  return;
               end if;
               if Tainted (Block)
                 or else First_Hazard (Block) in 1 .. Position - 1
                 or else (Narrow (Positive (Slot))
                          and then Depths (Block) > 0)
               then
                  Lost (Positive (Slot)) := True;
               end if;
            end Read;

         begin
            for B in 1 .. Blocks loop
               for Position in 1 .. Length (Into, Item, Block_Id (B)) loop
                  declare
                     Code : constant Code_Ref := Code_Of
                       (Into, Held,
                        Nth_Value (Into, Item, Block_Id (B), Position));
                  begin
                     if First_Hazard (B) = 0
                       and then
                         (Writes_Outside (Into, Held, Framed, Code)
                          or else (Code.Op = Call
                                   and then Outside (Positive (Code.Named))))
                     then
                        First_Hazard (B) := Position;
                     end if;
                  end;
               end loop;
               if First_Hazard (B) /= 0 then
                  for Index in 1 .. 2 loop
                     Taint (Control_Flow.Successor
                       (Graph, Block_Id (B), Index));
                  end loop;
               end if;
            end loop;
            while not Work.Is_Empty loop
               declare
                  Block : constant Block_Id := Block_Id (Work.Last_Element);
               begin
                  Work.Delete_Last;
                  for Index in 1 .. 2 loop
                     Taint (Control_Flow.Successor (Graph, Block, Index));
                  end loop;
               end;
            end loop;

            --  Which values are a parameter's address, and which address
            --  slots carry nothing else.
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Code_Ref :=
                    Code_Of (Into, Held, Value_Id (V));
               begin
                  if Code.Op = Storage_Address
                    and then Watched (Code.Destination)
                    and then not Code.Indexed_Address
                  then
                     Carried (V) := Natural (Code.Destination.Slot);
                  end if;
                  Name_Except_Reads (Code);
               end;
            end loop;
            for P in 1 .. Held.Parameters.Count loop
               Mixed (Positive (Into.Parameters.Element
                 (Held.Parameters.First + P))) := True;
            end loop;
            for A in 1 .. Held.Aliases.Count loop
               declare
                  Place : constant Storage :=
                    Into.Aliases.Element (Held.Aliases.First + A).Info.Place;
               begin
                  if Place.Kind = Runtime_Address then
                     Mixed (Positive (Place.Address)) := True;
                  end if;
               end;
            end loop;
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Code_Ref :=
                    Code_Of (Into, Held, Value_Id (V));
               begin
                  if Code.Op = Store then
                     declare
                        Slot : constant Positive := Positive (Code.Slot);
                        Stored : constant Natural := Carried
                          (Positive (Operand (Into, Code, 1)));
                     begin
                        if Stored = 0
                          or else not Is_Address (Into, Item, Code.Slot)
                          or else Declares (Into, Item, Code.Slot)
                                    /= No_Declaration
                          or else Through (Slot) not in 0 | Stored
                        then
                           Mixed (Slot) := True;
                        end if;
                        if Stored /= 0 then
                           if Through (Slot) not in 0 | Stored then
                              Lost (Through (Slot)) := True;
                           end if;
                           Through (Slot) := Stored;
                        end if;
                     end;
                  end if;
               end;
            end loop;
            for Slot in 1 .. Held.Slots.Count loop
               if Mixed (Slot) and then Through (Slot) /= 0 then
                  Lost (Through (Slot)) := True;
                  Through (Slot) := 0;
               end if;
            end loop;

            for B in 1 .. Blocks loop
               for Position in 1 .. Length (Into, Item, Block_Id (B)) loop
                  declare
                     Value : constant Value_Id :=
                       Nth_Value (Into, Item, Block_Id (B), Position);
                     Code : constant Code_Ref :=
                       Code_Of (Into, Held, Value);
                  begin
                     --  A load of a saved carrier is the address again, and
                     --  so is an address formed through one.
                     if Code.Op = Load
                       and then Through (Positive (Code.Slot)) /= 0
                     then
                        Carried (Positive (Value)) :=
                          Through (Positive (Code.Slot));
                     elsif Code.Op = Storage_Address
                       and then Read_Through (Code) /= No_Slot
                       and then Through (Positive (Read_Through (Code))) /= 0
                     then
                        Carried (Positive (Value)) :=
                          Through (Positive (Read_Through (Code)));
                     end if;

                     --  A read through a saved carrier reads the parameter.
                     if Code.Op /= Storage_Address
                       and then Read_Through (Code) /= No_Slot
                       and then Through (Positive (Read_Through (Code))) /= 0
                     then
                        Read
                          (Slot_Id (Through (Positive (Read_Through (Code)))),
                           B, Position);
                     end if;

                     --  A parameter's address read by the call it is
                     --  passed to, kept in a saved carrier, or put
                     --  anywhere else.
                     for Index in 1 .. Code.Args loop
                        declare
                           Slot : constant Natural := Carried
                             (Positive (Operand (Into, Code, Index)));
                        begin
                           if Slot /= 0
                             and then Code.Op = Store
                             and then Through (Positive (Code.Slot)) = Slot
                           then
                              null;
                           elsif Slot /= 0 then
                              if By_Value (Into, Code, Index) then
                                 Read (Slot_Id (Slot), B, Position);
                              else
                                 Lost (Slot) := True;
                              end if;
                           end if;
                        end;
                     end loop;

                     case Code.Op is
                        when Load_Field | Load_Element =>
                           if Watched (Code.Slot) then
                              Read (Code.Slot, B, Position);
                           end if;
                        when Load_Variant_Tag | Load_Variant_Field =>
                           if Watched (Code.Source) then
                              Read (Code.Source.Slot, B, Position);
                           end if;
                        when Copy_Array | Copy_Variant =>
                           if Watched (Code.Source) then
                              Read (Code.Source.Slot, B, Position);
                           end if;
                           if Watched (Code.Destination) then
                              Lost (Positive (Code.Destination.Slot)) :=
                                True;
                           end if;
                        when Storage_Address =>
                           if Watched (Code.Destination)
                             and then Code.Indexed_Address
                           then
                              Lost (Positive (Code.Destination.Slot)) :=
                                True;
                           end if;
                        when Place_Address | Clear_Array | Fill_Array
                           | Select_Variant | Store_Variant_Field =>
                           if Watched (Code.Destination) then
                              Lost (Positive (Code.Destination.Slot)) :=
                                True;
                           end if;
                        when Load | Store | Store_Field | Store_Element =>
                           if Watched (Code.Slot) then
                              Lost (Positive (Code.Slot)) := True;
                           end if;
                        when others =>
                           null;
                     end case;
                  end;
               end loop;
            end loop;

            for Slot in 1 .. Held.Slots.Count loop
               if Candidate (Slot) and then not Lost (Slot) then
                  Chosen_Items.Append (Positive (Item));
                  Chosen_Slots.Append (Slot);
               end if;
            end loop;
         end;
      end Choose;

      --  Every reach of the chosen parameters goes through their address.
      --  A field or element operation names its slot whichever it is, and
      --  an address slot is what makes it a runtime address.
      procedure Rewrite (Item : Item_Id; First, Last : Positive) is
         Held : constant Item_Record := Into.Items.Element (Positive (Item));
         Marked : Flag_Vectors.Vector :=
           Flag_Vectors.To_Vector
             (False, Ada.Containers.Count_Type (Held.Slots.Count));

         function Chosen (Place : Storage) return Boolean
           is (Place.Kind = Frame_Slot
               and then Place.Slot /= No_Slot
               and then Marked (Positive (Place.Slot)));

         function Moved (Place : Storage) return Storage
           is (if Chosen (Place)
               then (Kind => Runtime_Address, Address => Place.Slot)
               else Place);
      begin
         for C in First .. Last loop
            Marked (Chosen_Slots (C)) := True;
         end loop;
         for V in 1 .. Held.Values.Count loop
            declare
               At_Code : constant Positive := Held.Values.First + V;
               Code : Instruction := Into.Code.Element (At_Code);
            begin
               if Code.Op in Copy_Array | Copy_Variant | Load_Variant_Tag
                            | Load_Variant_Field
                 and then Chosen (Code.Source)
               then
                  Code.Source := Moved (Code.Source);
                  Into.Code.Replace_Element (At_Code, Code);
               elsif Code.Op = Storage_Address
                 and then Chosen (Code.Destination)
               then
                  Code.Destination := Moved (Code.Destination);
                  Into.Code.Replace_Element (At_Code, Code);
               end if;
            end;
         end loop;
         for A in 1 .. Held.Aliases.Count loop
            declare
               Kept : Stored_Source_Alias :=
                 Into.Aliases.Element (Held.Aliases.First + A);
            begin
               if Chosen (Kept.Info.Place) then
                  Kept.Info.Place := Moved (Kept.Info.Place);
                  Into.Aliases.Replace_Element (Held.Aliases.First + A, Kept);
               end if;
            end;
         end loop;
      end Rewrite;

      --  Each chosen parameter keeps its identity, declaration and
      --  position, and becomes an address slot; its old shaped record,
      --  without a declaration, becomes a new last slot of its item.  An
      --  item's slots are one run, so the vector is laid out again.
      procedure Rehome is
         Slots : Slot_Vectors.Vector;
         Next : Positive := 1;
      begin
         Slots.Reserve_Capacity (Into.Slots.Length + Chosen_Slots.Length);
         for I in 1 .. Items loop
            declare
               Held : Item_Record := Into.Items.Element (I);
               Old : constant Landin.IR.Run := Held.Slots;
               Count : Natural := Old.Count;
            begin
               Held.Slots.First := Natural (Slots.Length);
               for S in 1 .. Old.Count loop
                  Slots.Append (Into.Slots.Element (Old.First + S));
               end loop;
               while Next <= Natural (Chosen_Items.Length)
                 and then Chosen_Items (Next) = I
               loop
                  declare
                     Slot : constant Positive := Chosen_Slots (Next);
                     Was : constant Slot_Record :=
                       Into.Slots.Element (Old.First + Slot);
                     Home : Slot_Record := Was;
                     Shape : Field_Shape;
                  begin
                     if Was.Aggregate then
                        declare
                           Parts : Field_Shape_Array (1 .. Was.Fields.Count);
                        begin
                           for F in Parts'Range loop
                              Parts (F) :=
                                Into.Slot_Fields.Element
                                  (Was.Fields.First + F);
                           end loop;
                           Shape :=
                             (Kind           => Aggregate_Field_Shape,
                              Element        => Landin.Types.Bool,
                              Length         => 1,
                              Cases          => Parts'Length,
                              Payloads_First => Add_Shape_Run (Into, Parts),
                              Nominal        => Was.Nominal,
                              others         => <>);
                        end;
                     else
                        Shape :=
                          (Kind           => Array_Field_Shape,
                           Element        => Was.Element.Element,
                           Length         => Was.Length,
                           Cases          =>
                             (if Was.Element_Run = 0 then 0 else 1),
                           Payloads_First => Was.Element_Run,
                           Nominal        => Was.Element.Nominal,
                           Slice_Element  => Was.Slice_Element,
                           others         => <>);
                     end if;
                     Count := Count + 1;
                     Home.Declaration := No_Declaration;
                     Slots.Append (Home);
                     Slots.Replace_Element
                       (Held.Slots.First + Slot,
                        Slot_Record'(Of_Type     => Landin.Types.Usize,
                                     Element     => Shape,
                                     Addressed   => True,
                                     Declaration => Was.Declaration,
                                     Site        => Was.Site,
                                     Home        => Slot_Id (Count),
                                     others      => <>));
                  end;
                  Next := Next + 1;
               end loop;
               Held.Slots.Count := Count;
               Into.Items.Replace_Element (I, Held);
            end;
         end loop;
         Into.Slots.Move (Slots);
      end Rehome;

      --  The shape an address slot gives for what a shaped slot held.
      function Shape_Of (Was : Slot_Record) return Field_Shape;
      function Shape_Of (Was : Slot_Record) return Field_Shape is
      begin
         if Was.Aggregate then
            declare
               Parts : Field_Shape_Array (1 .. Was.Fields.Count);
            begin
               for F in Parts'Range loop
                  Parts (F) := Into.Slot_Fields.Element (Was.Fields.First + F);
               end loop;
               return (Kind           => Aggregate_Field_Shape,
                       Element        => Landin.Types.Bool,
                       Length         => 1,
                       Cases          => Parts'Length,
                       Payloads_First => Add_Shape_Run (Into, Parts),
                       Nominal        => Was.Nominal,
                       others         => <>);
            end;
         else
            return (Kind           => Array_Field_Shape,
                    Element        => Was.Element.Element,
                    Length         => Was.Length,
                    Cases          => (if Was.Element_Run = 0 then 0 else 1),
                    Payloads_First => Was.Element_Run,
                    Nominal        => Was.Element.Nominal,
                    Slice_Element  => Was.Slice_Element,
                    others         => <>);
         end if;
      end Shape_Of;

      --  A local aggregate that is only ever filled by whole copies and
      --  otherwise only read holds the bytes its last copy read, for as
      --  long as nothing writes them: a copied call's result, the binding
      --  it is copied into, a copied routine's parameter.  Read where those
      --  bytes lie instead, the local becomes an address slot holding the
      --  copy's source address, and each copy into it stores that address.
      --  It keeps its declaration, so a debugger describes it as before.
      --
      --  Lowering and the inliner reach much of a routine's own storage
      --  through a carrier: an address slot that only ever holds one frame
      --  slot's whole address and is never loaded as a value.  A reach
      --  through one is a reach of that slot, and a carrier of a local read
      --  in place goes, its reaches naming the local's address slot.
      --
      --  Reading in place is unobservable when no write that could reach
      --  the source comes between a copy and any read it reaches, on every
      --  path.  A read counts there when it is a field or element load, a
      --  copy out, a variant read, or the local's address taken for a
      --  by-value argument or a load through it later in the same block.
      --  Writes that cannot reach the source: a scalar slot's store, a copy
      --  into another such local, and a write to a slot of this frame that
      --  no copy reads from and whose address goes nowhere but to a call
      --  that reads it by value or writes its result there; a direct call
      --  writes no more when its routine writes nothing outside its own
      --  frame.  Everything else may.  A local whose copy comes from
      --  another one reads what that one reads, so that one must be clean
      --  where it is copied.  The choice is the greatest set that holds:
      --  a local that fails turns its copies back into writes, and the
      --  rest are checked again.  At speed only.
      procedure Locals
        (Item : Item_Id;
         Keep : in out Rewriting.Keep_Vectors.Vector;
         Additions : in out Rewriting.Addition_Vectors.Vector;
         Changed : in out Boolean);

      procedure Locals
        (Item : Item_Id;
         Keep : in out Rewriting.Keep_Vectors.Vector;
         Additions : in out Rewriting.Addition_Vectors.Vector;
         Changed : in out Boolean)
      is
         Held : constant Item_Record := Into.Items.Element (Positive (Item));
         Slots : constant Ada.Containers.Count_Type :=
           Ada.Containers.Count_Type (Held.Slots.Count);
         Values : constant Ada.Containers.Count_Type :=
           Ada.Containers.Count_Type (Held.Values.Count);
         Fixed : constant Flag_Vectors.Vector := Fixed_Slots (Into, Held);
         --  Each candidate's index among the candidates, or zero.
         Index_Of : Count_Vectors.Vector :=
           Count_Vectors.To_Vector (0, Slots);
         Chosen_Slot : Count_Vectors.Vector;
         Lost : Flag_Vectors.Vector;
         Count : Natural := 0;
         --  How often each value is used, and by what when once.
         Used : Count_Vectors.Vector := Count_Vectors.To_Vector (0, Values);
         User : Count_Vectors.Vector := Count_Vectors.To_Vector (0, Values);
         User_Index : Count_Vectors.Vector :=
           Count_Vectors.To_Vector (0, Values);
         --  The frame slot each carrier holds the address of, or zero.
         Target : Count_Vectors.Vector := Count_Vectors.To_Vector (0, Slots);
         --  A frame slot whose address goes somewhere a later write might
         --  come through.
         Exposed : Flag_Vectors.Vector :=
           Flag_Vectors.To_Vector (False, Slots);
         --  A view: an address slot that holds only addresses of one
         --  candidate, read through in the block that stored it.
         View_Of : Count_Vectors.Vector := Count_Vectors.To_Vector (0, Slots);
         Views : Count_Vectors.Vector;
         View_Index : Count_Vectors.Vector :=
           Count_Vectors.To_Vector (0, Slots);
         --  The block walk's state: its width, and each candidate's
         --  position in it, or zero for one lost before the walk.
         Width : Natural := 0;
         Live_Count : Natural := 0;
         Position_Of : Count_Vectors.Vector;
         --  Whether the linear test judges this routine; for it, each
         --  view's one store, or Many when it has several.
         Linear : Boolean := False;
         View_Store : Count_Vectors.Vector :=
           Count_Vectors.To_Vector (0, Slots);
         Dominators : Dominance.Tree;
         --  Each candidate's copies, Fill_At (Fill_First (C) + 1 ..
         --  Fill_First (C + 1)).
         Fill_First, Fill_Next, Fill_At : Count_Access;
         --  The reachable blocks in reverse post-order.
         Order, Rank : Count_Access;
         Order_Count : Natural := 0;
         --  A frame slot a live candidate's copies read.
         Root : Flag_Vectors.Vector := Flag_Vectors.To_Vector (False, Slots);
         --  An address only ever stored into a carrier of its slot.
         Carrying_Value : Flag_Vectors.Vector :=
           Flag_Vectors.To_Vector (False, Values);

         Graph : constant Control_Flow.Graph := Control_Flow.Make (Into, Item);
         Blocks : constant Natural := Held.Blocks.Count;

         function Code_At (Value : Value_Id) return Code_Ref
           is (Code_Of (Into, Held, Value));

         --  The frame slot a carrier stands for, or No_Slot.
         function Carried (Slot : Slot_Id) return Slot_Id
           is (if Slot = No_Slot or else Target (Positive (Slot)) = 0
               then No_Slot else Slot_Id (Target (Positive (Slot))));

         --  A field or element operation's slot, seen through a carrier.
         function Named (Slot : Slot_Id) return Slot_Id
           is (if Carried (Slot) /= No_Slot then Carried (Slot) else Slot);

         function Resolve (Place : Storage) return Storage
           is (if Place.Kind = Runtime_Address
                 and then Carried (Place.Address) /= No_Slot
               then (Kind => Frame_Slot, Slot => Carried (Place.Address))
               else Place);

         function Candidate (Slot : Slot_Id) return Natural
           is (if Slot = No_Slot then 0 else Index_Of (Positive (Slot)));

         function Candidate (Place : Storage) return Natural
           is (if Resolve (Place).Kind = Frame_Slot
               then Candidate (Resolve (Place).Slot) else 0);

         function Live (C : Natural) return Boolean
           is (C /= 0 and then not Lost (C));

         procedure Lose (C : Natural);
         procedure Lose (C : Natural) is
         begin
            if C /= 0 then
               Lost (C) := True;
            end if;
         end Lose;

         --  The candidate a copy fills, when it is one of its copies.
         function Fills (Code : Instruction) return Natural
           is (if Code.Op = Copy_Array and then Whole (Code)
                 and then Candidate (Code.Destination) /= 0
                 and then
                   (Resolve (Code.Source).Kind = Runtime_Address
                    or else
                      (Resolve (Code.Source).Kind = Frame_Slot
                       and then Resolve (Code.Source).Slot /= No_Slot
                       and then Resolve (Code.Source).Slot
                                  /= Resolve (Code.Destination).Slot
                       and then not Is_Address
                         (Into, Item, Resolve (Code.Source).Slot)))
               then Candidate (Code.Destination) else 0);

         --  The view an address is formed through, or No_Slot.
         function Through (Code : Instruction) return Slot_Id
           is (if Code.Op in Storage_Address | Place_Address
                 and then Code.Destination.Kind = Runtime_Address
                 and then View_Of (Positive (Code.Destination.Address)) /= 0
               then Code.Destination.Address else No_Slot);

         --  The candidate an address is taken of: its own storage, or
         --  storage within it through a view.
         function Address_Of (Code : Instruction) return Natural
           is (if Code.Op not in Storage_Address | Place_Address then 0
               elsif Through (Code) /= No_Slot
               then View_Of (Positive (Through (Code)))
               elsif Code.Indexed_Address then 0
               else Candidate (Code.Destination));

         --  The view an instruction reads through, or No_Slot.
         function Read_View (Code : Instruction) return Slot_Id
           is (case Code.Op is
                  when Load_Field | Load_Element | Load_Indirect =>
                    (if Code.Slot /= No_Slot
                       and then View_Of (Positive (Code.Slot)) /= 0
                     then Code.Slot else No_Slot),
                  when Copy_Array | Copy_Variant | Load_Variant_Tag
                     | Load_Variant_Field =>
                    (if Code.Source.Kind = Runtime_Address
                       and then View_Of (Positive (Code.Source.Address)) /= 0
                     then Code.Source.Address else No_Slot),
                  when Storage_Address | Place_Address => Through (Code),
                  when others => No_Slot);

         function May_Reach (Slot : Slot_Id) return Boolean
           is (Slot = No_Slot
               or else Is_Address (Into, Item, Slot)
               or else Exposed (Positive (Slot))
               or else Root (Positive (Slot)));

         --  Whether an instruction may write what a candidate reads.
         function Hazard (Code : Instruction) return Boolean;
         function Hazard (Code : Instruction) return Boolean is
         begin
            if not Effects.Of_Code (Code.Op).Writes then
               return False;
            end if;
            case Code.Op is
               when Store =>
                  return Exposed (Positive (Code.Slot));
               when Store_Field | Store_Element =>
                  return May_Reach (Named (Code.Slot));
               when Copy_Array | Copy_Variant | Clear_Array | Fill_Array
                  | Select_Variant | Store_Variant_Field =>
                  if Live (Fills (Code)) then
                     return False;
                  end if;
                  return Resolve (Code.Destination).Kind /= Frame_Slot
                    or else May_Reach (Resolve (Code.Destination).Slot);
               when Call =>
                  if not Has_Body (Code.Named)
                    or else Outside (Positive (Code.Named))
                  then
                     return True;
                  elsif Hidden_Count (Into, Code.Signature) = 1 then
                     declare
                        Destination : constant Code_Ref :=
                          Code_At (Operand (Into, Code, 1));
                     begin
                        return Destination.Op /= Storage_Address
                          or else Destination.Indexed_Address
                          or else Resolve (Destination.Destination).Kind
                                    /= Frame_Slot
                          or else May_Reach
                            (Resolve (Destination.Destination).Slot);
                     end;
                  end if;
                  return False;
               when others =>
                  return True;
            end case;
         end Hazard;
      begin
         for S in 1 .. Held.Slots.Count loop
            declare
               Kept : constant Slot_Record :=
                 Into.Slots.Element (Held.Slots.First + S);
            begin
               --  A vector slot (Is_Vector_Slot) is loaded and stored whole
               --  as one value, which an address slot cannot hold.
               if not Fixed (S)
                 and then not Kept.Addressed
                 and then not Kept.Vector
                 and then Kept.Concrete_Evidence = No_Evidence
                 and then ((Kept.Aggregate and then Kept.Fields.Count > 0)
                           or else Kept.Array_Shape)
               then
                  Count := Count + 1;
                  Index_Of (S) := Count;
                  Chosen_Slot.Append (S);
               end if;
            end;
         end loop;
         if Count = 0 then
            return;
         end if;
         Lost := Flag_Vectors.To_Vector
           (False, Ada.Containers.Count_Type (Count));
         Position_Of := Count_Vectors.To_Vector
           (0, Ada.Containers.Count_Type (Count));

         --  Uses of values, and the user of a value used once.
         for V in 1 .. Held.Values.Count loop
            declare
               Code : constant Code_Ref := Code_At (Value_Id (V));
            begin
               for Index in 1 .. Code.Args loop
                  declare
                     Argument : constant Positive :=
                       Positive (Operand (Into, Code, Index));
                  begin
                     Used (Argument) := Used (Argument) + 1;
                     User (Argument) := V;
                     User_Index (Argument) := Index;
                  end;
               end loop;
            end;
         end loop;

         --  Carriers, and views: an address slot without a declaration
         --  that every store gives an address within one candidate, taken
         --  of it or through another view, and that is otherwise only read
         --  through or loaded to load through.
         declare
            Not_Carrier : Flag_Vectors.Vector :=
              Flag_Vectors.To_Vector (False, Slots);
            Not_View : Flag_Vectors.Vector :=
              Flag_Vectors.To_Vector (False, Slots);

            procedure Spoil (Slot : Slot_Id; View_Too : Boolean := True);
            procedure Spoil (Slot : Slot_Id; View_Too : Boolean := True) is
            begin
               if Slot /= No_Slot then
                  Not_Carrier (Positive (Slot)) := True;
                  if View_Too then
                     Not_View (Positive (Slot)) := True;
                  end if;
               end if;
            end Spoil;

            procedure Reach
              (Place : Storage; Rewritable : Boolean; Read : Boolean := False);
            procedure Reach
              (Place : Storage; Rewritable : Boolean; Read : Boolean := False)
            is
            begin
               if Place.Kind = Runtime_Address then
                  if not Read then
                     Not_View (Positive (Place.Address)) := True;
                  end if;
                  if not Rewritable then
                     Not_Carrier (Positive (Place.Address)) := True;
                  end if;
               end if;
            end Reach;
         begin
            for S in 1 .. Held.Slots.Count loop
               if Fixed (S)
                 or else not Is_Address (Into, Item, Slot_Id (S))
                 or else Declares (Into, Item, Slot_Id (S)) /= No_Declaration
               then
                  Not_Carrier (S) := True;
                  Not_View (S) := True;
               end if;
            end loop;
            for A in 1 .. Held.Aliases.Count loop
               declare
                  Place : constant Storage :=
                    Into.Aliases.Element (Held.Aliases.First + A).Info.Place;
               begin
                  if Place.Kind = Frame_Slot and then Place.Slot /= No_Slot
                  then
                     Spoil (Place.Slot);
                  end if;
               end;
            end loop;
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Code_Ref := Code_At (Value_Id (V));
               begin
                  case Code.Op is
                     when Store =>
                        declare
                           Slot : constant Positive := Positive (Code.Slot);
                           Value : constant Code_Ref :=
                             Code_At (Operand (Into, Code, 1));
                           Address : constant Natural := 0;
                        begin
                           if Value.Op = Storage_Address
                             and then Value.Destination.Kind = Frame_Slot
                             and then Value.Destination.Slot /= No_Slot
                             and then Value.Destination.Slot /= Code.Slot
                             and then Value.Element_Field = 0
                             and then Value.Nested.Count = 0
                             and then not Value.Indexed_Address
                             and then not Is_Address
                               (Into, Item, Value.Destination.Slot)
                             and then Target (Slot)
                               in 0 | Natural (Value.Destination.Slot)
                           then
                              Target (Slot) :=
                                Natural (Value.Destination.Slot);
                           else
                              Not_Carrier (Slot) := True;
                           end if;
                           pragma Unreferenced (Address);
                        end;
                     when Load =>
                        --  A view's address may only be loaded through.
                        Spoil (Code.Slot, View_Too => False);
                        if Used (V) /= 1 then
                           Not_View (Positive (Code.Slot)) := True;
                        else
                           declare
                              Reader : constant Code_Ref :=
                                Code_At (Value_Id (User.Element (V)));
                           begin
                              if Reader.Op /= Load_Indirect
                                or else Reader.Slot /= Code.Slot
                              then
                                 Not_View (Positive (Code.Slot)) := True;
                              end if;
                           end;
                        end if;
                     when Load_Field | Load_Element =>
                        null;
                     when Store_Field | Store_Element =>
                        Spoil (Code.Slot);
                     when Load_Indirect =>
                        Spoil (Code.Slot, View_Too => False);
                     when Copy_Array | Copy_Variant =>
                        Reach (Code.Source, True, Read => True);
                        Reach (Code.Destination, True);
                        Spoil (Code.Slot);
                     when Load_Variant_Tag | Load_Variant_Field =>
                        Reach (Code.Source, True, Read => True);
                        Spoil (Code.Slot);
                     when Storage_Address | Place_Address =>
                        Reach (Code.Destination, True, Read => True);
                        Spoil (Code.Slot);
                     when Clear_Array | Fill_Array | Select_Variant
                        | Store_Variant_Field =>
                        Reach (Code.Destination, True);
                        Spoil (Code.Slot);
                     when others =>
                        Spoil (Code.Slot);
                        Reach (Code.Source, False);
                        Reach (Code.Destination, False);
                  end case;
               end;
            end loop;
            for S in 1 .. Held.Slots.Count loop
               if Not_Carrier (S) then
                  Target (S) := 0;
               else
                  --  A carrier is read as its slot, never as a view.
                  Not_View (S) := True;
               end if;
            end loop;
            --  Which candidate each view's stores give addresses within:
            --  the least answer, since an address through a view is known
            --  only once that view is.
            loop
               declare
                  Moving : Boolean := False;
               begin
                  for V in 1 .. Held.Values.Count loop
                     declare
                        Code : constant Code_Ref := Code_At (Value_Id (V));
                     begin
                        if Code.Op = Store
                          and then not Not_View (Positive (Code.Slot))
                        then
                           declare
                              Slot : constant Positive := Positive (Code.Slot);
                              Address : constant Natural :=
                                Address_Of (Code_At (Operand (Into, Code, 1)));
                           begin
                              if Address /= 0 and then View_Of (Slot) = 0
                              then
                                 View_Of (Slot) := Address;
                                 Moving := True;
                              elsif Address /= 0
                                and then View_Of (Slot) /= Address
                              then
                                 Not_View (Slot) := True;
                                 View_Of (Slot) := 0;
                                 Moving := True;
                              end if;
                           end;
                        end if;
                     end;
                  end loop;
                  exit when not Moving;
               end;
            end loop;
            --  Every store of a view gives such an address, or none is one.
            loop
               declare
                  Moving : Boolean := False;
               begin
                  for V in 1 .. Held.Values.Count loop
                     declare
                        Code : constant Code_Ref := Code_At (Value_Id (V));
                     begin
                        if Code.Op = Store
                          and then View_Of (Positive (Code.Slot)) /= 0
                          and then Address_Of
                            (Code_At (Operand (Into, Code, 1)))
                              /= View_Of (Positive (Code.Slot))
                        then
                           View_Of (Positive (Code.Slot)) := 0;
                           Moving := True;
                        end if;
                     end;
                  end loop;
                  exit when not Moving;
               end;
            end loop;
            --  Each view's store, for the linear test, which reads through
            --  a view stored once only.
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Code_Ref := Code_At (Value_Id (V));
               begin
                  if Code.Op = Store
                    and then View_Of (Positive (Code.Slot)) /= 0
                  then
                     View_Store (Positive (Code.Slot)) :=
                       (if View_Store (Positive (Code.Slot)) = 0 then V
                        else Many_Stores);
                  end if;
               end;
            end loop;
            for S in 1 .. Held.Slots.Count loop
               if Not_View (S) then
                  View_Of (S) := 0;
               end if;
            end loop;
         end;

         --  What each instruction does to a candidate, other than read or
         --  fill it in the ways the block walk below checks; and which
         --  frame slots have an address that goes elsewhere.
         for V in 1 .. Held.Values.Count loop
            declare
               Code : constant Code_Ref := Code_At (Value_Id (V));
            begin
               case Code.Op is
                  when Load_Field | Load_Element =>
                     null;
                  when Load | Store =>
                     --  A store into a carrier is its address's use, seen
                     --  where that address is taken; a load or store of a
                     --  candidate itself moves it whole as one value.
                     Lose (Candidate (Code.Slot));
                  when Copy_Array =>
                     if Fills (Code) = 0 then
                        Lose (Candidate (Code.Destination));
                     end if;
                  when Copy_Variant | Load_Variant_Tag | Load_Variant_Field =>
                     if Code.Op = Copy_Variant then
                        Lose (Candidate (Code.Destination));
                     end if;
                  when Storage_Address | Place_Address =>
                     declare
                        Place : constant Storage :=
                          Resolve (Code.Destination);
                        Slot : constant Slot_Id :=
                          (if Place.Kind = Frame_Slot
                           then Place.Slot else No_Slot);
                        Reader : constant Code_Ref :=
                          Code_At
                            (if Used (V) = 1
                             then Value_Id (User.Element (V))
                             else Value_Id (V));
                        Passed : constant Boolean :=
                          Used (V) = 1
                          and then Reader.Op = Call
                          and then Reader.In_Block = Code.In_Block
                          and then User (V) > V
                          and then
                            (By_Value (Into, Reader, User_Index (V))
                             or else (User_Index (V) = 1
                                      and then Hidden_Count
                                        (Into, Reader.Signature) = 1
                                      and then Code.Op = Storage_Address));
                        Stored : constant Boolean :=
                          Used (V) = 1 and then Reader.Op = Store;
                        Within : constant Natural := Address_Of (Code);
                        Viewed : constant Boolean :=
                          Stored
                          and then Within /= 0
                          and then View_Of (Positive (Reader.Slot)) = Within;
                        Carrying : constant Boolean :=
                          Stored
                          and then Slot /= No_Slot
                          and then Carried (Reader.Slot) = Slot;
                        --  A parameter Origins fenced is read in place for
                        --  the whole call, across its writes, on the proof
                        --  that this local's storage is its own: once the
                        --  local reads its source instead, that proof is
                        --  gone, so it keeps its copy.
                        To_Fenced : constant Boolean :=
                          Passed
                          and then Has_Body (Reader.Named)
                          and then User_Index (V)
                                     <= Into.Items.Element
                                          (Positive (Reader.Named))
                                          .Parameters.Count
                          and then Was_Fenced
                            (Reader.Named,
                             Into.Parameters.Element
                               (Into.Items.Element (Positive (Reader.Named))
                                  .Parameters.First + User_Index (V)));
                        Allowed : constant Boolean :=
                          (Passed
                           and then By_Value (Into, Reader, User_Index (V))
                           and then not To_Fenced)
                          or else Viewed
                          or else Carrying;
                     begin
                        Carrying_Value (V) := Carrying;
                        if Slot /= No_Slot then
                           if not (Passed or else Carrying) then
                              Exposed (Positive (Slot)) := True;
                           end if;
                           if Code.Indexed_Address or else not Allowed then
                              Lose (Candidate (Slot));
                           end if;
                        elsif Through (Code) /= No_Slot and then not Allowed
                        then
                           Lose (Within);
                        end if;
                     end;
                  when others =>
                     Lose (Candidate (Named (Code.Slot)));
                     Lose (Candidate (Code.Destination));
               end case;
            end;
         end loop;

         --  A candidate never filled is never clean.
         declare
            Filled : Flag_Vectors.Vector :=
              Flag_Vectors.To_Vector
                (False, Ada.Containers.Count_Type (Count));
         begin
            for V in 1 .. Held.Values.Count loop
               if Fills (Code_At (Value_Id (V))) /= 0 then
                  Filled (Fills (Code_At (Value_Id (V)))) := True;
               end if;
            end loop;
            for C in 1 .. Count loop
               if not Filled (C) then
                  Lost (C) := True;
               end if;
            end loop;
         end;

         --  The candidates' states are found by one of two walks.  A routine
         --  whose blocks times live candidates and views stay below a
         --  bound takes the block walk, a forward data flow with one state
         --  per candidate and view at each block's end; a larger one takes
         --  the epoch test below, linear in the routine and as sound, which
         --  may judge a few candidates otherwise than the walk would.
         declare
            Tracked : Natural := 0;
         begin
            for C in 1 .. Count loop
               if not Lost (C) then
                  Tracked := Tracked + 1;
               end if;
            end loop;
            for S in 1 .. Held.Slots.Count loop
               if View_Of (S) /= 0 and then Live (View_Of (S)) then
                  Tracked := Tracked + 1;
               end if;
            end loop;
            Linear := Long_Long_Integer (Tracked)
              * Long_Long_Integer (Blocks) > Walk_Bound;
         end;
         if not Linear then
            --  The walk's state: a position for each candidate still live
            --  and, after them, one for each view of one.
            for C in 1 .. Count loop
               if not Lost (C) then
                  Width := Width + 1;
                  Position_Of (C) := Width;
               end if;
            end loop;
            if Width = 0 then
               return;
            end if;
            Live_Count := Width;
            for S in 1 .. Held.Slots.Count loop
               if View_Of (S) /= 0 and then Live (View_Of (S)) then
                  Views.Append (S);
                  Width := Width + 1;
                  View_Index (S) := Width;
               else
                  View_Of (S) := 0;
               end if;
            end loop;

            loop
               declare
                  --  Each reachable block's state at its end: per candidate,
                  --  whether it is clean, and per view, whether its candidate
                  --  has been filled again since it was given its address.
                  Out_State : Flag_Access :=
                    new Flag_Array'(1 .. Blocks * Width => True);
                  State : Flag_Array (1 .. Width) := [others => False];
                  --  The last copy into each candidate in the walk that
                  --  stamped it.
                  Last_Fill : Count_Array (1 .. Count) := [others => 0];
                  Stamp : Count_Array (1 .. Count) := [others => 0];
                  Walks : Natural := 0;
                  Newly_Lost : Boolean := False;
                  Moving : Boolean := True;

                  procedure Enter (Block : Positive);
                  procedure Enter (Block : Positive) is
                     Edge : Natural :=
                       Control_Flow.First_Predecessor
                         (Graph, Block_Id (Block));
                  begin
                     State := [others => Block /= 1];
                     while Edge /= 0 loop
                        declare
                           From : constant Natural := (Positive
                             (Control_Flow.Predecessor (Graph, Edge)) - 1)
                             * Width;
                        begin
                           for C in 1 .. Width loop
                              State (C) := State (C)
                                and then Out_State (From + C);
                           end loop;
                        end;
                        Edge := Control_Flow.Next_Predecessor (Graph, Edge);
                     end loop;
                  end Enter;

                  function Clean (C : Natural) return Boolean
                    is (Position_Of (C) /= 0 and then State (Position_Of (C)));

                  function Filled_Since (C : Natural; Taken : Natural)
                    return Boolean
                    is (Stamp (C) = Walks and then Last_Fill (C) > Taken);

                  --  One block walked from State; with Check, every read that
                  --  is not clean loses its candidate.
                  procedure Walk (Block : Positive; Check : Boolean);
                  procedure Walk (Block : Positive; Check : Boolean) is

                     procedure Fail (C : Natural);
                     procedure Fail (C : Natural) is
                     begin
                        if Check and then Live (C) then
                           Lost (C) := True;
                           Newly_Lost := True;
                        end if;
                     end Fail;

                     procedure Read (C : Natural);
                     procedure Read (C : Natural) is
                     begin
                        if C /= 0 and then not Clean (C) then
                           Fail (C);
                        end if;
                     end Read;

                     --  A read through an address taken in this block: the
                     --  candidate must not have been filled again since.
                     procedure Read_At (C : Natural; Taken : Natural);
                     procedure Read_At (C : Natural; Taken : Natural) is
                     begin
                        if C /= 0 then
                           Read (C);
                           if Taken = 0 or else Filled_Since (C, Taken) then
                              Fail (C);
                           end if;
                        end if;
                     end Read_At;

                     --  A read through a view: of its candidate, which must
                     --  not
                     --  have been filled again since the view was given its
                     --  address.
                     procedure Through_View (Slot : Slot_Id);
                     procedure Through_View (Slot : Slot_Id) is
                     begin
                        if Slot /= No_Slot then
                           Read (View_Of (Positive (Slot)));
                           if not State (View_Index (Positive (Slot))) then
                              Fail (View_Of (Positive (Slot)));
                           end if;
                        end if;
                     end Through_View;
                  begin
                     Walks := Walks + 1;
                     for Position in 1 .. Length (Into, Item, Block_Id (Block))
                     loop
                        declare
                           Value : constant Value_Id :=
                             Nth_Value
                               (Into, Item, Block_Id (Block), Position);
                           Code : constant Code_Ref := Code_At (Value);
                           Filling : constant Natural := Fills (Code);
                        begin
                           Through_View (Read_View (Code));
                           case Code.Op is
                              when Load_Field | Load_Element =>
                                 Read (Candidate (Named (Code.Slot)));
                              when Copy_Array | Copy_Variant
                                 | Load_Variant_Tag | Load_Variant_Field =>
                                 Read (Candidate (Code.Source));
                              when Storage_Address | Place_Address =>
                                 if not Carrying_Value (Positive (Value)) then
                                    Read (Address_Of (Code));
                                 end if;
                              when Store =>
                                 --  A view given an address taken in this
                                 --  block, before any copy into its candidate.
                                 if View_Of (Positive (Code.Slot)) /= 0 then
                                    State
                                      (View_Index (Positive (Code.Slot))) :=
                                        not Filled_Since
                                          (View_Of (Positive (Code.Slot)),
                                           Natural
                                             (Operand (Into, Code, 1)));
                                 end if;
                              when Call =>
                                 for Index in 1 .. Code.Args loop
                                    declare
                                       Argument : constant Value_Id :=
                                         Operand (Into, Code, Index);
                                    begin
                                       Read_At
                                         (Address_Of (Code_At (Argument)),
                                          Natural (Argument));
                                    end;
                                 end loop;
                              when others =>
                                 null;
                           end case;
                           if Live (Filling) then
                              State (Position_Of (Filling)) :=
                                (if Live (Candidate (Code.Source))
                                 then Clean (Candidate (Code.Source))
                                 else True);
                              Last_Fill (Filling) := Positive (Value);
                              Stamp (Filling) := Walks;
                              for View of Views loop
                                 if View_Of (View) = Filling then
                                    State (View_Index (View)) := False;
                                 end if;
                              end loop;
                           elsif Hazard (Code) then
                              State (1 .. Live_Count) := [others => False];
                           end if;
                        end;
                     end loop;
                  end Walk;
               begin
                  Root := Flag_Vectors.To_Vector (False, Slots);
                  for V in 1 .. Held.Values.Count loop
                     declare
                        Code : constant Code_Ref := Code_At (Value_Id (V));
                     begin
                        if Live (Fills (Code))
                          and then Resolve (Code.Source).Kind = Frame_Slot
                          and then not Live (Candidate (Code.Source))
                        then
                           Root (Positive (Resolve (Code.Source).Slot)) :=
                             True;
                        end if;
                     end;
                  end loop;
                  while Moving loop
                     Moving := False;
                     for B in 1 .. Blocks loop
                        if Control_Flow.Is_Reachable (Graph, Block_Id (B)) then
                           Enter (B);
                           Walk (B, Check => False);
                           declare
                              Last : constant Natural := B * Width;
                           begin
                              if Out_State (Last - Width + 1 .. Last) /= State
                              then
                                 Out_State (Last - Width + 1 .. Last) := State;
                                 Moving := True;
                              end if;
                           end;
                        end if;
                     end loop;
                  end loop;
                  for B in 1 .. Blocks loop
                     if Control_Flow.Is_Reachable (Graph, Block_Id (B)) then
                        Enter (B);
                        Walk (B, Check => True);
                     end if;
                  end loop;
                  Free (Out_State);
                  exit when not Newly_Lost;
               end;
            end loop;
         else
            --  Whether a candidate is clean where it is read, in time linear
            --  in the routine.  Each instruction gets an epoch: a fresh one
            --  after every write that might reach a source (Hazard), and at a
            --  block whose predecessors end in different epochs.  A write on
            --  some path between two points leaves them in different epochs,
            --  since an epoch begins at one place only.  A candidate is clean
            --  at a read when one of its copies dominates the read in the
            --  read's epoch, and that copy's own source, when it is another
            --  candidate, is clean at the copy.  A view is read through only
            --  where its one store dominates the read with no copy into any
            --  candidate or write between the address it stored and the read:
            --  a second epoch numbering counts those copies too.
            for S in 1 .. Held.Slots.Count loop
               if View_Of (S) /= 0 and then View_Store (S) = Many_Stores then
                  Lose (View_Of (S));
                  View_Of (S) := 0;
               end if;
            end loop;
            if (for all C in 1 .. Count => Lost (C)) then
               return;
            end if;
            Dominance.Build (Dominators, Graph);
            --  The reachable blocks in reverse post-order.
            declare
               Post : Count_Array (1 .. Blocks) := [others => 0];
               Seen : array (1 .. Blocks) of Boolean := [others => False];
               Stack : Count_Array (1 .. Blocks) := [others => 0];
               Next_Edge : Count_Array (1 .. Blocks) := [others => 1];
               Depth : Natural := 0;
               Done : Natural := 0;
            begin
               Order := new Count_Array'(1 .. Blocks => 0);
               Rank := new Count_Array'(1 .. Blocks => 0);
               Seen (1) := True;
               Depth := 1;
               Stack (1) := 1;
               while Depth > 0 loop
                  declare
                     B : constant Positive := Stack (Depth);
                  begin
                     if Next_Edge (B) <= 2 then
                        declare
                           S : constant Block_Id := Control_Flow.Successor
                             (Graph, Block_Id (B), Next_Edge (B));
                        begin
                           Next_Edge (B) := Next_Edge (B) + 1;
                           if S /= No_Block
                             and then not Seen (Positive (S))
                           then
                              Seen (Positive (S)) := True;
                              Depth := Depth + 1;
                              Stack (Depth) := Positive (S);
                           end if;
                        end;
                     else
                        Depth := Depth - 1;
                        Done := Done + 1;
                        Post (Done) := B;
                     end if;
                  end;
               end loop;
               Order_Count := Done;
               for I in 1 .. Done loop
                  Order (I) := Post (Done - I + 1);
                  Rank (Order (I)) := I;
               end loop;
            end;
            Fill_First := new Count_Array'(1 .. Count + 1 => 0);
            Fill_Next := new Count_Array'(1 .. Count + 1 => 0);
            Fill_At := new Count_Array'
              (1 .. Natural'Max (Held.Values.Count, 1) => 0);
            --  Each candidate's copies, laid out by candidate.
            declare
               Next : Natural := 0;
            begin
               for V in 1 .. Held.Values.Count loop
                  if Fills (Code_At (Value_Id (V))) /= 0 then
                     Fill_First (Fills (Code_At (Value_Id (V))) + 1) :=
                       Fill_First (Fills (Code_At (Value_Id (V))) + 1) + 1;
                  end if;
               end loop;
               for C in 2 .. Count + 1 loop
                  Fill_First (C) := Fill_First (C) + Fill_First (C - 1);
               end loop;
               Fill_Next.all := Fill_First.all;
               for V in 1 .. Held.Values.Count loop
                  if Fills (Code_At (Value_Id (V))) /= 0 then
                     Next := Fills (Code_At (Value_Id (V)));
                     Fill_Next (Next) := Fill_Next (Next) + 1;
                     Fill_At (Fill_Next (Next)) := V;
                  end if;
               end loop;
            end;

            loop
               declare
                  Newly_Lost : Boolean := False;
                  --  The candidates lost before this pass.  A copy from a
                  --  candidate takes the source's state where it copies:
                  --  within the read's own block as the pass has found it so
                  --  far, from another block as the pass began, which is how
                  --  the block walk this replaces judged it.
                  Was_Lost : constant Flag_Vectors.Vector := Lost;

                  --  Number the epochs; Fills_Too counts a copy into a live
                  --  candidate as an event as well as a hazard.
                  procedure Number
                    (Fills_Too : Boolean; Marks : out Count_Array);
                  procedure Number
                    (Fills_Too : Boolean; Marks : out Count_Array)
                  is
                     In_Epoch, Out_Epoch : Count_Array (1 .. Blocks) :=
                       [others => 0];
                     --  A block whose back edges bring another epoch than it
                     --  began with begins its own; marks only grow.
                     Fresh : array (1 .. Blocks) of Boolean :=
                       [others => False];
                     Moving : Boolean := True;
                  begin
                     Marks := [others => 0];
                     while Moving loop
                        Moving := False;
                        for Index in 1 .. Order_Count loop
                           declare
                              B : constant Positive := Order (Index);
                              Found : Natural := 0;
                              Agreed : Boolean := True;
                              Edge : Natural :=
                                Control_Flow.First_Predecessor
                                  (Graph, Block_Id (B));
                              Now : Natural;
                           begin
                              --  The forward edges, from blocks earlier in
                              --  the order.
                              while Edge /= 0 loop
                                 declare
                                    From : constant Positive := Positive
                                      (Control_Flow.Predecessor (Graph, Edge));
                                 begin
                                    if Rank (From) /= 0
                                      and then Rank (From) < Index
                                    then
                                       if Found = 0 then
                                          Found := Out_Epoch (From);
                                       elsif Found /= Out_Epoch (From) then
                                          Agreed := False;
                                       end if;
                                    end if;
                                 end;
                                 Edge := Control_Flow.Next_Predecessor
                                   (Graph, Edge);
                              end loop;
                              Now :=
                                (if B = 1 or else Fresh (B) or else not Agreed
                                   or else Found = 0
                                 then B else Found);
                              In_Epoch (B) := Now;
                              for Position in
                                1 .. Length (Into, Item, Block_Id (B))
                              loop
                                 declare
                                    Value : constant Value_Id := Nth_Value
                                      (Into, Item, Block_Id (B), Position);
                                    Code : constant Code_Ref :=
                                      Code_At (Value);
                                    Filling : constant Natural := Fills (Code);
                                 begin
                                    Marks (Positive (Value)) := Now;
                                    if Live (Filling) then
                                       if Fills_Too then
                                          Now := Blocks + Positive (Value);
                                       end if;
                                    elsif Hazard (Code) then
                                       Now := Blocks + Positive (Value);
                                    end if;
                                 end;
                              end loop;
                              Out_Epoch (B) := Now;
                           end;
                        end loop;
                        --  The back edges.
                        for Index in 1 .. Order_Count loop
                           declare
                              B : constant Positive := Order (Index);
                              Edge : Natural :=
                                Control_Flow.First_Predecessor
                                  (Graph, Block_Id (B));
                           begin
                              while Edge /= 0 loop
                                 declare
                                    From : constant Positive := Positive
                                      (Control_Flow.Predecessor (Graph, Edge));
                                 begin
                                    if Rank (From) >= Index
                                      and then not Fresh (B)
                                      and then Out_Epoch (From) /= In_Epoch (B)
                                    then
                                       Fresh (B) := True;
                                       Moving := True;
                                    end if;
                                 end;
                                 Edge := Control_Flow.Next_Predecessor
                                   (Graph, Edge);
                              end loop;
                           end;
                        end loop;
                     end loop;
                  end Number;

                  Epoch, Fill_Epoch : Count_Array (1 .. Held.Values.Count);

                  function Before (Upper, Lower : Positive) return Boolean
                    is (if Code_At (Value_Id (Upper)).In_Block
                            = Code_At (Value_Id (Lower)).In_Block
                        then Upper < Lower
                        else Dominance.Dominates
                          (Dominators, Code_At (Value_Id (Upper)).In_Block,
                           Code_At (Value_Id (Lower)).In_Block));

                  function Clean_At (C : Positive; At_Value : Positive)
                    return Boolean;
                  function Clean_At (C : Positive; At_Value : Positive)
                    return Boolean is
                  begin
                     for E in Fill_First (C) + 1 .. Fill_First (C + 1) loop
                        declare
                           Fill : constant Positive := Fill_At (E);
                           Source : constant Natural :=
                             Candidate (Code_At (Value_Id (Fill)).Source);
                        begin
                           if Fill /= At_Value
                             and then Epoch (Fill) = Epoch (At_Value)
                             and then Before (Fill, At_Value)
                             and then
                               (Source = 0
                                or else
                                  (if Code_At (Value_Id (Fill)).In_Block
                                  = Code_At
                                    (Value_Id (At_Value)).In_Block
                                   then Lost (Source) else Was_Lost (Source))
                                or else Clean_At (Source, Fill))
                           then
                              return True;
                           end if;
                        end;
                     end loop;
                     return False;
                  end Clean_At;

                  procedure Fail (C : Natural);
                  procedure Fail (C : Natural) is
                  begin
                     if Live (C) then
                        Lost (C) := True;
                        Newly_Lost := True;
                     end if;
                  end Fail;

                  procedure Read (C : Natural; At_Value : Positive);
                  procedure Read (C : Natural; At_Value : Positive) is
                  begin
                     if Live (C) and then not Clean_At (C, At_Value) then
                        Fail (C);
                     end if;
                  end Read;

                  --  A read through an address taken earlier in this block:
                  --  no copy into the candidate may come between.
                  procedure Read_At (C : Natural; Taken, At_Value : Positive);
                  procedure Read_At (C : Natural; Taken, At_Value : Positive)
                  is
                  begin
                     if Live (C) then
                        Read (C, At_Value);
                        for E in Fill_First (C) + 1 .. Fill_First (C + 1) loop
                           if Code_At (Value_Id (Fill_At (E))).In_Block
                                = Code_At (Value_Id (At_Value)).In_Block
                             and then Fill_At (E) > Taken
                             and then Fill_At (E) < At_Value
                           then
                              Fail (C);
                           end if;
                        end loop;
                     end if;
                  end Read_At;

                  --  A read through a view: of its candidate, through the
                  --  address its one store gave it, with nothing copied or
                  --  written since that address was taken.
                  procedure Through_View (Slot : Slot_Id; At_Value : Positive);
                  procedure Through_View (Slot : Slot_Id; At_Value : Positive)
                  is
                  begin
                     if Slot /= No_Slot then
                        declare
                           C : constant Natural := View_Of (Positive (Slot));
                           Store : constant Natural :=
                             View_Store (Positive (Slot));
                           Taken : constant Positive := Positive
                             (Operand (Into, Code_At (Value_Id (Store)),
                                       1));
                        begin
                           Read (C, At_Value);
                           if not Before (Store, At_Value)
                             or else Fill_Epoch (Taken)
                                       /= Fill_Epoch (At_Value)
                           then
                              Fail (C);
                           end if;
                        end;
                     end if;
                  end Through_View;
               begin
                  Root := Flag_Vectors.To_Vector (False, Slots);
                  for V in 1 .. Held.Values.Count loop
                     declare
                        Code : constant Code_Ref := Code_At (Value_Id (V));
                     begin
                        if Live (Fills (Code))
                          and then Resolve (Code.Source).Kind = Frame_Slot
                          and then not Live (Candidate (Code.Source))
                        then
                           Root (Positive (Resolve (Code.Source).Slot)) :=
                             True;
                        end if;
                     end;
                  end loop;
                  Number (Fills_Too => False, Marks => Epoch);
                  Number (Fills_Too => True, Marks => Fill_Epoch);
                  for V in 1 .. Held.Values.Count loop
                     declare
                        Code : constant Code_Ref := Code_At (Value_Id (V));
                     begin
                        if Control_Flow.Is_Reachable
                          (Graph, Code.In_Block)
                        then
                           Through_View (Read_View (Code), V);
                           case Code.Op is
                              when Load_Field | Load_Element =>
                                 Read (Candidate (Named (Code.Slot)), V);
                              when Copy_Array | Copy_Variant
                                 | Load_Variant_Tag | Load_Variant_Field =>
                                 Read (Candidate (Code.Source), V);
                              when Storage_Address | Place_Address =>
                                 if not Carrying_Value (V) then
                                    Read (Address_Of (Code), V);
                                 end if;
                              when Call =>
                                 for Index in 1 .. Code.Args loop
                                    declare
                                       Argument : constant Value_Id :=
                                         Operand (Into, Code, Index);
                                    begin
                                       Read_At
                                         (Address_Of (Code_At (Argument)),
                                          Positive (Argument), V);
                                    end;
                                 end loop;
                              when others =>
                                 null;
                           end case;
                        end if;
                     end;
                  end loop;
                  exit when not Newly_Lost;
               end;
            end loop;
            Free (Order);
            Free (Rank);
            Free (Fill_First);
            Free (Fill_Next);
            Free (Fill_At);
         end if;

         --  Each live candidate's copies store the address they read, every
         --  reach of it goes through that address, and its carriers go.
         declare
            Added : Natural := 0;
            Any : Boolean := False;

            function Moved (Place : Storage) return Storage
              is (if Live (Candidate (Place))
                  then (Kind => Runtime_Address,
                        Address => Resolve (Place).Slot)
                  else Place);
         begin
            for C in 1 .. Count loop
               Any := Any or else not Lost (C);
            end loop;
            if not Any then
               return;
            end if;
            for V in 1 .. Held.Values.Count loop
               declare
                  At_Code : constant Positive := Held.Values.First + V;
                  Code : Instruction := Into.Code.Element (At_Code);
                  Filling : constant Natural := Fills (Code);
               begin
                  if Live (Filling) then
                     declare
                        Source : constant Storage := Code.Source;
                        Made : Rewriting.Addition;
                     begin
                        Made.Before := At_Code;
                        if Live (Candidate (Source)) then
                           Made.Code :=
                             (Op => Load, Result => Landin.Types.Usize,
                              Site => Code.Site, In_Block => Code.In_Block,
                              Slot => Resolve (Source).Slot, others => <>);
                        elsif Source.Kind = Runtime_Address then
                           Made.Code :=
                             (Op => Load, Result => Landin.Types.Usize,
                              Site => Code.Site, In_Block => Code.In_Block,
                              Slot => Source.Address, others => <>);
                        else
                           Made.Code :=
                             (Op => Storage_Address,
                              Result => Landin.Types.Usize,
                              Site => Code.Site, In_Block => Code.In_Block,
                              Destination => Source, others => <>);
                        end if;
                        Additions.Append (Made);
                        Added := Added + 1;
                        Into.Operands.Append
                          (Value_Id (Held.Values.Count + Added));
                        Code :=
                          (Op => Store, Site => Code.Site,
                           In_Block => Code.In_Block,
                           Slot => Slot_Id (Chosen_Slot (Filling)),
                           Args => 1,
                           First_Arg => Natural (Into.Operands.Length) - 1,
                           others => <>);
                        Into.Code.Replace_Element (At_Code, Code);
                     end;
                  elsif Code.Op = Store
                    and then Live (Candidate (Carried (Code.Slot)))
                  then
                     Keep (At_Code) := False;
                     Keep (Held.Values.First
                           + Positive (Operand (Into, Code, 1))) := False;
                  elsif Code.Op in Load_Field | Store_Field | Load_Element
                                 | Store_Element
                    and then Live (Candidate (Carried (Code.Slot)))
                  then
                     Code.Slot := Carried (Code.Slot);
                     Into.Code.Replace_Element (At_Code, Code);
                  elsif Moved (Code.Source) /= Code.Source
                    or else Moved (Code.Destination) /= Code.Destination
                  then
                     Code.Source := Moved (Code.Source);
                     Code.Destination := Moved (Code.Destination);
                     Into.Code.Replace_Element (At_Code, Code);
                  end if;
               end;
            end loop;
            for A in 1 .. Held.Aliases.Count loop
               declare
                  Kept : Stored_Source_Alias :=
                    Into.Aliases.Element (Held.Aliases.First + A);
               begin
                  if Moved (Kept.Info.Place) /= Kept.Info.Place then
                     Kept.Info.Place := Moved (Kept.Info.Place);
                     Into.Aliases.Replace_Element
                       (Held.Aliases.First + A, Kept);
                  end if;
               end;
            end loop;
            for C in 1 .. Count loop
               if not Lost (C) then
                  declare
                     At_Slot : constant Positive :=
                       Held.Slots.First + Chosen_Slot (C);
                     Was : constant Slot_Record :=
                       Into.Slots.Element (At_Slot);
                  begin
                     Into.Slots.Replace_Element
                       (At_Slot,
                        Slot_Record'(Of_Type     => Landin.Types.Usize,
                                     Element     => Shape_Of (Was),
                                     Addressed   => True,
                                     Declaration => Was.Declaration,
                                     Site        => Was.Site,
                                     Inlined     => Was.Inlined,
                                     Origin      => Was.Origin,
                                     others      => <>));
                  end;
               end if;
            end loop;
            Changed := True;
         end;
      end Locals;
   begin
      if Objective = Landin.Optimization.None then
         return;
      end if;
      declare
         Keep : Rewriting.Keep_Vectors.Vector :=
           Rewriting.Keep_Vectors.To_Vector (True, Into.Code.Length);
      begin
         for I in 1 .. Items loop
            if Has_Body (Item_Id (I)) then
               Forward (Into, Item_Id (I), Keep, Forwarded);
            end if;
         end loop;
         if Forwarded then
            Rewriting.Compact (Into, Keep);
         end if;
      end;
      Summarize;
      if Objective = Landin.Optimization.Speed then
         Fenced := Origins.Fenced (Into);
      end if;
      for I in 1 .. Items loop
         if Has_Body (Item_Id (I)) then
            Choose (Item_Id (I));
         end if;
      end loop;
      if not Fenced.Is_Empty then
         for C in 1 .. Natural (Chosen_Items.Length) loop
            if Fenced (Into.Items.Element (Chosen_Items (C)).Slots.First
                       + Chosen_Slots (C))
            then
               Fenced_Items.Append (Chosen_Items (C));
               Fenced_Slots.Append (Chosen_Slots (C));
            end if;
         end loop;
      end if;
      if not Chosen_Items.Is_Empty then
         declare
            First : Positive := 1;
         begin
            while First <= Natural (Chosen_Items.Length) loop
               declare
                  Last : Positive := First;
               begin
                  while Last < Natural (Chosen_Items.Length)
                    and then Chosen_Items (Last + 1) = Chosen_Items (First)
                  loop
                     Last := Last + 1;
                  end loop;
                  Rewrite (Item_Id (Chosen_Items (First)), First, Last);
                  First := Last + 1;
               end;
            end loop;
         end;
         Rehome;
      end if;
      if Objective = Landin.Optimization.Speed then
         declare
            Keep : Rewriting.Keep_Vectors.Vector :=
              Rewriting.Keep_Vectors.To_Vector (True, Into.Code.Length);
            Additions : Rewriting.Addition_Vectors.Vector;
         begin
            for I in 1 .. Items loop
               if Has_Body (Item_Id (I)) then
                  Locals (Item_Id (I), Keep, Additions, Read_Locals);
               end if;
            end loop;
            if Read_Locals then
               Rewriting.Compact (Into, Keep, Additions);
            end if;
         end;
      end if;
      if Forwarded or else Read_Locals
        or else not Chosen_Items.Is_Empty
      then
         Verifier.Verify_Pass (Into, Facts);
      end if;
   end Run_On_Verified;
end Landin.IR.In_Place;
