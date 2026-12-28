with Landin.Stages.Folding;
with Landin.Types;
with Landin.Syntax.Forest;

procedure Landin.Stages.Show_Constants
  (Work : aliased in out Compilation;
   Put  : not null access procedure (Ch : Character))
is
   package X renames Landin.Syntax;
   package T renames Landin.Types;
   package R renames Landin.Resolution;
   use type T.Type_Kind;
   use type X.Node_Kind;
   Data : R.Table renames Meanings (Work).all;
   Checked : Landin.Checking.Table renames Types (Work).all;

   function Snapshot (Id : Landin.Source.Source_Id)
     return Landin.Source.Snapshot_Reference is (Source (Work, Id));
   function Tree (Id : Landin.Source.Source_Id)
     return not null access constant X.Tree
     is (X.Forest.Tree_Of (Trees (Work).all, Id));
   --  Calls in these probes are scalar conversions only.
   function Conversion (Unit : X.Tree; Node : X.Node_Id)
     return T.Type_Kind is (Checked.Type_Of (Unit, Node));
   function Offset (Unit : X.Tree; Node : X.Node_Id)
     return Boolean is (Checked.Type_Of (Unit, Node) = T.Usize);
   function Unsupported (Unit : X.Tree; Node : X.Node_Id)
     return T.Magnitude;
   function Unsupported (Unit : X.Tree; Node : X.Node_Id)
     return T.Magnitude is
      pragma Unreferenced (Unit, Node);
   begin
      return (raise Program_Error);
   end Unsupported;
   function No_Special (Unit : X.Tree; Node : X.Node_Id)
     return T.Type_Kind;
   function No_Special (Unit : X.Tree; Node : X.Node_Id)
     return T.Type_Kind is
      pragma Unreferenced (Unit, Node);
   begin
      return (T.Ill_Typed);
   end No_Special;
   --  Cycles have already failed checking.
   function Ready (Id : R.Declaration_Id) return Boolean;
   function Ready (Id : R.Declaration_Id) return Boolean is
      pragma Unreferenced (Id);
   begin
      return (True);
   end Ready;
   procedure Leave (Id : R.Declaration_Id) is null;
   function Runtime return Boolean is (False);

   package Values is new Landin.Stages.Folding
     (Types (Work), Meanings (Work), Target (Work), Configurations (Work),
      Snapshot, Tree, Conversion, Unsupported, No_Special, Unsupported,
      Ready, Leave, Ready, Runtime, Offset);
begin
   for I in 1 .. Data.Declaration_Count loop
      declare
         Id : constant R.Declaration_Id := R.Declaration_Id (I);
         Unit : X.Tree renames Tree (Data.Source_Of (Id)).all;
         Node : constant X.Node_Id := Data.Node_Of (Id);
         Value : T.Integer_Value;
         Known, Overflowed : Boolean;
      begin
         if Data.Sort_Of (Id) in R.Module_Binding
           and then Checked.Type_Of (Id) in T.Integer_Name | T.Bool
         then
            Values.Fold_Wide
              (Unit, X.Value_Of (Unit, Node), 0, Value, Known, Overflowed);
            --  The scalar folder handles named arrays and literals.
            --  A selected field also has a checked length, even though
            --  its value is not a scalar constant.
            if not Known and then not Overflowed
              and then X.Kind (Unit, X.Value_Of (Unit, Node)) = X.Len_Of
            then
               declare
                  Asked : constant X.Node_Id :=
                    X.Operand_Of (Unit, X.Value_Of (Unit, Node));
               begin
                  if Checked.Type_Of (Unit, Asked) = T.Fixed_Array then
                     Value := (T.Pattern (Checked.Array_Length (Unit, Asked)),
                               False);
                     Known := True;
                  end if;
               end;
            end if;
            if not Known or else Overflowed then
               raise Program_Error with "expected a folded module value";
            end if;
            declare
               Line : constant String := Natural'Image (I)
                 & Natural'Image (Boolean'Pos (Value.Negative))
                 & T.Pattern'Image (Value.Absolute);
            begin
               for Ch of Line
               loop
                  Put (Ch);
               end loop;
            end;
            Put (ASCII.LF);
         end if;
      end;
   end loop;
end Landin.Stages.Show_Constants;
