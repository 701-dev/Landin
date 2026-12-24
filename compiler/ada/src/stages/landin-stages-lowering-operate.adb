--  Arithmetic on the two words of a wide integer. All carries, signs and
--  masks below are u64. Only the final comparison produces a bool.
separate (Landin.Stages.Lowering)
function Operate
  (Unit : not null access IR.Unit;
   Filling : IR.Item_Id;
   Current : in out IR.Block_Id;
   Scope : Res.Scope_Id;
   Site : Landin.Provenance.Origin;
   Op : IR.Opcode;
   Left, Right : Wide_Value;
   Source, Target : Ty.Scalar_Name) return Wide_Value
is
   subtype Word is IR.Value_Id;
   subtype Pair is Wide_Value;
   Signed : constant Boolean := Source = Ty.I128;
   Checked : constant Boolean := not IR.In_Unchecked (Unit.all, Filling);

   function N (Value : Ty.Magnitude) return Word
     is (IR.Emit_Number (Unit.all, Filling, Ty.U64, Value, False, Site));
   function Binary (Code : IR.Binary_Kind; A, B : Word) return Word
     is (IR.Emit_Binary (Unit.all, Filling, Code, A, B, Ty.U64, Site));
   function Plus (A, B : Word) return Word
     is (Binary (IR.Wrapping_Add, A, B));
   function Minus (A, B : Word) return Word
     is (Binary (IR.Wrapping_Subtract, A, B));
   function Times (A, B : Word) return Word
     is (Binary (IR.Wrapping_Multiply, A, B));
   function Both (A, B : Word) return Word is (Binary (IR.Bitwise_And, A, B));
   function Either (A, B : Word) return Word is (Binary (IR.Bitwise_Or, A, B));
   function Flip (A, B : Word) return Word is (Binary (IR.Bitwise_Xor, A, B));
   function Shl (A, B : Word) return Word is (Binary (IR.Shift_Left, A, B));
   function Shr (A, B : Word) return Word is (Binary (IR.Shift_Right, A, B));
   function Top (A : Word) return Word is (Shr (A, N (63)));
   function Sign (A : Pair) return Word
     is (if Signed then Top (A.Hi) else N (0));
   function Mask (Bit : Word) return Word is (Minus (N (0), Bit));
   function Convert (A : Word; Into : Ty.Scalar_Name) return Word
     is (IR.Emit_Conversion (Unit.all, Filling, A, Into, Site));
   function Test (Code : IR.Binary_Kind; A, B : Word) return Word
     is (IR.Emit_Binary (Unit.all, Filling, Code, A, B, Ty.Bool, Site));
   function Less (A, B : Word) return Word
     is (Convert (Test (IR.Less_Than, A, B), Ty.U64));
   function Equal (A, B : Word) return Word
     is (Convert (Test (IR.Equal_To, A, B), Ty.U64));
   function Less (A, B : Pair) return Word
     is (declare
            Smaller : constant Word := Less (A.Hi, B.Hi);
            Same : constant Word := Equal (A.Hi, B.Hi);
            Tie_Break : constant Word := Less (A.Lo, B.Lo);
         begin Either (Smaller, Both (Same, Tie_Break)));
   function Nonzero (A : Word) return Word is (Less (N (0), A));
   function Different (A, B : Pair) return Word
     is (declare
            Hi : constant Word := Flip (A.Hi, B.Hi);
         begin Either (Hi, Flip (A.Lo, B.Lo)));
   function Scalar (A : Word) return Pair is ((A, IR.No_Value));
   function Repeat_Word (Value : Word) return Pair is ((Value, Value));
   function Zero return Pair is (Repeat_Word (N (0)));

   --  A check is retained for its trap even when its value is unused.
   --  The caller omits only the checks [1120] makes removable.
   procedure Require_Zero (A : Word);

   procedure Require_Zero (A : Word) is
      Ignored : constant Word := IR.Emit_Range_Check
        (Unit.all, Filling, A, Ty.U64, 0, 0, Site);
      pragma Unreferenced (Ignored);
   begin
      null;
   end Require_Zero;

   function Sum (A, B : Pair; Subtract : Boolean) return Pair;

   function Sum (A, B : Pair; Subtract : Boolean) return Pair is
      Lo : constant Word :=
        (if Subtract then Minus (A.Lo, B.Lo) else Plus (A.Lo, B.Lo));
      Hi : constant Word :=
        (if Subtract then Minus (A.Hi, B.Hi) else Plus (A.Hi, B.Hi));
   begin
      if Subtract then
         return (Lo, Minus (Hi, Less (A.Lo, B.Lo)));
      end if;
      return (Lo, Plus (Hi, Less (Lo, A.Lo)));
   end Sum;

   function Negate_If (A : Pair; Bit : Word) return Pair;

   function Negate_If (A : Pair; Bit : Word) return Pair is
      M : constant Word := Mask (Bit);
      Lo : constant Word := Flip (A.Lo, M);
      Hi : constant Word := Flip (A.Hi, M);
   begin
      return Sum ((Lo, Hi), (Bit, N (0)), False);
   end Negate_If;

   function Add (A, B : Pair) return Pair;

   function Add (A, B : Pair) return Pair is
      Sub : constant Boolean := Op /= IR.Add and then Op /= IR.Wrapping_Add;
      Result : constant Pair := Sum (A, B, Sub);
   begin
      if Checked and then Op in IR.Add | IR.Subtract | IR.Negation then
         if Signed then
            --  Addition can overflow only for equal signs, subtraction
            --  only for opposite signs. The answer then changes sign.
            declare
               Changed : constant Word := Flip (A.Hi, Result.Hi);
               Other : constant Word :=
                 (if Sub then Flip (A.Hi, B.Hi) else Flip (B.Hi, Result.Hi));
            begin
               Require_Zero (Top (Both (Changed, Other)));
            end;
         else
            Require_Zero (if Sub then Less (A, B) else Less (Result, A));
         end if;
      end if;
      return Result;
   end Add;

   function Compare return Word;

   function Compare return Word is
      A : Pair := Left;
      B : Pair := Right;
      Z : constant Word := N (0);
   begin
      if Op in IR.Equal_To | IR.Not_Equal_To then
         return Test (Op, Different (A, B), Z);
      end if;
      if Signed then
         A.Hi := Flip (A.Hi, N (2 ** 63));
         B.Hi := Flip (B.Hi, N (2 ** 63));
      end if;
      return Test
        ((if Op in IR.Less_Than | IR.Greater_Than then IR.Not_Equal_To
          else IR.Equal_To),
         (if Op in IR.Less_Than | IR.Greater_Or_Equal then Less (A, B)
          else Less (A => B, B => A)), Z);
   end Compare;

   function Shift return Pair;

   function Shift return Pair is
      K : constant Word := Right.Lo;
      --  A u64 shift by 64 or more yields zero. Exactly one of K and
      --  K - 64 can be in range. The cross-word contribution vanishes
      --  at zero and takes the whole word at 64.
      Back : constant Word := Minus (N (64), K);
      Past : constant Word := Minus (K, N (64));
      Keep : constant Word := Mask (Equal (Right.Hi, N (0)));
      A : constant Word := Both (Left.Lo, Keep);
      B : constant Word := Both (Left.Hi, Keep);
      Lo, Hi, Fill, In_Range, Cross : Word;
   begin
      if Signed then
         Require_Zero (Sign (Right));
      end if;
      if Op = IR.Shift_Left then
         Lo := Shl (A, K);
         Hi := Shl (B, K);
         Cross := Shr (A, Back);
         Hi := Either (Hi, Either (Cross, Shl (A, Past)));
      else
         Fill := (if Signed then Mask (Top (B)) else N (0));
         In_Range := Mask (Less (K, N (128)));
         Lo := Shr (A, K);
         Lo := Either (Lo, Shl (B, Back));
         Lo := Either (Lo, Shr (B, Past));
         Lo := Either (Lo, Shl (Fill, Minus (N (128), K)));
         Lo := Both (Lo, In_Range);
         Hi := Shr (B, K);
         Hi := Either (Hi, Shl (Fill, Back));
         Hi := Either (Hi, Both (Fill, Mask (Less (N (63), K))));
         Hi := Both (Hi, In_Range);
      end if;
      return (Lo, Hi);
   end Shift;

   --  Combine four 32-bit partial products. The first middle sum has
   --  at most a 32-bit carry from the low product. Retaining just its
   --  low 32 bits for the second sum keeps both within one u64.
   function Product (A, B : Word) return Pair;

   function Product (A, B : Word) return Pair is
      function Bottom (X : Word) return Word
        is (Both (X, N (2 ** 32 - 1)));
      function Upper (X : Word) return Word is (Shr (X, N (32)));
      X : constant Word := Bottom (A);
      Y : constant Word := Bottom (B);
      U : constant Word := Upper (A);
      V : constant Word := Upper (B);
      Base : constant Word := Times (X, Y);
      Cross_1 : constant Word := Times (U, Y);
      First : constant Word := Plus (Cross_1, Upper (Base));
      Cross_2 : constant Word := Times (X, V);
      Last : constant Word := Plus (Cross_2, Bottom (First));
      Carry : constant Word := Upper (First);
      Carries : constant Word := Plus (Carry, Upper (Last));
      Hi : constant Word := Plus (Times (U, V), Carries);
      --  The low word is the wrapping u64 product, one instruction on a
      --  64-bit target; the partial products remain for the high word,
      --  which simplification forms as one high multiply where the
      --  target has it (D4820).  Made after it, so that x86-64 takes the
      --  low half that multiply leaves (D5340, D7883).
      Lo : constant Word := Times (A, B);
   begin
      return (Lo, Hi);
   end Product;

   function Multiply return Pair;

   function Multiply return Pair is
      Check : constant Boolean := Checked and then Op = IR.Multiply;
      A : Pair := Left;
      B : Pair := Right;
      Negative : Word := IR.No_Value;
      Result, Limit : Pair;
      First_Sign, Second_Sign, Upper_Nonzero : Word;
   begin
      if Signed and then Check then
         First_Sign := Sign (A);
         Second_Sign := Sign (B);
         Negative := Flip (First_Sign, Second_Sign);
         A := Negate_If (A, First_Sign);
         B := Negate_If (B, Second_Sign);
      end if;
      Result := Product (A.Lo, B.Lo);
      if not Check then
         Result.Hi := Plus (Result.Hi, Times (A.Lo, B.Hi));
         Result.Hi := Plus (Result.Hi, Times (A.Hi, B.Lo));
         return Result;
      end if;
      --  The high-high term must vanish, and neither cross product
      --  nor either addition may carry past bit 127.
      Upper_Nonzero := Nonzero (A.Hi);
      Require_Zero (Both (Upper_Nonzero, Nonzero (B.Hi)));
      for First in Boolean loop
         declare
            Cross : constant Pair :=
              (if First then Product (A.Lo, B.Hi) else Product (A.Hi, B.Lo));
            Total : constant Word := Plus (Result.Hi, Cross.Lo);
         begin
            Require_Zero (Either (Cross.Hi, Less (Total, Result.Hi)));
            Result.Hi := Total;
         end;
      end loop;
      if Signed then
         --  A negative product may reach exactly 2**127.
         Limit.Lo := Minus (Negative, N (1));
         Limit.Hi := Plus (N (2 ** 63 - 1), Negative);
         Require_Zero (Less (Limit, Result));
         Result := Negate_If (Result, Negative);
      end if;
      return Result;
   end Multiply;

   function Divide return Pair;

   function Divide return Pair is
      function Slot return IR.Slot_Id
        is (IR.Add_Slot (Unit.all, Filling, Ty.U64, Res.No_Declaration, Site));
      function Read (Id : IR.Slot_Id) return Word
        is (IR.Emit_Load (Unit.all, Filling, Id, Site));
      procedure Save (Id : IR.Slot_Id; Value : Word);

      procedure Save (Id : IR.Slot_Id; Value : Word) is
      begin
         IR.Emit_Store (Unit.all, Filling, Id, Value, Site);
      end Save;

      function Read (Lo, Hi : IR.Slot_Id) return Pair
        is (declare
               Lower : constant Word := Read (Lo);
               Upper : constant Word := Read (Hi);
            begin (Lower, Upper));

      Q_Lo : constant IR.Slot_Id := Slot;
      Q_Hi : constant IR.Slot_Id := Slot;
      R_Lo : constant IR.Slot_Id := Slot;
      R_Hi : constant IR.Slot_Id := Slot;
      D_Lo : constant IR.Slot_Id := Slot;
      D_Hi : constant IR.Slot_Id := Slot;
      Count : constant IR.Slot_Id := Slot;
      Negative : constant IR.Slot_Id := Slot;
      Step : constant IR.Block_Id := IR.Add_Block
        (Unit.all, Filling, Scope, Site);
      Done : constant IR.Block_Id := IR.Add_Block
        (Unit.all, Filling, Scope, Site);
      Q : Pair := Left;
      D : Pair := Right;
      R : Pair;
      Take, M, Next, One, Carry, Old : Word;
      Z : constant Word := N (0);
   begin
      Require_Zero (Equal (Either (D.Lo, D.Hi), Z));
      if Signed then
         declare
            Q_Sign : constant Word := Sign (Q);
            D_Sign : constant Word := Sign (D);
         begin
            if Op = IR.Divide then
               declare
                  Not_Min : constant Word := Different (Q, (Z, N (2 ** 63)));
                  Minus_One : constant Pair :=
                    Repeat_Word (N (Ty.Magnitude'Last));
               begin
                  Require_Zero
                    (Equal (Either (Not_Min, Different (D, Minus_One)), Z));
               end;
               Save (Negative, Flip (Q_Sign, D_Sign));
            else
               Save (Negative, Q_Sign);
            end if;
            Q := Negate_If (Q, Q_Sign);
            D := Negate_If (D, D_Sign);
         end;
      end if;
      Save (Q_Lo, Q.Lo);
      Save (Q_Hi, Q.Hi);
      Save (D_Lo, D.Lo);
      Save (D_Hi, D.Hi);
      Save (R_Lo, N (0));
      Save (R_Hi, N (0));
      Save (Count, N (128));
      IR.Emit_Jump (Unit.all, Filling, Step, Site);
      IR.Leave_Block (Unit.all, Filling);
      IR.Enter (Unit.all, Filling, Step);

      --  Restoring division. Q initially holds the dividend. Each turn
      --  brings down its next bit and replaces it at the other end with
      --  a quotient bit. The prefix seen so far fits in 128 bits, hence
      --  the partial remainder fits even before subtraction.
      Q := Read (Q_Lo, Q_Hi);
      R := Read (R_Lo, R_Hi);
      D := Read (D_Lo, D_Hi);
      One := N (1);
      Carry := Top (R.Lo);
      R.Hi := Either (Shl (R.Hi, One), Carry);
      Carry := Top (Q.Hi);
      R.Lo := Either (Shl (R.Lo, One), Carry);
      Take := Flip (Less (R, D), One);
      M := Mask (Take);
      D.Lo := Both (D.Lo, M);
      D.Hi := Both (D.Hi, M);
      R := Sum (R, D, True);
      Save (R_Lo, R.Lo);
      Save (R_Hi, R.Hi);
      Save (Q_Lo, Either (Shl (Q.Lo, One), Take));
      Carry := Top (Q.Lo);
      Save (Q_Hi, Either (Shl (Q.Hi, One), Carry));
      Old := Read (Count);
      Next := Minus (Old, One);
      Save (Count, Next);
      IR.Emit_Branch
        (Unit.all, Filling, Test (IR.Not_Equal_To, Next, N (0)),
         Step, Done, Site);
      IR.Leave_Block (Unit.all, Filling);
      IR.Enter (Unit.all, Filling, Done);
      Current := Done;
      Q := (if Op = IR.Divide then Read (Q_Lo, Q_Hi)
            else Read (R_Lo, R_Hi));
      return (if Signed then Negate_If (Q, Read (Negative)) else Q);
   end Divide;

   function Conversion return Pair;

   function Conversion return Pair is
      X : Word := Left.Lo;
      Hi : constant Word := Left.Hi;
      Sign_Bit : Word;
   begin
      if not Ty.Is_Wide (Source) then
         if Source in Ty.Integer_Name and then Ty.Is_Signed (Source)
           and then Target = Ty.I128
         then
            --  Extract the low 63 bits before converting to unsigned.
            X := Convert (X, Ty.I64);
            Sign_Bit := Convert
              (Test (IR.Less_Than, X, IR.Emit_Number
                 (Unit.all, Filling, Ty.I64, 0, False, Site)), Ty.U64);
            X := IR.Emit_Binary
              (Unit.all, Filling, IR.Bitwise_And, X, IR.Emit_Number
                 (Unit.all, Filling, Ty.I64, 2 ** 63 - 1, False, Site),
               Ty.I64, Site);
            X := Convert (X, Ty.U64);
            X := Either (X, Shl (Sign_Bit, N (63)));
            return (X, Mask (Sign_Bit));
         elsif Source in Ty.Integer_Name and then Ty.Is_Signed (Source)
           and then not Checked
         then
            --  Even an unchecked widening extends the source sign.
            X := Convert (X, Ty.I64);
            X := Convert (X, Ty.U64);
            return (X, Mask (Top (X)));
         end if;
         X := Convert (X, Ty.U64);
         return (X, N (0));
      elsif Ty.Is_Wide (Target) then
         if Checked and then Target /= Source then
            Require_Zero (Top (Hi));
         end if;
         return Left;
      elsif Target in Ty.Integer_Name and then Ty.Is_Signed (Target) then
         if Checked then
            if Signed then
               Require_Zero (Flip (Hi, Mask (Top (X))));
            else
               Require_Zero (Either (Hi, Top (X)));
            end if;
         end if;
         --  Reconstruct the signed word without converting an out-of-
         --  range unsigned magnitude. The last conversion checks any
         --  additional narrowing to the destination width.
         Sign_Bit := Convert (Top (X), Ty.I64);
         X := Convert (Both (X, N (2 ** 63 - 1)), Ty.I64);
         X := IR.Emit_Binary
           (Unit.all, Filling, IR.Wrapping_Add, X,
            IR.Emit_Binary
              (Unit.all, Filling, IR.Wrapping_Multiply, Sign_Bit,
               IR.Emit_Number
                 (Unit.all, Filling, Ty.I64, 2 ** 63, True, Site),
               Ty.I64, Site),
            Ty.I64, Site);
         return Scalar (Convert (X, Target));
      end if;
      if Checked or else Target = Ty.Bool then
         Require_Zero (Hi);
      end if;
      return Scalar (Convert (X, Target));
   end Conversion;

begin
   case Op is
      when IR.Conversion =>
         return Conversion;
      when IR.Equal_To .. IR.Greater_Or_Equal =>
         return Scalar (Compare);
      when IR.Add | IR.Subtract | IR.Wrapping_Add | IR.Wrapping_Subtract =>
         return Add (Left, Right);
      when IR.Negation =>
         return Add (Zero, Left);
      when IR.Multiply | IR.Wrapping_Multiply =>
         return Multiply;
      when IR.Divide | IR.Remainder =>
         return Divide;
      when IR.Shift_Left | IR.Shift_Right =>
         return Shift;
      when IR.Bitwise_And | IR.Bitwise_Or | IR.Bitwise_Xor =>
         declare
            Lo : constant Word := Binary (Op, Left.Lo, Right.Lo);
         begin
            return (Lo, Binary (Op, Left.Hi, Right.Hi));
         end;
      when IR.Complement =>
         declare
            All_Ones : constant Word := N (Ty.Magnitude'Last);
            Lo : constant Word := Flip (Left.Lo, All_Ones);
         begin
            return (Lo, Flip (Left.Hi, All_Ones));
         end;
      when others =>
         raise Landin.Compiler_Defect with "unexpected wide operator";
   end case;
end Operate;
