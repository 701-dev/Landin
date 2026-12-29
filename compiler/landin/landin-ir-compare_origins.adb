with Landin.IR.Origins;

procedure Landin.IR.Compare_Origins
  (Into : Unit;
   Number : not null access procedure (N : Natural);
   Put : not null access procedure (Ch : Character))
is
   procedure Show
     (Position : Positive; Retained, Private_Frame, Conflict,
      Overflow : Boolean; Sources : Origins.Root_List);

   procedure Show
     (Position : Positive; Retained, Private_Frame, Conflict,
      Overflow : Boolean; Sources : Origins.Root_List) is
   begin
      Number (28);
      Number (Position);
      Number (Boolean'Pos (Retained));
      Number (Boolean'Pos (Private_Frame));
      Number (Boolean'Pos (Conflict));
      Number (Boolean'Pos (Overflow));
      for Root of Sources loop
         Number (Root);
      end loop;
      Put (ASCII.LF);
   end Show;

   Flags : constant Origins.Flag_Vectors.Vector :=
     Origins.Fenced (Into, Show'Access);
begin
   for S in 1 .. Natural (Flags.Length) loop
      Number (29);
      Number (S);
      Number (Boolean'Pos (Flags.Element (S)));
      Put (ASCII.LF);
   end loop;
end Landin.IR.Compare_Origins;
