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
     is (Either (Less (A.Hi, B.Hi),
                 Both (Equal (A.Hi, B.Hi), Less (A.Lo, B.Lo))));
   function Nonzero (A : Word) return Word is (Less (N (0), A));
   function Different (A, B : Pair) return Word
     is (Either (Flip (A.Hi, B.Hi), Flip (A.Lo, B.Lo)));
   function Scalar (A : Word) return Pair is ((A, IR.No_Value));
   function Zero return Pair is ((N (0), N (0)));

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
   begin
      if Subtract then
         return (Lo, Minus (Minus (A.Hi, B.Hi), Less (A.Lo, B.Lo)));
      end if;
      return (Lo, Plus (Plus (A.Hi, B.Hi), Less (Lo, A.Lo)));
   end Sum;

   function Negate_If (A : Pair; Bit : Word) return Pair;

   function Negate_If (A : Pair; Bit : Word) return Pair is
      M : constant Word := Mask (Bit);
   begin
      return Sum ((Flip (A.Lo, M), Flip (A.Hi, M)), (Bit, N (0)), False);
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
            Require_Zero
              (Top (Both (Flip (A.Hi, Result.Hi),
                          (if Sub then Flip (A.Hi, B.Hi)
                           else Flip (B.Hi, Result.Hi)))));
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
   begin
      if Op in IR.Equal_To | IR.Not_Equal_To then
         return Test (Op, Different (A, B), N (0));
      end if;
      if Signed then
         A.Hi := Flip (A.Hi, N (2 ** 63));
         B.Hi := Flip (B.Hi, N (2 ** 63));
      end if;
      return Test
        ((if Op in IR.Less_Than | IR.Greater_Than then IR.Not_Equal_To
          else IR.Equal_To),
         (if Op in IR.Less_Than | IR.Greater_Or_Equal then Less (A, B)
          else Less (A => B, B => A)), N (0));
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
      Fill : Word;
   begin
      if Signed then
         Require_Zero (Sign (Right));
      end if;
      if Op = IR.Shift_Left then
         return (Shl (A, K),
                 Either (Shl (B, K), Either (Shr (A, Back), Shl (A, Past))));
      end if;
      Fill := (if Signed then Mask (Top (B)) else N (0));
      return
        (Either (Either (Shr (A, K), Shl (B, Back)),
                 Either (Shr (B, Past),
                         Both (Shl (Fill, Minus (N (128), K)),
                               Mask (Less (K, N (128)))))),
         Both (Either (Either (Shr (B, K), Shl (Fill, Back)),
                      Both (Fill, Mask (Less (N (63), K)))),
               Mask (Less (K, N (128)))));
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
      First : constant Word := Plus (Times (U, Y), Upper (Base));
      Last : constant Word := Plus (Times (X, V), Bottom (First));
   begin
      return (Either (Bottom (Base), Shl (Last, N (32))),
              Plus (Times (U, V), Plus (Upper (First), Upper (Last))));
   end Product;

   function Multiply return Pair;

   function Multiply return Pair is
      Check : constant Boolean := Checked and then Op = IR.Multiply;
      A : Pair := Left;
      B : Pair := Right;
      Negative : Word := IR.No_Value;
      Result : Pair;
   begin
      if Signed and then Check then
         Negative := Flip (Sign (A), Sign (B));
         A := Negate_If (A, Sign (A));
         B := Negate_If (B, Sign (B));
      end if;
      Result := Product (A.Lo, B.Lo);
      if not Check then
         Result.Hi := Plus
           (Result.Hi, Plus (Times (A.Lo, B.Hi), Times (A.Hi, B.Lo)));
         return Result;
      end if;
      --  The high-high term must vanish, and neither cross product
      --  nor either addition may carry past bit 127.
      Require_Zero (Both (Nonzero (A.Hi), Nonzero (B.Hi)));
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
         Require_Zero
           (Less ((Minus (Negative, N (1)),
                   Plus (N (2 ** 63 - 1), Negative)), Result));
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

      Q_Lo, Q_Hi, R_Lo, R_Hi, D_Lo, D_Hi, Count, Negative :
        constant IR.Slot_Id := Slot;
      Step : constant IR.Block_Id := IR.Add_Block
        (Unit.all, Filling, Scope, Site);
      Done : constant IR.Block_Id := IR.Add_Block
        (Unit.all, Filling, Scope, Site);
      Q : Pair := Left;
      D : Pair := Right;
      R : Pair;
      Take, M, Next : Word;
   begin
      Require_Zero (Equal (Either (D.Lo, D.Hi), N (0)));
      if Signed then
         if Op = IR.Divide then
            Require_Zero
              (Equal (Either
                 (Different (Q, (N (0), N (2 ** 63))),
                  Different (D, (N (Ty.Magnitude'Last),
                                 N (Ty.Magnitude'Last)))), N (0)));
         end if;
         Save (Negative, (if Op = IR.Divide then Flip (Sign (Q), Sign (D))
                          else Sign (Q)));
         Q := Negate_If (Q, Sign (Q));
         D := Negate_If (D, Sign (D));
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
      Q := (Read (Q_Lo), Read (Q_Hi));
      R := (Read (R_Lo), Read (R_Hi));
      D := (Read (D_Lo), Read (D_Hi));
      R := (Either (Shl (R.Lo, N (1)), Top (Q.Hi)),
            Either (Shl (R.Hi, N (1)), Top (R.Lo)));
      Take := Flip (Less (R, D), N (1));
      M := Mask (Take);
      R := Sum (R, (Both (D.Lo, M), Both (D.Hi, M)), True);
      Save (R_Lo, R.Lo);
      Save (R_Hi, R.Hi);
      Save (Q_Lo, Either (Shl (Q.Lo, N (1)), Take));
      Save (Q_Hi, Either (Shl (Q.Hi, N (1)), Top (Q.Lo)));
      Next := Minus (Read (Count), N (1));
      Save (Count, Next);
      IR.Emit_Branch
        (Unit.all, Filling, Test (IR.Not_Equal_To, Next, N (0)),
         Step, Done, Site);
      IR.Leave_Block (Unit.all, Filling);
      IR.Enter (Unit.all, Filling, Done);
      Current := Done;
      Q := (if Op = IR.Divide then (Read (Q_Lo), Read (Q_Hi))
            else (Read (R_Lo), Read (R_Hi)));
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
            return (Either (Convert (X, Ty.U64), Shl (Sign_Bit, N (63))),
                    Mask (Sign_Bit));
         elsif Source in Ty.Integer_Name and then Ty.Is_Signed (Source)
           and then not Checked
         then
            --  Even an unchecked widening extends the source sign.
            X := Convert (X, Ty.I64);
            X := Convert (X, Ty.U64);
            return (X, Mask (Top (X)));
         end if;
         return (Convert (X, Ty.U64), N (0));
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
         X := IR.Emit_Binary
           (Unit.all, Filling, IR.Wrapping_Add,
            Convert (Both (X, N (2 ** 63 - 1)), Ty.I64),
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
         return (Binary (Op, Left.Lo, Right.Lo),
                 Binary (Op, Left.Hi, Right.Hi));
      when IR.Complement =>
         return (Flip (Left.Lo, N (Ty.Magnitude'Last)),
                 Flip (Left.Hi, N (Ty.Magnitude'Last)));
      when others =>
         raise Landin.Compiler_Defect with "unexpected wide operator";
   end case;
end Operate;
