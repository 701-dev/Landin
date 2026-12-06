with Landin.Types;

package body Landin.IR.Origins is

   package Count_Vectors is new Ada.Containers.Vectors (Positive, Natural);
   use type Count_Vectors.Vector;
   package Set_Vectors is new Ada.Containers.Vectors
     (Positive, Count_Vectors.Vector);

   --  A set of origins: global positions of private slots, sorted, or
   --  one of these two.
   Other : constant Natural := 0;           --  no private slot
   Many : constant Natural := Natural'Last;  --  any slot at all
   Bound : constant := 16;

   Empty : Count_Vectors.Vector renames Count_Vectors.Empty_Vector;

   procedure Join
     (Into : in out Count_Vectors.Vector; Root : Natural;
      Grew : in out Boolean);
   procedure Join
     (Into : in out Count_Vectors.Vector; Root : Natural;
      Grew : in out Boolean)
   is
      At_Index : Positive := 1;
   begin
      if not Into.Is_Empty and then Into.Last_Element = Many then
         return;
      elsif Root = Many then
         Into := Count_Vectors.To_Vector (Many, 1);
         Grew := True;
         return;
      end if;
      while At_Index <= Natural (Into.Length)
        and then Into (At_Index) < Root
      loop
         At_Index := At_Index + 1;
      end loop;
      if At_Index <= Natural (Into.Length) and then Into (At_Index) = Root
      then
         return;
      end if;
      if Natural (Into.Length) >= Bound then
         Into := Count_Vectors.To_Vector (Many, 1);
      else
         Into.Insert (At_Index, Root);
      end if;
      Grew := True;
   end Join;

   procedure Join
     (Into : in out Count_Vectors.Vector; From : Count_Vectors.Vector;
      Grew : in out Boolean);
   procedure Join
     (Into : in out Count_Vectors.Vector; From : Count_Vectors.Vector;
      Grew : in out Boolean) is
   begin
      for Root of From loop
         Join (Into, Root, Grew);
      end loop;
   end Join;

   --  Whether two sets may share a private slot.
   function Meets (Left, Right : Count_Vectors.Vector) return Boolean;
   function Meets (Left, Right : Count_Vectors.Vector) return Boolean is
     (for some L of Left =>
        L = Many
        or else (for some R of Right =>
                   R = Many or else (R = L and then R /= Other)));

   function Fenced (Into : Unit) return Flag_Vectors.Vector is
      Items : constant Natural := Item_Count (Into);
      Total : constant Natural := Natural (Into.Slots.Length);
      Result : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Total));
      Exposed : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Items));
      --  Per parameter slot, by global position.
      Retains : Flag_Vectors.Vector :=
        Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Total));
      Roots : Set_Vectors.Vector :=
        Set_Vectors.To_Vector (Empty, Ada.Containers.Count_Type (Total));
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
        return Instruction
        is (Into.Code.Element (Held.Values.First + Positive (Value)));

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
               Callee : constant Instruction :=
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

      --  Whether an address goes anywhere a later write could come
      --  through: the addresses of frame slot Seed when Frame, or those an
      --  address parameter Seed holds.
      function Escapes
        (Item : Item_Id; Seed : Slot_Id; Frame : Boolean) return Boolean;
      function Escapes
        (Item : Item_Id; Seed : Slot_Id; Frame : Boolean) return Boolean
      is
         Held : constant Item_Record := Held_Of (Item);
         Was : constant Item_Record := Current;
         Derived_Value : Flag_Vectors.Vector :=
           Flag_Vectors.To_Vector
             (False, Ada.Containers.Count_Type (Held.Values.Count));
         Derived_Slot : Flag_Vectors.Vector :=
           Flag_Vectors.To_Vector
             (False, Ada.Containers.Count_Type (Held.Slots.Count));
         Moving : Boolean := True;

         function Derived (Value : Value_Id) return Boolean
           is (Derived_Value (Positive (Value)));
      begin
         Current := Held;
         if not Frame then
            Derived_Slot (Positive (Seed)) := True;
         end if;
         while Moving loop
            Moving := False;
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Instruction := Code_Of (Held, Value_Id (V));
               begin
                  if not Derived_Value (V)
                    and then
                      ((Frame
                        and then Code.Op in Storage_Address | Place_Address
                        and then Code.Destination.Kind = Frame_Slot
                        and then Code.Destination.Slot = Seed)
                       or else (Code.Op = Load
                                and then Derived_Slot (Positive (Code.Slot)))
                       or else (Code.Op in Storage_Address | Place_Address
                                and then Code.Destination.Kind
                                           = Runtime_Address
                                and then Derived_Slot
                                  (Positive (Code.Destination.Address)))
                       or else (Propagates (Code.Op)
                                and then (for some A in 1 .. Code.Args =>
                                            Derived (Operand (Code, A)))))
                  then
                     Derived_Value (V) := True;
                     Moving := True;
                  end if;
                  if Code.Op = Store
                    and then Derived (Operand (Code, 1))
                    and then not Derived_Slot (Positive (Code.Slot))
                  then
                     Derived_Slot (Positive (Code.Slot)) := True;
                     Moving := True;
                  end if;
               end;
            end loop;
         end loop;

         if Held.Returns_To /= No_Slot
           and then Derived_Slot (Positive (Held.Returns_To))
         then
            Current := Was;
            return True;
         end if;
         for V in 1 .. Held.Values.Count loop
            declare
               Code : constant Instruction := Code_Of (Held, Value_Id (V));
            begin
               for A in 1 .. Code.Args loop
                  if Derived (Operand (Code, A)) then
                     case Code.Op is
                        when Store | Load_Indirect | Branch
                           | Comparison_Kind =>
                           null;
                        when Store_Indirect =>
                           if A = 2 then
                              Current := Was;
                              return True;
                           end if;
                        when Call | Indirect_Call =>
                           if not Passes (Code, A) then
                              Current := Was;
                              return True;
                           end if;
                        when others =>
                           if not Propagates (Code.Op) then
                              Current := Was;
                              return True;
                           end if;
                     end case;
                  end if;
               end loop;
            end;
         end loop;
         Current := Was;
         return False;
      end Escapes;

      function Private_Slot (Item : Item_Id; Slot : Slot_Id) return Boolean;
      function Private_Slot (Item : Item_Id; Slot : Slot_Id) return Boolean
      is
         Held : constant Item_Record := Held_Of (Item);
         At_Slot : constant Positive := Global (Held, Slot);
      begin
         if Privacy (At_Slot) = 0 then
            Privacy (At_Slot) :=
              (if Escapes (Item, Slot, Frame => True) then 2 else 1);
         end if;
         return Privacy (At_Slot) = 1;
      end Private_Slot;

      --  The origins of every value of a routine, from its parameters'
      --  origins and what it stores in its own slots.
      procedure Value_Origins
        (Item : Item_Id; Values : in out Set_Vectors.Vector);
      procedure Value_Origins
        (Item : Item_Id; Values : in out Set_Vectors.Vector)
      is
         Held : constant Item_Record := Held_Of (Item);
         Slots : Set_Vectors.Vector :=
           Set_Vectors.To_Vector
             (Empty, Ada.Containers.Count_Type (Held.Slots.Count));
         Moving : Boolean := True;
      begin
         Values := Set_Vectors.To_Vector
           (Empty, Ada.Containers.Count_Type (Held.Values.Count));
         for P in 1 .. Held.Parameters.Count loop
            declare
               Slot : constant Slot_Id :=
                 Into.Parameters.Element (Held.Parameters.First + P);
            begin
               if Is_Address (Into, Item, Slot) then
                  Slots (Positive (Slot)) := Roots (Global (Held, Slot));
               elsif Slot_Of (Held, Slot).Of_Type = Landin.Types.Usize then
                  Slots (Positive (Slot)) :=
                    Count_Vectors.To_Vector (Other, 1);
               end if;
            end;
         end loop;
         while Moving loop
            Moving := False;
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Instruction := Code_Of (Held, Value_Id (V));
                  Found : Count_Vectors.Vector;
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
                              Found := Count_Vectors.To_Vector (Other, 1);
                           else
                              Found := Count_Vectors.To_Vector
                                (Global (Held, Code.Destination.Slot), 1);
                           end if;
                        when Runtime_Address =>
                           Found := Slots
                             (Positive (Code.Destination.Address));
                        when Module_Datum =>
                           Found := Count_Vectors.To_Vector (Other, 1);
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
                     Found := Count_Vectors.To_Vector (Other, 1);
                  end if;
                  Values (V) := Found;
                  if Code.Op = Store then
                     declare
                        Grew : Boolean := False;
                        Kept : Count_Vectors.Vector :=
                          Slots (Positive (Code.Slot));
                     begin
                        Join (Kept, Values (Positive (Operand (Code, 1))),
                              Grew);
                        if Grew then
                           Slots (Positive (Code.Slot)) := Kept;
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
   begin
      Visit_Address_Exposures (Into, Expose'Access);
      for I in 1 .. Items loop
         if Has_Body (Item_Id (I)) then
            declare
               Held : constant Item_Record := Held_Of (Item_Id (I));
            begin
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Instruction :=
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

      --  Which address parameters a routine retains: the least answer.
      loop
         declare
            Moving : Boolean := False;
         begin
            for I in 1 .. Items loop
               if Has_Body (Item_Id (I)) then
                  declare
                     Held : constant Item_Record := Held_Of (Item_Id (I));
                  begin
                     for P in 1 .. Held.Parameters.Count loop
                        declare
                           Slot : constant Slot_Id := Into.Parameters.Element
                             (Held.Parameters.First + P);
                        begin
                           if Is_Address (Into, Item_Id (I), Slot)
                             and then not Retains (Global (Held, Slot))
                             and then Escapes
                               (Item_Id (I), Slot, Frame => False)
                           then
                              Retains (Global (Held, Slot)) := True;
                              Moving := True;
                           end if;
                        end;
                     end loop;
                  end;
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
                     Code : constant Instruction :=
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
                       := Count_Vectors.To_Vector (Other, 1);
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
            Values : Set_Vectors.Vector;
         begin
            Work.Delete_Last;
            Queued (Positive (Item)) := False;
            Value_Origins (Item, Values);
            for V in 1 .. Held.Values.Count loop
               declare
                  Code : constant Instruction := Code_Of (Held, Value_Id (V));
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
                              declare
                                 Kept : Count_Vectors.Vector := Roots (Slot);
                              begin
                                 Join (Kept, Values (Positive
                                   (Operand (Code, A))), Grew);
                                 if Grew then
                                    Roots (Slot) := Kept;
                                 end if;
                              end;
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
               Values : Set_Vectors.Vector;
            begin
               Value_Origins (Item, Values);
               for V in 1 .. Held.Values.Count loop
                  declare
                     Code : constant Instruction :=
                       Code_Of (Held, Value_Id (V));
                  begin
                     if Code.Op = Call and then Has_Body (Code.Named) then
                        for A in 1 .. Code.Args loop
                           if By_Value (Part_Of (Code, A))
                             and then Callee_Slot (Code, A) /= 0
                           then
                              declare
                                 Mine : constant Count_Vectors.Vector :=
                                   Values (Positive (Operand (Code, A)));
                              begin
                                 if Mine.Is_Empty
                                   or else (for some R of Mine =>
                                              R in Other | Many)
                                   or else
                                     (for some B in 1 .. Code.Args =>
                                        B /= A
                                        and then
                                          (Part_Of (Code, B).Convention
                                             = Inout_Place
                                           or else B <= Hidden_Count
                                             (Code.Signature))
                                        and then Meets
                                          (Values (Positive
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
                       and then not Roots (At_Slot).Is_Empty
                     then
                        Result (At_Slot) := True;
                     end if;
                  end;
               end loop;
            end;
         end if;
      end loop;
      return Result;
   end Fenced;
end Landin.IR.Origins;
