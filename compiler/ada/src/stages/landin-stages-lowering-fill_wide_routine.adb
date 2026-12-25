--  D7901: the bodies of the wide routines Make_Wide_Routine made.  Every
--  word is a u64 and every operation wraps; a caller's check reads the
--  fault words.
--
--  Both quotient routines divide magnitudes as libgcc's __udivmodti4
--  does, by the cases Hacker's Delight (2nd ed., 9-5) gives: both words
--  by one when the divisor and the dividend's high word fit in one word;
--  one 128-by-64 step after a 64-by-64 one when only the divisor does;
--  and otherwise one 128-by-64 step on the normalized divisor's high
--  word, whose quotient is exact or one short.  The 128-by-64 step is
--  the book's divlu: two 64-by-32 digits, each estimated from the
--  divisor's normalized top half and corrected at most twice, here
--  without a branch.  The divisor is
--  normalized by six shifts, as no IR operation counts leading zeros.  A
--  target without a high multiply keeps the first case and divides the
--  others a bit a pass: there those steps took more flash than the
--  programs that divide could spare.  Wide_Signed_Quotient takes the
--  signs off the operands first and puts them on the answers last, and
--  Wide_Quotient, for u128, has none to take.
--
--  Wide_Multiply is the checked product lowering forms inline where the
--  target has a high multiply (Landin.Stages.Lowering.Operate), its traps
--  gathered into one fault word.  Its product is the wrapped one at
--  either signedness, so a wrapping product reads it and not the fault.
separate (Landin.Stages.Lowering)
procedure Fill_Wide_Routine
  (Unit : not null access IR.Unit;
   Item : IR.Item_Id;
   Which : Wide_Routine;
   Facts : Landin.Targets.Target_Facts)
