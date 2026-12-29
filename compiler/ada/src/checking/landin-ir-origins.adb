with Landin.Types;

package body Landin.IR.Origins is

   package Count_Vectors is new Ada.Containers.Vectors (Positive, Natural);

   --  A set of origins: global positions of private slots, sorted, or
   --  one of these two.
   Other : constant Natural := 0;           --  no private slot
   Many : constant Natural := Natural'Last;  --  any slot at all
   Bound : constant := 16;

   subtype Origin_Index is Positive range 1 .. Bound;
   subtype Origin_Count is Natural range 0 .. Bound;
   type Origin_Array is array (Origin_Index) of Natural;

   type Origin_Set is record
      Length   : Origin_Count := 0;
      Overflow : Boolean      := False;
      Items    : Origin_Array := [others => 0];
   end record;

   package Set_Vectors is new Ada.Containers.Vectors (Positive, Origin_Set);

   Empty : constant Origin_Set := (others => <>);
   Other_Set : constant Origin_Set :=
     (Length => 1, Overflow => False, Items => [1 => Other, others => 0]);

   function Singleton (Root : Natural) return Origin_Set
     is (if Root = Many
         then (Length => 0, Overflow => True, Items => [others => 0])
         else (Length => 1, Overflow => False,
               Items => [1 => Root, others => 0]));

   function Is_Empty (Set : Origin_Set) return Boolean
     is (not Set.Overflow and then Set.Length = 0);

   function Has_Non_Private (Set : Origin_Set) return Boolean
     is (Set.Overflow
         or else (Set.Length > 0 and then Set.Items (1) = Other));

   procedure Join
     (Into : in out Origin_Set; Root : Natural; Grew : in out Boolean);
   procedure Join
     (Into : in out Origin_Set; Root : Natural; Grew : in out Boolean)
   is
      At_Index : Positive := 1;
   begin
      if Into.Overflow then
         return;
      elsif Root = Many then
         Into.Length := 0;
         Into.Overflow := True;
         Grew := True;
         return;
      end if;
      while At_Index <= Into.Length
        and then Into.Items (At_Index) < Root
      loop
         At_Index := At_Index + 1;
      end loop;
      if At_Index <= Into.Length and then Into.Items (At_Index) = Root then
         return;
      end if;
      if Into.Length = Bound then
         Into.Length := 0;
         Into.Overflow := True;
      else
         for Shift in reverse At_Index .. Into.Length loop
            Into.Items (Shift + 1) := Into.Items (Shift);
         end loop;
         Into.Items (At_Index) := Root;
         Into.Length := Into.Length + 1;
      end if;
      Grew := True;
   end Join;

   procedure Join
     (Into : in out Origin_Set; From : Origin_Set; Grew : in out Boolean);
   procedure Join
     (Into : in out Origin_Set; From : Origin_Set; Grew : in out Boolean) is
   begin
      if Into.Overflow then
         return;
      elsif From.Overflow then
         Into.Length := 0;
         Into.Overflow := True;
         Grew := True;
         return;
      end if;
      for Index in 1 .. From.Length loop
         Join (Into, From.Items (Index), Grew);
         exit when Into.Overflow;
      end loop;
   end Join;

   --  Whether two sets may share a private slot.
   function Meets (Left, Right : Origin_Set) return Boolean;
   function Meets (Left, Right : Origin_Set) return Boolean is
   begin
      if Left.Overflow then
         return True;
      elsif Left.Length = 0 then
         return False;
      elsif Right.Overflow then
         return True;
      end if;
      for I in 1 .. Left.Length loop
         if Left.Items (I) /= Other then
            for J in 1 .. Right.Length loop
               if Right.Items (J) = Left.Items (I) then
                  return True;
               end if;
            end loop;
         end if;
      end loop;
      return False;
   end Meets;

   procedure Reset (Into : in out Set_Vectors.Vector; Count : Natural);
   procedure Reset (Into : in out Set_Vectors.Vector; Count : Natural) is
   begin
      Into.Clear;
      Into.Reserve_Capacity (Ada.Containers.Count_Type (Count));
      for Index in 1 .. Count loop
         Into.Append (Empty);
      end loop;
   end Reset;

   function Fenced
     (Into : Unit;
      Observe : access procedure
        (Position : Positive; Retained, Private_Frame, Conflict,
         Overflow : Boolean; Sources : Root_List) := null)
      return Flag_Vectors.Vector is
      Items : constant Natural := Item_Count (Into);
      Total : constant Natural := Natural (Into.Slots.Length);
      Result : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Total));
      Exposed : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Items));
      --  Per parameter slot, by global position.
      Retains : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Total));
      Roots : Set_Vectors.Vector;
      Called : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Items));
      Bad : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Total));
      --  Per frame slot, by global position: 0 not yet asked, 1 private,
      --  2 not.
      Privacy : Count_Vectors.Vector :=
        Count_Vectors.To_Vector (0, Ada.Containers.Count_Type (Total));

      --  The routines whose address is taken, and the signatures of C code
      --  reached by address.
      Exposed_Items : Count_Vectors.Vector;
      Code_Signatures : Count_Vectors.Vector;
      --  Each function value a routine's address is taken as: the routine
      --  and the signature it is taken with.
      Taken_Items : Count_Vectors.Vector;
      Taken_Signatures : Count_Vectors.Vector;
      --  The routine Escapes is reading.
      Current : Item_Record;

      procedure Expose (Item : Item_Id);
      procedure Expose (Item : Item_Id) is
      begin
         if not Exposed (Positive (Item)) then
            Exposed (Positive (Item)) := True;
            Exposed_Items.Append (Positive (Item));
         end if;
      end Expose;

      function Held_Of (Item : Item_Id) return Item_Record
        is (Into.Items.Element (Positive (Item)));

      function Has_Body (Item : Item_Id) return Boolean
        is (Item /= No_Item
            and then Kind_Of (Into, Item) = Routine
            and then not Is_External (Into, Item));

      function Code_Of (Held : Item_Record; Value : Value_Id)
        return Code_Vectors.Constant_Reference_Type
        is (Into.Code.Constant_Reference
              (Held.Values.First + Positive (Value)));

      function Operand (Code : Instruction; Index : Positive) return Value_Id
        is (Into.Operands.Element (Code.First_Arg + Index));

      function Global (Held : Item_Record; Slot : Slot_Id) return Positive
        is (Held.Slots.First + Positive (Slot));

      function Slot_Of (Held : Item_Record; Slot : Slot_Id) return Slot_Record
        is (Into.Slots.Element (Global (Held, Slot)));

      function Hidden_Count (Signature : Signature_Id) return Natural
        is (if Signature_Result_Count (Into, Signature) > 1
              or else
                (Signature_Result_Count (Into, Signature) = 1
                 and then Nth_Signature_Result (Into, Signature, 1).Kind
                            in Landin.Types.Aggregate
                             | Landin.Types.Fixed_Array)
            then 1 else 0);

      function Is_Parameter (Held : Item_Record; Slot : Slot_Id)
        return Boolean
        is (for some P in 1 .. Held.Parameters.Count =>
              Into.Parameters.Element (Held.Parameters.First + P) = Slot);

      --  The signature part argument Index of a direct call fills, when it
      --  is not the hidden result destination.
      function Part_Of (Code : Instruction; Index : Positive)
        return Signature_Part;
      function Part_Of (Code : Instruction; Index : Positive)
        return Signature_Part
      is
         Hidden : constant Natural := Hidden_Count (Code.Signature);
      begin
         if Index <= Hidden
           or else Index - Hidden
                     > Signature_Parameter_Count (Into, Code.Signature)
         then
            return (others => <>);
         end if;
         return Nth_Signature_Parameter (Into, Code.Signature, Index - Hidden);
      end Part_Of;

      function By_Value (Part : Signature_Part) return Boolean
        is (Part.Convention /= Inout_Place
            and then Part.Kind
              in Landin.Types.Aggregate | Landin.Types.Fixed_Array);

      --  The callee's slot argument Index of a direct call lands in.
      function Callee_Slot (Code : Instruction; Index : Positive)
        return Natural;
      function Callee_Slot (Code : Instruction; Index : Positive)
        return Natural
      is
         Callee : constant Item_Record := Held_Of (Code.Named);
      begin
         if Index > Callee.Parameters.Count then
            return 0;
         end if;
         return Global
           (Callee,
            Into.Parameters.Element (Callee.Parameters.First + Index));
      end Callee_Slot;

      function Propagates (Op : Opcode) return Boolean
        is (Op in Numeric_Kind | Unary_Kind | Conversion | Range_Check
                | Slice_Address | Choose);

      --  Whether an address reaching argument Index of a call goes only
      --  where the call reads it, writes its result or keeps it as a place
      --  it does not retain.
      function Passes (Code : Instruction; Index : Positive) return Boolean;
      --  Whether a function value of Signature may retain its parameter
      --  Index: some routine whose address is taken and whose signature
      --  agrees retains it, or has no body here, or C code of that
      --  signature may be reached by address.
      function Indirect_Retains
        (Signature : Signature_Id; Index : Positive) return Boolean;
      function Indirect_Retains
        (Signature : Signature_Id; Index : Positive) return Boolean is
      begin
         for C of Code_Signatures loop
            if Signatures_Agree (Into, Signature_Id (C), Signature) then
               return True;
            end if;
         end loop;
         for E of Exposed_Items loop
            declare
               Held : constant Item_Record := Held_Of (Item_Id (E));
            begin
               if (Held.Signature /= No_Signature
                   and then Signatures_Agree (Into, Held.Signature, Signature))
                 or else
                   (for some Taken in 1 .. Natural (Taken_Items.Length) =>
                      Taken_Items (Taken) = E
                      and then Signatures_Agree
                        (Into, Signature_Id (Taken_Signatures (Taken)),
                         Signature))
               then
                  if not Has_Body (Item_Id (E))
                    or else Index > Held.Parameters.Count
                    or else Retains
                      (Global (Held, Into.Parameters.Element
                         (Held.Parameters.First + Index)))
                  then
                     return True;
                  end if;
               end if;
            end;
         end loop;
         return False;
      end Indirect_Retains;

      function Passes (Code : Instruction; Index : Positive) return Boolean
      is
      begin
         if Code.Op = Indirect_Call then
            declare
               Callee : constant Code_Vectors.Constant_Reference_Type :=
                 Code_Of (Current, Operand (Code, 1));
               Position : constant Natural := Index - 1;
               Hidden : constant Natural := Hidden_Count (Code.Signature);
            begin
               if Index = 1 or else Callee.Op = Evidence_Function then
                  return False;
               elsif Position <= Hidden then
                  return True;
               elsif Position - Hidden
                       > Signature_Parameter_Count (Into, Code.Signature)
               then
                  return False;
               end if;
               declare
                  Part : constant Signature_Part :=
                    Nth_Signature_Parameter
                      (Into, Code.Signature, Position - Hidden);
               begin
                  if By_Value (Part) then
                     return True;
                  elsif Part.Convention = Inout_Place then
                     return not Indirect_Retains (Code.Signature, Position);
                  end if;
                  return False;
               end;
            end;
         elsif Code.Op /= Call or else not Has_Body (Code.Named) then
            return False;
         elsif Index <= Hidden_Count (Code.Signature) then
            return True;
         end if;
         declare
            Part : constant Signature_Part := Part_Of (Code, Index);
            Slot : constant Natural := Callee_Slot (Code, Index);
         begin
            if By_Value (Part) then
               return True;
            elsif Part.Convention = Inout_Place and then Slot /= 0 then
               return not Retains (Slot);
            end if;
            return False;
         end;
      end Passes;

      --  Which of a routine's values and slots carry an address that goes
      --  anywhere a later write could come through: every value used where
      --  an address escapes, and the routine's result slot, and everything
      --  an address flows from into one of those.  A frame slot's address
      --  escapes when one of its Storage_Address or Place_Address values
      --  is marked, an address parameter's when its slot is.  One walk of
      --  the routine and one backward search over its address flow: a
      --  store into a slot, a load of it, an address formed through it and
      --  an operation that carries an operand's address into its result.
      type Bool_Array is array (Positive range <>) of Boolean;
      type Natural_Array is array (Positive range <>) of Natural;

      procedure Escaping (Item : Item_Id; Marked : out Bool_Array);
      procedure Escaping (Item : Item_Id; Marked : out Bool_Array) is
         Held : constant Item_Record := Held_Of (Item);
         Values : constant Natural := Held.Values.Count;
         Slots : constant Natural := Held.Slots.Count;
         --  The values stored into each slot, laid out by slot.
         First : Natural_Array (1 .. Slots + 1) := [others => 0];
         Stored : Natural_Array (1 .. Natural'Max (Values, 1));
         Fill : Natural_Array (1 .. Slots + 1);
         Work : Natural_Array (1 .. Values + Slots);
         Top : Natural := 0;

         function Slot_Node (Slot : Slot_Id) return Positive
           is (Values + Positive (Slot));

         procedure Mark (Node : Positive);
         procedure Mark (Node : Positive) is
         begin
            if not Marked (Node) then
               Marked (Node) := True;
               Top := Top + 1;
               Work (Top) := Node;
            end if;
         end Mark;
      begin
         Marked := [others => False];
         for V in 1 .. Values loop
            declare
               Code : constant Code_Vectors.Constant_Reference_Type :=
                 Code_Of (Held, Value_Id (V));
            begin
               if Code.Op = Store then
                  First (Positive (Code.Slot) + 1) :=
                    First (Positive (Code.Slot) + 1) + 1;
               end if;
            end;
         end loop;
         for S in 2 .. Slots + 1 loop
            First (S) := First (S) + First (S - 1);
         end loop;
         Fill := First;
         for V in 1 .. Values loop
            declare
               Code : constant Code_Vectors.Constant_Reference_Type :=
                 Code_Of (Held, Value_Id (V));
            begin
               if Code.Op = Store then
                  Fill (Positive (Code.Slot)) :=
                    Fill (Positive (Code.Slot)) + 1;
                  Stored (Fill (Positive (Code.Slot))) :=
                    Natural (Operand (Code, 1));
               end if;
               for A in 1 .. Code.Args loop
                  declare
                     Escapes_Here : constant Boolean :=
                       (case Code.Op is
                          when Store | Load_Indirect | Branch
                             | Comparison_Kind => False,
                          when Store_Indirect => A = 2,
                          when Call | Indirect_Call => not Passes (Code, A),
                          when others => not Propagates (Code.Op));
                  begin
                     if Escapes_Here then
                        Mark (Positive (Operand (Code, A)));
                     end if;
                  end;
               end loop;
            end;
         end loop;
         if Held.Returns_To /= No_Slot then
            Mark (Slot_Node (Held.Returns_To));
         end if;
         while Top > 0 loop
            declare
               Node : constant Positive := Work (Top);
            begin
               Top := Top - 1;
               if Node > Values then
                  for E in First (Node - Values) + 1
                             .. First (Node - Values + 1)
                  loop
                     Mark (Stored (E));
                  end loop;
               else
                  declare
                     Code : constant Code_Vectors.Constant_Reference_Type :=
                       Code_Of (Held, Value_Id (Node));
                  begin
                     if Code.Op = Load then
                        Mark (Slot_Node (Code.Slot));
                     elsif Code.Op in Storage_Address | Place_Address
                       and then Code.Destination.Kind = Runtime_Address
                     then
                        Mark (Slot_Node (Code.Destination.Address));
                     elsif Propagates (Code.Op) then
                        for A in 1 .. Code.Args loop
                           Mark (Positive (Operand (Code, A)));
                        end loop;
                     end if;
                  end;
               end if;
            end;
         end loop;
      end Escaping;

      --  Whether each address parameter of a routine is retained, and
      --  each of its frame slots private; Changed when a parameter's answer
      --  grew.
      procedure Answer (Item : Item_Id; Changed : in out Boolean);
      procedure Answer (Item : Item_Id; Changed : in out Boolean) is
         Held : constant Item_Record := Held_Of (Item);
         Was : constant Item_Record := Current;
         Marked : Bool_Array (1 .. Held.Values.Count + Held.Slots.Count);
      begin
         Current := Held;
         Escaping (Item, Marked);
         Current := Was;
         for P in 1 .. Held.Parameters.Count loop
            declare
               Slot : constant Slot_Id :=
                 Into.Parameters.Element (Held.Parameters.First + P);
            begin
               if Is_Address (Into, Item, Slot)
                 and then not Retains (Global (Held, Slot))
                 and then Marked (Held.Values.Count + Positive (Slot))
               then
                  Retains (Global (Held, Slot)) := True;
                  Changed := True;
               end if;
            end;
         end loop;
         for S in 1 .. Held.Slots.Count loop
            Privacy (Global (Held, Slot_Id (S))) := 1;
         end loop;
         for V in 1 .. Held.Values.Count loop
            declare
               Code : constant Code_Vectors.Constant_Reference_Type :=
                 Code_Of (Held, Value_Id (V));
            begin
               if Code.Op in Storage_Address | Place_Address
                 and then Code.Destination.Kind = Frame_Slot
                 and then Code.Destination.Slot /= No_Slot
                 and then Marked (V)
               then
                  Privacy (Global (Held, Code.Destination.Slot)) := 2;
               end if;
            end;
         end loop;
      end Answer;

      function Private_Slot (Item : Item_Id; Slot : Slot_Id) return Boolean
        is (Privacy (Global (Held_Of (Item), Slot)) = 1);

      --  The origins of every value of a routine, from its parameters'
      --  origins and what it stores in its own slots.
      procedure Value_Origins
        (Item : Item_Id;
         Slots : in out Set_Vectors.Vector;
         Values : in out Set_Vectors.Vector);
      procedure Value_Origins
        (Item : Item_Id;
         Slots : in out Set_Vectors.Vector;
         Values : in out Set_Vectors.Vector)
      is
         Held : constant Item_Record := Held_Of (Item);
         Moving : Boolean := True;
      begin
         Reset (Slots, Held.Slots.Count);
         Reset (Values, Held.Values.Count);
         for P in 1 .. Held.Parameters.Count loop
            declare
               Slot : constant Slot_Id :=
                 Into.Parameters.Element (Held.Parameters.First + P);
            begin
               if Is_Address (Into, Item, Slot) then
                  Slots (Positive (Slot)) := Roots (Global (Held, Slot));
               elsif Slot_Of (Held, Slot).Of_Type = Landin.Types.Usize then
                  Slots (Positive (Slot)) := Other_Set;
               end if;
            end;
         end loop;
         while Moving loop
            Moving := False;
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Code_Vectors.Constant_Reference_Type :=
                    Code_Of (Held, Value_Id (V));
                  Found : Origin_Set := Empty;
                  Unused : Boolean := False;
               begin
                  if Code.Op in Storage_Address | Place_Address then
                     case Code.Destination.Kind is
                        when Frame_Slot =>
                           if Code.Destination.Slot = No_Slot
                             or else Is_Parameter (Held, Code.Destination.Slot)
                             or else Code.Destination.Slot = Held.Returns_To
                             or else not Private_Slot
                               (Item, Code.Destination.Slot)
                           then
                              Found := Other_Set;
                           else
                              Found := Singleton
                                (Global (Held, Code.Destination.Slot));
                           end if;
                        when Runtime_Address =>
                           Found := Slots
                             (Positive (Code.Destination.Address));
                        when Module_Datum =>
                           Found := Other_Set;
                     end case;
                  elsif Code.Op = Load then
                     Found := Slots (Positive (Code.Slot));
                  elsif Code.Op in Number | Truth | Atom | Comparison_Kind
                  then
                     null;
                  elsif Propagates (Code.Op) then
                     for A in 1 .. Code.Args loop
                        Join (Found, Values (Positive (Operand (Code, A))),
                              Unused);
                     end loop;
                  elsif Code.Result /= Landin.Types.Not_Typed
                    and then not Defines_Nothing (Code.Op)
                  then
                     Found := Other_Set;
                  end if;
                  Values (V) := Found;
                  if Code.Op = Store then
                     declare
                        Grew : Boolean := False;
                     begin
                        Join (Slots (Positive (Code.Slot)),
                              Values (Positive (Operand (Code, 1))), Grew);
                        if Grew then
                           Moving := True;
                        end if;
                     end;
                  end if;
               end;
            end loop;
         end loop;
      end Value_Origins;

      Work : Count_Vectors.Vector;
      Queued : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Items));
      Scratch_Slots : Set_Vectors.Vector;
      Scratch_Values : Set_Vectors.Vector;
   begin
      Reset (Roots, Total);
      Visit_Address_Exposures (Into, Expose'Access);
      for I in 1 .. Items loop
         if Has_Body (Item_Id (I)) then
            declare
               Held : constant Item_Record := Held_Of (Item_Id (I));
            begin
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Code_Vectors.Constant_Reference_Type :=
                       Code_Of (Held, Value_Id (V));
                  begin
                     if Code.Op = Code_Address
                       and then Code.Signature /= No_Signature
                     then
                        Code_Signatures.Append (Natural (Code.Signature));
                     elsif Code.Op = Function_Address
                       and then Code.Named /= No_Item
                       and then Code.Signature /= No_Signature
                     then
                        Taken_Items.Append (Positive (Code.Named));
                        Taken_Signatures.Append (Natural (Code.Signature));
                     end if;
                  end;
               end loop;
            end;
         end if;
      end loop;

      --  Which address parameters a routine retains: the least answer; the
      --  last round, which changes nothing, leaves every frame slot's
      --  privacy answered against the final retention.
      loop
         declare
            Moving : Boolean := False;
         begin
            for I in 1 .. Items loop
               if Has_Body (Item_Id (I)) then
                  Answer (Item_Id (I), Moving);
               end if;
            end loop;
            exit when not Moving;
         end;
      end loop;

      --  The origins of each address parameter, from its callers; a
      --  routine some caller may reach other than by a direct call is
      --  given storage that is no private slot.
      for I in 1 .. Items loop
         if Has_Body (Item_Id (I)) then
            declare
               Held : constant Item_Record := Held_Of (Item_Id (I));
            begin
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Code_Vectors.Constant_Reference_Type :=
                       Code_Of (Held, Value_Id (V));
                  begin
                     if Code.Op = Call and then Has_Body (Code.Named) then
                        Called (Positive (Code.Named)) := True;
                     end if;
                  end;
               end loop;
            end;
         end if;
      end loop;
      for I in 1 .. Items loop
         if Has_Body (Item_Id (I)) then
            if Exposed (I) or else not Called (I) then
               declare
                  Held : constant Item_Record := Held_Of (Item_Id (I));
               begin
                  for P in 1 .. Held.Parameters.Count loop
                     Roots (Global
                       (Held,
                        Into.Parameters.Element (Held.Parameters.First + P)))
                       := Other_Set;
                  end loop;
               end;
            end if;
            Work.Append (I);
            Queued (I) := True;
         end if;
      end loop;
      while not Work.Is_Empty loop
         declare
            Item : constant Item_Id := Item_Id (Work.Last_Element);
            Held : constant Item_Record := Held_Of (Item);
         begin
            Work.Delete_Last;
            Queued (Positive (Item)) := False;
            Value_Origins (Item, Scratch_Slots, Scratch_Values);
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Code_Vectors.Constant_Reference_Type :=
                    Code_Of (Held, Value_Id (V));
               begin
                  if Code.Op = Call and then Has_Body (Code.Named) then
                     for A in 1 .. Code.Args loop
                        declare
                           Slot : constant Natural := Callee_Slot (Code, A);
                           Grew : Boolean := False;
                        begin
                           if Slot /= 0
                             and then not Exposed (Positive (Code.Named))
                           then
                              Join (Roots (Slot),
                                    Scratch_Values (Positive
                                      (Operand (Code, A))), Grew);
                           end if;
                           if Grew and then not Queued (Positive (Code.Named))
                           then
                              Queued (Positive (Code.Named)) := True;
                              Work.Append (Positive (Code.Named));
                           end if;
                        end;
                     end loop;
                  end if;
               end;
            end loop;
         end;
      end loop;

      --  A by-value parameter is fenced when, at every call, its argument
      --  lies only in private slots that no inout argument may reach.
      for I in 1 .. Items loop
         if Has_Body (Item_Id (I)) then
            declare
               Item : constant Item_Id := Item_Id (I);
               Held : constant Item_Record := Held_Of (Item);
            begin
               Value_Origins (Item, Scratch_Slots, Scratch_Values);
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Code_Vectors.Constant_Reference_Type :=
                       Code_Of (Held, Value_Id (V));
                  begin
                     if Code.Op = Call and then Has_Body (Code.Named) then
                        for A in 1 .. Code.Args loop
                           if By_Value (Part_Of (Code, A))
                             and then Callee_Slot (Code, A) /= 0
                           then
                              declare
                                 Mine : Origin_Set renames
                                   Scratch_Values
                                     (Positive (Operand (Code, A)));
                              begin
                                 if Is_Empty (Mine)
                                   or else Has_Non_Private (Mine)
                                   or else
                                     (for some B in 1 .. Code.Args =>
                                        B /= A
                                        and then
                                          (Part_Of (Code, B).Convention
                                             = Inout_Place
                                           or else B <= Hidden_Count
                                             (Code.Signature))
                                        and then Meets
                                          (Scratch_Values (Positive
                                             (Operand (Code, B))),
                                           Mine))
                                 then
                                    Bad (Callee_Slot (Code, A)) := True;
                                 end if;
                              end;
                           end if;
                        end loop;
                     end if;
                  end;
               end loop;
            end;
         end if;
      end loop;
      for I in 1 .. Items loop
         if Has_Body (Item_Id (I))
           and then Called (I)
           and then not Exposed (I)
         then
            declare
               Held : constant Item_Record := Held_Of (Item_Id (I));
            begin
               for P in 1 .. Held.Parameters.Count loop
                  declare
                     Slot : constant Slot_Id :=
                       Into.Parameters.Element (Held.Parameters.First + P);
                     At_Slot : constant Positive := Global (Held, Slot);
                     Kept : constant Slot_Record := Slot_Of (Held, Slot);
                  begin
                     if not Kept.Addressed
                       and then (Kept.Aggregate or else Kept.Array_Shape)
                       and then not Bad (At_Slot)
                       and then not Is_Empty (Roots (At_Slot))
                     then
                        Result (At_Slot) := True;
                     end if;
                  end;
               end loop;
            end;
         end if;
      end loop;
      if Observe /= null then
         for S in 1 .. Total loop
            declare
               R : constant Origin_Set := Roots.Element (S);
            begin
               Observe (S, Retains (S), Privacy (S) = 1, Bad (S),
                        R.Overflow, Root_List (R.Items (1 .. R.Length)));
            end;
         end loop;
      end if;
      return Result;
   end Fenced;
end Landin.IR.Origins;
