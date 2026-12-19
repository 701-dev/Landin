with Ada.Containers.Ordered_Maps;
with Ada.Containers.Ordered_Sets;
with Ada.Containers.Vectors;
with Landin.IR.Control_Flow;
with Landin.IR.Dominance;
with Landin.IR.Verifier;

package body Landin.IR.Loop_Vectors is
   use type Landin.Optimization.Objective;
   use type Landin.Targets.Architecture;
   use type Landin.Types.Magnitude;

   subtype Code_Ref is Code_Vectors.Constant_Reference_Type;

   type Direction is (Up, Down);

   --  What a value of a qualifying loop's body is: the same in every
   --  iteration (Invariant), the same in every iteration of a vector or
   --  differing only by an element's position (Uniform), one per lane
   --  (Lane), a lane mask (Mask), or one of the counter's and stepped
   --  slots' own updates, which the copy makes itself (Step).
   type Class is (Unknown, Invariant, Uniform, Lane, Mask, Step);

   --  An element access of the body: the Slice_Address that forms it,
   --  the stepped slot its index reads and the constant added to it, and
   --  whether its bounds are checked.
   type Stream is record
      Address : Value_Id := No_Value;
      Slot : Slot_Id := No_Slot;
      Offset : Integer := 0;
      Checked : Boolean := False;
      Base, Length : Value_Id := No_Value;
      Loads, Stores : Boolean := False;
   end record;
   package Stream_Vectors is new Ada.Containers.Vectors (Positive, Stream);

   --  A slot stepped with the counter, the invariant value it steps by,
   --  No_Value when that is the constant one, and whether its step is a
   --  checked sum, which a guard shows cannot overflow in the copy.
   type Stepped is record
      Slot : Slot_Id := No_Slot;
      Step : Value_Id := No_Value;
      Checked : Boolean := False;
   end record;
   package Stepped_Vectors is new Ada.Containers.Vectors (Positive, Stepped);

   package Block_Lists is new Ada.Containers.Vectors (Positive, Block_Id);
   package Value_Lists is new Ada.Containers.Vectors (Positive, Value_Id);
   package Class_Vectors is new Ada.Containers.Vectors (Positive, Class);
   package Natural_Vectors is new Ada.Containers.Vectors (Positive, Natural);
   package Integer_Vectors is new Ada.Containers.Vectors (Positive, Integer);
   package Flag_Vectors is new Ada.Containers.Vectors (Positive, Boolean);
   package Slot_Sets is new Ada.Containers.Ordered_Sets (Slot_Id);
   package Value_Maps is new Ada.Containers.Ordered_Maps (Value_Id, Value_Id);
   package Slot_Maps is new Ada.Containers.Ordered_Maps (Slot_Id, Slot_Id);
   package Class_Maps is new Ada.Containers.Ordered_Maps (Slot_Id, Class);

   --  One loop to vectorize.
   type Plan is record
      Head, Preheader, Latch : Block_Id := No_Block;
      Way : Direction := Up;
      Counter : Slot_Id := No_Slot;
      --  The head's comparison and whether the loop runs on while it is
      --  true; the bound it compares the counter with.
      Compare : Value_Id := No_Value;
      Continue_On : Boolean := True;
      Bound : Value_Id := No_Value;
      Lane_Type : Landin.Types.Scalar_Name := Landin.Types.Bool;
      Lanes : Positive := 1;
      Order : Block_Lists.Vector;
      Streams : Stream_Vectors.Vector;
      Steps : Stepped_Vectors.Vector;
      Classes : Class_Vectors.Vector;
      Stream_Of : Natural_Vectors.Vector;
      Index_Slot : Natural_Vectors.Vector;
      Offset_Of : Integer_Vectors.Vector;
      --  Invariant values some lanewise operation reads, each broadcast
      --  once before the copy into a vector slot of its own.
      Spread : Value_Lists.Vector;
      --  Slots the body writes lane values to.
      Lane_Slots : Slot_Sets.Set;
      Exits : Boolean := False;
      --  Invariant reads of slots whose address something takes, which
      --  the one store must be shown not to reach.
      Watched : Value_Lists.Vector;
   end record;
   package Plan_Vectors is new Ada.Containers.Vectors (Positive, Plan);

   function Lane_Bytes (Of_Type : Landin.Types.Scalar_Name) return Natural
     is (case Of_Type is
            when Landin.Types.U8 | Landin.Types.I8 => 1,
            when Landin.Types.U16 | Landin.Types.I16 => 2,
            when Landin.Types.U32 | Landin.Types.I32 | Landin.Types.F32 => 4,
            when Landin.Types.U64 | Landin.Types.I64 | Landin.Types.F64 => 8,
            when others => 0);

   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Level : Landin.Targets.Levels.Feature_Level;
      Objective : Landin.Optimization.Objective)
   is
      Width : constant Natural := Landin.Targets.Levels.Vector_Bytes (Level);
      X86 : constant Boolean :=
        Landin.Targets.Architecture_Of (Facts) = Landin.Targets.X86_64;
      Items : constant Natural := Item_Count (Into);
      Plans_Of : array (1 .. Items) of Plan_Vectors.Vector;
      Any : Boolean := False;

      function Held (Item : Item_Id) return Item_Record
        is (Into.Items.Element (Positive (Item)));

      procedure Plan_Item (Item : Item_Id);
      procedure Plan_Item (Item : Item_Id) is
         Own : constant Item_Record := Held (Item);
         Graph : constant Control_Flow.Graph := Control_Flow.Make (Into, Item);
         Dominators : Dominance.Tree;
         Total : constant Natural := Own.Blocks.Count;
         Addressed : Flag_Vectors.Vector :=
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

         function Scalar_Slot (S : Slot_Id) return Boolean
           is (not Slot_Of (S).Aggregate
               and then not Slot_Of (S).Array_Shape);

         function Successors (B : Block_Id) return Block_Lists.Vector;
         function Successors (B : Block_Id) return Block_Lists.Vector is
            Result : Block_Lists.Vector;
         begin
            for Index in 1 .. 2 loop
               declare
                  Next : constant Block_Id :=
                    Control_Flow.Successor (Graph, B, Index);
               begin
                  if Next /= No_Block then
                     Result.Append (Next);
                  end if;
               end;
            end loop;
            return Result;
         end Successors;

         function Predecessors (B : Block_Id) return Block_Lists.Vector;
         function Predecessors (B : Block_Id) return Block_Lists.Vector is
            Result : Block_Lists.Vector;
            Edge : Natural := Control_Flow.First_Predecessor (Graph, B);
         begin
            while Edge /= 0 loop
               Result.Append (Control_Flow.Predecessor (Graph, Edge));
               Edge := Control_Flow.Next_Predecessor (Graph, Edge);
            end loop;
            return Result;
         end Predecessors;

         --  Whether two invariant values are read from one place: one slot,
         --  or one field of one slot.
         function Same_Source (A, B : Value_Id) return Boolean is
           (Code_At (A).Op = Code_At (B).Op
            and then Code_At (A).Op in Load | Load_Field
            and then Code_At (A).Slot = Code_At (B).Slot
            and then Code_At (A).Part = Code_At (B).Part
            and then Code_At (A).Nested = Code_At (B).Nested);

         --  Whether two accesses index one slice by one stepped slot.
         function Same_Slice (A, B : Stream) return Boolean is
           (A.Slot = B.Slot and then Same_Source (A.Base, B.Base)
            and then Same_Source (A.Length, B.Length));

         --  Whether Head heads a loop this pass vectorizes; if so, Made is
         --  its plan.
         function Analyse (Head : Block_Id; Made : out Plan) return Boolean;
         function Analyse (Head : Block_Id; Made : out Plan) return Boolean
         is
            Terminator : constant Value_Id := Last_Of (Head);
            Term : constant Code_Ref := Code_At (Terminator);
            --  These three are made once a block has shown it heads a
            --  loop: every other block is refused before they are needed,
            --  and making them for each would cost a routine's blocks times
            --  its blocks and slots.
            In_Loop : Flag_Vectors.Vector;
            Values : constant Ada.Containers.Count_Type :=
              Ada.Containers.Count_Type (Own.Values.Count);
            Body_Entry : Block_Id := No_Block;
            Lane_Seen : Boolean := False;

            function Inside (B : Block_Id) return Boolean
              is (B /= No_Block and then In_Loop.Element (Positive (B)));

            function Class_Of (V : Value_Id) return Class
              is (Made.Classes.Element (Positive (V)));

            procedure Set (V : Value_Id; To : Class);
            procedure Set (V : Value_Id; To : Class) is
            begin
               Made.Classes.Replace_Element (Positive (V), To);
            end Set;

            --  Whether a lane's type is Of_Type, which the first lane
            --  value fixes.
            function Agrees (Of_Type : Landin.Types.Type_Kind)
              return Boolean;
            function Agrees (Of_Type : Landin.Types.Type_Kind)
              return Boolean is
            begin
               if Of_Type not in Landin.Types.Scalar_Name
                 or else Lane_Bytes (Of_Type) = 0
               then
                  return False;
               elsif not Lane_Seen then
                  Lane_Seen := True;
                  Made.Lane_Type := Of_Type;
                  return True;
               end if;
               return Made.Lane_Type = Of_Type;
            end Agrees;

            --  Slots the loop stores, and how often.
            Stores_Of : Natural_Vectors.Vector;
            Temporaries : Slot_Sets.Set;
            Temporary_Class : Class_Maps.Map;
            Step_Values : Value_Lists.Vector;
            --  The stream each address slot holds: every store to one in
            --  the body stores the same, and one comes before each read of
            --  it in an iteration.
            Holding_Stream : Natural_Vectors.Vector;
         begin
            Made := (others => <>);
            Made.Head := Head;
            if Term.Op /= Branch then
               return False;
            end if;
            --  A head holds loads, constants and the comparison it
            --  branches on: ask that before anything costs a walk.
            declare
               Compare : constant Value_Id := Operand (Terminator, 1);
            begin
               if Code_At (Compare).In_Block /= Head
                 or else Code_At (Compare).Op not in Less_Than
                   | Greater_Than | Less_Or_Equal | Greater_Or_Equal
                 or else (for some V in First_Of (Head) .. Terminator - 1 =>
                            Code_At (V).Op not in Load | Number
                            and then V /= Compare)
               then
                  return False;
               end if;
            end;
            --  The loop's blocks: the head's back edge's natural loop.  The
            --  head's one predecessor it dominates is the latch, and the
            --  blocks that reach the latch without passing the head are
            --  the body; its one other predecessor, which jumps to it, is
            --  the way in.
            for From of Predecessors (Head) loop
               if Dominance.Dominates (Dominators, Head, From) then
                  if Made.Latch /= No_Block or else From = Head then
                     return False;
                  end if;
                  Made.Latch := From;
               else
                  if Made.Preheader /= No_Block
                    or else Code_At (Last_Of (From)).Op /= Jump
                  then
                     return False;
                  end if;
                  Made.Preheader := From;
               end if;
            end loop;
            if Made.Latch = No_Block or else Made.Preheader = No_Block then
               return False;
            end if;
            In_Loop := Flag_Vectors.To_Vector
              (False, Ada.Containers.Count_Type (Total));
            Stores_Of := Natural_Vectors.To_Vector
              (0, Ada.Containers.Count_Type (Own.Slots.Count));
            Holding_Stream := Natural_Vectors.To_Vector
              (0, Ada.Containers.Count_Type (Own.Slots.Count));
            declare
               Found : Natural := 1;
               Work : Block_Lists.Vector;
            begin
               In_Loop.Replace_Element (Positive (Made.Latch), True);
               Work.Append (Made.Latch);
               while not Work.Is_Empty loop
                  declare
                     B : constant Block_Id := Work.Last_Element;
                  begin
                     Work.Delete_Last;
                     for Earlier of Predecessors (B) loop
                        if Earlier /= Head
                          and then not In_Loop.Element (Positive (Earlier))
                        then
                           Found := Found + 1;
                           if Found > 12 then
                              return False;
                           end if;
                           In_Loop.Replace_Element (Positive (Earlier), True);
                           Work.Append (Earlier);
                        end if;
                     end loop;
                  end;
               end loop;
            end;
            if Inside (Term.Target) = Inside (Term.Alternative) then
               return False;
            end if;
            Made.Continue_On := Inside (Term.Target);
            Body_Entry :=
              (if Made.Continue_On then Term.Target else Term.Alternative);
            if Code_At (Last_Of (Made.Latch)).Op /= Jump then
               return False;
            end if;
            --  Nothing enters the body but through the head, and the body
            --  holds no loop of its own: its blocks in an order where each
            --  follows every block of the body before it.
            declare
               Waiting : Natural_Vectors.Vector :=
                 Natural_Vectors.To_Vector
                   (0, Ada.Containers.Count_Type (Total));
               Ready : Block_Lists.Vector;
               Count : Natural := 0;
            begin
               for B in 1 .. Total loop
                  if In_Loop.Element (B) then
                     Count := Count + 1;
                     for From of Predecessors (Block_Id (B)) loop
                        if Inside (From) then
                           Waiting.Replace_Element
                             (B, Waiting.Element (B) + 1);
                        elsif From /= Head then
                           return False;
                        end if;
                     end loop;
                  end if;
               end loop;
               if Waiting.Element (Positive (Body_Entry)) /= 0 then
                  return False;
               end if;
               Ready.Append (Body_Entry);
               while not Ready.Is_Empty loop
                  declare
                     B : constant Block_Id := Ready.Last_Element;
                  begin
                     Ready.Delete_Last;
                     Made.Order.Append (B);
                     for Next of Successors (B) loop
                        if Inside (Next) then
                           Waiting.Replace_Element
                             (Positive (Next),
                              Waiting.Element (Positive (Next)) - 1);
                           if Waiting.Element (Positive (Next)) = 0 then
                              Ready.Append (Next);
                           end if;
                        end if;
                     end loop;
                  end;
               end loop;
               if Natural (Made.Order.Length) /= Count
                 or else Made.Order.Last_Element /= Made.Latch
               then
                  return False;
               end if;
            end;
            --  The head's comparison, as the relation the loop runs on
            --  while it holds.
            declare
               Compare : constant Value_Id := Operand (Terminator, 1);
               Code : constant Code_Ref := Code_At (Compare);
               Relation : Opcode := Code.Op;
               Left, Right : Value_Id;
            begin
               Left := Operand (Compare, 1);
               Right := Operand (Compare, 2);
               if not Made.Continue_On then
                  Relation :=
                    (case Relation is
                        when Less_Than => Greater_Or_Equal,
                        when Greater_Or_Equal => Less_Than,
                        when Greater_Than => Less_Or_Equal,
                        when others => Greater_Than);
               end if;
               if Relation in Less_Or_Equal | Greater_Or_Equal then
                  return False;
               end if;
               --  `counter < bound` runs up and `counter > bound` down,
               --  either way round.
               declare
                  function Counter_Side (V : Value_Id) return Boolean
                    is (Code_At (V).Op = Load
                        and then Code_At (V).Result = Landin.Types.Usize
                        and then Scalar_Slot (Code_At (V).Slot));
                  Matched : Boolean;
               begin
                  --  Which side is the counter is learnt from the latch.
                  if not Counter_Side (Left) and then not Counter_Side (Right)
                  then
                     return False;
                  end if;
                  Matched := False;
                  for Try in 1 .. 2 loop
                     declare
                        Counter_Value : constant Value_Id :=
                          (if Try = 1 then Left else Right);
                        Bound_Value : constant Value_Id :=
                          (if Try = 1 then Right else Left);
                        Slot : constant Slot_Id :=
                          (if Counter_Side (Counter_Value)
                           then Code_At (Counter_Value).Slot else No_Slot);
                        Latch_Store : Value_Id := No_Value;
                     begin
                        if Slot /= No_Slot then
                           for V in First_Of (Made.Latch)
                             .. Last_Of (Made.Latch) - 1
                           loop
                              if Code_At (V).Op = Store
                                and then Code_At (V).Slot = Slot
                              then
                                 Latch_Store := V;
                              end if;
                           end loop;
                        end if;
                        if Latch_Store /= No_Value
                          and then Latch_Store = Last_Of (Made.Latch) - 1
                        then
                           declare
                              Stepped_Value : constant Value_Id :=
                                Operand (Latch_Store, 1);
                              Step : constant Code_Ref :=
                                Code_At (Stepped_Value);
                              Way : Direction;
                              Good : Boolean := False;
                           begin
                              if Step.In_Block = Made.Latch
                                and then Step.Op in Add | Wrapping_Add
                                  | Subtract | Wrapping_Subtract
                              then
                                 declare
                                    A : constant Value_Id :=
                                      Operand (Stepped_Value, 1);
                                    B : constant Value_Id :=
                                      Operand (Stepped_Value, 2);
                                    function One (V : Value_Id)
                                      return Boolean
                                      is (Code_At (V).Op = Number
                                          and then Code_At (V).Number = 1
                                          and then not Code_At (V).Negated);
                                    function Reads (V : Value_Id)
                                      return Boolean
                                      is (Code_At (V).Op = Load
                                          and then Code_At (V).Slot = Slot);
                                 begin
                                    if Step.Op in Add | Wrapping_Add then
                                       Way := Up;
                                       Good := (Reads (A) and then One (B))
                                         or else (Reads (B) and then One (A));
                                    else
                                       Way := Down;
                                       Good := Reads (A) and then One (B);
                                    end if;
                                 end;
                              end if;
                              if Good
                                and then
                                  ((Way = Up
                                    and then Relation =
                                      (if Try = 1 then Less_Than
                                       else Greater_Than))
                                   or else
                                     (Way = Down
                                      and then Relation =
                                        (if Try = 1 then Greater_Than
                                         else Less_Than)))
                              then
                                 Made.Way := Way;
                                 Made.Counter := Slot;
                                 Made.Bound := Bound_Value;
                                 Made.Compare := Compare;
                                 Matched := True;
                                 Step_Values.Append (Stepped_Value);
                              end if;
                           end;
                        end if;
                     end;
                     exit when Matched;
                  end loop;
                  if not Matched then
                     return False;
                  end if;
               end;
            end;
            --  What the body stores.
            Made.Classes := Class_Vectors.To_Vector (Unknown, Values);
            Made.Stream_Of := Natural_Vectors.To_Vector (0, Values);
            Made.Index_Slot := Natural_Vectors.To_Vector (0, Values);
            Made.Offset_Of := Integer_Vectors.To_Vector (0, Values);
            for B of Made.Order loop
               for V in First_Of (B) .. Last_Of (B) loop
                  declare
                     Code : constant Code_Ref := Code_At (V);
                  begin
                     if Code.Op = Store then
                        Stores_Of.Replace_Element
                          (Positive (Code.Slot),
                           Stores_Of.Element (Positive (Code.Slot)) + 1);
                     end if;
                  end;
               end loop;
            end loop;
            --  The latch's step is the one store to the counter.
            if Stores_Of.Element (Positive (Made.Counter)) /= 1 then
               return False;
            end if;
            --  The bound is a constant or a slot the loop leaves alone.
            declare
               Bound : constant Code_Ref := Code_At (Made.Bound);
            begin
               if Bound.Op = Load
                 and then (Stores_Of.Element (Positive (Bound.Slot)) /= 0
                           or else not Scalar_Slot (Bound.Slot))
               then
                  return False;
               elsif Bound.Op = Load
                 and then Addressed.Element (Positive (Bound.Slot))
               then
                  Made.Watched.Append (Made.Bound);
               end if;
            end;
            --  Each other stored slot is stepped with the counter or is a
            --  temporary of one iteration.
            for S in 1 .. Own.Slots.Count loop
               declare
                  Slot : constant Slot_Id := Slot_Id (S);
                  Count : constant Natural := Stores_Of.Element (S);
               begin
                  if Count = 0 or else Slot = Made.Counter then
                     null;
                  elsif Addressed.Element (S) or else not Scalar_Slot (Slot)
                  then
                     return False;
                  else
                     --  A stepped slot: `s = s + step` once, after every
                     --  read of it.
                     declare
                        Store_At : Value_Id := No_Value;
                        Stepped_Here : Boolean := False;
                     begin
                        if Count = 1 and then Made.Way = Up
                          and then Slot_Of (Slot).Of_Type = Landin.Types.Usize
                        then
                           for B of Made.Order loop
                              for V in First_Of (B) .. Last_Of (B) loop
                                 if Code_At (V).Op = Store
                                   and then Code_At (V).Slot = Slot
                                 then
                                    Store_At := V;
                                 end if;
                              end loop;
                           end loop;
                           declare
                              Stored : constant Value_Id :=
                                Operand (Store_At, 1);
                              Code : constant Code_Ref := Code_At (Stored);
                           begin
                              if Code.Op in Add | Wrapping_Add
                                and then Code.In_Block
                                  = Code_At (Store_At).In_Block
                                and then Code_At (Operand (Stored, 1)).Op
                                  = Load
                                and then Code_At (Operand (Stored, 1)).Slot
                                  = Slot
                              then
                                 Stepped_Here := True;
                                 Made.Steps.Append
                                   (Stepped'(Slot => Slot,
                                     Step => Operand (Stored, 2),
                                     Checked => Code.Op = Add
                                       and then not Code.Unchecked));
                                 Step_Values.Append (Stored);
                              end if;
                           end;
                        end if;
                        if not Stepped_Here then
                           Temporaries.Include (Slot);
                        end if;
                     end;
                  end if;
               end;
            end loop;
            --  No temporary is read outside the body, nor before it is
            --  written in an iteration; no stepped slot after its step.
            declare
               Position : Natural := 0;
               Place : Natural_Vectors.Vector :=
                 Natural_Vectors.To_Vector (0, Values);
               Store_Place : Natural_Vectors.Vector :=
                 Natural_Vectors.To_Vector
                   (0, Ada.Containers.Count_Type (Own.Slots.Count));
               Out_Of : array (1 .. Total) of Slot_Sets.Set;
            begin
               for B of Made.Order loop
                  for V in First_Of (B) .. Last_Of (B) loop
                     Position := Position + 1;
                     Place.Replace_Element (Positive (V), Position);
                     if Code_At (V).Op = Store then
                        Store_Place.Replace_Element
                          (Positive (Code_At (V).Slot), Position);
                     end if;
                  end loop;
               end loop;
               for B in 1 .. Total loop
                  if not In_Loop.Element (B) then
                     for V in First_Of (Block_Id (B)) .. Last_Of (Block_Id (B))
                     loop
                        if Code_At (V).Op = Load
                          and then Temporaries.Contains (Code_At (V).Slot)
                        then
                           return False;
                        end if;
                     end loop;
                  end if;
               end loop;
               for B of Made.Order loop
                  declare
                     Written : Slot_Sets.Set;
                     First : Boolean := True;
                  begin
                     for From of Predecessors (B) loop
                        if Inside (From) then
                           if First then
                              Written := Out_Of (Positive (From));
                              First := False;
                           else
                              Written := Slot_Sets.Intersection
                                (Written, Out_Of (Positive (From)));
                           end if;
                        end if;
                     end loop;
                     for V in First_Of (B) .. Last_Of (B) loop
                        declare
                           Code : constant Code_Ref := Code_At (V);
                        begin
                           if Code.Op = Store then
                              Written.Include (Code.Slot);
                           elsif Code.Op = Load
                             and then Temporaries.Contains (Code.Slot)
                             and then not Written.Contains (Code.Slot)
                           then
                              return False;
                           elsif Code.Op = Load
                             and then Code.Slot /= Made.Counter
                             and then Store_Place.Element
                               (Positive (Code.Slot)) /= 0
                             and then not Temporaries.Contains (Code.Slot)
                             and then Place.Element (Positive (V))
                               > Store_Place.Element (Positive (Code.Slot))
                           then
                              --  A stepped slot read after its step.
                              return False;
                           end if;
                        end;
                     end loop;
                     Out_Of (Positive (B)) := Written;
                  end;
               end loop;
               --  The copy steps every stepped slot by a vector at its
               --  latch, so each must be stepped on every path through
               --  an iteration, not only under a branch.
               for Each of Made.Steps loop
                  if not Out_Of (Positive (Made.Latch)).Contains (Each.Slot)
                  then
                     return False;
                  end if;
               end loop;
            end;
            --  A step nothing else reads, and its read of its slot when
            --  nothing else reads that, is the copy's own business: it
            --  steps by a vector.  A step the body also reads, `at - 1`
            --  as an index, is an index like any other.
            declare
               Uses : Natural_Vectors.Vector :=
                 Natural_Vectors.To_Vector (0, Values);
            begin
               for B of Made.Order loop
                  for V in First_Of (B) .. Last_Of (B) loop
                     for A in 1 .. Code_At (V).Args loop
                        Uses.Replace_Element
                          (Positive (Operand (V, A)),
                           Uses.Element (Positive (Operand (V, A))) + 1);
                     end loop;
                  end loop;
               end loop;
               for V of Step_Values loop
                  if Uses.Element (Positive (V)) = 1 then
                     Set (V, Step);
                     if Uses.Element (Positive (Operand (V, 1))) = 1 then
                        Set (Operand (V, 1), Step);
                     end if;
                  end if;
               end loop;
            end;
            --  The values, in order.
            for B of Made.Order loop
               begin
                  for V in First_Of (B) .. Last_Of (B) loop
                     declare
                        Code : constant Code_Ref := Code_At (V);
                        Args : constant Natural := Code.Args;

                        function Arg (A : Positive) return Value_Id
                          is (Operand (V, A));

                        function Of_Arg (A : Positive) return Class
                          is (Class_Of (Arg (A)));

                        --  A slot the loop does not write; one whose
                        --  address something takes is watched, so that a
                        --  guard shows the loop's one store cannot reach it.
                        function Invariant_Slot (S : Slot_Id) return Boolean
                          is (Stores_Of.Element (Positive (S)) = 0
                              and then S /= Made.Counter);

                        procedure Watch (S : Slot_Id);
                        procedure Watch (S : Slot_Id) is
                        begin
                           if Addressed.Element (Positive (S)) then
                              Made.Watched.Append (V);
                           end if;
                        end Watch;

                        function Is_Stepped (S : Slot_Id) return Boolean
                          is (S = Made.Counter
                              or else (for some Each of Made.Steps =>
                                         Each.Slot = S));

                        function Lane_Or_Invariant (A : Positive)
                          return Boolean
                          is (Of_Arg (A) in Lane | Invariant);

                        --  A lanewise operation over the operands, at
                        --  least one of them lanes.
                        function Lanewise_Over return Boolean
                          is ((for all A in 1 .. Args => Lane_Or_Invariant (A))
                              and then
                                (for some A in 1 .. Args =>
                                   Of_Arg (A) = Lane)
                              and then Agrees (Code.Result));

                        All_Invariant : constant Boolean :=
                          (for all A in 1 .. Args => Of_Arg (A) = Invariant);
                        Result : Class := Unknown;
                     begin
                        if Class_Of (V) = Step then
                           goto Next;
                        end if;
                        case Code.Op is
                           when Number =>
                              Result := Invariant;
                           when Load =>
                              if Is_Stepped (Code.Slot) then
                                 Result := Uniform;
                                 Made.Index_Slot.Replace_Element
                                   (Positive (V), Natural (Code.Slot));
                              elsif Temporaries.Contains (Code.Slot) then
                                 if Temporary_Class.Contains (Code.Slot) then
                                    Result :=
                                      Temporary_Class.Element (Code.Slot);
                                 end if;
                                 if Result = Uniform
                                   and then Holding_Stream.Element
                                     (Positive (Code.Slot)) /= 0
                                 then
                                    Made.Stream_Of.Replace_Element
                                      (Positive (V),
                                       Holding_Stream.Element
                                         (Positive (Code.Slot)));
                                 end if;
                              elsif Invariant_Slot (Code.Slot)
                                and then Scalar_Slot (Code.Slot)
                              then
                                 Result := Invariant;
                                 Watch (Code.Slot);
                              end if;
                           when Load_Field =>
                              if Code.Slot /= No_Slot
                                and then Invariant_Slot (Code.Slot)
                                and then not Slot_Of (Code.Slot).Addressed
                                and then Code.Result
                                  in Landin.Types.Scalar_Name
                                and then Code.Signature = No_Signature
                              then
                                 Result := Invariant;
                                 Watch (Code.Slot);
                              end if;
                           when Add | Subtract | Wrapping_Add
                              | Wrapping_Subtract =>
                              if Code.Result in Landin.Types.Float_Name then
                                 if All_Invariant then
                                    Result := Invariant;
                                 elsif Lanewise_Over then
                                    Result := Lane;
                                 end if;
                              elsif All_Invariant then
                                 if Code.Op in Wrapping_Add
                                      | Wrapping_Subtract
                                   or else Code.Unchecked
                                 then
                                    Result := Invariant;
                                 end if;
                              elsif Of_Arg (1) = Uniform
                                and then Made.Index_Slot.Element
                                  (Positive (Arg (1))) /= 0
                                and then Code_At (Arg (2)).Op = Number
                                and then not Code_At (Arg (2)).Negated
                                and then Code_At (Arg (2)).Number < 64
                                and then Code.Result = Landin.Types.Usize
                              then
                                 --  An index plus or minus a constant.
                                 Result := Uniform;
                                 Made.Index_Slot.Replace_Element
                                   (Positive (V),
                                    Made.Index_Slot.Element
                                      (Positive (Arg (1))));
                                 Made.Offset_Of.Replace_Element
                                   (Positive (V),
                                    Made.Offset_Of.Element
                                      (Positive (Arg (1)))
                                    + (if Code.Op in Add | Wrapping_Add
                                       then Integer (Code_At (Arg (2)).Number)
                                       else
                                         -Integer (Code_At (Arg (2)).Number)));
                              elsif (Code.Op in Wrapping_Add
                                       | Wrapping_Subtract
                                     or else Code.Unchecked)
                                and then Lanewise_Over
                              then
                                 Result := Lane;
                              end if;
                           when Multiply | Wrapping_Multiply =>
                              if Code.Result in Landin.Types.Float_Name then
                                 if All_Invariant then
                                    Result := Invariant;
                                 elsif Lanewise_Over then
                                    Result := Lane;
                                 end if;
                              elsif (Code.Op = Wrapping_Multiply
                                     or else Code.Unchecked)
                              then
                                 if All_Invariant then
                                    Result := Invariant;
                                 elsif Lanewise_Over
                                   and then Landin.Targets.Levels
                                     .Multiplies_Lanes
                                       (Level, Lane_Bytes (Code.Result))
                                 then
                                    Result := Lane;
                                 end if;
                              end if;
                           when Divide =>
                              if Code.Result in Landin.Types.Float_Name then
                                 if All_Invariant then
                                    Result := Invariant;
                                 elsif Lanewise_Over then
                                    Result := Lane;
                                 end if;
                              end if;
                           when Negation =>
                              if Code.Result in Landin.Types.Float_Name then
                                 if All_Invariant then
                                    Result := Invariant;
                                 elsif Lanewise_Over then
                                    Result := Lane;
                                 end if;
                              end if;
                           when Complement | Bitwise_And | Bitwise_Xor
                              | Bitwise_Or =>
                              if All_Invariant then
                                 Result := Invariant;
                              elsif Code.Result
                                  in Landin.Types.Integer_Name
                                and then Lanewise_Over
                              then
                                 Result := Lane;
                              end if;
                           when Shift_Left | Shift_Right =>
                              --  Unsigned, and of two bytes or more:
                              --  SSE2 shifts no byte lanes.
                              if Code.Result in Landin.Types.Integer_Name
                                and then not Landin.Types.Is_Signed
                                  (Landin.Types.Integer_Name (Code.Result))
                                and then Lane_Bytes (Code.Result) >= 2
                              then
                                 if All_Invariant then
                                    Result := Invariant;
                                 elsif Of_Arg (1) = Lane
                                   and then Of_Arg (2) = Invariant
                                   and then Agrees (Code.Result)
                                 then
                                    Result := Lane;
                                 end if;
                              end if;
                           when Equal_To | Not_Equal_To =>
                              declare
                                 Compared : constant Landin.Types.Type_Kind :=
                                   Code_At (Arg (1)).Result;
                              begin
                                 if All_Invariant then
                                    Result := Invariant;
                                 elsif Compared in Landin.Types.Integer_Name
                                   and then Lane_Or_Invariant (1)
                                   and then Lane_Or_Invariant (2)
                                   and then (Of_Arg (1) = Lane
                                             or else Of_Arg (2) = Lane)
                                   and then Agrees (Compared)
                                   and then (not X86
                                             or else Lane_Bytes (Compared) < 8
                                             or else Landin.Targets.Levels.Has
                                               (Level, Landin.Targets.Levels
                                                  .Sse4_1))
                                 then
                                    Result := Mask;
                                 end if;
                              end;
                           when Less_Than | Less_Or_Equal | Greater_Than
                              | Greater_Or_Equal =>
                              if All_Invariant then
                                 Result := Invariant;
                              end if;
                           when Slice_Address =>
                              if Of_Arg (1) = Invariant
                                and then Of_Arg (2) = Invariant
                                and then Arg (3) = Arg (4)
                                and then Of_Arg (3) = Uniform
                                and then Made.Index_Slot.Element
                                  (Positive (Arg (3))) /= 0
                                and then Lane_Bytes
                                  (Code.Element_Shape.Element) > 0
                                and then Code.Element_Shape.Kind
                                  = Scalar_Field_Shape
                                and then Code.Element_Shape.Packing.Bits = 0
                              then
                                 declare
                                    Index : constant Value_Id := Arg (3);
                                    Index_Code : constant Code_Ref :=
                                      Code_At (Index);
                                 begin
                                    --  A checked index sum is in range only
                                    --  where the access is checked too.
                                    if Code.Unchecked
                                      and then Index_Code.Op
                                        in Add | Subtract
                                      and then not Index_Code.Unchecked
                                    then
                                       return False;
                                    end if;
                                    Made.Streams.Append
                                      (Stream'(Address => V,
                                        Slot => Slot_Id
                                          (Made.Index_Slot.Element
                                             (Positive (Index))),
                                        Offset => Made.Offset_Of.Element
                                          (Positive (Index)),
                                        Checked => not Code.Unchecked,
                                        Base => Arg (1),
                                        Length => Arg (2),
                                        Loads => False,
                                        Stores => False));
                                    Made.Stream_Of.Replace_Element
                                      (Positive (V),
                                       Natural (Made.Streams.Length));
                                    Result := Uniform;
                                 end;
                              end if;
                           when Store =>
                              if Code.Slot = Made.Counter
                                or else Is_Stepped (Code.Slot)
                              then
                                 --  A step, which the copy makes itself.
                                 Result := Step;
                              elsif Temporaries.Contains (Code.Slot) then
                                 declare
                                    Stored : constant Class := Of_Arg (1);
                                    Marker : constant Class :=
                                      (if Stored = Lane then Lane
                                       else Uniform);
                                 begin
                                    if Stored in Lane | Uniform | Invariant
                                      and then
                                        (not Temporary_Class.Contains
                                               (Code.Slot)
                                         or else Temporary_Class.Element
                                           (Code.Slot) = Marker)
                                      and then
                                        (Stored /= Lane
                                         or else Agrees
                                           (Slot_Of (Code.Slot).Of_Type))
                                    then
                                       Temporary_Class.Include
                                         (Code.Slot, Marker);
                                       if Stored = Lane then
                                          Made.Lane_Slots.Include (Code.Slot);
                                       end if;
                                       declare
                                          Held_Stream : constant Natural :=
                                            Made.Stream_Of.Element
                                              (Positive (Arg (1)));
                                          Before : constant Natural :=
                                            Holding_Stream.Element
                                              (Positive (Code.Slot));
                                       begin
                                          if Held_Stream /= 0
                                            and then Slot_Of (Code.Slot)
                                              .Addressed
                                            and then Before
                                              in 0 | Held_Stream
                                          then
                                             Holding_Stream.Replace_Element
                                               (Positive (Code.Slot),
                                                Held_Stream);
                                             Result := Uniform;
                                          elsif Slot_Of (Code.Slot).Addressed
                                          then
                                             --  Two streams in one slot.
                                             Result := Unknown;
                                          else
                                             Result := Uniform;
                                          end if;
                                       end;
                                    end if;
                                 end;
                              end if;
                           when Load_Indirect =>
                              declare
                                 Through : constant Natural :=
                                   Made.Stream_Of.Element
                                     (Positive (Arg (1)));
                              begin
                                 if Through /= 0
                                   and then Code_At (Arg (1)).Op = Load
                                   and then Code_At (Arg (1)).Slot = Code.Slot
                                   and then Code.Signature = No_Signature
                                   and then Code.Atom_Set = No_Atom_Set
                                   and then Code.Pointee = No_Pointee
                                   and then Agrees (Code.Result)
                                 then
                                    declare
                                       Each : Stream :=
                                         Made.Streams.Element (Through);
                                    begin
                                       Each.Loads := True;
                                       Made.Streams.Replace_Element
                                         (Through, Each);
                                    end;
                                    Result := Lane;
                                 end if;
                              end;
                           when Store_Indirect =>
                              declare
                                 Through : constant Natural :=
                                   Made.Stream_Of.Element
                                     (Positive (Arg (1)));
                              begin
                                 if Through /= 0
                                   and then Code_At (Arg (1)).Op = Load
                                   and then Code_At (Arg (1)).Slot = Code.Slot
                                   and then Lane_Or_Invariant (2)
                                   and then Agrees (Code_At (Arg (2)).Result)
                                 then
                                    declare
                                       Each : Stream :=
                                         Made.Streams.Element (Through);
                                    begin
                                       Each.Stores := True;
                                       Made.Streams.Replace_Element
                                         (Through, Each);
                                    end;
                                    if Of_Arg (2) = Invariant then
                                       Made.Spread.Append (Arg (2));
                                    end if;
                                    Result := Uniform;
                                 end if;
                              end;
                           when Branch =>
                              if Of_Arg (1) = Mask
                                and then Inside (Code.Target)
                                  /= Inside (Code.Alternative)
                                and then Code.Target /= Head
                                and then Code.Alternative /= Head
                              then
                                 Made.Exits := True;
                                 Result := Uniform;
                              elsif Of_Arg (1) in Invariant | Uniform
                                and then Inside (Code.Target)
                                and then Inside (Code.Alternative)
                              then
                                 Result := Uniform;
                              end if;
                           when Jump =>
                              if Inside (Code.Target)
                                or else (B = Made.Latch
                                         and then Code.Target = Head)
                              then
                                 Result := Uniform;
                              end if;
                           when others =>
                              null;
                        end case;
                        if Result = Unknown then
                           return False;
                        end if;
                        Set (V, Result);
                        <<Next>>
                     end;
                  end loop;
               end;
            end loop;
            if not Lane_Seen then
               return False;
            end if;
            --  A stepped slot steps by an amount the loop never changes
            --  (D4780): the guard compares it with one once, before the
            --  copy, and the copy reads it no more.  The counter or
            --  another stepped slot is uniform, not invariant.
            for Each of Made.Steps loop
               if Each.Step /= No_Value
                 and then Class_Of (Each.Step) /= Invariant
               then
                  return False;
               end if;
            end loop;
            --  The copy computes a uniform index sum unchecked, for the
            --  first iteration of each vector.  That is sound for a
            --  checked sum only where the guards bound it over every
            --  iteration the copy runs: the sum is one constant from a
            --  stepped slot's read, and it is read only as the index of
            --  a checked access, whose guards bound that very index, or
            --  as a step, which cannot leave its range (D4780's "no trap
            --  moves").  An inner link of a chain, `(i - 1) + 1`, or a
            --  sum stored elsewhere has no such guard.
            for B of Made.Order loop
               for V in First_Of (B) .. Last_Of (B) loop
                  declare
                     Code : constant Code_Ref := Code_At (V);
                  begin
                     for A in 1 .. Code.Args loop
                        declare
                           Used : constant Value_Id := Operand (V, A);
                           Sum : constant Code_Ref := Code_At (Used);
                        begin
                           if Class_Of (Used) = Uniform
                             and then Sum.Op in Add | Subtract
                             and then not Sum.Unchecked
                             and then not
                               (Code_At (Operand (Used, 1)).Op = Load
                                and then
                                  ((Code.Op = Slice_Address
                                    and then A in 3 | 4
                                    and then not Code.Unchecked)
                                   or else (Code.Op = Store
                                            and then Class_Of (V) = Step)))
                           then
                              return False;
                           end if;
                        end;
                     end loop;
                  end;
               end loop;
            end loop;
            --  D5159: a search leaves for the original loop at the vector
            --  that matched, which then reads that vector's elements again
            --  one by one, so a wider vector only lengthens that rescan of
            --  a search that stops early; it takes 16 bytes at every level.
            Made.Lanes :=
              (if Made.Exits then Natural'Min (Width, 16) else Width)
              / Lane_Bytes (Made.Lane_Type);
            if Made.Lanes < 2 then
               return False;
            end if;
            --  Lanewise reads of invariants, each broadcast once.
            for B of Made.Order loop
               for V in First_Of (B) .. Last_Of (B) loop
                  if Class_Of (V) in Lane | Mask
                    and then Code_At (V).Op not in Load | Load_Indirect
                  then
                     for A in 1 .. Code_At (V).Args loop
                        declare
                           Read : constant Value_Id := Operand (V, A);
                           Shift_Amount : constant Boolean :=
                             A = 2 and then Code_At (V).Op
                               in Shift_Left | Shift_Right;
                        begin
                           if Class_Of (Read) = Invariant
                             and then not Shift_Amount
                             and then not Made.Spread.Contains (Read)
                           then
                              Made.Spread.Append (Read);
                           end if;
                        end;
                     end loop;
                  end if;
               end loop;
            end loop;
            --  Every access is read or written; at most one is written,
            --  and a search writes none and steps nothing else.
            declare
               Written : Natural := 0;
               Store_Stream : Stream;
            begin
               for Each of Made.Streams loop
                  if not Each.Loads and then not Each.Stores then
                     return False;
                  elsif Each.Stores then
                     Written := Written + 1;
                     Store_Stream := Each;
                  end if;
                  if Made.Way = Down and then Each.Slot /= Made.Counter then
                     return False;
                  end if;
               end loop;
               if Written = 0 then
                  --  Nothing the loop writes can change what it reads.
                  Made.Watched.Clear;
               end if;
               if Written > 1
                 or else (Made.Exits
                          and then (Written > 0
                                    or else not Made.Steps.Is_Empty))
                 or else (Written = 0 and then not Made.Exits)
               then
                  return False;
               end if;
               --  Where a load and the store use one slice and one index
               --  slot, whether a vector's load reads an earlier lane's
               --  store is known now: refuse it, and test nothing later.
               if Written = 1 then
                  for Each of Made.Streams loop
                     if Each.Loads and then Same_Slice (Each, Store_Stream)
                     then
                        declare
                           Ahead : constant Integer :=
                             (if Made.Way = Up
                              then Store_Stream.Offset - Each.Offset
                              else Each.Offset - Store_Stream.Offset);
                        begin
                           if Ahead > 0 and then Ahead < Made.Lanes then
                              return False;
                           end if;
                        end;
                     end if;
                  end loop;
               end if;
            end;
            return True;
         end Analyse;
      begin
         Dominance.Build (Dominators, Graph);
         --  Slots whose address anything takes.
         for V in 1 .. Own.Values.Count loop
            declare
               Code : constant Code_Ref := Code_At (Value_Id (V));
            begin
               if Code.Op in Storage_Address | Place_Address
                 and then Code.Destination.Kind = Frame_Slot
                 and then Code.Destination.Slot /= No_Slot
               then
                  Addressed.Replace_Element
                    (Positive (Code.Destination.Slot), True);
               end if;
               if Code.Op = Assembly then
                  --  Its outputs write slots: keep away from the routine.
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

      --  An item no loop of is vectorized keeps every identity.
      procedure Keep_Item (Item : Item_Id);
      procedure Keep_Item (Item : Item_Id) is
         Old : constant Item_Record := Held (Item);
         Now : Item_Record := Old;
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
         New_Items.Append (Now);
      end Keep_Item;

      --  The item with a vector copy before each planned loop, its blocks
      --  and slots after the item's own, so no identity the item had
      --  changes: only each preheader's jump now enters the copy.
      procedure Expand_Item (Item : Item_Id);
      procedure Expand_Item (Item : Item_Id) is
         Old : constant Item_Record := Held (Item);
         Now : Item_Record := Old;
         Block_Total : Natural := Old.Blocks.Count;
         Value_Total : Natural := Old.Values.Count;
         Slot_Total : Natural := Old.Slots.Count;
         Current : Block_Id := No_Block;
         Current_At : Positive := 1;
         --  What each value of the original is in the block being
         --  written, and each broadcast invariant's vector there.
         Here : Value_Maps.Map;
         Spread_Here : Value_Maps.Map;

         function Old_Code (V : Value_Id) return Code_Ref
           is (Into.Code.Constant_Reference (Old.Values.First + Positive (V)));

         function Old_Operand (V : Value_Id; A : Positive) return Value_Id
           is (Into.Operands.Element (Old_Code (V).First_Arg + A));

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
            Here.Clear;
            Spread_Here.Clear;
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

         procedure Vectorize (Made : Plan);
         procedure Vectorize (Made : Plan) is
            Head : constant Block_Record := Old_Block (Made.Head);
            Site : constant Landin.Provenance.Origin :=
              Old_Code (Made.Compare).Site;
            Lanes : constant Positive := Made.Lanes;
            Of_Lane : constant Landin.Types.Scalar_Name := Made.Lane_Type;
            Usize : constant Landin.Types.Scalar_Name := Landin.Types.Usize;
            Run_Slot, End_Slot : Slot_Id;
            Spread_Slots : Natural_Vectors.Vector;
            Lane_Slot_Of : Slot_Maps.Map;
            --  Where the copy's blocks start: its head, then the body's.
            Vector_Head : Block_Id;

            function Vector_Slot return Slot_Id
              is (New_Slot
                    ((Array_Shape => True,
                      Element => (Kind => Scalar_Field_Shape,
                                  Element => Of_Lane, Length => 1,
                                  others => <>),
                      Element_Run => 0,
                      Length => Element_Total (Lanes),
                      Site => Old_Block (Made.Head).Site,
                      Vector => True,
                      others => <>)));

            function Scalar_Slot return Slot_Id
              is (New_Slot ((Of_Type => Usize,
                             Site => Old_Block (Made.Head).Site,
                             others => <>)));

            function Plain (Op : Opcode; Result : Landin.Types.Type_Kind)
              return Instruction
              is (Instruction'(Op => Op, Result => Result, Site => Site,
                               others => <>));

            function Literal (Value : Landin.Types.Magnitude) return Value_Id;
            function Literal (Value : Landin.Types.Magnitude) return Value_Id
            is
               Made_Number : Instruction := Plain (IR.Number, Usize);
            begin
               Made_Number.Number := Value;
               return Put (Made_Number, []);
            end Literal;

            function Binary (Op : Opcode; Left, Right : Value_Id)
              return Value_Id
              is (Put (Plain (Op, (if Op in Comparison_Kind
                                   then Landin.Types.Bool else Usize)),
                       [Left, Right]));

            function Load (Slot : Slot_Id) return Value_Id;
            function Load (Slot : Slot_Id) return Value_Id
            is
               Made_Load : Instruction := Plain (IR.Load, Usize);
            begin
               Made_Load.Slot := Slot;
               return Put (Made_Load, []);
            end Load;

            procedure Store (Slot : Slot_Id; Value : Value_Id);
            procedure Store (Slot : Slot_Id; Value : Value_Id) is
               Made_Store : Instruction :=
                 Plain (IR.Store, Landin.Types.Not_Typed);
            begin
               Made_Store.Slot := Slot;
               Put (Made_Store, [Value]);
            end Store;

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

            --  Go on to a new block when Condition holds, and to the
            --  scalar loop when it does not.
            procedure Guard (Condition : Value_Id);
            procedure Guard (Condition : Value_Id) is
            begin
               Branch (Condition, Current + 1, Made.Head);
               Open (Head);
            end Guard;

            --  An invariant value made again in the current block.
            function Remake (V : Value_Id) return Value_Id;
            function Remake (V : Value_Id) return Value_Id is
            begin
               if Here.Contains (V) then
                  return Here.Element (V);
               end if;
               declare
                  Code : constant Code_Ref := Old_Code (V);
                  Operands : Value_Id_Array (1 .. Code.Args);
                  Result : Value_Id;
               begin
                  for A in Operands'Range loop
                     Operands (A) := Remake (Old_Operand (V, A));
                  end loop;
                  Result := Put (Code, Operands);
                  Here.Include (V, Result);
                  return Result;
               end;
            end Remake;

            --  A stream's element address for the first iteration a
            --  vector covers, unchecked: the guards compare such addresses
            --  and the copy reads and writes through them.
            function Address
              (Of_Stream : Stream; Index : Value_Id) return Value_Id;
            function Address
              (Of_Stream : Stream; Index : Value_Id) return Value_Id
            is
               Code : Instruction := Old_Code (Of_Stream.Address);
               At_Lane : Value_Id := Index;
            begin
               Code.Unchecked := True;
               if Made.Way = Down then
                  --  Lane zero is the lowest element: the last iteration's.
                  declare
                     Before : constant Value_Id :=
                       Literal (Landin.Types.Magnitude (Lanes - 1));
                  begin
                     At_Lane := Binary (Wrapping_Subtract, Index, Before);
                  end;
               end if;
               --  Each operand made in turn: Ada leaves the order of a
               --  call's actual parameters to the compiler, and every one
               --  of these appends an instruction.
               declare
                  Base : constant Value_Id := Remake (Of_Stream.Base);
                  Length : constant Value_Id := Remake (Of_Stream.Length);
               begin
                  return Put (Code, [Base, Length, At_Lane, At_Lane]);
               end;
            end Address;

            function Index_At (Of_Stream : Stream) return Value_Id;
            function Index_At (Of_Stream : Stream) return Value_Id is
               Base : constant Value_Id := Load (Of_Stream.Slot);
            begin
               if Of_Stream.Offset = 0 then
                  return Base;
               end if;
               declare
                  Offset : constant Value_Id :=
                    Literal (Landin.Types.Magnitude (abs Of_Stream.Offset));
               begin
                  return Binary
                    ((if Of_Stream.Offset > 0 then Wrapping_Add
                      else Wrapping_Subtract), Base, Offset);
               end;
            end Index_At;

            --  The element a stream reaches in the current iteration.
            function Element_At (Of_Stream : Stream) return Value_Id;
            function Element_At (Of_Stream : Stream) return Value_Id is
               Code : Instruction := Old_Code (Of_Stream.Address);
               Index : constant Value_Id := Index_At (Of_Stream);
            begin
               Code.Unchecked := True;
               declare
                  Base : constant Value_Id := Remake (Of_Stream.Base);
                  Length : constant Value_Id := Remake (Of_Stream.Length);
               begin
                  return Put (Code, [Base, Length, Index, Index]);
               end;
            end Element_At;

            function Same_Source (A, B : Value_Id) return Boolean is
              (Old_Code (A).Op = Old_Code (B).Op
               and then Old_Code (A).Op in IR.Load | Load_Field
               and then Old_Code (A).Slot = Old_Code (B).Slot
               and then Old_Code (A).Part = Old_Code (B).Part
               and then Old_Code (A).Nested = Old_Code (B).Nested);

            function Same_Slice (A, B : Stream) return Boolean is
              (A.Slot = B.Slot and then Same_Source (A.Base, B.Base)
               and then Same_Source (A.Length, B.Length));

            function Vector_Of (Slot : Slot_Id) return Value_Id;
            function Vector_Of (Slot : Slot_Id) return Value_Id is
               Made_Load : Instruction :=
                 Plain (IR.Load, Landin.Types.Fixed_Array);
            begin
               Made_Load.Slot := Slot;
               Made_Load.Lanes := Lanes;
               Made_Load.Lane_Type := Of_Lane;
               return Put (Made_Load, []);
            end Vector_Of;

            procedure Vector_Store (Slot : Slot_Id; Value : Value_Id);
            procedure Vector_Store (Slot : Slot_Id; Value : Value_Id) is
               Made_Store : Instruction :=
                 Plain (IR.Store, Landin.Types.Not_Typed);
            begin
               Made_Store.Slot := Slot;
               Made_Store.Lanes := Lanes;
               Made_Store.Lane_Type := Of_Lane;
               Put (Made_Store, [Value]);
            end Vector_Store;

            function Lanewise (Op : Opcode; Operands : Value_Id_Array)
              return Value_Id;
            function Lanewise (Op : Opcode; Operands : Value_Id_Array)
              return Value_Id
            is
               Made_Lanes : Instruction :=
                 Plain (IR.Lanewise, Landin.Types.Fixed_Array);
            begin
               Made_Lanes.Lanes := Lanes;
               Made_Lanes.Lane_Type := Of_Lane;
               Made_Lanes.Lane_Op := Op;
               return Put (Made_Lanes, Operands);
            end Lanewise;

            --  The vector a lanewise operation reads for operand V of the
            --  original: its own lanes, or a broadcast invariant's.
            function Lanes_Of_Operand (V : Value_Id) return Value_Id;
            function Lanes_Of_Operand (V : Value_Id) return Value_Id is
            begin
               if Made.Classes.Element (Positive (V)) = Invariant then
                  if not Spread_Here.Contains (V) then
                     Spread_Here.Include
                       (V, Vector_Of
                          (Slot_Id (Spread_Slots.Element
                             (Made.Spread.Find_Index (V)))));
                  end if;
                  return Spread_Here.Element (V);
               end if;
               return Here.Element (V);
            end Lanes_Of_Operand;

            --  A scalar operand of the copy.
            function Scalar_Of (V : Value_Id) return Value_Id;
            function Scalar_Of (V : Value_Id) return Value_Id is
            begin
               if Here.Contains (V) then
                  return Here.Element (V);
               end if;
               return Remake (V);
            end Scalar_Of;

            function Copy_Block (B : Block_Id) return Block_Id
              is (Vector_Head
                  + Block_Id (Made.Order.Find_Index (B)));
         begin
            Run_Slot := Scalar_Slot;
            End_Slot := Scalar_Slot;
            for W of Made.Spread loop
               pragma Unreferenced (W);
               Spread_Slots.Append (Natural (Vector_Slot));
            end loop;
            for S of Made.Lane_Slots loop
               Lane_Slot_Of.Include (S, Vector_Slot);
            end loop;
            --  The guards.  The loop runs at all.
            Open (Head);
            First_Blocks.Append (Natural (Current));
            declare
               Test : constant Value_Id := Remake (Made.Compare);
            begin
               if Made.Continue_On then
                  Guard (Test);
               else
                  Branch (Test, Made.Head, Current + 1);
                  Open (Head);
               end if;
            end;
            --  At least one vector of iterations.  Every value below is
            --  made by a declaration of its own, in order: Ada leaves the
            --  order of a call's actual parameters to the compiler, and
            --  each of these appends an instruction.
            declare
               Counter : constant Value_Id := Load (Made.Counter);
               Bound : constant Value_Id := Remake (Made.Bound);
               Count : constant Value_Id :=
                 (if Made.Way = Up
                  then Binary (Wrapping_Subtract, Bound, Counter)
                  else Binary (Wrapping_Subtract, Counter, Bound));
               Vector : constant Value_Id :=
                 Literal (Landin.Types.Magnitude (Lanes));
            begin
               Guard (Binary (Greater_Or_Equal, Count, Vector));
            end;
            --  How many: whole vectors, and where the copy stops.
            declare
               Counter : constant Value_Id := Load (Made.Counter);
               Bound : constant Value_Id := Remake (Made.Bound);
               Count : constant Value_Id :=
                 (if Made.Way = Up
                  then Binary (Wrapping_Subtract, Bound, Counter)
                  else Binary (Wrapping_Subtract, Counter, Bound));
               Mask : constant Value_Id :=
                 Literal (Landin.Types.Magnitude (Lanes - 1));
               Over : constant Value_Id := Binary (Bitwise_And, Count, Mask);
               Run : constant Value_Id :=
                 Binary (Wrapping_Subtract, Count, Over);
            begin
               Store (Run_Slot, Run);
               Store (End_Slot,
                      Binary ((if Made.Way = Up then Wrapping_Add
                               else Wrapping_Subtract), Counter, Run));
            end;
            --  Every other stepped slot steps by one.
            for Each of Made.Steps loop
               if Each.Step /= No_Value
                 and then not (Old_Code (Each.Step).Op = IR.Number
                               and then Old_Code (Each.Step).Number = 1
                               and then not Old_Code (Each.Step).Negated)
               then
                  declare
                     Step : constant Value_Id := Remake (Each.Step);
                     One : constant Value_Id := Literal (1);
                  begin
                     Guard (Binary (Equal_To, Step, One));
                  end;
               end if;
            end loop;
            --  A checked step does not overflow while the copy runs: it
            --  steps by one, run times in all, so the slot plus the run
            --  must not wrap.  Where it would, the original loop runs and
            --  traps at the iteration it always did.  A checked access at
            --  the slot or a constant ahead of it is guarded below to end
            --  within its slice's length, which shows it already.
            for Each of Made.Steps loop
               if Each.Checked
                 and then not
                   (for some Access_At of Made.Streams =>
                      Access_At.Checked
                      and then Access_At.Slot = Each.Slot
                      and then Access_At.Offset >= 0)
               then
                  declare
                     First : constant Value_Id := Load (Each.Slot);
                     Run : constant Value_Id := Load (Run_Slot);
                     Last : constant Value_Id :=
                       Binary (Wrapping_Add, First, Run);
                     Again : constant Value_Id := Load (Each.Slot);
                  begin
                     Guard (Binary (Greater_Or_Equal, Last, Again));
                  end;
               end if;
            end loop;
            --  Every checked access is in bounds for every iteration the
            --  copy runs.
            for Each of Made.Streams loop
               if Each.Checked then
                  declare
                     K : constant Landin.Types.Magnitude :=
                       Landin.Types.Magnitude (abs Each.Offset);

                     --  The length less the run, both made here.
                     function Room return Value_Id;
                     function Room return Value_Id is
                        Length : constant Value_Id := Remake (Each.Length);
                        Run : constant Value_Id := Load (Run_Slot);
                     begin
                        return Binary (Wrapping_Subtract, Length, Run);
                     end Room;
                  begin
                     if Made.Way = Up then
                        --  first = v + k, and first + run <= length.
                        declare
                           Run : constant Value_Id := Load (Run_Slot);
                           Length : constant Value_Id :=
                             Remake (Each.Length);
                        begin
                           Guard (Binary (Less_Or_Equal, Run, Length));
                        end;
                        if Each.Offset > 0 then
                           declare
                              Ahead : constant Value_Id := Literal (K);
                              Left : constant Value_Id := Room;
                           begin
                              Guard (Binary (Less_Or_Equal, Ahead, Left));
                           end;
                           declare
                              First : constant Value_Id := Load (Each.Slot);
                              Left : constant Value_Id := Room;
                              Ahead : constant Value_Id := Literal (K);
                              Most : constant Value_Id :=
                                Binary (Wrapping_Subtract, Left, Ahead);
                           begin
                              Guard (Binary (Less_Or_Equal, First, Most));
                           end;
                        elsif Each.Offset < 0 then
                           declare
                              First : constant Value_Id := Load (Each.Slot);
                              Behind : constant Value_Id := Literal (K);
                           begin
                              Guard (Binary (Greater_Or_Equal, First,
                                             Behind));
                           end;
                           declare
                              First : constant Value_Id := Load (Each.Slot);
                              Behind : constant Value_Id := Literal (K);
                              Lowest : constant Value_Id :=
                                Binary (Wrapping_Subtract, First, Behind);
                              Left : constant Value_Id := Room;
                           begin
                              Guard (Binary (Less_Or_Equal, Lowest, Left));
                           end;
                        else
                           declare
                              First : constant Value_Id := Load (Each.Slot);
                              Left : constant Value_Id := Room;
                           begin
                              Guard (Binary (Less_Or_Equal, First, Left));
                           end;
                        end if;
                     else
                        --  last = c + k below length, and run <= last + 1.
                        if Each.Offset > 0 then
                           declare
                              Last : constant Value_Id := Load (Each.Slot);
                              Length : constant Value_Id :=
                                Remake (Each.Length);
                           begin
                              Guard (Binary (Less_Than, Last, Length));
                           end;
                           declare
                              Ahead : constant Value_Id := Literal (K);
                              Length : constant Value_Id :=
                                Remake (Each.Length);
                              Last : constant Value_Id := Load (Each.Slot);
                              Left : constant Value_Id :=
                                Binary (Wrapping_Subtract, Length, Last);
                           begin
                              Guard (Binary (Less_Than, Ahead, Left));
                           end;
                        else
                           declare
                              Last : constant Value_Id := Load (Each.Slot);
                              Behind : constant Value_Id := Literal (K);
                           begin
                              Guard (Binary (Greater_Or_Equal, Last,
                                             Behind));
                           end;
                           declare
                              Last : constant Value_Id := Load (Each.Slot);
                              Behind : constant Value_Id := Literal (K);
                              Highest : constant Value_Id :=
                                Binary (Wrapping_Subtract, Last, Behind);
                              Length : constant Value_Id :=
                                Remake (Each.Length);
                           begin
                              Guard (Binary (Less_Than, Highest, Length));
                           end;
                        end if;
                        declare
                           Run : constant Value_Id := Load (Run_Slot);
                           Last : constant Value_Id := Load (Each.Slot);
                           Offset : constant Value_Id := Literal (K);
                           Highest : constant Value_Id :=
                             Binary ((if Each.Offset > 0 then Wrapping_Add
                                      else Wrapping_Subtract), Last, Offset);
                           One : constant Value_Id := Literal (1);
                           Above : constant Value_Id :=
                             Binary (Wrapping_Add, Highest, One);
                        begin
                           Guard (Binary (Less_Or_Equal, Run, Above));
                        end;
                     end if;
                  end;
               end if;
            end loop;
            --  No load reads what an earlier lane of its vector stored.
            for Written of Made.Streams loop
               if Written.Stores then
                  for Read of Made.Streams loop
                     if Read.Loads and then not Same_Slice (Read, Written)
                     then
                        declare
                           Stored_At : constant Value_Id :=
                             Element_At (Written);
                           Read_At : constant Value_Id := Element_At (Read);
                           Apart : constant Value_Id :=
                             (if Made.Way = Up
                              then Binary (Wrapping_Subtract, Stored_At,
                                           Read_At)
                              else Binary (Wrapping_Subtract, Read_At,
                                           Stored_At));
                           One : constant Value_Id := Literal (1);
                           Past : constant Value_Id :=
                             Binary (Wrapping_Subtract, Apart, One);
                           Vector : constant Value_Id :=
                             Literal (Landin.Types.Magnitude
                                        (Lanes * Lane_Bytes (Of_Lane) - 1));
                        begin
                           Guard (Binary (Greater_Or_Equal, Past, Vector));
                        end;
                     end if;
                  end loop;
               end if;
            end loop;
            --  The store reaches no field of a slot whose address
            --  something takes and the loop reads: the field's bytes lie
            --  wholly below or above the bytes the copy stores.
            for Written of Made.Streams loop
               if Written.Stores then
                  for W of Made.Watched loop
                     declare
                        Read : constant Code_Ref := Old_Code (W);
                        Width : constant Landin.Types.Magnitude :=
                          Landin.Types.Magnitude
                            (Landin.Targets.Bytes
                               (Landin.Types.Storage_Size
                                  (Landin.Types.Scalar_Name (Read.Result),
                                   Facts)));
                        Element : constant Landin.Types.Magnitude :=
                          Landin.Types.Magnitude (Lane_Bytes (Of_Lane));
                        Field_Address : Instruction :=
                          Plain (Place_Address, Usize);
                     begin
                        Field_Address.Destination :=
                          (Kind => Frame_Slot, Slot => Read.Slot);
                        Field_Address.Element_Field :=
                          (if Read.Op = Load_Field then Natural (Read.Part)
                           else 0);
                        Field_Address.Nested :=
                          (if Read.Op = Load_Field then Read.Nested
                           else (others => <>));
                        declare
                           Run : constant Value_Id := Load (Run_Slot);
                           Size : constant Value_Id := Literal (Element);
                           Stored_Bytes : constant Value_Id :=
                             Binary (Wrapping_Multiply, Run, Size);
                           Stored_At : constant Value_Id :=
                             Element_At (Written);
                           Lowest : Value_Id := Stored_At;
                        begin
                           if Made.Way = Down then
                              declare
                                 Again : constant Value_Id :=
                                   Load (Run_Slot);
                                 One : constant Value_Id := Literal (1);
                                 Below : constant Value_Id :=
                                   Binary (Wrapping_Subtract, Again, One);
                                 Bytes : constant Value_Id :=
                                   Literal (Element);
                                 Span : constant Value_Id :=
                                   Binary (Wrapping_Multiply, Below, Bytes);
                              begin
                                 Lowest := Binary
                                   (Wrapping_Subtract, Stored_At, Span);
                              end;
                           end if;
                           declare
                              Field_At : constant Value_Id :=
                                Put (Field_Address, []);
                              Last_Byte : constant Value_Id :=
                                Literal (Width - 1);
                              Field_End : constant Value_Id :=
                                Binary (Wrapping_Add, Field_At, Last_Byte);
                              Distance : constant Value_Id :=
                                Binary (Wrapping_Subtract, Field_End, Lowest);
                              Widened : constant Value_Id :=
                                Literal (Width - 1);
                              Reach : constant Value_Id :=
                                Binary (Wrapping_Add, Stored_Bytes, Widened);
                           begin
                              Guard (Binary
                                (Greater_Or_Equal, Distance, Reach));
                           end;
                        end;
                     end;
                  end loop;
               end if;
            end loop;
            --  Each broadcast once.
            for Index in 1 .. Natural (Made.Spread.Length) loop
               declare
                  W : constant Value_Id := Made.Spread.Element (Index);
                  Made_Broadcast : Instruction :=
                    Plain (Broadcast, Landin.Types.Fixed_Array);
                  Scalar : constant Value_Id := Remake (W);
               begin
                  Made_Broadcast.Lanes := Lanes;
                  Made_Broadcast.Lane_Type := Of_Lane;
                  Vector_Store
                    (Slot_Id (Spread_Slots.Element (Index)),
                     Put (Made_Broadcast, [Scalar]));
               end;
            end loop;
            Vector_Head := Current + 1;
            Jump (Vector_Head);
            --  The copy's head: on while the counter is not where the
            --  whole vectors end.
            Open (Head);
            declare
               Counter : constant Value_Id := Load (Made.Counter);
               Stop : constant Value_Id := Load (End_Slot);
            begin
               Branch (Binary (Not_Equal_To, Counter, Stop),
                       Vector_Head + 1, Made.Head);
            end;
            --  The body, block for block.
            for B of Made.Order loop
               Open (Old_Block (B));
               for V in Value_Id (Old_Block (B).First_Value
                                  - Old.Values.First + 1)
                 .. Value_Id (Old_Block (B).First_Value
                              + Old_Block (B).Values - Old.Values.First)
               loop
                  declare
                     Code : constant Code_Ref := Old_Code (V);
                     Kind : constant Class :=
                       Made.Classes.Element (Positive (V));
                     Operands : Value_Id_Array (1 .. Code.Args);
                     Result : Value_Id := No_Value;
                  begin
                     case Kind is
                        when Invariant | Step | Unknown =>
                           --  Made where something reads it.
                           null;
                        when Uniform =>
                           case Code.Op is
                              when IR.Store =>
                                 declare
                                    Stored : constant Value_Id :=
                                      Old_Operand (V, 1);
                                 begin
                                    if Lane_Slot_Of.Contains (Code.Slot) then
                                       Vector_Store
                                         (Lane_Slot_Of.Element (Code.Slot),
                                          Lanes_Of_Operand (Stored));
                                    else
                                       Store (Code.Slot, Scalar_Of (Stored));
                                    end if;
                                 end;
                              when Store_Indirect =>
                                 declare
                                    Made_Store : Instruction := Code;
                                 begin
                                    Made_Store.Lanes := Lanes;
                                    Made_Store.Lane_Type := Of_Lane;
                                    declare
                                       Where : constant Value_Id :=
                                         Scalar_Of (Old_Operand (V, 1));
                                       What : constant Value_Id :=
                                         Lanes_Of_Operand
                                           (Old_Operand (V, 2));
                                    begin
                                       Put (Made_Store, [Where, What]);
                                    end;
                                 end;
                              when Slice_Address =>
                                 Result := Address
                                   (Made.Streams.Element
                                      (Made.Stream_Of.Element (Positive (V))),
                                    Scalar_Of (Old_Operand (V, 3)));
                              when IR.Branch =>
                                 declare
                                    Condition : constant Value_Id :=
                                      Old_Operand (V, 1);
                                 begin
                                    if Made.Classes.Element
                                        (Positive (Condition)) = Mask
                                    then
                                       --  Any lane that leaves sends the
                                       --  vector to the scalar loop, which
                                       --  leaves at the first.
                                       declare
                                          Leaves_On_True : constant Boolean :=
                                            not Made.Order.Contains
                                              (Code.Target);
                                          Stays : constant Block_Id :=
                                            (if Leaves_On_True
                                             then Code.Alternative
                                             else Code.Target);
                                          Leaving : Value_Id :=
                                            Here.Element (Condition);
                                          Any_Of : Instruction :=
                                            Plain (Any_Lane,
                                                   Landin.Types.Bool);
                                       begin
                                          if not Leaves_On_True then
                                             Leaving := Lanewise
                                               (Complement, [Leaving]);
                                          end if;
                                          Any_Of.Lanes := Lanes;
                                          Any_Of.Lane_Type := Of_Lane;
                                          Branch
                                            (Put (Any_Of, [Leaving]),
                                             Made.Head, Copy_Block (Stays));
                                       end;
                                    else
                                       Branch (Scalar_Of (Condition),
                                               Copy_Block (Code.Target),
                                               Copy_Block (Code.Alternative));
                                    end if;
                                 end;
                              when IR.Jump =>
                                 if Code.Target = Made.Head then
                                    --  The latch: step a vector on.
                                    declare
                                       Counter : constant Value_Id :=
                                         Load (Made.Counter);
                                       Vector : constant Value_Id :=
                                         Literal (Landin.Types.Magnitude
                                                    (Lanes));
                                    begin
                                       Store (Made.Counter,
                                              Binary
                                                ((if Made.Way = Up
                                                  then Wrapping_Add
                                                  else Wrapping_Subtract),
                                                 Counter, Vector));
                                    end;
                                    for Each of Made.Steps loop
                                       declare
                                          Index : constant Value_Id :=
                                            Load (Each.Slot);
                                          Vector : constant Value_Id :=
                                            Literal (Landin.Types.Magnitude
                                                       (Lanes));
                                       begin
                                          Store (Each.Slot,
                                                 Binary (Wrapping_Add,
                                                         Index, Vector));
                                       end;
                                    end loop;
                                    Jump (Vector_Head);
                                 else
                                    Jump (Copy_Block (Code.Target));
                                 end if;
                              when others =>
                                 for A in Operands'Range loop
                                    Operands (A) :=
                                      Scalar_Of (Old_Operand (V, A));
                                 end loop;
                                 declare
                                    Made_Code : Instruction := Code;
                                 begin
                                    --  An index sum: unchecked already,
                                    --  or a checked one the analysis
                                    --  admitted only as a checked
                                    --  access's index or a step, which
                                    --  the guards proved.
                                    if Code.Op in Add | Subtract then
                                       Made_Code.Unchecked := True;
                                    end if;
                                    Result := Put (Made_Code, Operands);
                                 end;
                           end case;
                        when Lane | Mask =>
                           case Code.Op is
                              when IR.Load =>
                                 Result := Vector_Of
                                   (Lane_Slot_Of.Element (Code.Slot));
                              when Load_Indirect =>
                                 declare
                                    Made_Load : Instruction := Code;
                                 begin
                                    Made_Load.Result :=
                                      Landin.Types.Fixed_Array;
                                    Made_Load.Lanes := Lanes;
                                    Made_Load.Lane_Type := Of_Lane;
                                    Result := Put
                                      (Made_Load,
                                       [Scalar_Of (Old_Operand (V, 1))]);
                                 end;
                              when Shift_Left | Shift_Right =>
                                 declare
                                    Shifted : constant Value_Id :=
                                      Lanes_Of_Operand (Old_Operand (V, 1));
                                    Amount : constant Value_Id :=
                                      Scalar_Of (Old_Operand (V, 2));
                                 begin
                                    Result := Lanewise
                                      (Code.Op, [Shifted, Amount]);
                                 end;
                              when Equal_To | Not_Equal_To =>
                                 declare
                                    Left : constant Value_Id :=
                                      Lanes_Of_Operand (Old_Operand (V, 1));
                                    Right : constant Value_Id :=
                                      Lanes_Of_Operand (Old_Operand (V, 2));
                                 begin
                                    Result := Lanewise
                                      (Equal_To, [Left, Right]);
                                 end;
                                 if Code.Op = Not_Equal_To then
                                    Result := Lanewise (Complement, [Result]);
                                 end if;
                              when others =>
                                 for A in Operands'Range loop
                                    Operands (A) :=
                                      Lanes_Of_Operand (Old_Operand (V, A));
                                 end loop;
                                 Result := Lanewise
                                   ((if Code.Result in Landin.Types.Float_Name
                                     then Code.Op
                                     else (case Code.Op is
                                              when Add => Wrapping_Add,
                                              when Subtract =>
                                                Wrapping_Subtract,
                                              when Multiply =>
                                                Wrapping_Multiply,
                                              when others => Code.Op)),
                                    Operands);
                           end case;
                     end case;
                     if Result /= No_Value then
                        Here.Include (V, Result);
                     end if;
                  end;
               end loop;
            end loop;
         end Vectorize;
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
         for Made of Plans_Of (Positive (Item)) loop
            Preheader_Jumps.Append
              (Old_Block (Made.Preheader).First_Value
               + Old_Block (Made.Preheader).Values
               - Old.Values.First + Now.Values.First);
            Vectorize (Made);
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
               Keep_Item (Item_Id (I));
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
          not in Landin.Targets.X86_64 | Landin.Targets.Arm64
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
end Landin.IR.Loop_Vectors;