is
   subtype Word is IR.Value_Id;
   type Word_List is array (Positive range <>) of Word;
   type Pair is record
      Lo, Hi : Word := IR.No_Value;
   end record;

   Site : constant Landin.Provenance.Origin := IR.Origin_Of (Unit.all, Item);
   Half_Mask : constant := 2 ** 32 - 1;
   Inputs : constant Positive :=
     (if Which in Wide_Quotients then 4 else 5);

   function N (Value : Ty.Magnitude) return Word
     is (IR.Emit_Number (Unit.all, Item, Ty.U64, Value, False, Site));
   function Binary (Code : IR.Binary_Kind; A, B : Word) return Word
     is (IR.Emit_Binary (Unit.all, Item, Code, A, B, Ty.U64, Site));
   function Plus (A, B : Word) return Word
     is (Binary (IR.Wrapping_Add, A, B));
   function Minus (A, B : Word) return Word
     is (Binary (IR.Wrapping_Subtract, A, B));
   function Times (A, B : Word) return Word
     is (Binary (IR.Wrapping_Multiply, A, B));
   function Over (A, B : Word) return Word is (Binary (IR.Divide, A, B));
   function Both (A, B : Word) return Word is (Binary (IR.Bitwise_And, A, B));
   function Either (A, B : Word) return Word is (Binary (IR.Bitwise_Or, A, B));
   function Flip (A, B : Word) return Word is (Binary (IR.Bitwise_Xor, A, B));
   function Shl (A : Word; B : Word) return Word
     is (Binary (IR.Shift_Left, A, B));
   function Shr (A : Word; B : Word) return Word
     is (Binary (IR.Shift_Right, A, B));
   function Test (Code : IR.Binary_Kind; A, B : Word) return Word
     is (IR.Emit_Binary (Unit.all, Item, Code, A, B, Ty.Bool, Site));
   --  A comparison as the u64 0 or 1.
   function Bit (Code : IR.Binary_Kind; A, B : Word) return Word
     is (IR.Emit_Conversion (Unit.all, Item, Test (Code, A, B), Ty.U64, Site));
   function Mask (One_Bit : Word) return Word is (Minus (N (0), One_Bit));
   function Upper (X : Word) return Word is (Shr (X, N (32)));
   function Lower (X : Word) return Word is (Both (X, N (Half_Mask)));
   function Top (X : Word) return Word is (Shr (X, N (63)));
   function Nonzero (X : Word) return Word
     is (Bit (IR.Not_Equal_To, X, N (0)));

   --  Whether A is below B, unsigned, as 0 or 1.
   function Below (A, B : Pair) return Word
     is (declare
            Smaller : constant Word := Bit (IR.Less_Than, A.Hi, B.Hi);
            Same : constant Word := Bit (IR.Equal_To, A.Hi, B.Hi);
            Tie_Break : constant Word := Bit (IR.Less_Than, A.Lo, B.Lo);
         begin Either (Smaller, Both (Same, Tie_Break)));

   function Difference (A, B : Pair) return Pair
     is (declare
            Lo : constant Word := Minus (A.Lo, B.Lo);
            Borrow : constant Word := Bit (IR.Less_Than, A.Lo, B.Lo);
            Hi : constant Word := Minus (A.Hi, B.Hi);
         begin (Lo, Minus (Hi, Borrow)));

   --  A negated when One_Bit is 1, and A when it is 0.
   function Negate_If (A : Pair; One_Bit : Word) return Pair
     is (declare
            M : constant Word := Mask (One_Bit);
            Lo : constant Word := Flip (A.Lo, M);
            Hi : constant Word := Flip (A.Hi, M);
            Sum : constant Word := Plus (Lo, One_Bit);
         begin (Sum, Plus (Hi, Bit (IR.Less_Than, Sum, Lo))));

   Hidden : constant IR.Slot_Id := IR.Add_Parameter
     (Unit.all, Item, Ty.Usize, Res.No_Declaration, Site);
   pragma Unreferenced (Hidden);
   Parameters : array (1 .. Inputs) of IR.Slot_Id;
   Answer : IR.Slot_Id;

   function Slot return IR.Slot_Id
     is (IR.Add_Slot (Unit.all, Item, Ty.U64, Res.No_Declaration, Site));
   function Read (Id : IR.Slot_Id) return Word
     is (IR.Emit_Load (Unit.all, Item, Id, Site));
   function Read (Lo, Hi : IR.Slot_Id) return Pair
     is (declare
            Lower_Word : constant Word := Read (Lo);
            Upper_Word : constant Word := Read (Hi);
         begin (Lower_Word, Upper_Word));

   procedure Save (Id : IR.Slot_Id; Value : Word);

   procedure Save (Id : IR.Slot_Id; Value : Word) is
   begin
      IR.Emit_Store (Unit.all, Item, Id, Value, Site);
   end Save;

   function Fresh return IR.Block_Id
     is (IR.Add_Block (Unit.all, Item, Res.Program_Scope, Site));

   procedure Open (Block : IR.Block_Id);

   procedure Open (Block : IR.Block_Id) is
   begin
      IR.Enter (Unit.all, Item, Block);
   end Open;

   procedure Branch (Condition : Word; Taken, Other : IR.Block_Id);

   procedure Branch (Condition : Word; Taken, Other : IR.Block_Id) is
   begin
      IR.Emit_Branch
        (Unit.all, Item, Test (IR.Not_Equal_To, Condition, N (0)),
         Taken, Other, Site);
      IR.Leave_Block (Unit.all, Item);
   end Branch;

   procedure Jump (Block : IR.Block_Id);

   procedure Jump (Block : IR.Block_Id) is
   begin
      IR.Emit_Jump (Unit.all, Item, Block, Site);
      IR.Leave_Block (Unit.all, Item);
   end Jump;

   --  Write the answer's words and return.
   procedure Give (Words : Word_List);

   procedure Give (Words : Word_List) is
   begin
      for Index in Words'Range loop
         IR.Emit_Store_Slot_Field
           (Unit.all, Item, Answer, IR.Part_Position (Index), Words (Index),
            Site);
      end loop;
      IR.Emit_Leave (Unit.all, Item, IR.No_Value, Site);
      IR.Leave_Block (Unit.all, Item);
   end Give;

   --  The 128-bit product of A and B: the high multiply where the target
   --  has one, and otherwise four products of 32-bit halves.  The first
   --  middle sum has at most a 32-bit carry from the low product, so
   --  keeping its low half for the second keeps both within one word.
   function Product (A, B : Word) return Pair;

   function Product (A, B : Word) return Pair is
   begin
      if Has_High_Product (Facts) then
         declare
            Lo : constant Word := Times (A, B);
         begin
            return (Lo, Binary (IR.Multiply_High, A, B));
         end;
      end if;
      declare
         X : constant Word := Lower (A);
         Y : constant Word := Lower (B);
         U : constant Word := Upper (A);
         V : constant Word := Upper (B);
         Base : constant Word := Times (X, Y);
         Middle : constant Word := Times (U, Y);
         First : constant Word := Plus (Middle, Upper (Base));
         Other : constant Word := Times (X, V);
         Last : constant Word := Plus (Other, Lower (First));
         First_Carry : constant Word := Upper (First);
         Carries : constant Word := Plus (First_Carry, Upper (Last));
         Low_Base : constant Word := Lower (Base);
         Lo : constant Word := Either (Low_Base, Shl (Last, N (32)));
      begin
         return (Lo, Plus (Times (U, V), Carries));
      end;
   end Product;

   --  Shift a nonzero X left until its top bit is set, and the count.
   procedure Normalize (X : in out Word; Count : out Word);

   procedure Normalize (X : in out Word; Count : out Word) is
      type Step is record
         Bits, Log : Ty.Magnitude;
      end record;
      Steps : constant array (1 .. 6) of Step :=
        [(32, 5), (16, 4), (8, 3), (4, 2), (2, 1), (1, 0)];
   begin
      Count := N (0);
      for S of Steps loop
         declare
            Upper_Bits : constant Word := Shr (X, N (64 - S.Bits));
            Empty : constant Word := Bit (IR.Equal_To, Upper_Bits, N (0));
            Amount : constant Word := Shl (Empty, N (S.Log));
         begin
            X := Shl (X, Amount);
            Count := Plus (Count, Amount);
         end;
      end loop;
   end Normalize;

   --  The 128-by-64 step: U1, U0 divided by V, where U1 < V, so the
   --  quotient fits in a word.
   procedure Long_Step
     (U1, U0 : Word; Divisor : Word; Quotient, Remainder : out Word);

   procedure Long_Step
     (U1, U0 : Word; Divisor : Word; Quotient, Remainder : out Word)
   is
      V : Word := Divisor;
      S, Un32, Un10, Un21, Un1, Un0, Vn1, Vn0, Q1, Q0, Rhat : Word;

      --  Hacker's Delight's `again` test, at most twice per digit: an
      --  estimate of a whole half or more, or one whose product with the
      --  divisor's lower half exceeds what remains, is one too large.
      --  After one correction the remainder may have left the half, and
      --  then the estimate is right.
      procedure Correct (Q : in out Word; Low : Word; First : Boolean);

      procedure Correct (Q : in out Word; Low : Word; First : Boolean) is
         Whole : constant Word := Nonzero (Upper (Q));
         Joined : constant Word := Either (Shl (Rhat, N (32)), Low);
         Too_Much : constant Word :=
           Bit (IR.Less_Than, Joined, Times (Q, Vn0));
         Large : Word := Either (Whole, Too_Much);
      begin
         if not First then
            declare
               Rhat_High : constant Word := Upper (Rhat);
               Rhat_Half : constant Word :=
                 Bit (IR.Equal_To, Rhat_High, N (0));
            begin
               Large := Both (Large, Rhat_Half);
            end;
         end if;
         Q := Minus (Q, Large);
         Rhat := Plus (Rhat, Both (Mask (Large), Vn1));
      end Correct;
   begin
      Normalize (V, S);
      --  A u64 shift by 64 gives zero, so S = 0 takes no bits of U0.
      declare
         High_Part : constant Word := Shl (U1, S);
         Spill : constant Word := Minus (N (64), S);
      begin
         Un32 := Either (High_Part, Shr (U0, Spill));
      end;
      Un10 := Shl (U0, S);
      Vn1 := Upper (V);
      Vn0 := Lower (V);
      Un1 := Upper (Un10);
      Un0 := Lower (Un10);

      Q1 := Over (Un32, Vn1);
      Rhat := Minus (Un32, Times (Q1, Vn1));
      Correct (Q1, Un1, First => True);
      Correct (Q1, Un1, First => False);

      declare
         Joined : constant Word := Plus (Shl (Un32, N (32)), Un1);
      begin
         Un21 := Minus (Joined, Times (Q1, V));
      end;
      Q0 := Over (Un21, Vn1);
      Rhat := Minus (Un21, Times (Q0, Vn1));
      Correct (Q0, Un0, First => True);
      Correct (Q0, Un0, First => False);

      Quotient := Either (Shl (Q1, N (32)), Q0);
      declare
         Joined : constant Word := Plus (Shl (Un21, N (32)), Un0);
         Taken : constant Word := Minus (Joined, Times (Q0, V));
      begin
         Remainder := Shr (Taken, S);
      end;
   end Long_Step;

   procedure Fill_Quotient;

   --  Every value is bound before it is used: Ada evaluates a call's
   --  arguments and an aggregate's components in no fixed order, and each
   --  helper here emits an instruction, so two emitting operands of one
   --  call would leave the instructions' order to the host compiler.
   procedure Fill_Quotient is
      Is_Signed : constant Boolean := Which = Wide_Signed_Quotient;
      --  The magnitudes, the answers' signs, and what the paths read and
      --  write.
      N_Lo : constant IR.Slot_Id := Slot;
      N_Hi : constant IR.Slot_Id := Slot;
      D_Lo : constant IR.Slot_Id := Slot;
      D_Hi : constant IR.Slot_Id := Slot;
      Q_Negative : constant IR.Slot_Id := Slot;
      R_Negative : constant IR.Slot_Id := Slot;
      Overflow : constant IR.Slot_Id := Slot;

      Faulted : constant IR.Block_Id := Fresh;
      Start : constant IR.Block_Id := Fresh;
      Single : constant IR.Block_Id := Fresh;

      function Zero return Word is (N (0));

      --  Give the quotient and remainder of the magnitudes their signs.
      procedure Finish (Q, R : Pair);

      procedure Finish (Q, R : Pair) is
      begin
         if Is_Signed then
            declare
               Q_Sign : constant Word := Read (Q_Negative);
               Signed_Q : constant Pair := Negate_If (Q, Q_Sign);
               R_Sign : constant Word := Read (R_Negative);
               Signed_R : constant Pair := Negate_If (R, R_Sign);
               Fault : constant Word := Zero;
               Out_Of_Range : constant Word := Read (Overflow);
            begin
               Give ([Signed_Q.Lo, Signed_Q.Hi, Signed_R.Lo, Signed_R.Hi,
                      Fault, Out_Of_Range]);
            end;
         else
            declare
               Fault : constant Word := Zero;
            begin
               Give ([Q.Lo, Q.Hi, R.Lo, R.Hi, Fault, Fault]);
            end;
         end if;
      end Finish;

      --  A one-word quotient and remainder.
      procedure Finish_Narrow (Q, R : Word);

      procedure Finish_Narrow (Q, R : Word) is
         High : constant Word := Zero;
      begin
         Finish ((Q, High), (R, High));
      end Finish_Narrow;

      --  With a high multiply: a 128-by-64 step for a one-word divisor
      --  and a normalized one for a two-word divisor.  Start is open;
      --  Single is the 64-by-64 path.
      procedure Long_Division;

      procedure Long_Division is
         General : constant IR.Block_Id := Fresh;
         Narrow : constant IR.Block_Id := Fresh;
         Long : constant IR.Block_Id := Fresh;
         Under : constant IR.Block_Id := Fresh;
         Big : constant IR.Block_Id := Fresh;
      begin
         Branch (Read (D_Hi), General, Narrow);

         --  A one-word divisor.
         Open (Narrow);
         declare
            High : constant Word := Read (N_Hi);
         begin
            Branch (High, Long, Single);
         end;

         Open (Long);
         declare
            High : constant Word := Read (N_Hi);
            Divisor : constant Word := Read (D_Lo);
            Low : constant Word := Read (N_Lo);
            Q_Hi : constant Word := Over (High, Divisor);
            Rest : constant Word := Minus (High, Times (Q_Hi, Divisor));
            Q, R : Word;
         begin
            Long_Step (Rest, Low, Divisor, Q, R);
            declare
               R_High : constant Word := Zero;
            begin
               Finish ((Q, Q_Hi), (R, R_High));
            end;
         end;

         --  A two-word divisor: the quotient fits in one.
         Open (General);
         declare
            Dividend : constant Pair := Read (N_Lo, N_Hi);
            Divisor : constant Pair := Read (D_Lo, D_Hi);
         begin
            Branch (Below (Dividend, Divisor), Under, Big);
         end;

         Open (Under);
         declare
            Dividend : constant Pair := Read (N_Lo, N_Hi);
            Nothing : constant Word := Zero;
         begin
            Finish ((Nothing, Nothing), Dividend);
         end;

         Open (Big);
         declare
            Dividend : constant Pair := Read (N_Lo, N_Hi);
            Divisor : constant Pair := Read (D_Lo, D_Hi);
            Top_Word : Word := Divisor.Hi;
            Count : Word;
            Step_Q, Step_R : Word;
         begin
            Normalize (Top_Word, Count);
            --  Halving the dividend keeps the step's high word below the
            --  normalized divisor's.
            declare
               Half_High : constant Word := Shr (Dividend.Hi, N (1));
               Low_Half : constant Word := Shr (Dividend.Lo, N (1));
               Moved : constant Word := Shl (Dividend.Hi, N (63));
               Half_Low : constant Word := Either (Low_Half, Moved);
               Spill : constant Word := Minus (N (64), Count);
               Taken : constant Word := Shr (Divisor.Lo, Spill);
               Step_Divisor : constant Word := Either (Top_Word, Taken);
            begin
               Long_Step (Half_High, Half_Low, Step_Divisor, Step_Q, Step_R);
            end;
            pragma Unreferenced (Step_R);
            declare
               Back : constant Word := Minus (N (63), Count);
               Estimate : constant Word := Shr (Step_Q, Back);
               --  Q is now exact or one short, so Q * D does not exceed N.
               Q : constant Word := Minus (Estimate, Nonzero (Estimate));
               P : Pair := Product (Q, Divisor.Lo);
               Cross : constant Word := Times (Q, Divisor.Hi);
            begin
               P.Hi := Plus (P.Hi, Cross);
               declare
                  R : constant Pair := Difference (Dividend, P);
                  Short : constant Word := Below (R, Divisor);
                  Again : constant Word := Minus (N (1), Short);
                  Keep : constant Word := Mask (Again);
                  Back_Lo : constant Word := Both (Divisor.Lo, Keep);
                  Back_Hi : constant Word := Both (Divisor.Hi, Keep);
                  Exact : constant Pair := Difference (R, (Back_Lo, Back_Hi));
                  Q_Lo : constant Word := Plus (Q, Again);
                  Q_Hi : constant Word := Zero;
               begin
                  Finish ((Q_Lo, Q_Hi), Exact);
               end;
            end;
         end;
      end Long_Division;

      --  Without one, where flash counts for more than the time: a
      --  restoring division, one quotient bit a pass, for any dividend or
      --  divisor wider than a word.  The dividend's slots shift into the
      --  remainder's and take the quotient's bits from below.
      procedure Bit_Division;

      procedure Bit_Division is
         R_Lo : constant IR.Slot_Id := Slot;
         R_Hi : constant IR.Slot_Id := Slot;
         Count : constant IR.Slot_Id := Slot;
         Bits : constant IR.Block_Id := Fresh;
         Pass : constant IR.Block_Id := Fresh;
         Done : constant IR.Block_Id := Fresh;
      begin
         declare
            Dividend_High : constant Word := Read (N_Hi);
            Divisor_High : constant Word := Read (D_Hi);
         begin
            Branch (Either (Dividend_High, Divisor_High), Bits, Single);
         end;

         Open (Bits);
         declare
            Nothing : constant Word := Zero;
            Passes : constant Word := N (128);
         begin
            Save (R_Lo, Nothing);
            Save (R_Hi, Nothing);
            Save (Count, Passes);
            Jump (Pass);
         end;

         Open (Pass);
         declare
            One : constant Word := N (1);
            Q : constant Pair := Read (N_Lo, N_Hi);
            Old : constant Pair := Read (R_Lo, R_Hi);
            Divisor : constant Pair := Read (D_Lo, D_Hi);
            Left : constant Word := Minus (Read (Count), One);
            --  A remainder may reach bit 127 below a divisor that does;
            --  the bit shifted out then means it exceeds the divisor.
            Carry : constant Word := Top (Old.Hi);
            R_Lo_Shifted : constant Word := Shl (Old.Lo, One);
            R_Lo_New : constant Word := Either (R_Lo_Shifted, Top (Q.Hi));
            R_Hi_Shifted : constant Word := Shl (Old.Hi, One);
            R_Hi_New : constant Word := Either (R_Hi_Shifted, Top (Old.Lo));
            Shifted : constant Pair := (R_Lo_New, R_Hi_New);
            Short : constant Word := Below (Shifted, Divisor);
            Fits : constant Word := Minus (One, Short);
            Take : constant Word := Either (Carry, Fits);
            Keep : constant Word := Mask (Take);
            Back_Lo : constant Word := Both (Divisor.Lo, Keep);
            Back_Hi : constant Word := Both (Divisor.Hi, Keep);
            R : constant Pair := Difference (Shifted, (Back_Lo, Back_Hi));
            Q_Hi_Shifted : constant Word := Shl (Q.Hi, One);
            Q_Hi_New : constant Word := Either (Q_Hi_Shifted, Top (Q.Lo));
            Q_Lo_Shifted : constant Word := Shl (Q.Lo, One);
            Q_Lo_New : constant Word := Either (Q_Lo_Shifted, Take);
         begin
            Save (N_Hi, Q_Hi_New);
            Save (N_Lo, Q_Lo_New);
            Save (R_Lo, R.Lo);
            Save (R_Hi, R.Hi);
            Save (Count, Left);
            Branch (Left, Pass, Done);
         end;

         Open (Done);
         declare
            Q : constant Pair := Read (N_Lo, N_Hi);
            R : constant Pair := Read (R_Lo, R_Hi);
         begin
            Finish (Q, R);
         end;
      end Bit_Division;
   begin
      declare
         Dividend : constant Pair := Read (Parameters (1), Parameters (2));
         Divisor : constant Pair := Read (Parameters (3), Parameters (4));
         Either_Word : constant Word := Either (Divisor.Lo, Divisor.Hi);
         No_Divisor : constant Word := Bit (IR.Equal_To, Either_Word, Zero);
      begin
         if Is_Signed then
            declare
               N_Sign : constant Word := Top (Dividend.Hi);
               D_Sign : constant Word := Top (Divisor.Hi);
               Low_Zero : constant Word :=
                 Bit (IR.Equal_To, Dividend.Lo, Zero);
               High_Least : constant Word :=
                 Bit (IR.Equal_To, Dividend.Hi, N (2 ** 63));
               Least : constant Word := Both (Low_Zero, High_Least);
               Low_Ones : constant Word :=
                 Bit (IR.Equal_To, Divisor.Lo, N (Ty.Magnitude'Last));
               High_Ones : constant Word :=
                 Bit (IR.Equal_To, Divisor.Hi, N (Ty.Magnitude'Last));
               Minus_One : constant Word := Both (Low_Ones, High_Ones);
               Magnitude_N : constant Pair := Negate_If (Dividend, N_Sign);
               Magnitude_D : constant Pair := Negate_If (Divisor, D_Sign);
            begin
               Save (N_Lo, Magnitude_N.Lo);
               Save (N_Hi, Magnitude_N.Hi);
               Save (D_Lo, Magnitude_D.Lo);
               Save (D_Hi, Magnitude_D.Hi);
               Save (Q_Negative, Flip (N_Sign, D_Sign));
               Save (R_Negative, N_Sign);
               Save (Overflow, Both (Least, Minus_One));
            end;
         else
            Save (N_Lo, Dividend.Lo);
            Save (N_Hi, Dividend.Hi);
            Save (D_Lo, Divisor.Lo);
            Save (D_Hi, Divisor.Hi);
         end if;
         Branch (No_Divisor, Faulted, Start);
      end;

      Open (Faulted);
      declare
         Nothing : constant Word := Zero;
         Fault : constant Word := N (1);
      begin
         Give ([Nothing, Nothing, Nothing, Nothing, Fault, Nothing]);
      end;

      Open (Start);
      if Has_High_Product (Facts) then
         Long_Division;
      else
         Bit_Division;
      end if;

      Open (Single);
      declare
         Dividend : constant Word := Read (N_Lo);
         Divisor : constant Word := Read (D_Lo);
         Q : constant Word := Over (Dividend, Divisor);
         R : constant Word := Minus (Dividend, Times (Q, Divisor));
      begin
         Finish_Narrow (Q, R);
      end;
   end Fill_Quotient;

   --  Operate's checked product, signs taken off the operands when the
   --  last word says signed.  Both high words nonzero is a fault; when one
   --  is, its product with the other operand's low word is the one cross
   --  product that must not reach past bit 127, alone or added to the low
   --  product's high word.  A negative product may reach exactly 2**127.
   --  The wrapped high word sums both cross products' low words, as a
   --  wrapping product reads it whatever the fault.  Values are bound
   --  before use, as Fill_Quotient's are.
   procedure Fill_Multiply;

   procedure Fill_Multiply is
      Signed : constant Word := Read (Parameters (5));
      A_In : constant Pair := Read (Parameters (1), Parameters (2));
      B_In : constant Pair := Read (Parameters (3), Parameters (4));
      First_Sign : constant Word := Both (Top (A_In.Hi), Signed);
      Second_Sign : constant Word := Both (Top (B_In.Hi), Signed);
      Negative : constant Word := Flip (First_Sign, Second_Sign);
      A : constant Pair := Negate_If (A_In, First_Sign);
      B : constant Pair := Negate_If (B_In, Second_Sign);
      Low_Product : constant Pair := Product (A.Lo, B.Lo);
      A_High : constant Word := Nonzero (A.Hi);
      B_High : constant Word := Nonzero (B.Hi);
      First_High : constant Word := Mask (A_High);
      Not_First : constant Word := Flip (First_High, N (Ty.Magnitude'Last));
      From_B : constant Word := Both (B.Lo, First_High);
      From_A : constant Word := Both (A.Lo, Not_First);
      Low : constant Word := Either (From_B, From_A);
      High : constant Word := Either (A.Hi, B.Hi);
      Cross : constant Pair := Product (Low, High);
      Total : constant Word := Plus (Low_Product.Hi, Cross.Lo);
      Both_High : constant Word := Both (A_High, B_High);
      Cross_High : constant Word := Nonzero (Cross.Hi);
      Carry : constant Word := Bit (IR.Less_Than, Total, Low_Product.Hi);
      Spilled : constant Word := Either (Cross_High, Carry);
      Unsigned_Fault : constant Word := Either (Both_High, Spilled);
      First_Cross : constant Word := Times (A.Lo, B.Hi);
      Second_Cross : constant Word := Times (A.Hi, B.Lo);
      Crosses : constant Word := Plus (First_Cross, Second_Cross);
      Result : constant Pair :=
        (Low_Product.Lo, Plus (Low_Product.Hi, Crosses));
      Limit_Lo : constant Word := Minus (Negative, N (1));
      Limit_Hi : constant Word := Plus (N (2 ** 63 - 1), Negative);
      Too_Large : constant Word := Below ((Limit_Lo, Limit_Hi), Result);
      Fault : constant Word :=
        Either (Unsigned_Fault, Both (Signed, Too_Large));
      Signed_Result : constant Pair := Negate_If (Result, Negative);
   begin
      Give ([Signed_Result.Lo, Signed_Result.Hi, Fault]);
   end Fill_Multiply;

begin
   for Position in Parameters'Range loop
      Parameters (Position) := IR.Add_Parameter
        (Unit.all, Item, Ty.U64, Res.No_Declaration, Site);
   end loop;
   Answer := IR.Add_Array_Slot
     (Unit.all, Item, (Element => Ty.U64, others => <>),
      IR.Array_Length (Unit.all, Item), Res.No_Declaration, Site);
   IR.Set_Result_Slot (Unit.all, Item, Answer);
   IR.Begin_Unchecked (Unit.all, Item);
   Open (Fresh);
   case Which is
      when Wide_Quotients =>
         Fill_Quotient;
      when Wide_Multiply =>
         Fill_Multiply;
   end case;
   IR.End_Unchecked (Unit.all, Item);
end Fill_Wide_Routine;
