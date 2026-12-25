with Ada.Containers.Ordered_Maps;
with Ada.Containers.Ordered_Sets;
with Ada.Containers.Vectors;
with Landin.IR.Control_Flow;
with Landin.IR.Verifier;

package body Landin.IR.Step_Vectors is
   use type Landin.Optimization.Objective;
   use type Landin.Targets.Architecture;
   use type Landin.Types.Magnitude;

   subtype Code_Ref is Code_Vectors.Constant_Reference_Type;

   --  The most instructions the W steps may hold together, which bounds
   --  the copy and the cost of trying each operation's packing.
   Most_Copied : constant := 512;

   --  What one instruction of the W steps is in the copy.  A Pure one
   --  neither traps nor reads memory; a Trap one may trap; a Read reads
   --  memory; a Slot_Read reads a slot nothing in the steps wrote before
   --  it; a Slot_Write is the last write of a slot code after the loop
   --  may read.  A Dropped one is not made: a read of a slot answered by
   --  the write before it or by an earlier read, a constant made before,
   --  or a write another write follows.
   type Node_Kind is (Pure, Trap, Read, Slot_Read, Slot_Write, Dropped);

   type Node is record
      Original : Value_Id := No_Value;
      Step : Natural := 0;
      Kind : Node_Kind := Dropped;
      --  For a Dropped read or constant, the node whose value it is.
      Alias : Natural := 0;
      --  Its operands, as nodes, in Plan.Args after First_Arg.
      First_Arg : Natural := 0;
      Args : Natural := 0;
      --  A Read's load of the address slot it reads through.
      Address_Load : Value_Id := No_Value;
      --  The slot a Slot_Read or Slot_Write reads or writes, or a Read
      --  reads through.
      Slot : Slot_Id := No_Slot;
      --  The value is that of node Base plus Offset, where Base is not 0:
      --  the counter as the steps' first read it, stepped.
      Base : Natural := 0;
      Offset : Integer := 0;
   end record;
   package Node_Vectors is new Ada.Containers.Vectors (Positive, Node);
   package Natural_Vectors is new Ada.Containers.Vectors (Positive, Natural);
   package Block_Lists is new Ada.Containers.Vectors (Positive, Block_Id);
   package Position_Maps is new Ada.Containers.Ordered_Maps
     (Value_Id, Positive);
   package Slot_Node_Maps is new Ada.Containers.Ordered_Maps
     (Slot_Id, Natural);
   package Key_Sets is new Ada.Containers.Ordered_Sets (Natural);
   package Flag_Vectors is new Ada.Containers.Vectors (Positive, Boolean);

   --  How a packed operation gets one operand's lanes: one value every
   --  lane holds, another packed operation's vector, or the W steps'
   --  values put in their lanes.
   type Operand_Kind is (Same, Grouped, Varying);
   type Group_Operand is record
      Kind : Operand_Kind := Same;
      Node : Natural := 0;
      Group : Natural := 0;
   end record;
   type Group_Operands is array (1 .. 2) of Group_Operand;

   --  One instruction of the body, at Position in a step, made once for
   --  the W steps: W adjacent elements read as one vector, or a Lanewise
   --  operation over its Operands.
   type Group is record
      Position : Positive := 1;
      Loads : Boolean := False;
      Operands : Group_Operands;
   end record;
   package Group_Vectors is new Ada.Containers.Vectors (Positive, Group);

   type Plan is record
      Head, Preheader, Body_First : Block_Id := No_Block;
      --  The head's load of the counter, its bound and their comparison.
      Counter_Load, Bound, Compare : Value_Id := No_Value;
      Lane_Type : Landin.Types.Scalar_Name := Landin.Types.F64;
      Lanes : Positive := 1;
      --  Instructions in one step.
      Length : Natural := 0;
      --  Node K * Length + P is the instruction at position P of step K.
      Nodes : Node_Vectors.Vector;
      Args : Natural_Vectors.Vector;
      Groups : Group_Vectors.Vector;
      --  Each node's group, or zero.
      Group_Of : Natural_Vectors.Vector;
      --  The order the copy makes them in: node N, or group G as the
      --  node count plus G.
      Order : Natural_Vectors.Vector;
   end record;
   package Plan_Vectors is new Ada.Containers.Vectors (Positive, Plan);

   function Lane_Bytes (Of_Type : Landin.Types.Scalar_Name) return Natural
     is (case Of_Type is
            when Landin.Types.F32 => 4,
            when Landin.Types.F64 => 8,
            when others => 0);

   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Level : Landin.Targets.Levels.Feature_Level;
      Objective : Landin.Optimization.Objective)
   is
      Width : constant Natural := Landin.Targets.Levels.Vector_Bytes (Level);
      Items : constant Natural := Item_Count (Into);
      Plans_Of : array (1 .. Items) of Plan_Vectors.Vector;
      Any : Boolean := False;

      function Held (Item : Item_Id) return Item_Record
        is (Into.Items.Element (Positive (Item)));

      --  The node that answers node N's value.
      function Resolved (Made : Plan; N : Natural) return Natural
        is (if N = 0 then 0
            elsif Made.Nodes.Element (N).Alias /= 0
            then Made.Nodes.Element (N).Alias
            else N);

      function Arg (Made : Plan; N : Positive; A : Positive) return Natural
        is (Made.Args.Element (Made.Nodes.Element (N).First_Arg + A));

      function Node_At (Made : Plan; Step : Natural; Position : Positive)
        return Positive
        is (Step * Made.Length + Position);

      --  Whether node N, the counter stepped by a later step, is made as
      --  the first step's counter plus its offset, so no step waits for
      --  the one before.  The guard leaves at least W iterations, so the
      --  sum cannot wrap however the original checks it.
      function Restepped (Made : Plan; N : Positive) return Boolean
        is (Made.Nodes.Element (N).Base /= 0
            and then Made.Nodes.Element (N).Base /= N
            and then Made.Nodes.Element (N).Alias = 0
            and then Made.Nodes.Element (N).Offset
              in 1 .. Made.Lanes);

      --  Which instructions are made, in what order, for the groups
      --  Made holds.  False when the groups cannot be ordered: one
      --  step's lane would need another's packed result.
      function Schedule (Made : in out Plan) return Boolean;
      function Schedule (Made : in out Plan) return Boolean is
         Total : constant Natural := Natural (Made.Nodes.Length);
         Group_Total : constant Natural := Natural (Made.Groups.Length);
         Units : constant Natural := Total + Group_Total;
         Needed : Flag_Vectors.Vector :=
           Flag_Vectors.To_Vector (False, Ada.Containers.Count_Type (Units));
         Work : Natural_Vectors.Vector;
         Last_Trap : Natural_Vectors.Vector :=
           Natural_Vectors.To_Vector (0, Ada.Containers.Count_Type (Total));
         From_List, To_List : Natural_Vectors.Vector;
         --  Whether the edge's source may be made just before its target:
         --  not where it is one lane of a vector the target puts together.
         Sinks : Flag_Vectors.Vector;
         Incoming : Natural_Vectors.Vector :=
           Natural_Vectors.To_Vector (0, Ada.Containers.Count_Type (Units));
         Ready : Key_Sets.Set;
         Unit_Count : Natural := 0;
         Own_Lane : Boolean := False;

         function Unit_Of (N : Natural) return Natural
           is (if N = 0 then 0
               elsif Made.Group_Of.Element (N) /= 0
               then Total + Made.Group_Of.Element (N)
               else N);

         function Last_Member (G : Positive) return Positive
           is (Node_At (Made, Made.Lanes - 1,
                        Made.Groups.Element (G).Position));

         function Key (U : Positive) return Natural
           is (if U <= Total then U else Last_Member (U - Total));

         procedure Need (U : Natural);
         procedure Need (U : Natural) is
         begin
            if U /= 0 and then not Needed.Element (U) then
               Needed.Replace_Element (U, True);
               Work.Append (U);
            end if;
         end Need;

         procedure Edge (From, To : Natural; Sink : Boolean := True);
         procedure Edge (From, To : Natural; Sink : Boolean := True) is
         begin
            if From = To then
               --  A group reading one of its own lanes, a step's
               --  division that divides the step before's.
               Own_Lane := True;
            elsif From /= 0 then
               From_List.Append (From);
               To_List.Append (To);
               Sinks.Append (Sink);
               Incoming.Replace_Element (To, Incoming.Element (To) + 1);
            end if;
         end Edge;

         --  The final write of the slot a Read reads through, if any.
         function Final_Write (Of_Slot : Slot_Id) return Natural;
         function Final_Write (Of_Slot : Slot_Id) return Natural is
         begin
            for N in 1 .. Total loop
               if Made.Nodes.Element (N).Kind = Slot_Write
                 and then Made.Nodes.Element (N).Slot = Of_Slot
               then
                  return N;
               end if;
            end loop;
            return 0;
         end Final_Write;
      begin
         --  What must be made: what may trap, what code after the loop
         --  reads, and what those read.
         for N in 1 .. Total loop
            if Made.Nodes.Element (N).Kind in Trap | Slot_Write then
               Need (Unit_Of (N));
            end if;
         end loop;
         while not Work.Is_Empty loop
            declare
               U : constant Positive := Work.Last_Element;
            begin
               Work.Delete_Last;
               if U <= Total and then Restepped (Made, U) then
                  Need (Made.Nodes.Element (U).Base);
               elsif U <= Total then
                  for A in 1 .. Made.Nodes.Element (U).Args loop
                     Need (Unit_Of (Arg (Made, U, A)));
                  end loop;
               else
                  declare
                     G : constant Group := Made.Groups.Element (U - Total);
                  begin
                     if G.Loads then
                        Need (Unit_Of (Arg (Made, G.Position, 1)));
                     else
                        for Operand of G.Operands loop
                           case Operand.Kind is
                              when Same =>
                                 Need (Unit_Of (Operand.Node));
                              when Grouped =>
                                 Need (Total + Operand.Group);
                              when Varying =>
                                 null;
                           end case;
                        end loop;
                        for A in 1 .. 2 loop
                           if G.Operands (A).Kind = Varying then
                              for K in 0 .. Made.Lanes - 1 loop
                                 Need (Unit_Of
                                   (Arg (Made, Node_At (Made, K, G.Position),
                                         A)));
                              end loop;
                           end if;
                        end loop;
                     end if;
                  end;
               end if;
            end;
         end loop;

         declare
            Previous : Natural := 0;
         begin
            for N in 1 .. Total loop
               Last_Trap.Replace_Element (N, Previous);
               if Made.Nodes.Element (N).Kind = Trap then
                  Previous := N;
               end if;
            end loop;
         end;

         for U in 1 .. Units loop
            if Needed.Element (U) then
               Unit_Count := Unit_Count + 1;
               if U <= Total then
                  declare
                     Each : constant Node := Made.Nodes.Element (U);
                  begin
                     if Restepped (Made, U) then
                        Edge (Each.Base, U);
                     else
                        for A in 1 .. Each.Args loop
                           Edge (Unit_Of (Arg (Made, U, A)), U);
                        end loop;
                     end if;
                     case Each.Kind is
                        when Trap =>
                           Edge (Last_Trap.Element (U), U);
                        when Read =>
                           Edge (Last_Trap.Element (U), U);
                           declare
                              Write : constant Natural :=
                                Final_Write (Each.Slot);
                           begin
                              if Write /= 0 then
                                 Edge (U, Write);
                              end if;
                           end;
                        when Slot_Write =>
                           for R in 1 .. Total loop
                              if Needed.Element (Unit_Of (R))
                                and then Made.Nodes.Element (R).Kind
                                  = Slot_Read
                                and then Made.Nodes.Element (R).Slot
                                  = Each.Slot
                              then
                                 Edge (Unit_Of (R), U);
                              end if;
                           end loop;
                        when others =>
                           null;
                     end case;
                  end;
               else
                  declare
                     G : constant Group := Made.Groups.Element (U - Total);
                  begin
                     if G.Loads then
                        Edge (Unit_Of (Arg (Made, G.Position, 1)), U);
                        Edge (Last_Trap.Element (Last_Member (U - Total)), U);
                        declare
                           Write : constant Natural := Final_Write
                             (Made.Nodes.Element (G.Position).Slot);
                        begin
                           if Write /= 0 then
                              Edge (U, Write);
                           end if;
                        end;
                     else
                        for A in 1 .. 2 loop
                           case G.Operands (A).Kind is
                              when Same =>
                                 Edge (Unit_Of (G.Operands (A).Node), U);
                              when Grouped =>
                                 Edge (Total + G.Operands (A).Group, U);
                              when Varying =>
                                 for K in 0 .. Made.Lanes - 1 loop
                                    Edge (Unit_Of
                                      (Arg (Made,
                                            Node_At (Made, K, G.Position),
                                            A)), U, Sink => False);
                                 end loop;
                           end case;
                        end loop;
                     end if;
                  end;
               end if;
            end if;
         end loop;

         declare
            Successors : Natural_Vectors.Vector;
            Sinking : Flag_Vectors.Vector;
            First_Out : Natural_Vectors.Vector :=
              Natural_Vectors.To_Vector
                (0, Ada.Containers.Count_Type (Units + 1));
            Primary : Natural_Vectors.Vector :=
              Natural_Vectors.To_Vector
                (0, Ada.Containers.Count_Type (Units));
            Scale : constant Natural := Units + 1;

            --  Kahn's order, the unit of least Primary first, the lesser
            --  unit of two alike.
            procedure Order_Units;
            procedure Order_Units is
               Left : Natural_Vectors.Vector := Incoming;
            begin
               Made.Order.Clear;
               Ready.Clear;
               for U in 1 .. Units loop
                  if Needed.Element (U) and then Left.Element (U) = 0 then
                     Ready.Include (Primary.Element (U) * Scale + U);
                  end if;
               end loop;
               while not Ready.Is_Empty loop
                  declare
                     U : constant Positive := Ready.First_Element mod Scale;
                  begin
                     Ready.Delete_First;
                     Made.Order.Append (U);
                     for E in First_Out.Element (U) + 1
                       .. First_Out.Element (U + 1)
                     loop
                        declare
                           To : constant Positive := Successors.Element (E);
                        begin
                           Left.Replace_Element (To, Left.Element (To) - 1);
                           if Left.Element (To) = 0 then
                              Ready.Include
                                (Primary.Element (To) * Scale + To);
                           end if;
                        end;
                     end loop;
                  end;
               end loop;
            end Order_Units;
         begin
            --  The edges by their source.
            for E in 1 .. Natural (From_List.Length) loop
               First_Out.Replace_Element
                 (From_List.Element (E) + 1,
                  First_Out.Element (From_List.Element (E) + 1) + 1);
            end loop;
            for U in 2 .. Units + 1 loop
               First_Out.Replace_Element
                 (U, First_Out.Element (U) + First_Out.Element (U - 1));
            end loop;
            Successors.Set_Length (From_List.Length);
            Sinking.Set_Length (From_List.Length);
            declare
               Filled : Natural_Vectors.Vector := First_Out;
            begin
               for E in 1 .. Natural (From_List.Length) loop
                  declare
                     From : constant Positive := From_List.Element (E);
                     At_Index : constant Natural := Filled.Element (From);
                  begin
                     Successors.Replace_Element
                       (At_Index + 1, To_List.Element (E));
                     Sinking.Replace_Element
                       (At_Index + 1, Sinks.Element (E));
                     Filled.Replace_Element (From, At_Index + 1);
                  end;
               end loop;
            end;
            --  First each unit where its step's instruction stood.
            for U in 1 .. Units loop
               Primary.Replace_Element (U, Key (U));
            end loop;
            Order_Units;
            if Own_Lane or else Natural (Made.Order.Length) /= Unit_Count
            then
               return False;
            end if;
            --  Then what neither traps nor writes a slot made just before
            --  the first unit that reads it, which keeps the registers
            --  the steps hold at once few; but a step's lane of a vector
            --  is made in its step, and a packed operation where its last
            --  step's instruction stood.
            for Index in reverse 1 .. Natural (Made.Order.Length) loop
               declare
                  U : constant Positive := Made.Order.Element (Index);
                  Moves : constant Boolean :=
                    U <= Total
                    and then Made.Nodes.Element (U).Kind
                      in Pure | Read | Slot_Read;
                  Least : Natural := Natural'Last;
               begin
                  if Moves then
                     for E in First_Out.Element (U) + 1
                       .. First_Out.Element (U + 1)
                     loop
                        if Sinking.Element (E) then
                           Least := Natural'Min
                             (Least,
                              Primary.Element (Successors.Element (E)));
                        else
                           Least := 0;
                        end if;
                     end loop;
                     if Least not in 0 | Natural'Last then
                        Primary.Replace_Element (U, Least);
                     end if;
                  end if;
               end;
            end loop;
            Order_Units;
         end;
         return Natural (Made.Order.Length) = Unit_Count;
      end Schedule;

      procedure Plan_Item (Item : Item_Id);
      procedure Plan_Item (Item : Item_Id) is
         Own : constant Item_Record := Held (Item);
         Graph : constant Control_Flow.Graph := Control_Flow.Make (Into, Item);
         Total : constant Natural := Own.Blocks.Count;
         Taken : Flag_Vectors.Vector :=
           Flag_Vectors.To_Vector
             (False, Ada.Containers.Count_Type (Own.Slots.Count));

         function Code_At (V : Value_Id) return Code_Ref
           is (Into.Code.Constant_Reference (Own.Values.First + Positive (V)));

         function Operand (V : Value_Id; A : Positive) return Value_Id
           is (Into.Operands.Element (Code_At (V).First_Arg + A));

         function Block_Of (B : Block_Id) return Block_Record
           is (Into.Blocks.Element (Own.Blocks.First + Positive (B)));

         function First_Of (B : Block_Id) return Value_Id
           is (Value_Id (Block_Of (B).First_Value - Own.Values.First + 1));

         function Last_Of (B : Block_Id) return Value_Id
           is (Value_Id (Block_Of (B).First_Value + Block_Of (B).Values
                         - Own.Values.First));

         function Slot_Of (S : Slot_Id) return Slot_Record
           is (Into.Slots.Element (Own.Slots.First + Positive (S)));

         --  A slot the copy may read and write as a value: a scalar no
         --  address is taken of.
         function Plain_Slot (S : Slot_Id) return Boolean
           is (S /= No_Slot
               and then not Slot_Of (S).Aggregate
               and then not Slot_Of (S).Array_Shape
               and then not Slot_Of (S).Vector
               and then not Taken.Element (Positive (S)));

         function Predecessor_Count (B : Block_Id) return Natural;
         function Predecessor_Count (B : Block_Id) return Natural is
            Count : Natural := 0;
            Edge : Natural := Control_Flow.First_Predecessor (Graph, B);
         begin
            while Edge /= 0 loop
               Count := Count + 1;
               Edge := Control_Flow.Next_Predecessor (Graph, Edge);
            end loop;
            return Count;
         end Predecessor_Count;

         --  Whether Code can neither trap nor read memory: Hoisting's
         --  movable operations (D4713) and a constant.
         function Cannot_Trap (V : Value_Id) return Boolean;
         function Cannot_Trap (V : Value_Id) return Boolean is
            Code : constant Code_Ref := Code_At (V);
         begin
            case Code.Op is
               when Number =>
                  return Code.Args = 0;
               when Complement | Logical_Not | Square_Root
                  | Half_Conversion
                  | Wrapping_Multiply | Wrapping_Add | Wrapping_Subtract
                  | Bitwise_And | Bitwise_Xor | Bitwise_Or | Rotate_Left
                  | Multiply_High | Comparison_Kind | Choose
                  | Fused_Multiply_Add =>
                  return True;
               when Add | Subtract | Multiply | Negation =>
                  return Code.Result in Landin.Types.Float_Name
                    or else Code.Unchecked;
               when Divide =>
                  return Code.Result in Landin.Types.Float_Name;
               when Slice_Address =>
                  return Code.Unchecked;
               when Conversion =>
                  declare
                     From : constant Landin.Types.Type_Kind :=
                       Code_At (Operand (V, 1)).Result;
                  begin
                     return
                       (From in Landin.Types.Integer_Name
                        and then Code.Result in Landin.Types.Float_Name)
                       or else (From = Landin.Types.F32
                                and then Code.Result = Landin.Types.F64);
                  end;
               when others =>
                  return False;
            end case;
         end Cannot_Trap;

         --  Whether code outside Inside reads or names slot S.
         function Named_Outside
           (S : Slot_Id; Inside : Block_Lists.Vector) return Boolean;
         function Named_Outside
           (S : Slot_Id; Inside : Block_Lists.Vector) return Boolean is
         begin
            for V in 1 .. Own.Values.Count loop
               declare
                  Code : constant Code_Ref := Code_At (Value_Id (V));

                  function Names (Place : Storage) return Boolean
                    is (case Place.Kind is
                           when Frame_Slot => Place.Slot = S,
                           when Runtime_Address => Place.Address = S,
                           when Module_Datum => False);
               begin
                  if not Inside.Contains (Code.In_Block)
                    and then (Code.Slot = S or else Names (Code.Source)
                              or else Names (Code.Destination))
                  then
                     return True;
                  end if;
               end;
            end loop;
            return False;
         end Named_Outside;

         function Analyse (Head : Block_Id; Made : out Plan) return Boolean;
         function Analyse (Head : Block_Id; Made : out Plan) return Boolean is
            Last : constant Value_Id := Last_Of (Head);
            Ends : constant Code_Ref := Code_At (Last);
            Order : Block_Lists.Vector;
            Counter, Bound_Slot : Slot_Id := No_Slot;
            Position_Of : Position_Maps.Map;
            Body_Values : Natural_Vectors.Vector;
            Divider : Value_Id := No_Value;
         begin
            Made := (others => <>);
            --  The head: the counter and its bound loaded, compared, and
            --  the body entered while the counter is below the bound.
            if Ends.Op /= Branch or else Block_Of (Head).Values > 4
              or else Block_Of (Head).Values < 3
              or else Ends.Target = No_Block or else Ends.Target = Head
              or else Ends.Alternative = Head
            then
               return False;
            end if;
            Made.Compare := Operand (Last, 1);
            if Made.Compare = Last - 1
              and then Code_At (Made.Compare).Op = Less_Than
            then
               Made.Counter_Load := Operand (Made.Compare, 1);
               Made.Bound := Operand (Made.Compare, 2);
            else
               return False;
            end if;
            for V in First_Of (Head) .. Last - 2 loop
               if Code_At (V).Op not in Load | Number then
                  return False;
               end if;
            end loop;
            if Code_At (Made.Counter_Load).Op /= Load
              or else Code_At (Made.Counter_Load).In_Block /= Head
              or else Code_At (Made.Counter_Load).Result
                /= Landin.Types.Usize
              or else Code_At (Made.Bound).In_Block /= Head
            then
               return False;
            end if;
            Counter := Code_At (Made.Counter_Load).Slot;
            if not Plain_Slot (Counter) then
               return False;
            end if;
            if Code_At (Made.Bound).Op = Load then
               Bound_Slot := Code_At (Made.Bound).Slot;
               if Bound_Slot = Counter then
                  return False;
               end if;
            end if;

            --  The body: a chain of blocks, each the one way into the
            --  next, back to the head.
            declare
               B : Block_Id := Ends.Target;
            begin
               loop
                  if B = Head or else Order.Contains (B)
                    or else Natural (Order.Length) >= Total
                    or else Predecessor_Count (B) /= 1
                    or else Code_At (Last_Of (B)).Op /= Jump
                  then
                     return False;
                  end if;
                  Order.Append (B);
                  B := Code_At (Last_Of (B)).Target;
                  exit when B = Head;
               end loop;
            end;
            --  The head's one other predecessor jumps to it.
            if Predecessor_Count (Head) /= 2 then
               return False;
            end if;
            declare
               Edge : Natural := Control_Flow.First_Predecessor (Graph, Head);
            begin
               while Edge /= 0 loop
                  declare
                     From : constant Block_Id :=
                       Control_Flow.Predecessor (Graph, Edge);
                  begin
                     if From /= Order.Last_Element then
                        if Code_At (Last_Of (From)).Op /= Jump
                          or else Order.Contains (From)
                        then
                           return False;
                        end if;
                        Made.Preheader := From;
                     end if;
                  end;
                  Edge := Control_Flow.Next_Predecessor (Graph, Edge);
               end loop;
            end;
            if Made.Preheader = No_Block then
               return False;
            end if;
            Made.Head := Head;
            Made.Body_First := Ends.Target;

            --  What the body does.  The counter is stored once, as its
            --  value plus one; the bound is not stored.
            declare
               Counter_Stores : Natural := 0;
            begin
               for B of Order loop
                  for V in First_Of (B) .. Last_Of (B) - 1 loop
                     declare
                        Code : constant Code_Ref := Code_At (V);
                     begin
                        if Code.Lanes /= 0
                          or else Code.Result = Landin.Types.Fixed_Array
                        then
                           return False;
                        end if;
                        case Code.Op is
                           when Load =>
                              if not Plain_Slot (Code.Slot) then
                                 return False;
                              end if;
                           when Store =>
                              if not Plain_Slot (Code.Slot)
                                or else Code.Slot = Bound_Slot
                              then
                                 return False;
                              end if;
                              if Code.Slot = Counter then
                                 Counter_Stores := Counter_Stores + 1;
                                 declare
                                    Step : constant Value_Id :=
                                      Operand (V, 1);
                                    Step_Code : constant Code_Ref :=
                                      Code_At (Step);
                                 begin
                                    if Step_Code.Op not in Add | Wrapping_Add
                                      or else Code_At (Operand (Step, 1)).Op
                                        /= Load
                                      or else Code_At (Operand (Step, 1)).Slot
                                        /= Counter
                                      or else Code_At (Operand (Step, 2)).Op
                                        /= Number
                                      or else Code_At (Operand (Step, 2))
                                        .Number /= 1
                                      or else Code_At (Operand (Step, 2))
                                        .Negated
                                    then
                                       return False;
                                    end if;
                                 end;
                              end if;
                           when Load_Indirect =>
                              --  Through a load of its address slot.
                              if Code.Args /= 1
                                or else Code_At (Operand (V, 1)).Op /= Load
                                or else Code_At (Operand (V, 1)).Slot
                                  /= Code.Slot
                              then
                                 return False;
                              end if;
                           when others =>
                              if not Cannot_Trap (V)
                                and then Code.Op not in Add | Subtract
                                  | Multiply | Negation | Divide | Remainder
                                  | Conversion | Shift_Left | Shift_Right
                                  | Slice_Address | Range_Check
                              then
                                 return False;
                              end if;
                              if Code.Op = Divide
                                and then Divider = No_Value
                                and then Code.Result
                                  in Landin.Types.F32 | Landin.Types.F64
                              then
                                 Divider := V;
                              end if;
                        end case;
                        Body_Values.Append (Natural (V));
                        Position_Of.Include (V, Natural (Body_Values.Length));
                     end;
                  end loop;
               end loop;
               if Counter_Stores /= 1 or else Divider = No_Value then
                  return False;
               end if;
            end;
            Made.Lane_Type :=
              Landin.Types.Scalar_Name (Code_At (Divider).Result);
            if Width / Lane_Bytes (Made.Lane_Type) < 2 then
               return False;
            end if;
            Made.Lanes := Width / Lane_Bytes (Made.Lane_Type);
            Made.Length := Natural (Body_Values.Length);
            if Made.Length * Made.Lanes > Most_Copied then
               return False;
            end if;

            --  The W steps one after another, each read of a slot taken
            --  from the write before it.
            declare
               Last_Store : Slot_Node_Maps.Map;
               First_Read : Slot_Node_Maps.Map;
               --  The first node of each constant, by its bits.
               Constants : Natural_Vectors.Vector;
            begin
               for K in 0 .. Made.Lanes - 1 loop
                  for P in 1 .. Made.Length loop
                     declare
                        V : constant Value_Id :=
                          Value_Id (Body_Values.Element (P));
                        Code : constant Code_Ref := Code_At (V);
                        Each : Node :=
                          (Original => V, Step => K, others => <>);
                        N : constant Positive := Node_At (Made, K, P);
                     begin
                        Each.First_Arg := Natural (Made.Args.Length);
                        if Code.Op in Load | Store | Load_Indirect then
                           Each.Slot := Code.Slot;
                        end if;
                        Each.Args := Code.Args;
                        for A in 1 .. Code.Args loop
                           Made.Args.Append
                             (Resolved
                                (Made,
                                 Node_At (Made, K,
                                          Position_Of.Element
                                            (Operand (V, A)))));
                        end loop;
                        case Code.Op is
                           when Number =>
                              Each.Kind := Pure;
                              for C of Constants loop
                                 declare
                                    Other : constant Code_Ref :=
                                      Code_At
                                        (Made.Nodes.Element (C).Original);
                                 begin
                                    if Other.Result = Code.Result
                                      and then Other.Number = Code.Number
                                      and then Other.Negated = Code.Negated
                                    then
                                       Each.Kind := Dropped;
                                       Each.Alias := C;
                                       exit;
                                    end if;
                                 end;
                              end loop;
                              if Each.Kind = Pure then
                                 Constants.Append (N);
                              end if;
                           when Load =>
                              if Last_Store.Contains (Code.Slot) then
                                 Each.Kind := Dropped;
                                 Each.Alias := Arg
                                   (Made, Last_Store.Element (Code.Slot), 1);
                              elsif First_Read.Contains (Code.Slot) then
                                 Each.Kind := Dropped;
                                 Each.Alias := First_Read.Element (Code.Slot);
                              else
                                 Each.Kind := Slot_Read;
                                 First_Read.Include (Code.Slot, N);
                                 if Code.Slot = Counter then
                                    Each.Base := N;
                                 end if;
                              end if;
                           when Store =>
                              Each.Kind := Dropped;
                           when Load_Indirect =>
                              Each.Kind := Read;
                              Each.Address_Load := Operand (V, 1);
                           when others =>
                              Each.Kind :=
                                (if Cannot_Trap (V) then Pure else Trap);
                        end case;
                        Made.Nodes.Append (Each);
                        Made.Group_Of.Append (0);
                        if Code.Op = Store then
                           Last_Store.Include (Code.Slot, N);
                        end if;
                        --  The counter stepped: its first read plus a
                        --  constant.
                        if Each.Alias = 0
                          and then Code.Op in Add | Wrapping_Add | Subtract
                            | Wrapping_Subtract
                          and then Code.Result = Landin.Types.Usize
                        then
                           declare
                              Left : constant Node :=
                                Made.Nodes.Element (Arg (Made, N, 1));
                              Right : constant Code_Ref := Code_At
                                (Made.Nodes.Element (Arg (Made, N, 2))
                                   .Original);
                           begin
                              if Left.Base /= 0 and then Right.Op = Number
                                and then not Right.Negated
                                and then Right.Number < 2 ** 16
                              then
                                 Each.Base := Left.Base;
                                 Each.Offset := Left.Offset
                                   + (if Code.Op in Add | Wrapping_Add
                                      then Integer (Right.Number)
                                      else -Integer (Right.Number));
                                 Made.Nodes.Replace_Element (N, Each);
                              end if;
                           end;
                        end if;
                     end;
                  end loop;
               end loop;
               --  An address slot is written before each read in a step,
               --  and only the last write is kept, where code after the
               --  loop may read the slot.
               for N in 1 .. Natural (Made.Nodes.Length) loop
                  declare
                     Each : constant Node := Made.Nodes.Element (N);
                  begin
                     if Each.Kind = Read
                       and then First_Read.Contains (Each.Slot)
                     then
                        return False;
                     end if;
                  end;
               end loop;
               for Cursor in Last_Store.Iterate loop
                  if Named_Outside (Slot_Node_Maps.Key (Cursor), Order) then
                     declare
                        N : constant Positive :=
                          Slot_Node_Maps.Element (Cursor);
                        Each : Node := Made.Nodes.Element (N);
                     begin
                        Each.Kind := Slot_Write;
                        Made.Nodes.Replace_Element (N, Each);
                     end;
                  end if;
               end loop;
            end;
            if not Schedule (Made) then
               return False;
            end if;

            --  The operations packed, each tried in its step's order and
            --  kept where the steps can still be ordered.
            declare
               Divides : Natural := 0;

               --  Whether the instructions at P are W adjacent elements of
               --  one slice, read in their steps' order.
               function Adjacent (P : Positive) return Boolean;
               function Adjacent (P : Positive) return Boolean is
                  Code : constant Code_Ref :=
                    Code_At (Made.Nodes.Element (P).Original);
                  First_Address : constant Natural := Arg (Made, P, 1);
               begin
                  if Code.Op /= Load_Indirect
                    or else Code.Result /= Made.Lane_Type
                    or else Code.Signature /= No_Signature
                    or else Code.Atom_Set /= No_Atom_Set
                    or else Code.Pointee /= No_Pointee
                  then
                     return False;
                  end if;
                  for K in 0 .. Made.Lanes - 1 loop
                     declare
                        Address : constant Natural :=
                          Arg (Made, Node_At (Made, K, P), 1);
                        Forms : constant Code_Ref :=
                          Code_At (Made.Nodes.Element (Address).Original);
                     begin
                        if Forms.Op /= Slice_Address
                          or else Code_At (Made.Nodes.Element
                            (First_Address).Original).Op /= Slice_Address
                        then
                           return False;
                        end if;
                     end;
                     declare
                        Address : constant Natural :=
                          Arg (Made, Node_At (Made, K, P), 1);
                        Forms : constant Code_Ref :=
                          Code_At (Made.Nodes.Element (Address).Original);
                        Index : constant Node :=
                          Made.Nodes.Element (Arg (Made, Address, 3));
                        First_Index : constant Node :=
                          Made.Nodes.Element (Arg (Made, First_Address, 3));
                     begin
                        if Forms.Element_Shape.Kind
                            /= Scalar_Field_Shape
                          or else Forms.Element_Shape.Element
                            /= Made.Lane_Type
                          or else Forms.Element_Shape.Packing.Bits /= 0
                          or else Arg (Made, Address, 3)
                            /= Arg (Made, Address, 4)
                          or else Arg (Made, Address, 1)
                            /= Arg (Made, First_Address, 1)
                          or else Arg (Made, Address, 2)
                            /= Arg (Made, First_Address, 2)
                          or else Index.Base = 0
                          or else Index.Base /= First_Index.Base
                          or else Index.Offset /= First_Index.Offset + K
                        then
                           return False;
                        end if;
                     end;
                  end loop;
                  return True;
               end Adjacent;

               --  The group of the instructions at P, made for Adjacent
               --  ones when none is yet.
               function Group_At (P : Positive) return Natural;
               function Group_At (P : Positive) return Natural is
               begin
                  if Made.Group_Of.Element (P) /= 0 then
                     return Made.Group_Of.Element (P);
                  elsif Adjacent (P) then
                     Made.Groups.Append (Group'(Position => P, Loads => True,
                                                 Operands => <>));
                     for K in 0 .. Made.Lanes - 1 loop
                        Made.Group_Of.Replace_Element
                          (Node_At (Made, K, P),
                           Natural (Made.Groups.Length));
                     end loop;
                     return Natural (Made.Groups.Length);
                  end if;
                  return 0;
               end Group_At;

               procedure Undo (Groups_Before : Natural);
               procedure Undo (Groups_Before : Natural) is
               begin
                  while Natural (Made.Groups.Length) > Groups_Before loop
                     declare
                        P : constant Positive :=
                          Made.Groups.Last_Element.Position;
                     begin
                        for K in 0 .. Made.Lanes - 1 loop
                           Made.Group_Of.Replace_Element
                             (Node_At (Made, K, P), 0);
                        end loop;
                        Made.Groups.Delete_Last;
                     end;
                  end loop;
               end Undo;
            begin
               for P in 1 .. Made.Length loop
                  declare
                     Code : constant Code_Ref :=
                       Code_At (Made.Nodes.Element (P).Original);
                     Before : constant Natural := Natural (Made.Groups.Length);
                     Made_Group : Group := (Position => P, others => <>);
                     Fed, Mixed : Boolean := False;
                  begin
                     if Code.Op in Add | Subtract | Multiply | Divide
                       and then Code.Result = Made.Lane_Type
                       and then Made.Nodes.Element (P).Alias = 0
                     then
                        for A in 1 .. 2 loop
                           declare
                              First : constant Natural := Arg (Made, P, A);
                              --  The operand's place in the first step.
                              Q : constant Integer :=
                                (if First <= Made.Length
                                 then Integer (First) else 0);
                              Each_Same, Each_Along : Boolean := True;
                           begin
                              for K in 1 .. Made.Lanes - 1 loop
                                 declare
                                    Other : constant Natural :=
                                      Arg (Made, Node_At (Made, K, P), A);
                                 begin
                                    Each_Same := Each_Same
                                      and then Other = First;
                                    Each_Along := Each_Along
                                      and then Q >= 1
                                      and then Other
                                        = Natural (Q) + K * Made.Length;
                                 end;
                              end loop;
                              if Each_Same then
                                 Made_Group.Operands (A) :=
                                   (Kind => Same, Node => First, Group => 0);
                              elsif Each_Along
                                and then Group_At (Positive (Q)) /= 0
                              then
                                 Made_Group.Operands (A) :=
                                   (Kind => Grouped, Node => 0,
                                    Group => Group_At (Positive (Q)));
                                 Fed := Fed or else not Made.Groups.Element
                                   (Group_At (Positive (Q))).Loads;
                              else
                                 Made_Group.Operands (A) :=
                                   (Kind => Varying, Node => 0, Group => 0);
                                 Mixed := True;
                              end if;
                           end;
                        end loop;
                        if (Code.Op = Divide
                            and then (Made_Group.Operands (1).Kind /= Same
                                      or else Made_Group.Operands (2).Kind
                                        /= Same))
                          or else (Fed and then not Mixed)
                        then
                           Made.Groups.Append (Made_Group);
                           for K in 0 .. Made.Lanes - 1 loop
                              Made.Group_Of.Replace_Element
                                (Node_At (Made, K, P),
                                 Natural (Made.Groups.Length));
                           end loop;
                           if Schedule (Made) then
                              if Code.Op = Divide then
                                 Divides := Divides + 1;
                              end if;
                           else
                              Undo (Before);
                           end if;
                        else
                           Undo (Before);
                        end if;
                     end if;
                  end;
               end loop;
               if Divides = 0 or else not Schedule (Made) then
                  return False;
               end if;
            end;
            return True;
         end Analyse;
      begin
         for V in 1 .. Own.Values.Count loop
            declare
               Code : constant Code_Ref := Code_At (Value_Id (V));
            begin
               if Code.Op in Storage_Address | Place_Address
                 and then Code.Destination.Kind = Frame_Slot
                 and then Code.Destination.Slot /= No_Slot
               then
                  Taken.Replace_Element
                    (Positive (Code.Destination.Slot), True);
               end if;
               if Code.Op = Assembly then
                  return;
               end if;
            end;
         end loop;
         for B in 1 .. Total loop
            if Control_Flow.Is_Reachable (Graph, Block_Id (B)) then
               declare
                  Made : Plan;
               begin
                  if Analyse (Block_Id (B), Made) then
                     Plans_Of (Positive (Item)).Append (Made);
                     Any := True;
                  end if;
               end;
            end if;
         end loop;
      end Plan_Item;

      New_Items : Item_Vectors.Vector;
      New_Slots : Slot_Vectors.Vector;
      New_Blocks : Block_Vectors.Vector;
      New_Code : Code_Vectors.Vector;
      New_Args : Value_Ref_Vectors.Vector;

      --  The item's own slots, blocks and instructions, each at the
      --  identity it had.
      procedure Copy_Item (Old : Item_Record; Now : in out Item_Record);
      procedure Copy_Item (Old : Item_Record; Now : in out Item_Record) is
      begin
         Now.Slots.First := Natural (New_Slots.Length);
         for S in 1 .. Old.Slots.Count loop
            New_Slots.Append (Into.Slots.Element (Old.Slots.First + S));
         end loop;
         Now.Values.First := Natural (New_Code.Length);
         Now.Blocks.First := Natural (New_Blocks.Length);
         for B in 1 .. Old.Blocks.Count loop
            declare
               Block : Block_Record :=
                 Into.Blocks.Element (Old.Blocks.First + B);
            begin
               Block.First_Value :=
                 Block.First_Value - Old.Values.First + Now.Values.First;
               New_Blocks.Append (Block);
            end;
         end loop;
         for V in 1 .. Old.Values.Count loop
            declare
               Was : constant Code_Ref :=
                 Into.Code.Constant_Reference (Old.Values.First + V);
               First_Arg : constant Natural := Natural (New_Args.Length);
            begin
               for A in 1 .. Was.Args loop
                  New_Args.Append (Into.Operands.Element (Was.First_Arg + A));
               end loop;
               New_Code.Append (Was.Element.all);
               New_Code.Reference (Positive (New_Code.Length)).First_Arg :=
                 First_Arg;
            end;
         end loop;
      end Copy_Item;

      --  The item with the W steps' block and its two guards before each
      --  planned loop, after the item's own blocks, so no identity the
      --  item had changes: only each preheader's jump now enters them.
      procedure Expand_Item (Item : Item_Id);
      procedure Expand_Item (Item : Item_Id) is
         Old : constant Item_Record := Held (Item);
         Now : Item_Record := Old;
         Block_Total : Natural := Old.Blocks.Count;
         Value_Total : Natural := Old.Values.Count;
         Slot_Total : Natural := Old.Slots.Count;
         Current : Block_Id := No_Block;
         Current_At : Positive := 1;

         function Old_Code (V : Value_Id) return Code_Ref
           is (Into.Code.Constant_Reference (Old.Values.First + Positive (V)));

         function Old_Block (B : Block_Id) return Block_Record
           is (Into.Blocks.Element (Old.Blocks.First + Positive (B)));

         procedure Open (Like : Block_Record);
         procedure Open (Like : Block_Record) is
         begin
            Block_Total := Block_Total + 1;
            Current := Block_Id (Block_Total);
            New_Blocks.Append
              (Block_Record'(Scope => Like.Scope, Site => Like.Site,
                First_Value => Natural (New_Code.Length), Values => 0,
                Inlined => Like.Inlined));
            Current_At := Positive (New_Blocks.Length);
         end Open;

         function Put
           (Code : Instruction; Operands : Value_Id_Array) return Value_Id;
         function Put
           (Code : Instruction; Operands : Value_Id_Array) return Value_Id
         is
            Made : Instruction := Code;
            Block : Block_Record := New_Blocks.Element (Current_At);
         begin
            Made.In_Block := Current;
            Made.First_Arg := Natural (New_Args.Length);
            Made.Args := Operands'Length;
            for Each of Operands loop
               New_Args.Append (Each);
            end loop;
            New_Code.Append (Made);
            Block.Values := Block.Values + 1;
            New_Blocks.Replace_Element (Current_At, Block);
            Value_Total := Value_Total + 1;
            return Value_Id (Value_Total);
         end Put;

         procedure Put (Code : Instruction; Operands : Value_Id_Array);
         procedure Put (Code : Instruction; Operands : Value_Id_Array) is
            Ignored : constant Value_Id := Put (Code, Operands);
         begin
            pragma Unreferenced (Ignored);
         end Put;

         function New_Slot (Made : Slot_Record) return Slot_Id;
         function New_Slot (Made : Slot_Record) return Slot_Id is
         begin
            New_Slots.Append (Made);
            Slot_Total := Slot_Total + 1;
            return Slot_Id (Slot_Total);
         end New_Slot;

         Preheader_Jumps : Natural_Vectors.Vector;
         First_Blocks : Natural_Vectors.Vector;

         procedure Unroll (Made : Plan);
         procedure Unroll (Made : Plan) is
            Head : constant Block_Record := Old_Block (Made.Head);
            Site : constant Landin.Provenance.Origin :=
              Old_Code (Made.Compare).Site;
            Total : constant Natural := Natural (Made.Nodes.Length);
            Of_Lane : constant Landin.Types.Scalar_Name := Made.Lane_Type;
            Made_Value : Natural_Vectors.Vector :=
              Natural_Vectors.To_Vector
                (0, Ada.Containers.Count_Type (Total));
            Extracted : Natural_Vectors.Vector :=
              Natural_Vectors.To_Vector
                (0, Ada.Containers.Count_Type (Total));
            Spread : Natural_Vectors.Vector :=
              Natural_Vectors.To_Vector
                (0, Ada.Containers.Count_Type (Total));
            Vector_Of : Natural_Vectors.Vector :=
              Natural_Vectors.To_Vector
                (0, Made.Groups.Length);
            --  The vector slot each invariant operand is broadcast to.
            Spread_Slot : Natural_Vectors.Vector :=
              Natural_Vectors.To_Vector
                (0, Ada.Containers.Count_Type (Total));

            function Plain (Op : Opcode; Result : Landin.Types.Type_Kind)
              return Instruction
              is (Instruction'(Op => Op, Result => Result, Site => Site,
                               others => <>));

            function Vector_Code (Op : Opcode; Result : Landin.Types.Type_Kind)
              return Instruction;
            function Vector_Code (Op : Opcode; Result : Landin.Types.Type_Kind)
              return Instruction
            is
               Made_Code : Instruction := Plain (Op, Result);
            begin
               Made_Code.Lanes := Made.Lanes;
               Made_Code.Lane_Type := Of_Lane;
               return Made_Code;
            end Vector_Code;

            function Number_Of (Value : Natural) return Value_Id;
            function Number_Of (Value : Natural) return Value_Id is
               Made_Number : Instruction := Plain (Number, Landin.Types.Usize);
            begin
               Made_Number.Number := Landin.Types.Magnitude (Value);
               return Put (Made_Number, []);
            end Number_Of;

            --  Whether node N is the same in every iteration of the W
            --  steps' block: a constant, or a read of a slot it does not
            --  write.
            function Invariant (N : Positive) return Boolean;
            function Invariant (N : Positive) return Boolean is
               Each : constant Node := Made.Nodes.Element (N);
            begin
               if Old_Code (Each.Original).Op = Number then
                  return True;
               elsif Each.Kind /= Slot_Read then
                  return False;
               end if;
               for Other of Made.Nodes loop
                  if Other.Slot = Each.Slot
                    and then Old_Code (Other.Original).Op = IR.Store
                  then
                     return False;
                  end if;
               end loop;
               return True;
            end Invariant;

            procedure Jump (To : Block_Id);
            procedure Jump (To : Block_Id) is
               Made_Jump : Instruction :=
                 Plain (IR.Jump, Landin.Types.Not_Typed);
            begin
               Made_Jump.Target := To;
               Put (Made_Jump, []);
            end Jump;

            procedure Branch (Condition : Value_Id; To, Otherwise : Block_Id);
            procedure Branch (Condition : Value_Id; To, Otherwise : Block_Id)
            is
               Made_Branch : Instruction :=
                 Plain (IR.Branch, Landin.Types.Not_Typed);
            begin
               Made_Branch.Target := To;
               Made_Branch.Alternative := Otherwise;
               Put (Made_Branch, [Condition]);
            end Branch;

            --  A Read's address put in the slot it reads through, and
            --  loaded from there, as the original reads it.
            function Through (Address : Value_Id; Load_Code : Instruction)
              return Value_Id;
            function Through (Address : Value_Id; Load_Code : Instruction)
              return Value_Id
            is
               Made_Store : Instruction :=
                 Plain (IR.Store, Landin.Types.Not_Typed);
            begin
               Made_Store.Slot := Load_Code.Slot;
               Made_Store.Site := Load_Code.Site;
               Put (Made_Store, [Address]);
               return Put (Load_Code, []);
            end Through;

            --  Node N's value as a scalar: its own, or its lane of the
            --  vector its group made.
            function Scalar (N : Positive) return Value_Id;
            function Scalar (N : Positive) return Value_Id is
               G : constant Natural := Made.Group_Of.Element (N);
            begin
               if G = 0 then
                  return Value_Id (Made_Value.Element (N));
               elsif Extracted.Element (N) = 0 then
                  declare
                     Made_Extract : Instruction :=
                       Vector_Code (Extract_Lane, Of_Lane);
                  begin
                     Made_Extract.Number := Landin.Types.Magnitude
                       (Made.Nodes.Element (N).Step);
                     Made_Extract.Site :=
                       Old_Code (Made.Nodes.Element (N).Original).Site;
                     Extracted.Replace_Element
                       (N, Natural (Put
                          (Made_Extract,
                           [Value_Id (Vector_Of.Element (G))])));
                  end;
               end if;
               return Value_Id (Extracted.Element (N));
            end Scalar;

            --  The vector of one operand of group G.
            function Lanes_Of (G : Positive; A : Positive) return Value_Id;
            function Lanes_Of (G : Positive; A : Positive) return Value_Id is
               Each : constant Group := Made.Groups.Element (G);
               Operand : constant Group_Operand := Each.Operands (A);
            begin
               case Operand.Kind is
                  when Grouped =>
                     return Value_Id (Vector_Of.Element (Operand.Group));
                  when Same =>
                     if Spread.Element (Operand.Node) = 0
                       and then Spread_Slot.Element (Operand.Node) /= 0
                     then
                        declare
                           Made_Load : Instruction :=
                             Vector_Code (IR.Load, Landin.Types.Fixed_Array);
                        begin
                           Made_Load.Slot :=
                             Slot_Id (Spread_Slot.Element (Operand.Node));
                           Spread.Replace_Element
                             (Operand.Node, Natural (Put (Made_Load, [])));
                        end;
                     elsif Spread.Element (Operand.Node) = 0 then
                        declare
                           One : constant Value_Id := Scalar (Operand.Node);
                        begin
                           Spread.Replace_Element
                             (Operand.Node, Natural (Put
                                (Vector_Code
                                   (Broadcast, Landin.Types.Fixed_Array),
                                 [One])));
                        end;
                     end if;
                     return Value_Id (Spread.Element (Operand.Node));
                  when Varying =>
                     declare
                        First : constant Value_Id :=
                          Scalar (Arg (Made, Node_At (Made, 0, Each.Position),
                                       A));
                        Result : Value_Id := Put
                          (Vector_Code (Broadcast, Landin.Types.Fixed_Array),
                           [First]);
                     begin
                        for K in 1 .. Made.Lanes - 1 loop
                           declare
                              Lane : constant Value_Id := Scalar
                                (Arg (Made, Node_At (Made, K, Each.Position),
                                      A));
                              Made_Insert : Instruction := Vector_Code
                                (Insert_Lane, Landin.Types.Fixed_Array);
                           begin
                              Made_Insert.Number :=
                                Landin.Types.Magnitude (K);
                              Result := Put (Made_Insert, [Result, Lane]);
                           end;
                        end loop;
                        return Result;
                     end;
               end case;
            end Lanes_Of;

            Steps_Block, Again : Block_Id;
         begin
            --  Once: W iterations can remain at all, the last counter that
            --  leaves them, and each value the same in every iteration a
            --  vector's lanes all hold.  Then, before each W steps, that
            --  the counter is below that limit.
            Open (Head);
            First_Blocks.Append (Natural (Current));
            Branch (Put (Plain (Less_Or_Equal, Landin.Types.Bool),
                         [Number_Of (Made.Lanes - 1),
                          Put (Old_Code (Made.Bound), [])]),
                    Current + 1, Made.Head);
            Open (Head);
            for G of Made.Groups loop
               if not G.Loads then
                  for Operand of G.Operands loop
                     if Operand.Kind = Same
                       and then Invariant (Operand.Node)
                       and then Spread_Slot.Element (Operand.Node) = 0
                     then
                        declare
                           Slot : constant Slot_Id := New_Slot
                             ((Array_Shape => True,
                               Element => (Kind => Scalar_Field_Shape,
                                           Element => Of_Lane, Length => 1,
                                           others => <>),
                               Element_Run => 0,
                               Length => Element_Total (Made.Lanes),
                               Site => Head.Site,
                               Vector => True,
                               others => <>));
                           One : constant Value_Id := Put
                             (Old_Code
                                (Made.Nodes.Element (Operand.Node).Original),
                              []);
                           Made_Store : Instruction :=
                             Vector_Code (IR.Store, Landin.Types.Not_Typed);
                        begin
                           Spread_Slot.Replace_Element
                             (Operand.Node, Natural (Slot));
                           Made_Store.Slot := Slot;
                           Put (Made_Store,
                                [Put (Vector_Code
                                        (Broadcast, Landin.Types.Fixed_Array),
                                      [One])]);
                        end;
                     end if;
                  end loop;
               end if;
            end loop;
            Jump (Current + 1);
            Open (Head);
            Again := Current;
            --  The bound less W - 1, which the first guard showed cannot
            --  wrap, made again here rather than kept in a slot of its own
            --  that would hold a register across the steps.
            declare
               Counter : constant Value_Id :=
                 Put (Old_Code (Made.Counter_Load), []);
               Bound : constant Value_Id := Put (Old_Code (Made.Bound), []);
               Less : constant Value_Id := Number_Of (Made.Lanes - 1);
               Limit : constant Value_Id :=
                 Put (Plain (Wrapping_Subtract, Landin.Types.Usize),
                      [Bound, Less]);
            begin
               Branch (Put (Plain (Less_Than, Landin.Types.Bool),
                            [Counter, Limit]),
                       Current + 1, Made.Head);
            end;
            Open (Head);
            Steps_Block := Current;
            for U of Made.Order loop
               if U <= Total then
                  declare
                     Each : constant Node := Made.Nodes.Element (U);
                     Code : constant Code_Ref := Old_Code (Each.Original);
                     Operands : Value_Id_Array (1 .. Each.Args);
                  begin
                     if Restepped (Made, U) then
                        declare
                           Base : constant Value_Id := Scalar (Each.Base);
                           Step : constant Value_Id := Number_Of
                             (Each.Offset);
                           Made_Sum : Instruction := Code;
                        begin
                           Made_Sum.Op := Wrapping_Add;
                           Made_Sum.Unchecked := False;
                           Made_Value.Replace_Element
                             (U, Natural (Put (Made_Sum, [Base, Step])));
                        end;
                     else
                        --  One at a time: each may append an extraction.
                        for A in 1 .. Each.Args loop
                           Operands (A) := Scalar (Arg (Made, U, A));
                        end loop;
                        if Each.Kind = Read then
                           Operands (1) := Through
                             (Operands (1), Old_Code (Each.Address_Load));
                        end if;
                        Made_Value.Replace_Element
                          (U, Natural (Put (Code, Operands)));
                     end if;
                  end;
               else
                  declare
                     G : constant Positive := U - Total;
                     Each : constant Group := Made.Groups.Element (G);
                     First : constant Node := Made.Nodes.Element
                       (Node_At (Made, 0, Each.Position));
                     Code : constant Code_Ref := Old_Code (First.Original);
                  begin
                     if Each.Loads then
                        declare
                           --  The tail reads through the original slot.
                           --  Give this whole load its own address witness
                           --  so the backend can fold the single use.
                           Carrier : Slot_Record := Into.Slots.Element
                             (Old.Slots.First + Positive (Code.Slot));
                           Read : Instruction := Old_Code (First.Address_Load);
                           Made_Load : Instruction := Code;
                           Address : Value_Id;
                        begin
                           Carrier.Declaration := No_Declaration;
                           Read.Slot := New_Slot (Carrier);
                           Made_Load.Slot := Read.Slot;
                           Address := Through
                             (Scalar (Arg (Made, Each.Position, 1)), Read);
                           Made_Load.Result := Landin.Types.Fixed_Array;
                           Made_Load.Lanes := Made.Lanes;
                           Made_Load.Lane_Type := Of_Lane;
                           Vector_Of.Replace_Element
                             (G, Natural (Put (Made_Load, [Address])));
                        end;
                     else
                        declare
                           Left : constant Value_Id := Lanes_Of (G, 1);
                           Right : constant Value_Id := Lanes_Of (G, 2);
                           Made_Lanes : Instruction := Vector_Code
                             (Lanewise, Landin.Types.Fixed_Array);
                        begin
                           Made_Lanes.Lane_Op := Code.Op;
                           Made_Lanes.Site := Code.Site;
                           Vector_Of.Replace_Element
                             (G, Natural (Put (Made_Lanes, [Left, Right])));
                        end;
                     end if;
                  end;
               end if;
            end loop;
            pragma Assert (Current = Steps_Block);
            Jump (Again);
         end Unroll;
      begin
         Copy_Item (Old, Now);
         for Made of Plans_Of (Positive (Item)) loop
            Preheader_Jumps.Append
              (Old_Block (Made.Preheader).First_Value
               + Old_Block (Made.Preheader).Values
               - Old.Values.First + Now.Values.First);
            Unroll (Made);
         end loop;
         for Index in 1 .. Natural (Preheader_Jumps.Length) loop
            New_Code.Reference (Preheader_Jumps.Element (Index)).Target :=
              Block_Id (First_Blocks.Element (Index));
         end loop;
         Now.Slots.Count := Slot_Total;
         Now.Blocks.Count := Block_Total;
         Now.Values.Count := Value_Total;
         New_Items.Append (Now);
      end Expand_Item;

      procedure Rebuild;
      procedure Rebuild is
      begin
         New_Slots.Reserve_Capacity (Into.Slots.Length);
         New_Blocks.Reserve_Capacity (Into.Blocks.Length);
         New_Code.Reserve_Capacity (Into.Code.Length);
         New_Args.Reserve_Capacity (Into.Operands.Length);
         for I in 1 .. Items loop
            if Plans_Of (I).Is_Empty then
               declare
                  Now : Item_Record := Held (Item_Id (I));
               begin
                  Copy_Item (Held (Item_Id (I)), Now);
                  New_Items.Append (Now);
               end;
            else
               Expand_Item (Item_Id (I));
            end if;
         end loop;
         Into.Items.Move (New_Items);
         Into.Slots.Move (New_Slots);
         Into.Blocks.Move (New_Blocks);
         Into.Code.Move (New_Code);
         Into.Operands.Move (New_Args);
      end Rebuild;
   begin
      if Objective /= Landin.Optimization.Speed or else Width = 0
        or else Landin.Targets.Is_Firmware (Facts)
        or else Landin.Targets.Architecture_Of (Facts)
          /= Landin.Targets.X86_64
      then
         return;
      end if;
      for I in 1 .. Items loop
         if Held (Item_Id (I)).Kind = Routine
           and then not Held (Item_Id (I)).External
           and then Held (Item_Id (I)).Blocks.Count > 0
         then
            Plan_Item (Item_Id (I));
         end if;
      end loop;
      if not Any then
         return;
      end if;
      Rebuild;
      Verifier.Verify_Pass (Into, Facts);
   end Run_On_Verified;
end Landin.IR.Step_Vectors;
