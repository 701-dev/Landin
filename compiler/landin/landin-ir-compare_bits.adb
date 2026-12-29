with Landin.IR.Bit_Casts;
with Landin.IR.Identities;
with Landin.IR.Rewriting;
with Landin.IR.Verifier;

procedure Landin.IR.Compare_Bits
  (Into : in out Unit;
   Facts : Landin.Targets.Target_Facts;
   Objective : Landin.Optimization.Objective;
   Prepared : Boolean)
is
   use type Landin.Optimization.Objective;

   --  Build synthetic inputs from the comparison probes.
   --  Bypass scalar spills and the view binding, mark word conversions
   --  unchecked and use constant left shifts as rotation placeholders.
   --  No production pass performs this substitution.
   procedure Prepare;
   procedure Prepare is
      Keep : Rewriting.Keep_Vectors.Vector :=
        Rewriting.Keep_Vectors.To_Vector (True, Into.Code.Length);
   begin
      for I in 1 .. Item_Count (Into) loop
         declare
            R : constant Item_Record := Into.Items.Element (I);
            Saved : Value_Id_Array (1 .. R.Slots.Count) :=
              [others => No_Value];
            Alias : Value_Id_Array (1 .. R.Values.Count);
         begin
            for V in Alias'Range loop
               declare
                  At_Code : constant Positive := R.Values.First + V;
                  C : Instruction := Into.Code.Element (At_Code);
                  S : constant Natural := Natural (C.Slot);
               begin
                  Alias (V) := Value_Id (V);
                  for A in 1 .. C.Args loop
                     declare
                        K : constant Positive := C.First_Arg + A;
                        Old : constant Value_Id := Into.Operands.Element (K);
                     begin
                        Into.Operands.Replace_Element
                          (K, Alias (Positive (Old)));
                     end;
                  end loop;
                  if C.Op = Store then
                     declare
                        Cell : constant Slot_Record :=
                          Into.Slots.Element (R.Slots.First + S);
                        Arg : constant Value_Id :=
                          Into.Operands.Element (C.First_Arg + 1);
                     begin
                        if not Cell.Addressed and then
                          (Natural (Cell.Declaration) = 0 or else
                           Into.Code (R.Values.First + Positive (Arg)).Op
                             = Range_Check)
                        then
                           Saved (S) := Arg;
                           Keep (At_Code) := Natural (Cell.Declaration) /= 0
                             or else (R.Blocks.Count /= 1 and then
                                      Cell.Inlined = 0);
                        end if;
                     end;
                  elsif C.Op = Load and then Saved (S) /= No_Value
                    and then Into.Code
                      (R.Values.First + Positive (Saved (S))).In_Block
                        = C.In_Block
                  then
                     Alias (V) := Saved (S);
                     Keep (At_Code) := False;
                  elsif C.Op = Shift_Left then
                     C.Op := Rotate_Left;
                     Into.Code.Replace_Element (At_Code, C);
                  elsif C.Op = Conversion
                    and then C.Result = Landin.Types.Usize
                  then
                     C.Unchecked := True;
                     Into.Code.Replace_Element (At_Code, C);
                  end if;
               end;
            end loop;
         end;
      end loop;
      Rewriting.Compact (Into, Keep);
   end Prepare;
begin
   Verifier.Verify_Pass (Into, Facts);
   if Prepared then
      Prepare;
      Verifier.Verify_Pass (Into, Facts);
   end if;
   if Objective /= Landin.Optimization.None then
      Bit_Casts.Apply (Into, Facts, Objective);
      Verifier.Verify_Pass (Into, Facts);
      Identities.Apply (Into, Facts);
      Verifier.Verify_Pass (Into, Facts);
   end if;
end Landin.IR.Compare_Bits;
