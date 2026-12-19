with Landin.IR.Control_Flow;

package body Landin.IR.Rewriting is
   use type Ada.Containers.Count_Type;

   procedure Compact (Into : in out Unit; Keep : Keep_Vectors.Vector) is
   begin
      Compact (Into, Keep, Addition_Vectors.Empty_Vector);
   end Compact;

   procedure Compact_In_Place
     (Into : in out Unit; Keep : Keep_Vectors.Vector);
   procedure Compact_In_Place
     (Into : in out Unit; Keep : Keep_Vectors.Vector)
   is
      Args : Value_Ref_Vectors.Vector;
      Write_Block : Natural := 0;
      Write_Code : Natural := 0;
      Write_Asm : Natural := 0;
   begin
      Args.Reserve_Capacity (Into.Operands.Length);
      for I in 1 .. Item_Count (Into) loop
         declare
            Item : constant Item_Id := Item_Id (I);
            Old : constant Item_Record := Into.Items (I);
            Held : Item_Record := Old;
            Graph : constant Control_Flow.Graph :=
              Control_Flow.Make (Into, Item);
            Block_Map : array (1 .. Old.Blocks.Count) of Block_Id :=
              [others => No_Block];
            Value_Map : array (1 .. Old.Values.Count) of Value_Id :=
              [others => No_Value];

            function Mapped (Before : Value_Id) return Value_Id;
            function Mapped (Before : Value_Id) return Value_Id is
               After : constant Value_Id :=
                 (if Before = No_Value
                    or else Natural (Before) > Value_Map'Last
                  then No_Value
                  else Value_Map (Positive (Before)));
            begin
               if After = No_Value then
                  raise Landin.Compiler_Defect with
                    "rewrite discarded a retained operand";
               end if;
               return After;
            end Mapped;
         begin
            Held.Blocks := (First => Write_Block, Count => 0);
            Held.Values := (First => Write_Code, Count => 0);
            for B in Block_Map'Range loop
               if Control_Flow.Is_Reachable (Graph, Block_Id (B)) then
                  Write_Block := Write_Block + 1;
                  Held.Blocks.Count := Held.Blocks.Count + 1;
                  Block_Map (B) := Block_Id (Held.Blocks.Count);
                  if Write_Block /= Old.Blocks.First + B then
                     Into.Blocks (Write_Block) :=
                       Into.Blocks (Old.Blocks.First + B);
                  end if;
                  Into.Blocks (Write_Block).First_Value := 0;
                  Into.Blocks (Write_Block).Values := 0;
               end if;
            end loop;
            for V in 1 .. Old.Values.Count loop
               declare
                  Read_At : constant Positive := Old.Values.First + V;
                  Old_Block : constant Block_Id :=
                    Into.Code.Constant_Reference (Read_At).In_Block;
                  New_Block : constant Block_Id :=
                    Block_Map (Positive (Old_Block));
               begin
                  if New_Block /= No_Block and then Keep (Read_At) then
                     Write_Code := Write_Code + 1;
                     Held.Values.Count := Held.Values.Count + 1;
                     Value_Map (V) := Value_Id (Held.Values.Count);
                     if Write_Code /= Read_At then
                        Into.Code (Write_Code) := Into.Code (Read_At);
                     end if;
                     declare
                        Now : constant Code_Vectors.Reference_Type :=
                          Into.Code.Reference (Write_Code);
                        Old_First_Arg : constant Natural := Now.First_Arg;
                        Old_Asm_First : constant Natural :=
                          Now.Assembly_Run.First;
                        At_Block : constant Positive :=
                          Held.Blocks.First + Positive (New_Block);
                     begin
                        Now.In_Block := New_Block;
                        Now.First_Arg := Natural (Args.Length);
                        for A in 1 .. Now.Args loop
                           Args.Append
                             (Mapped (Into.Operands (Old_First_Arg + A)));
                        end loop;
                        Now.Assembly_Run.First := Write_Asm;
                        for A in 1 .. Now.Assembly_Run.Count loop
                           Write_Asm := Write_Asm + 1;
                           if Write_Asm /= Old_Asm_First + A then
                              Into.Assembly_Operands (Write_Asm) :=
                                Into.Assembly_Operands (Old_Asm_First + A);
                           end if;
                        end loop;
                        if Now.Op in Jump | Branch then
                           Now.Target := Block_Map (Positive (Now.Target));
                           if Now.Op = Branch then
                              Now.Alternative :=
                                Block_Map (Positive (Now.Alternative));
                           end if;
                        end if;
                        if Into.Blocks (At_Block).Values = 0 then
                           Into.Blocks (At_Block).First_Value :=
                             Write_Code - 1;
                        end if;
                        Into.Blocks (At_Block).Values :=
                          Into.Blocks (At_Block).Values + 1;
                     end;
                  end if;
               end;
            end loop;
            Into.Items (I) := Held;
         end;
      end loop;
      Into.Code.Set_Length (Ada.Containers.Count_Type (Write_Code));
      Into.Blocks.Set_Length (Ada.Containers.Count_Type (Write_Block));
      Into.Assembly_Operands.Set_Length
        (Ada.Containers.Count_Type (Write_Asm));
      Into.Operands.Move (Args);
   end Compact_In_Place;

   procedure Compact
     (Into : in out Unit;
      Keep : Keep_Vectors.Vector;
      Additions : Addition_Vectors.Vector)
   is
      Code : Code_Vectors.Vector;
      Args : Value_Ref_Vectors.Vector;
      Assembled : Assembly_Operand_Vectors.Vector;
      Blocks : Block_Vectors.Vector;
      Next_Addition : Positive := 1;
   begin
      if Natural (Keep.Length) /= Natural (Into.Code.Length) then
         raise Landin.Compiler_Defect with "invalid rewrite retention map";
      end if;
      if Additions.Is_Empty then
         Compact_In_Place (Into, Keep);
         return;
      end if;
      Code.Reserve_Capacity (Into.Code.Length + Additions.Length);
      Args.Reserve_Capacity (Into.Operands.Length + 2 * Additions.Length);
      Assembled.Reserve_Capacity (Into.Assembly_Operands.Length);
      Blocks.Reserve_Capacity (Into.Blocks.Length);
      for I in 1 .. Item_Count (Into) loop
         declare
            Item : constant Item_Id := Item_Id (I);
            Old : constant Item_Record := Into.Items (I);
            Held : Item_Record := Old;
            Graph : constant Control_Flow.Graph :=
              Control_Flow.Make (Into, Item);
            Block_Map : array (1 .. Old.Blocks.Count) of Block_Id :=
              [others => No_Block];
            Last_Code : constant Natural := Old.Values.First
              + Old.Values.Count;
            First_Addition : constant Positive := Next_Addition;
            Added : Natural := 0;
         begin
            while First_Addition + Added <= Natural (Additions.Length)
              and then Additions (First_Addition + Added).Before <= Last_Code
            loop
               if Additions (First_Addition + Added).Before
                 <= Old.Values.First
               then
                  raise Landin.Compiler_Defect with
                    "rewrite additions out of order";
               end if;
               Added := Added + 1;
            end loop;
            Next_Addition := First_Addition + Added;
            declare
               Value_Map : array (1 .. Old.Values.Count + Added) of Value_Id :=
                 [others => No_Value];
               Cursor : Positive := First_Addition;

               procedure Place (Now : Instruction);
               procedure Place (Now : Instruction) is
                  At_Block : constant Positive := Held.Blocks.First
                    + Positive (Now.In_Block);
               begin
                  if Blocks (At_Block).Values = 0 then
                     Blocks (At_Block).First_Value := Natural (Code.Length);
                  end if;
                  Blocks (At_Block).Values := Blocks (At_Block).Values + 1;
                  Code.Append (Now);
               end Place;

               function Mapped (Before : Value_Id) return Value_Id;
               function Mapped (Before : Value_Id) return Value_Id is
                  After : constant Value_Id :=
                    (if Before = No_Value
                       or else Natural (Before) > Value_Map'Last
                     then No_Value
                     else Value_Map (Positive (Before)));
               begin
                  if After = No_Value then
                     raise Landin.Compiler_Defect with
                       "rewrite discarded a retained operand";
                  end if;
                  return After;
               end Mapped;
            begin
               Held.Blocks := (First => Natural (Blocks.Length), Count => 0);
               Held.Values := (First => Natural (Code.Length), Count => 0);
               for B in Block_Map'Range loop
                  if Control_Flow.Is_Reachable (Graph, Block_Id (B)) then
                     declare
                        Block : Block_Record := Into.Blocks
                          (Old.Blocks.First + B);
                     begin
                        Held.Blocks.Count := Held.Blocks.Count + 1;
                        Block_Map (B) := Block_Id (Held.Blocks.Count);
                        Block.First_Value := 0;
                        Block.Values := 0;
                        Blocks.Append (Block);
                     end;
                  end if;
               end loop;
               for V in 1 .. Old.Values.Count loop
                  declare
                     Was : constant Code_Vectors.Constant_Reference_Type :=
                       Into.Code.Constant_Reference (Old.Values.First + V);
                  begin
                     while Cursor < First_Addition + Added
                       and then Additions (Cursor).Before
                                  = Old.Values.First + V
                     loop
                        declare
                           Made : constant Addition_Vectors
                             .Constant_Reference_Type :=
                             Additions.Constant_Reference (Cursor);
                           Fresh : Instruction := Made.Code;
                        begin
                           if Block_Map (Positive (Was.In_Block)) = No_Block
                             or else not Keep (Old.Values.First + V)
                           then
                              raise Landin.Compiler_Defect with
                                "rewrite addition before a discarded value";
                           end if;
                           Held.Values.Count := Held.Values.Count + 1;
                           Value_Map (Old.Values.Count + 1
                                      + (Cursor - First_Addition)) :=
                             Value_Id (Held.Values.Count);
                           Fresh.In_Block :=
                             Block_Map (Positive (Was.In_Block));
                           Fresh.First_Arg := Natural (Args.Length);
                           for A in 1 .. Fresh.Args loop
                              Args.Append (Mapped (Made.Operands (A)));
                           end loop;
                           Fresh.Assembly_Run :=
                             (First => Natural (Assembled.Length), Count => 0);
                           Place (Fresh);
                        end;
                        Cursor := Cursor + 1;
                     end loop;
                     if Block_Map (Positive (Was.In_Block)) /= No_Block
                       and then Keep (Old.Values.First + V)
                     then
                        declare
                           Now : Instruction := Was;
                        begin
                           Held.Values.Count := Held.Values.Count + 1;
                           Value_Map (V) := Value_Id (Held.Values.Count);
                           Now.In_Block := Block_Map (Positive (Was.In_Block));
                           Now.First_Arg := Natural (Args.Length);
                           for A in 1 .. Was.Args loop
                              Args.Append (Mapped (Into.Operands
                                (Was.First_Arg + A)));
                           end loop;
                           Now.Assembly_Run :=
                             (First => Natural (Assembled.Length),
                              Count => Was.Assembly_Run.Count);
                           for A in 1 .. Was.Assembly_Run.Count loop
                              Assembled.Append
                                (Into.Assembly_Operands
                                   (Was.Assembly_Run.First + A));
                           end loop;
                           if Was.Op in Jump | Branch then
                              Now.Target := Block_Map (Positive (Was.Target));
                              if Was.Op = Branch then
                                 Now.Alternative :=
                                   Block_Map (Positive (Was.Alternative));
                              end if;
                           end if;
                           Place (Now);
                        end;
                     end if;
                  end;
               end loop;
               if Cursor /= First_Addition + Added then
                  raise Landin.Compiler_Defect with
                    "rewrite addition after its item's last value";
               end if;
            end;
            Into.Items (I) := Held;
         end;
      end loop;
      if Next_Addition /= Natural (Additions.Length) + 1 then
         raise Landin.Compiler_Defect with "rewrite addition outside an item";
      end if;
      Into.Code.Move (Code);
      Into.Operands.Move (Args);
      Into.Assembly_Operands.Move (Assembled);
      Into.Blocks.Move (Blocks);
   end Compact;
end Landin.IR.Rewriting;
