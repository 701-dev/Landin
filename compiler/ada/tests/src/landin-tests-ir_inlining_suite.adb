with Ada.Strings.Unbounded;
with Landin.Build_Reports;
with Landin.IR.Dump;
with Landin.IR.Inlining;
with Landin.IR.Simplification;
with Landin.Optimization;
with Landin.Provenance;
with Landin.Resolution;
with Landin.Source;
with Landin.Source.Names;
with Landin.Stages.Checking;
with Landin.Stages.Configuration;
with Landin.Stages.Lowering;
with Landin.Stages.Resolution;
with Landin.Stages.Syntax;
with Landin.Targets;
with Landin.Types;

package body Landin.Tests.IR_Inlining_Suite is
   package IR renames Landin.IR;
   package Opt renames Landin.Optimization;
   use type IR.Opcode;
   use type IR.Item_Id;
   use type IR.Slot_Id;
   use type Landin.Provenance.Origin;
   use type Landin.Provenance.Declaration_Id;
   use type Landin.Source.Source_Id;
   use type Landin.Types.Magnitude;
   use type Landin.Types.Type_Kind;

   Frontend : aliased Landin.Stages.Syntax.Instance;
   Configurer : aliased Landin.Stages.Configuration.Instance;
   Resolver : aliased Landin.Stages.Resolution.Instance;
   Checker : aliased Landin.Stages.Checking.Instance;
   Lowerer : aliased Landin.Stages.Lowering.Instance;

   procedure Lower
     (Item : in out Landin.Testing.Context;
      Work : in out Landin.Stages.Compilation; Text : String);
   procedure Lower
     (Item : in out Landin.Testing.Context;
      Work : in out Landin.Stages.Compilation; Text : String)
   is
      Order : Landin.Stages.Pipeline;
      Written : constant Landin.Source.Source_Id :=
        Landin.Stages.Add_Source (Work, "ir-inline.ldn", Text);
      Ran : Natural;
   begin
      pragma Assert (Written /= Landin.Source.No_Source);
      Landin.Stages.Append (Order, Frontend'Access);
      Landin.Stages.Append (Order, Configurer'Access);
      Landin.Stages.Append (Order, Resolver'Access);
      Landin.Stages.Append (Order, Checker'Access);
      Landin.Stages.Append (Order, Lowerer'Access);
      Ran := Landin.Stages.Run (Order, Work);
      Landin.Testing.Check_Equal
        (Item, Ran, 5, "source reaches verified lowering: "
         & Landin.Stages.Rendered_Report (Work));
   end Lower;

   function Text (Work : in out Landin.Stages.Compilation) return String is
     (IR.Dump.Text (Landin.Stages.Code (Work).all,
                    Landin.Stages.Meanings (Work).all,
                    Landin.Stages.Identities (Work).all));

   function Named
     (Work : in out Landin.Stages.Compilation; Spelling : String)
      return IR.Item_Id;
   function Named
     (Work : in out Landin.Stages.Compilation; Spelling : String)
      return IR.Item_Id
   is
      Code : IR.Unit renames Landin.Stages.Code (Work).all;
   begin
      for Which in 1 .. IR.Item_Count (Code) loop
         declare
            Id : constant IR.Item_Id := IR.Item_Id (Which);
         begin
            if IR.Declares (Code, Id) /= IR.No_Declaration
              and then Landin.Source.Names.Spelling
                (Landin.Stages.Identities (Work).all,
                 Landin.Resolution.Name_Of
                   (Landin.Stages.Meanings (Work).all,
                    IR.Declares (Code, Id))) = Spelling
            then
               return Id;
            end if;
         end;
      end loop;
      raise Landin.Compiler_Defect with "missing item " & Spelling;
   end Named;

   function Count
     (Code : IR.Unit; Item : IR.Item_Id; Op : IR.Opcode) return Natural;
   function Count
     (Code : IR.Unit; Item : IR.Item_Id; Op : IR.Opcode) return Natural
   is
      Total : Natural := 0;
   begin
      for V in 1 .. IR.Value_Count (Code, Item) loop
         if IR.Op_Of (Code, Item, IR.Value_Id (V)) = Op then
            Total := Total + 1;
         end if;
      end loop;
      return Total;
   end Count;

   function Calls_To
     (Code : IR.Unit; Item, Callee : IR.Item_Id) return Natural;
   function Calls_To
     (Code : IR.Unit; Item, Callee : IR.Item_Id) return Natural
   is
      Total : Natural := 0;
   begin
      for V in 1 .. IR.Value_Count (Code, Item) loop
         if IR.Op_Of (Code, Item, IR.Value_Id (V)) = IR.Call
           and then IR.Callee_Of (Code, Item, IR.Value_Id (V)) = Callee
         then
            Total := Total + 1;
         end if;
      end loop;
      return Total;
   end Calls_To;

   function Weight (Code : IR.Unit; Item : IR.Item_Id) return Natural;
   function Weight (Code : IR.Unit; Item : IR.Item_Id) return Natural
     is (IR.Inlining.Weight (Code, Item));

   --  A statement of the form `a = a * 3 + 1` weighs more than two once
   --  its slot's loads and stores weigh nothing (D2100), so this many of
   --  them put a routine past the bound.
   function Heavy_Body return String;
   function Heavy_Body return String is
      Result : Ada.Strings.Unbounded.Unbounded_String;
   begin
      for Index in 1 .. IR.Inlining.Body_Bound / 2 + 2 loop
         Ada.Strings.Unbounded.Append (Result, "a = a * 3 + 1 ");
      end loop;
      return Ada.Strings.Unbounded.To_String (Result);
   end Heavy_Body;

   procedure Copies_At_Speed_Only (Item : in out Landin.Testing.Context);
   procedure Copies_At_Speed_Only (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "leaf: (x: u32) -> (y: u32) = y = x + 1 end leaf "
        & "big: (x: u32) -> (y: u32) = mut a: u32 = x "
        & Heavy_Body & "y = a end big "
        --  Its address is taken, which a copy leaves as it was (D3196).
        & "taken: (x: u32) -> (y: u32) = y = x + 2 end taken "
        & "down: (n: u32) -> (r: u32) = r = 0 "
        & "if n > 0 then r = down(n - 1) end if end down "
        & "public main: () -> (code: i32) = kept := taken "
        & "code = i32(leaf(41) + big(1) + taken(1) + kept(1) + down(3)) "
        & "end main";
   begin
      for Objective in Opt.None .. Opt.Size loop
         declare
            Work : Landin.Stages.Compilation :=
              Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         begin
            Lower (Item, Work, Source);
            declare
               Before : constant String := Text (Work);
            begin
               IR.Inlining.Run
                 (Landin.Stages.Code (Work).all, Landin.Stages.Target (Work),
                  Objective);
               Landin.Testing.Check_Equal
                 (Item, Text (Work), Before,
                  Opt.Objective'Image (Objective) & " copies nothing");
            end;
         end;
      end loop;
      declare
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower (Item, Work, Source);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Work).all;
            Main : constant IR.Item_Id := Named (Work, "main");
            Leaf : constant IR.Item_Id := Named (Work, "leaf");
            Big : constant IR.Item_Id := Named (Work, "big");
            Taken : constant IR.Item_Id := Named (Work, "taken");
            Down : constant IR.Item_Id := Named (Work, "down");
            Call_Site : Landin.Provenance.Origin :=
              Landin.Provenance.No_Origin;
         begin
            Landin.Testing.Check
              (Item, Weight (Code, Leaf) <= IR.Inlining.Body_Bound
                 and then Weight (Code, Down) <= IR.Inlining.Body_Bound
                 and then Weight (Code, Big) > IR.Inlining.Body_Bound,
               "the routines weigh what the cases below assume");
            for V in 1 .. IR.Value_Count (Code, Main) loop
               if IR.Op_Of (Code, Main, IR.Value_Id (V)) = IR.Call
                 and then IR.Callee_Of (Code, Main, IR.Value_Id (V)) = Leaf
               then
                  Call_Site := IR.Origin_Of (Code, Main, IR.Value_Id (V));
               end if;
            end loop;
            IR.Inlining.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
            Landin.Testing.Check_Equal
              (Item, IR.Inline_Site_Count (Code, Main), 3,
               "main copies leaf, taken and down");
            Landin.Testing.Check
              (Item, IR.Nth_Inline_Site (Code, Main, 1).Callee = Leaf
                 and then IR.Nth_Inline_Site (Code, Main, 1).Call = Call_Site
                 and then IR.Nth_Inline_Site (Code, Main, 2).Callee = Taken
                 and then IR.Nth_Inline_Site (Code, Main, 3).Callee = Down,
               "each copy records its routine and the call it replaced");
            Landin.Testing.Check_Equal
              (Item, Calls_To (Code, Main, Leaf), 0, "leaf is no call");
            Landin.Testing.Check_Equal
              (Item, Calls_To (Code, Main, Big), 1,
               "a routine past the bound stays a call");
            Landin.Testing.Check_Equal
              (Item, Calls_To (Code, Main, Taken), 0,
               "a routine whose address is taken is copied too");
            Landin.Testing.Check_Equal
              (Item, Count (Code, Main, IR.Indirect_Call), 1,
               "a call through a function value stays indirect");
            Landin.Testing.Check_Equal
              (Item, Calls_To (Code, Main, Down), 1,
               "a recursive routine's copy keeps its own call (D4540)");
            Landin.Testing.Check
              (Item, IR.Inline_Site_Count (Code, Down) = 0
                 and then Calls_To (Code, Down, Down) = 1,
               "a routine is not copied into itself");
            declare
               Copied_Blocks, Copied_Slots : Natural := 0;
            begin
               for B in 1 .. IR.Block_Count (Code, Main) loop
                  if IR.Inlined_At (Code, Main, IR.Block_Id (B)) = 1 then
                     Copied_Blocks := Copied_Blocks + 1;
                  end if;
               end loop;
               for S in 1 .. IR.Slot_Count (Code, Main) loop
                  if IR.Inlined_At (Code, Main, IR.Slot_Id (S)) = 1 then
                     Copied_Slots := Copied_Slots + 1;
                     Landin.Testing.Check
                       (Item, IR.Declares (Code, Main, IR.Slot_Id (S))
                          = IR.Declares
                              (Code, Leaf,
                               IR.Inlined_Origin
                                 (Code, Main, IR.Slot_Id (S))),
                        "a copied slot keeps the declaration it copies");
                  end if;
               end loop;
               Landin.Testing.Check_Equal
                 (Item, Copied_Blocks, IR.Block_Count (Code, Leaf),
                  "each of leaf's blocks is copied once");
               Landin.Testing.Check_Equal
                 (Item, Copied_Slots, IR.Slot_Count (Code, Leaf),
                  "each of leaf's slots is copied once");
            end;
            --  The argument is a constant, so the copy reads it as one and
            --  simplification folds the copy's addition.
            IR.Simplification.Run
              (Code, Landin.Stages.Target (Work), Opt.Speed);
            declare
               Folded : Boolean := False;
            begin
               for V in 1 .. IR.Value_Count (Code, Main) loop
                  if IR.Op_Of (Code, Main, IR.Value_Id (V)) = IR.Number
                    and then IR.Result_Of (Code, Main, IR.Value_Id (V))
                      = Landin.Types.U32
                    and then IR.Number_Of (Code, Main, IR.Value_Id (V)) = 42
                  then
                     Folded := True;
                  end if;
               end loop;
               Landin.Testing.Check
                 (Item, Folded, "leaf(41) folds to 42 in its copy");
            end;
         end;
      end;
   end Copies_At_Speed_Only;

   procedure Copies_Keep_Their_Checks (Item : in out Landin.Testing.Context);
   procedure Copies_Keep_Their_Checks (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work,
        "grow: (value: u8) -> (result: u8) = result = value + 200 end grow "
        & "public main: () -> (code: i32) = small: u8 = grow(50) "
        & "code = i32(grow(small)) end main");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Main : constant IR.Item_Id := Named (Work, "main");
         Grow : constant IR.Item_Id := Named (Work, "grow");
         Check_Site : Landin.Provenance.Origin := Landin.Provenance.No_Origin;
         Kept, Remade : Natural := 0;
      begin
         for V in 1 .. IR.Value_Count (Code, Grow) loop
            if IR.Op_Of (Code, Grow, IR.Value_Id (V)) = IR.Add then
               Check_Site := IR.Origin_Of (Code, Grow, IR.Value_Id (V));
            end if;
         end loop;
         IR.Inlining.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
         IR.Simplification.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
         Landin.Testing.Check_Equal
           (Item, Calls_To (Code, Main, Grow), 0, "both calls are copied");
         for V in 1 .. IR.Value_Count (Code, Main) loop
            if IR.Op_Of (Code, Main, IR.Value_Id (V)) = IR.Add then
               Kept := Kept + 1;
               Landin.Testing.Check
                 (Item, IR.Origin_Of (Code, Main, IR.Value_Id (V)) = Check_Site
                    and then not IR.Is_Unchecked
                      (Code, Main, IR.Value_Id (V))
                    and then IR.Inlined_At
                      (Code, Main, IR.Block_Of (Code, Main, IR.Value_Id (V)))
                      /= 0,
                  "a copy's addition keeps grow's own site and its check");
            elsif IR.Op_Of (Code, Main, IR.Value_Id (V)) = IR.Number
              and then IR.Result_Of (Code, Main, IR.Value_Id (V))
                = Landin.Types.U8
              and then IR.Number_Of (Code, Main, IR.Value_Id (V)) = 250
            then
               Remade := Remade + 1;
            end if;
         end loop;
         --  50 + 200 fits and folds; 250 + 200 cannot, and its trap stays.
         Landin.Testing.Check_Equal
           (Item, Kept, 1, "the addition that overflows keeps its trap");
         Landin.Testing.Check
           (Item, Remade > 0, "the addition that fits folds to 250");
      end;
   end Copies_Keep_Their_Checks;

   procedure Failing_Copies_Take_The_Test
     (Item : in out Landin.Testing.Context);
   procedure Failing_Copies_Take_The_Test
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work,
        "odd: atom "
        & "half: (v: u32) -> (r: u32) ! odd = "
        & "fail odd when v % 2 == 1 r = v / 2 end half "
        --  Declares the error and never fails: its call stays.
        & "never: (v: u32) -> (r: u32) ! odd = r = v end never "
        & "twice: (v: u32) -> (r: u32) ! odd = "
        & "r = try half(v) + try never(v) end twice "
        & "public main: () -> (code: i32) = "
        & "code = i32(twice(4) else 0) end main");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Twice : constant IR.Item_Id := Named (Work, "twice");
         Half : constant IR.Item_Id := Named (Work, "half");
         Never : constant IR.Item_Id := Named (Work, "never");
         Tests : constant Natural := Count (Code, Twice, IR.Failure_Test);
         Fails : constant Natural := Count (Code, Twice, IR.Fail);
      begin
         IR.Inlining.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
         Landin.Testing.Check
           (Item, Calls_To (Code, Twice, Half) = 0
              and then IR.Inline_Site_Count (Code, Twice) = 1,
            "the call that can fail is copied at its failure test");
         Landin.Testing.Check_Equal
           (Item, Calls_To (Code, Twice, Never), 1,
            "a routine that never fails stays a call");
         Landin.Testing.Check_Equal
           (Item, Count (Code, Twice, IR.Failure_Test), Tests - 1,
            "the copy's test is the choice its exits make");
         Landin.Testing.Check_Equal
           (Item, Count (Code, Twice, IR.Fail), Fails,
            "the copy's failure is twice's own propagation, unchanged");
      end;
   end Failing_Copies_Take_The_Test;

   procedure Copies_Read_Arguments_In_Place
     (Item : in out Landin.Testing.Context);
   procedure Copies_Read_Arguments_In_Place
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work,
        "pair: type = struct left: u64 right: u64 rows: [6]u64 end pair "
        & "total: (value: pair) -> (sum: u64) = "
        & "sum = value.left + value.rows[5] end total "
        & "public main: () -> (code: i32) = mut p: pair = zeroed "
        & "p.left = 1 q: pair = p "
        --  An address of p could write it while a copy reads it.
        & "seen: ptr mut pair = addr p seen.val.right = 2 "
        & "code = i32(total(q)) + i32(total(p)) end main");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Main : constant IR.Item_Id := Named (Work, "main");
         Total : constant IR.Item_Id := Named (Work, "total");
         Copies : constant Natural := Count (Code, Main, IR.Copy_Array);
         Read_There : Natural := 0;
      begin
         IR.Inlining.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
         Landin.Testing.Check_Equal
           (Item, Calls_To (Code, Main, Total), 0, "both calls are copied");
         for A in 1 .. IR.Source_Alias_Count (Code, Main) loop
            if IR.Alias_Inlined_Parameter (Code, Main, A) /= IR.No_Slot then
               Read_There := Read_There + 1;
               Landin.Testing.Check
                 (Item, IR.Nth_Source_Alias (Code, Main, A).Binding
                    = IR.Declares
                        (Code, Total,
                         IR.Alias_Inlined_Parameter (Code, Main, A)),
                  "the debugger finds the parameter where it is read");
            end if;
         end loop;
         Landin.Testing.Check_Equal
           (Item, Read_There, 1, "q is read where main keeps it");
         Landin.Testing.Check_Equal
           (Item, Count (Code, Main, IR.Copy_Array), Copies + 1,
            "p, whose address is taken, is copied");
      end;
   end Copies_Read_Arguments_In_Place;

   --  D4542: a by-value aggregate given as the storage an `inout`
   --  parameter names is a carrier.  A routine that writes nothing but
   --  its own frame reads it there, through the parameter's address; one
   --  that calls is given a copy, as its entry would have made.
   procedure Copies_Read_Through_Addresses
     (Item : in out Landin.Testing.Context);
   procedure Copies_Read_Through_Addresses
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work,
        "pair: type = struct left: u64 right: u64 rows: [6]u64 end pair "
        & "total: (value: pair) -> (sum: u64) = "
        & "sum = value.left + value.rows[5] end total "
        & "told: (value: pair) -> (sum: u64) = "
        & "sum = total(value) + value.right end told "
        & "bump: (inout p: pair) -> (sum: u64) = "
        & "p.right = 2 sum = total(p) end bump "
        & "nudge: (inout p: pair) -> (sum: u64) = "
        & "p.right = 3 sum = told(p) end nudge "
        & "public main: () -> (code: i32) = mut p: pair = zeroed "
        & "code = i32(bump(p) + nudge(p)) end main");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Bump : constant IR.Item_Id := Named (Work, "bump");
         Nudge : constant IR.Item_Id := Named (Work, "nudge");
         Bump_Copies : constant Natural := Count (Code, Bump, IR.Copy_Array);
         Nudge_Copies : constant Natural :=
           Count (Code, Nudge, IR.Copy_Array);
      begin
         IR.Inlining.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
         Landin.Testing.Check
           (Item, Calls_To (Code, Bump, Named (Work, "total")) = 0
              and then Calls_To (Code, Nudge, Named (Work, "told")) = 0,
            "a call given an inout parameter's storage is copied");
         Landin.Testing.Check_Equal
           (Item, Count (Code, Bump, IR.Copy_Array), Bump_Copies,
            "total, which writes only its frame, reads p where it is");
         Landin.Testing.Check
           (Item, Count (Code, Nudge, IR.Copy_Array) > Nudge_Copies,
            "told, which calls, is given a copy of p");
      end;
   end Copies_Read_Through_Addresses;

   --  D3216: a routine with a loop is weighed as one without, so fasta's
   --  select_symbol is copied into its caller's loop; D3215: a slice its
   --  caller keeps the address of in an address slot is read in the slot
   --  itself, whose address is then taken nowhere, so simplification
   --  splits it and the copy's parameter alias is described by its pieces
   --  (D3217).
   procedure Copies_Read_Holders_In_Place
     (Item : in out Landin.Testing.Context);
   procedure Copies_Read_Holders_In_Place
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work,
        "count: (values: []u64, limit: u64) -> (n: u64) = n = 0 "
        & "first: usize = 0 "
        & "for at in first..<lenof values do "
        & "if values[at] < limit then inc n end if end for end count "
        & "outer: (values: []u64) -> (s: u64) = s = 0 "
        & "first: usize = 0 "
        & "for k in first..<lenof values do "
        & "s += count(values, values[k]) end for end outer "
        & "public main: () -> (code: i32) = mut a: [4]u64 = zeroed "
        & "a[1] = 3 code = i32(outer(a)) end main");
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Outer : constant IR.Item_Id := Named (Work, "outer");
         Counter : constant IR.Item_Id := Named (Work, "count");
         Addresses : constant Natural :=
           Count (Code, Outer, IR.Storage_Address);
         In_Place, Pieces : Natural := 0;
      begin
         IR.Inlining.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
         Landin.Testing.Check_Equal
           (Item, Calls_To (Code, Outer, Counter), 0,
            "a routine with a loop is copied into its caller's loop");
         Landin.Testing.Check_Equal
           (Item, Count (Code, Outer, IR.Storage_Address), Addresses - 1,
            "the slice's address is taken for the copy no more");
         IR.Simplification.Run
           (Code, Landin.Stages.Target (Work), Opt.Speed);
         for A in 1 .. IR.Source_Alias_Count (Code, Outer) loop
            if IR.Alias_Inlined_Parameter (Code, Outer, A) /= IR.No_Slot
            then
               In_Place := In_Place + 1;
               if IR.Alias_Names_Pieces (Code, Outer, A) then
                  Pieces := Pieces + 1;
               end if;
            end if;
         end loop;
         Landin.Testing.Check_Equal
           (Item, In_Place, 1, "the copied slice is read where outer has it");
         Landin.Testing.Check_Equal
           (Item, Pieces, 1,
            "the slot it is read in is split, and its alias names the pieces");
      end;
   end Copies_Read_Holders_In_Place;

   procedure Growth_Is_Bounded (Item : in out Landin.Testing.Context);
   procedure Growth_Is_Bounded (Item : in out Landin.Testing.Context) is
      Calls : constant := 300;
      Source : Ada.Strings.Unbounded.Unbounded_String :=
        Ada.Strings.Unbounded.To_Unbounded_String
          --  Heavier than the call it replaces, so the budget binds.
          ("step: (x: u64) -> (y: u64) = "
           & "y = ((x *% 3 +% 7) ^ (x >> 5)) *% 5 +% (x & 9) end step "
           & "public main: () -> (code: i32) = mut s: u64 = 1 ");
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      for Index in 1 .. Calls loop
         Ada.Strings.Unbounded.Append (Source, "s = step(s) ");
      end loop;
      --  The one call in a loop, written last.
      Ada.Strings.Unbounded.Append
        (Source, "mut i: u64 = 0 while i < 3 do s = step(s) inc i end while "
         & "code = i32(s & 1) end main");
      Lower (Item, Work, Ada.Strings.Unbounded.To_String (Source));
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Main : constant IR.Item_Id := Named (Work, "main");
         Step : constant IR.Item_Id := Named (Work, "step");
         Budget : constant Natural :=
           Natural'Max (IR.Inlining.Growth_Floor, Weight (Code, Main));
         Each : constant Natural := Weight (Code, Step);
         Copies : Natural;
      begin
         IR.Inlining.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
         Copies := IR.Inline_Site_Count (Code, Main);
         Landin.Testing.Check
           (Item, Each <= IR.Inlining.Body_Bound
              and then (Calls + 1) * Each > Budget,
            "step is light enough to copy and main may not copy them all");
         Landin.Testing.Check
           (Item, Copies > 0 and then Copies < Calls + 1,
            "some calls are copied and some are not");
         Landin.Testing.Check
           (Item, Copies * Each <= Budget,
            "the copies weigh no more than main may grow by");
         Landin.Testing.Check_Equal
           (Item, Calls_To (Code, Main, Step), Calls + 1 - Copies,
            "every call not copied is still a call");
         for V in 1 .. IR.Value_Count (Code, Main) loop
            if IR.Op_Of (Code, Main, IR.Value_Id (V)) = IR.Call then
               Landin.Testing.Check_Equal
                 (Item, IR.Call_Loop_Depth (Code, Main, IR.Value_Id (V)), 0,
                  "the call in the loop is copied first");
            end if;
         end loop;
      end;
   end Growth_Is_Bounded;

   --  D2101: every direct call the inliner considered is in the build
   --  report, copied or kept, with the rule that decided it.
   procedure Report_Names_Each_Call (Item : in out Landin.Testing.Context);
   procedure Report_Names_Each_Call (Item : in out Landin.Testing.Context) is
      package Reports renames Landin.Build_Reports;
      use type Reports.Copy_Reason;
      Source : constant String :=
        "leaf: (x: u32) -> (y: u32) = y = x + 1 end leaf "
        & "big: (x: u32) -> (y: u32) = mut a: u32 = x "
        & Heavy_Body & "y = a end big "
        & "taken: (x: u32) -> (y: u32) = y = x + 2 end taken "
        & "down: (n: u32) -> (r: u32) = r = 0 "
        & "if n > 0 then r = down(n - 1) end if end down "
        & "public main: () -> (code: i32) = kept := taken "
        & "code = i32(leaf(41) + big(1) + taken(1) + kept(1) + down(3)) "
        & "end main";
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Report : Reports.Report;
   begin
      Lower (Item, Work, Source);
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Main : constant IR.Item_Id := Named (Work, "main");
         Down : constant IR.Item_Id := Named (Work, "down");

         function Reason_Of (Caller, Callee : IR.Item_Id)
            return Reports.Copy_Reason;
         function Reason_Of (Caller, Callee : IR.Item_Id)
            return Reports.Copy_Reason is
         begin
            for Index in 1 .. Reports.Copy_Count (Report) loop
               if Reports.Nth_Copy (Report, Index).Caller = Caller
                 and then Reports.Nth_Copy (Report, Index).Callee = Callee
               then
                  return Reports.Nth_Copy (Report, Index).Reason;
               end if;
            end loop;
            raise Program_Error with "no report of the call";
         end Reason_Of;
      begin
         IR.Inlining.Run
           (Code, Landin.Stages.Target (Work), Opt.Speed, Report);
         Landin.Testing.Check
           (Item, Reason_Of (Main, Named (Work, "leaf")) = Reports.Copied
              and then Reason_Of (Main, Down) = Reports.Copied,
            "the copies are reported as copied");
         Landin.Testing.Check
           (Item, Reason_Of (Main, Named (Work, "big")) = Reports.Weight,
            "a routine past the bound is kept for its weight");
         Landin.Testing.Check
           (Item, Reason_Of (Main, Named (Work, "taken")) = Reports.Copied,
            "a routine whose address is taken is copied (D3196)");
         Landin.Testing.Check
           (Item, Reason_Of (Down, Down) = Reports.Recursive,
            "a routine's call of itself is kept as recursive");
         Landin.Testing.Check
           (Item, Reports.Nth_Copy (Report, 1).Site
                    /= Landin.Provenance.No_Origin,
            "each call is reported with its site");
      end;
      declare
         Sized : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
         Quiet : Reports.Report;
      begin
         Lower (Item, Sized, Source);
         IR.Inlining.Run
           (Landin.Stages.Code (Sized).all, Landin.Stages.Target (Sized),
            Opt.Size, Quiet);
         Landin.Testing.Check_Equal
           (Item, Reports.Copy_Count (Quiet), 0,
            "size considers no call and reports none");
      end;
   end Report_Names_Each_Call;

   --  D3197: a call of a routine that only forwards its parameters to
   --  another is a call of that other, which is what is then copied; a
   --  routine that does anything more is copied as itself.
   procedure Forwarders_Call_Through (Item : in out Landin.Testing.Context);
   procedure Forwarders_Call_Through (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "inner: (x: u32, y: u32) -> (z: u32) = z = x + y end inner "
        & "outer: (a: u32, b: u32) -> (c: u32) = c = inner(b, a) end outer "
        & "around: (a: u32) -> (c: u32) = c = outer(a, a) end around "
        & "more: (a: u32) -> (c: u32) = c = inner(a, 1) end more "
        & "drain: (x: u32) -> none = _ = x end drain "
        & "pass: (x: u32) -> none = drain(x) end pass "
        & "public main: () -> (code: i32) = pass(5) "
        & "code = i32(outer(1, 2) + around(3) + more(4)) end main";
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
   begin
      Lower (Item, Work, Source);
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Main : constant IR.Item_Id := Named (Work, "main");
         Inner : constant IR.Item_Id := Named (Work, "inner");
         Outer : constant IR.Item_Id := Named (Work, "outer");
         More : constant IR.Item_Id := Named (Work, "more");
         Copied : Natural := 0;
      begin
         IR.Inlining.Run (Code, Landin.Stages.Target (Work), Opt.Speed);
         Landin.Testing.Check_Equal
           (Item, Calls_To (Code, Main, Outer), 0,
            "main calls no forwarder");
         for Site in 1 .. IR.Inline_Site_Count (Code, Main) loop
            if IR.Nth_Inline_Site (Code, Main, Site).Callee = Inner
              and then IR.Nth_Inline_Site (Code, Main, Site).Parent = 0
            then
               Copied := Copied + 1;
            end if;
         end loop;
         Landin.Testing.Check_Equal
           (Item, Copied, 2,
            "outer(1, 2) and around(3), a chain of two forwarders, are"
            & " copies of inner");
         Landin.Testing.Check
           (Item, (for some Site in 1 .. IR.Inline_Site_Count (Code, Main)
                     => IR.Nth_Inline_Site (Code, Main, Site).Callee = More),
            "a routine that passes a constant is no forwarder");
         Landin.Testing.Check_Equal
           (Item, Calls_To (Code, Main, Inner), 0,
            "more's copy's call of inner is copied in the next round"
            & " (D4540)");
      end;
      declare
         Sized : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      begin
         Lower (Item, Sized, Source);
         declare
            Code : IR.Unit renames Landin.Stages.Code (Sized).all;
            Main : constant IR.Item_Id := Named (Sized, "main");
         begin
            IR.Inlining.Run (Code, Landin.Stages.Target (Sized), Opt.Size);
            Landin.Testing.Check
              (Item, Calls_To (Code, Main, Named (Sized, "outer")) = 0
                 and then Calls_To (Code, Main, Named (Sized, "inner")) = 2
                 and then Calls_To (Code, Main, Named (Sized, "more")) = 1
                 and then Calls_To (Code, Main, Named (Sized, "pass")) = 0
                 and then Calls_To (Code, Main, Named (Sized, "drain")) = 1
                 and then IR.Inline_Site_Count (Code, Main) = 0,
               "at size a forwarder's caller calls what it forwards to,"
               & " and nothing is copied (D3218)");
         end;
      end;
   end Forwarders_Call_Through;

   --  D4540: a copied body's own calls are copied in the rounds after,
   --  each such copy naming the copy it stands in; a constant reaches
   --  through the chain (D4543); a recursion is not unrolled a round at a
   --  time.
   procedure Copies_Nest_In_Rounds (Item : in out Landin.Testing.Context);
   procedure Copies_Nest_In_Rounds (Item : in out Landin.Testing.Context)
   is
      package Reports renames Landin.Build_Reports;
      use type Reports.Copy_Reason;
      Source : constant String :=
        "leaf: (x: u32) -> (y: u32) = y = x * 3 end leaf "
        & "middle: (x: u32) -> (y: u32) = y = leaf(x % 8) + 1 end middle "
        & "spin: (n: u32) -> (r: u32) = r = 0 "
        & "if n > 0 then r = spin(n - 1) end if end spin "
        & "public main: () -> (code: i32) = "
        & "code = i32(middle(4) + spin(3)) end main";
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_X86_64);
      Report : Reports.Report;
   begin
      Lower (Item, Work, Source);
      declare
         Code : IR.Unit renames Landin.Stages.Code (Work).all;
         Main : constant IR.Item_Id := Named (Work, "main");
         Leaf : constant IR.Item_Id := Named (Work, "leaf");
         Middle : constant IR.Item_Id := Named (Work, "middle");
         Spin : constant IR.Item_Id := Named (Work, "spin");
         Nested : Boolean := False;
         Leaf_Row, Spin_Row : Boolean := False;
         Folded : Boolean := False;
      begin
         IR.Inlining.Run
           (Code, Landin.Stages.Target (Work), Opt.Speed, Report);
         Landin.Testing.Check
           (Item, Calls_To (Code, Main, Middle) = 0
              and then Calls_To (Code, Main, Leaf) = 0,
            "main copies middle and, inside that copy, leaf");
         for Site in 1 .. IR.Inline_Site_Count (Code, Main) loop
            declare
               Copy : constant IR.Inline_Site :=
                 IR.Nth_Inline_Site (Code, Main, Site);
            begin
               if Copy.Callee = Leaf and then Copy.Parent in 1 .. Site - 1
                 and then IR.Nth_Inline_Site (Code, Main, Copy.Parent).Callee
                   = Middle
                 and then IR.Inline_Child_Of (Code, Main, Site, 0)
                   = Copy.Parent
               then
                  Nested := True;
               end if;
            end;
         end loop;
         Landin.Testing.Check
           (Item, Nested, "leaf's copy names middle's copy as its parent");
         for Index in 1 .. Reports.Copy_Count (Report) loop
            declare
               Row : constant Reports.Copy_Decision :=
                 Reports.Nth_Copy (Report, Index);
            begin
               if Row.Caller = Main and then Row.Callee = Leaf
                 and then Row.Within = Middle
                 and then Row.Reason = Reports.Copied
               then
                  Leaf_Row := True;
               elsif Row.Caller = Main and then Row.Callee = Spin
                 and then Row.Within = Spin
                 and then Row.Reason = Reports.Recursive
               then
                  Spin_Row := True;
               end if;
            end;
         end loop;
         Landin.Testing.Check
           (Item, Leaf_Row,
            "the report names the call copied inside middle's copy");
         Landin.Testing.Check
           (Item, Spin_Row and then Calls_To (Code, Main, Spin) = 1,
            "spin's call of itself inside its copy is kept as recursive");
         --  `4 % 8` is folded in middle's copy, stored once to leaf's
         --  copied parameter, and reaches leaf's multiplication there.
         IR.Simplification.Run
           (Code, Landin.Stages.Target (Work), Opt.Speed);
         for V in 1 .. IR.Value_Count (Code, Main) loop
            if IR.Op_Of (Code, Main, IR.Value_Id (V)) = IR.Number
              and then IR.Result_Of (Code, Main, IR.Value_Id (V))
                = Landin.Types.U32
              and then IR.Number_Of (Code, Main, IR.Value_Id (V)) = 13
            then
               Folded := True;
            end if;
         end loop;
         Landin.Testing.Check
           (Item, Folded and then Count (Code, Main, IR.Multiply) = 0
              and then Count (Code, Main, IR.Remainder) = 0,
            "middle(4) folds to 13 through both copies (D4543)");
      end;
   end Copies_Nest_In_Rounds;

   procedure Register (Into : in out Landin.Testing.Registry) is
   begin
      Landin.Testing.Register
        (Into, "ir opt", "inlining copies small calls at speed only",
         Copies_At_Speed_Only'Access);
      Landin.Testing.Register
        (Into, "ir opt", "a forwarder's caller calls what it forwards to",
         Forwarders_Call_Through'Access);
      Landin.Testing.Register
        (Into, "ir opt", "inlined copies keep their checks",
         Copies_Keep_Their_Checks'Access);
      Landin.Testing.Register
        (Into, "ir opt", "inlined failures take the failure test",
         Failing_Copies_Take_The_Test'Access);
      Landin.Testing.Register
        (Into, "ir opt", "inlined copies read arguments in place",
         Copies_Read_Arguments_In_Place'Access);
      Landin.Testing.Register
        (Into, "ir opt", "inlined copies read slices where they are kept",
         Copies_Read_Holders_In_Place'Access);
      Landin.Testing.Register
        (Into, "ir opt", "inlined growth is bounded",
         Growth_Is_Bounded'Access);
      Landin.Testing.Register
        (Into, "ir opt", "the build report says why each call stayed one",
         Report_Names_Each_Call'Access);
      Landin.Testing.Register
        (Into, "ir opt", "copies nest in rounds",
         Copies_Nest_In_Rounds'Access);
      Landin.Testing.Register
        (Into, "ir opt", "inlined copies read through an inout's address",
         Copies_Read_Through_Addresses'Access);
   end Register;
end Landin.Tests.IR_Inlining_Suite;
