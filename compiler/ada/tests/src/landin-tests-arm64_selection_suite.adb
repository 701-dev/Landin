--  arm64 instruction selection evidence.  These cases inspect assembly
--  text and the selection helpers' own answers; the arm64 runtime lanes,
--  under emulation or on a native host, execute what they select.  Like
--  the x86 optimization suite, each emits from lowered IR that the
--  pipeline's simplification has not seen.
with Ada.Containers.Ordered_Sets;
with Ada.Strings.Fixed;
with Ada.Strings.Unbounded;
with Ada.Unchecked_Conversion;
with Interfaces;

with Landin.Backend.Arm64;
with Landin.Backend.Arm64.Selection;
with Landin.Backend.Reciprocals;
with Landin.Build_Reports;
with Landin.IR.If_Conversion;
with Landin.IR.Pipeline;
with Landin.IR.Simplification;
with Landin.Optimization;
with Landin.Source;
with Landin.Stages.Checking;
with Landin.Stages.Configuration;
with Landin.Stages.Lowering;
with Landin.Stages.Resolution;
with Landin.Stages.Syntax;
with Landin.Targets;

package body Landin.Tests.Arm64_Selection_Suite is

   package Selection renames Landin.Backend.Arm64.Selection;
   package Opt renames Landin.Optimization;
   package US renames Ada.Strings.Unbounded;
   use type Selection.Word;
   use type Landin.Source.Source_Id;
   use type Opt.Objective;

   Frontend : aliased Landin.Stages.Syntax.Instance;
   Configurer : aliased Landin.Stages.Configuration.Instance;
   Resolver : aliased Landin.Stages.Resolution.Instance;
   Checker : aliased Landin.Stages.Checking.Instance;
   Lowerer : aliased Landin.Stages.Lowering.Instance;
   LF : constant Character := Character'Val (10);
   HT : constant Character := Character'Val (9);

   function Contains (Text, Needle : String) return Boolean is
     (Ada.Strings.Fixed.Index (Text, Needle) > 0);

   function Count (Text, Needle : String) return Natural is
     (Ada.Strings.Fixed.Count (Text, Needle));

   --  The text from a routine's label through the end of its body.
   function Routine (Text, Name : String) return String;

   procedure Lower
     (Item : in out Landin.Testing.Context;
      Work : in out Landin.Stages.Compilation; Text : String);
   function Emitted
     (Work : in out Landin.Stages.Compilation;
      Objective : Opt.Objective) return String;

   procedure Selection_Immediates (Item : in out Landin.Testing.Context);
   procedure Reciprocals_Select_Exactly
     (Item : in out Landin.Testing.Context);
   procedure Arithmetic_Shapes (Item : in out Landin.Testing.Context);
   procedure Narrowed_Shifts_Move_Nothing
     (Item : in out Landin.Testing.Context);
   procedure Shifts_Rotate (Item : in out Landin.Testing.Context);
   procedure Strides_Multiply_Add (Item : in out Landin.Testing.Context);
   procedure Carry_Flags (Item : in out Landin.Testing.Context);
   procedure High_Products (Item : in out Landin.Testing.Context);
   procedure Fused_Products_And_Bits
     (Item : in out Landin.Testing.Context);
   procedure Speed_Multiplies_Known_Divisors
     (Item : in out Landin.Testing.Context);
   procedure Comparisons_Branch_On_Flags
     (Item : in out Landin.Testing.Context);
   procedure Constants_Live_Nowhere (Item : in out Landin.Testing.Context);
   procedure Speed_Unrolls_Transfers
     (Item : in out Landin.Testing.Context);
   procedure Frames_Reach_Homes (Item : in out Landin.Testing.Context);
   procedure Size_Keeps_Loops_In_Registers
     (Item : in out Landin.Testing.Context);
   procedure Stores_Into_Slot_Registers
     (Item : in out Landin.Testing.Context);
   procedure Stores_Early_Into_Slot_Registers
     (Item : in out Landin.Testing.Context);
   procedure Slice_Elements_Check_Once
     (Item : in out Landin.Testing.Context);
   procedure Counted_Flag_Adds (Item : in out Landin.Testing.Context);
   procedure Addresses_Reach_Accesses
     (Item : in out Landin.Testing.Context);
   procedure Fields_Reached_At_Offsets
     (Item : in out Landin.Testing.Context);
   procedure Arrays_In_V_Registers (Item : in out Landin.Testing.Context);
   procedure Choices_Select_Conditionally
     (Item : in out Landin.Testing.Context);
   procedure Results_In_Dying_Registers
     (Item : in out Landin.Testing.Context);
   procedure Checks_Branch_Short (Item : in out Landin.Testing.Context);
   procedure Windows_Epilogue_Scopes (Item : in out Landin.Testing.Context);

   --  Source lowered, simplified and if-converted at Objective, as the
   --  driver does, then emitted.
   function Converted
     (Item : in out Landin.Testing.Context;
      Source : String;
      Objective : Opt.Objective) return String;

   function Routine (Text, Name : String) return String is
      First : constant Natural :=
        Ada.Strings.Fixed.Index (Text, LF & Name & ":" & LF);
      Last : constant Natural :=
        (if First = 0 then 0
         else Ada.Strings.Fixed.Index
           (Text (First .. Text'Last), ".size " & Name & ","));
   begin
      if First = 0 or else Last = 0 then
         return "";
      end if;
      return Text (First .. Last);
   end Routine;

   procedure Lower
     (Item : in out Landin.Testing.Context;
      Work : in out Landin.Stages.Compilation; Text : String)
   is
      Order : Landin.Stages.Pipeline;
      Written : constant Landin.Source.Source_Id :=
        Landin.Stages.Add_Source (Work, "arm64-selection.ldn", Text);
   begin
      pragma Assert (Written /= Landin.Source.No_Source);
      Landin.Stages.Append (Order, Frontend'Access);
      Landin.Stages.Append (Order, Configurer'Access);
      Landin.Stages.Append (Order, Resolver'Access);
      Landin.Stages.Append (Order, Checker'Access);
      Landin.Stages.Append (Order, Lowerer'Access);
      declare
         Ran : constant Natural := Landin.Stages.Run (Order, Work);
      begin
         Landin.Testing.Check_Equal
           (Item, Ran, 5, "in-memory source reaches verified IR: "
            & Landin.Stages.Rendered_Report (Work));
      end;
   end Lower;

   function Emitted
     (Work : in out Landin.Stages.Compilation;
      Objective : Opt.Objective) return String
   is
      Assembly : US.Unbounded_String;
      Report : Landin.Build_Reports.Report;
   begin
      Landin.Backend.Arm64.Emit
        (Landin.Stages.Code (Work).all, Landin.Stages.Meanings (Work).all,
         Landin.Stages.Identities (Work).all, Landin.Stages.Target (Work),
         (Objective, Opt.Off), Assembly, Report);
      return US.To_String (Assembly);
   end Emitted;

   --  The immediates selection puts inside an instruction are the ones
   --  the encodings have: every rotated run of ones repeated across 32
   --  or 64 bits and nothing else, twelve bits shifted by nothing or
   --  twelve, and fmov's 256 floats, written as exact decimals.  The
   --  move-wide lines are the fewest a seed and its movk need.
   procedure Selection_Immediates (Item : in out Landin.Testing.Context) is
      package Word_Sets is new Ada.Containers.Ordered_Sets (Selection.Word);
      Valid : array (Boolean) of Word_Sets.Set;
      Wrong : Natural := 0;
      Seed : Selection.Word := 16#2545_F491_4F6C_DD1D#;
      Floats : Natural := 0;
      type Sizes is array (Positive range <>) of Positive;
   begin
      for Size of Sizes'[2, 4, 8, 16, 32, 64] loop
         for Ones in 1 .. Size - 1 loop
            for Rotation in 0 .. Size - 1 loop
               declare
                  Mask : constant Selection.Word :=
                    (if Size = 64 then Selection.Word'Last
                     else 2 ** Size - 1);
                  Run : constant Selection.Word := 2 ** Ones - 1;
                  Element : constant Selection.Word :=
                    (if Rotation = 0 then Run
                     else (Run * 2 ** Rotation
                           or Run / 2 ** (Size - Rotation)) and Mask);
                  Whole : Selection.Word := 0;
               begin
                  for Copy in 0 .. 64 / Size - 1 loop
                     Whole := Whole or Element * 2 ** (Copy * Size);
                  end loop;
                  Valid (True).Include (Whole);
                  if Size <= 32 then
                     Valid (False).Include (Whole and 16#FFFF_FFFF#);
                  end if;
               end;
            end loop;
         end loop;
      end loop;
      for Wide in Boolean loop
         for Value of Valid (Wide) loop
            if not Selection.Is_Logical_Immediate
              (Value, (if Wide then 64 else 32))
            then
               Wrong := Wrong + 1;
            end if;
         end loop;
      end loop;
      for Probe in 1 .. 20_000 loop
         Seed := Seed * 6_364_136_223_846_793_005 + 1_442_695_040_888_963_407;
         declare
            Value : constant Selection.Word :=
              (if Probe mod 2 = 0 then Seed else Seed and 16#FFFF_FFFF#);
         begin
            if Selection.Is_Logical_Immediate (Value, 64)
              /= Valid (True).Contains (Value)
              or else Selection.Is_Logical_Immediate (Value, 32)
                /= Valid (False).Contains (Value and 16#FFFF_FFFF#)
            then
               Wrong := Wrong + 1;
            end if;
         end;
      end loop;
      Landin.Testing.Check
        (Item, Wrong = 0
         and then Natural (Valid (True).Length) = 5_334
         and then Natural (Valid (False).Length) = 1_302
         and then not Selection.Is_Logical_Immediate (0, 64)
         and then not Selection.Is_Logical_Immediate
           (Selection.Word'Last, 64)
         and then not Selection.Is_Logical_Immediate (16#FFFF_FFFF#, 32),
         "logical immediates are exactly the rotated repeated runs;"
         & Natural'Image (Wrong) & " disagree");
      Landin.Testing.Check
        (Item, Selection.Arithmetic_Immediate (4095) = "#4095"
         and then Selection.Arithmetic_Immediate (4096) = "#1, lsl #12"
         and then Selection.Arithmetic_Immediate (16#FFF000#)
           = "#4095, lsl #12"
         and then Selection.Arithmetic_Immediate (4097) = ""
         and then Selection.Arithmetic_Immediate (16#1000000#) = "",
         "arithmetic immediates are twelve bits, shifted or not");
      Landin.Testing.Check
        (Item, Selection.Immediate ("x9", 0) = "movz x9, #0"
         and then Selection.Immediate ("x9", Selection.Word'Last)
           = "movn x9, #0"
         and then Selection.Immediate ("x14", 139_968)
           = "movz x14, #8896" & LF & "movk x14, #2, lsl #16"
         and then Selection.Immediate ("x9", 16#FFFF_FFFF_FFFF_0001#)
           = "movn x9, #65534",
         "a constant takes the fewest move-wide lines");
      --  Every imm8 expands to an encodable pattern at both widths, and
      --  a pattern one bit away from it is not one.
      for Encoded in Selection.Word range 0 .. 255 loop
         declare
            A : constant Selection.Word := Encoded / 128;
            B : constant Selection.Word := Encoded / 64 and 1;
            CDEFGH : constant Selection.Word := Encoded and 63;
            Double : constant Selection.Word :=
              A * 2 ** 63 + (1 - B) * 2 ** 62 + B * 16#FF# * 2 ** 54
              + CDEFGH * 2 ** 48;
            Single : constant Selection.Word :=
              A * 2 ** 31 + (1 - B) * 2 ** 30 + B * 16#1F# * 2 ** 25
              + CDEFGH * 2 ** 19;
         begin
            if Selection.Float_Immediate (Double, False) /= ""
              and then Selection.Float_Immediate (Single, True) /= ""
              and then Selection.Float_Immediate (Double + 1, False) = ""
              and then Selection.Float_Immediate (Single + 1, True) = ""
            then
               Floats := Floats + 1;
            end if;
         end;
      end loop;
      Landin.Testing.Check
        (Item, Floats = 256
         and then Selection.Float_Immediate (16#4010_0000_0000_0000#, False)
           = "#4.0"
         and then Selection.Float_Immediate (16#BFC0_0000_0000_0000#, False)
           = "#-0.125"
         and then Selection.Float_Immediate (16#403F_0000_0000_0000#, False)
           = "#31.0"
         and then Selection.Float_Immediate (16#3FF8_0000#, True)
           = "#1.9375"
         and then Selection.Float_Immediate (0, False) = ""
         and then Selection.Float_Immediate
           (16#3FB9_9999_9999_999A#, False) = "",
         "fmov's 256 immediates at each width, written exactly");
   end Selection_Immediates;

   --  Every sequence Divide_By_Constant selects, run by a small model of
   --  the instructions it may contain, against Ada's own division and
   --  remainder: every 8-bit dividend by every 8-bit divisor, and at the
   --  wider widths each divisor up to 1100, those beside every power of
   --  two, the largest and a pseudo-random spread, over the width's
   --  extreme dividends, those beside the divisor and its largest
   --  multiples and a pseudo-random spread.  Each sign of a signed divisor
   --  and three placements of dividend and result, one shared with the
   --  scratch register, are selected in turn.  The model refuses any
   --  register outside the ones the selection is allowed to write, and a
   --  result that claims to be zero-extended and is not.
   procedure Reciprocals_Select_Exactly
     (Item : in out Landin.Testing.Context)
   is
      package R renames Landin.Backend.Reciprocals;
      use type Interfaces.Integer_64;
      subtype Word is Selection.Word;
      subtype Wide is Interfaces.Integer_64;
      function As_Wide is new Ada.Unchecked_Conversion (Word, Wide);
      function As_Word is new Ada.Unchecked_Conversion (Wide, Word);

      type Operation is
        (Move_Zero, Move_Not, Move_Keep, High, Signed_High, Add, Sub,
         Shift_Right, Shift_Signed, And_Mask, Negate, Multiply_Subtract,
         Copy, Extend_8, Extend_16, Extend_32);
      type Step is record
         Op : Operation := Copy;
         D, N, M, A : Natural := 0;
         Value : Word := 0;
         Shift : Natural := 0;
      end record;
      type Steps is array (Positive range 1 .. 16) of Step;
      type Registers is array (0 .. 30) of Word;
      type Word_Array is array (Positive range <>) of Word;

      Seed : Word := 16#9E37_79B9_7F4A_7C15#;
      Checked : Natural := 0;
      Failed : Natural := 0;
      First_Failure : US.Unbounded_String;
      Sequences : Natural := 0;

      function Upper (Left, Right : Word) return Word;
      function Signed_Upper (Left, Right : Word) return Word;
      function Next return Word;
      procedure Fail (Text : String);
      procedure Parse
        (Lines : String; Program : out Steps; Length : out Natural;
         Result : Natural);
      function Run
        (Program : Steps; Length : Natural; Input : Natural;
         Dividend : Word) return Registers;
      procedure Divisor
        (Bits : R.Dividend_Bits; Signed : Boolean; Magnitude : Word;
         Negative : Boolean);
      procedure Divisors (Bits : R.Dividend_Bits; Signed : Boolean);

      function Upper (Left, Right : Word) return Word is
         Mask : constant Word := 16#FFFF_FFFF#;
         Low_Low : constant Word := (Left and Mask) * (Right and Mask);
         Low_High : constant Word := (Left and Mask) * (Right / 2 ** 32);
         High_Low : constant Word := (Left / 2 ** 32) * (Right and Mask);
         Middle : constant Word :=
           Low_Low / 2 ** 32 + (Low_High and Mask) + (High_Low and Mask);
      begin
         return (Left / 2 ** 32) * (Right / 2 ** 32)
           + Low_High / 2 ** 32 + High_Low / 2 ** 32 + Middle / 2 ** 32;
      end Upper;

      function Signed_Upper (Left, Right : Word) return Word is
        (Upper (Left, Right)
         - (if Left >= 2 ** 63 then Right else 0)
         - (if Right >= 2 ** 63 then Left else 0));

      function Next return Word is
      begin
         Seed := Seed * 6_364_136_223_846_793_005 + 1_442_695_040_888_963_407;
         return Seed xor Seed / 2 ** 31;
      end Next;

      procedure Fail (Text : String) is
      begin
         if Failed = 0 then
            First_Failure := US.To_Unbounded_String (Text);
         end if;
         Failed := Failed + 1;
      end Fail;

      --  One instruction per line, in the forms the selection writes.
      --  Any other line, or a write to a register the selection may not
      --  touch, is a failure.
      procedure Parse
        (Lines : String; Program : out Steps; Length : out Natural;
         Result : Natural)
      is
         First : Positive := Lines'First;

         procedure Line (Text : String);

         procedure Line (Text : String) is
            Space : constant Natural := Ada.Strings.Fixed.Index (Text, " ");
            Mnemonic : constant String := Text (Text'First .. Space - 1);
            Operands : array (1 .. 5) of US.Unbounded_String;
            Count_Of : Natural := 0;
            Start : Positive := Space + 1;
            Current : Step;

            function Register (Index : Positive) return Natural is
              (Natural'Value (US.Slice (Operands (Index), 2,
                 US.Length (Operands (Index)))));
            function Number (Text : String) return Word is
              (if Text'Length > 3
                  and then Text (Text'First .. Text'First + 2) = "#0x"
               then Word'Value ("16#" & Text (Text'First + 3 .. Text'Last)
                                & "#")
               else Word'Value (Text (Text'First + 1 .. Text'Last)));
            --  A trailing `lsl #n` or `lsr #n`.
            function Shifted (Index : Positive) return Natural is
              (if Index <= Count_Of
               then Natural'Value (US.Slice (Operands (Index), 6,
                      US.Length (Operands (Index))))
               else 0);
         begin
            for Index in Space + 1 .. Text'Last + 1 loop
               if Index > Text'Last or else Text (Index) = ',' then
                  Count_Of := Count_Of + 1;
                  Operands (Count_Of) := US.To_Unbounded_String
                    (Ada.Strings.Fixed.Trim
                       (Text (Start .. Index - 1), Ada.Strings.Both));
                  Start := Index + 1;
               end if;
            end loop;
            Current.D := Register (1);
            if Mnemonic in "movz" | "movn" | "movk" then
               Current.Op := (if Mnemonic = "movz" then Move_Zero
                              elsif Mnemonic = "movn" then Move_Not
                              else Move_Keep);
               Current.Value := Number (US.To_String (Operands (2)));
               Current.Shift := Shifted (3);
            elsif Mnemonic in "umulh" | "smulh" | "sub" then
               Current.Op := (if Mnemonic = "umulh" then High
                              elsif Mnemonic = "smulh" then Signed_High
                              else Sub);
               Current.N := Register (2);
               Current.M := Register (3);
            elsif Mnemonic = "add" then
               Current.Op := Add;
               Current.N := Register (2);
               Current.M := Register (3);
               Current.Shift := Shifted (4);
            elsif Mnemonic in "lsr" | "asr" | "and" then
               Current.Op := (if Mnemonic = "lsr" then Shift_Right
                              elsif Mnemonic = "asr" then Shift_Signed
                              else And_Mask);
               Current.N := Register (2);
               Current.Value := Number (US.To_String (Operands (3)));
            elsif Mnemonic in "neg" | "mov" | "sxtb" | "sxth" | "sxtw" then
               Current.Op := (if Mnemonic = "neg" then Negate
                              elsif Mnemonic = "mov" then Copy
                              elsif Mnemonic = "sxtb" then Extend_8
                              elsif Mnemonic = "sxth" then Extend_16
                              else Extend_32);
               Current.N := Register (2);
            elsif Mnemonic = "msub" then
               Current.Op := Multiply_Subtract;
               Current.N := Register (2);
               Current.M := Register (3);
               Current.A := Register (4);
            else
               Fail ("unmodelled line " & Text);
               return;
            end if;
            if Current.D not in 9 | 11 | 12 | 14
              and then Current.D /= Result
            then
               Fail ("writes x" & Natural'Image (Current.D) & ": " & Text);
            end if;
            Length := Length + 1;
            Program (Length) := Current;
         end Line;
      begin
         Length := 0;
         for Index in Lines'Range loop
            if Lines (Index) = LF then
               Line (Lines (First .. Index - 1));
               First := Index + 1;
            end if;
         end loop;
         Line (Lines (First .. Lines'Last));
         if Length = 0 or else Program (Length).D /= Result then
            Fail ("the result is not written last: " & Lines);
         end if;
      end Parse;

      function Run
        (Program : Steps; Length : Natural; Input : Natural;
         Dividend : Word) return Registers
      is
         X : Registers := [others => 16#DEAD_BEEF_DEAD_BEEF#];

         function Sign (Value : Word; Bits : Natural) return Word is
           (if (Value / 2 ** (Bits - 1) and 1) = 1
            then (Value and (2 ** Bits - 1)) - 2 ** Bits
            else Value and (2 ** Bits - 1));
      begin
         X (Input) := Dividend;
         for Index in 1 .. Length loop
            declare
               S : Step renames Program (Index);
               N : constant Word := X (S.N);
               M : constant Word := X (S.M);
            begin
               X (S.D) :=
                 (case S.Op is
                     when Move_Zero => S.Value * 2 ** S.Shift,
                     when Move_Not => not (S.Value * 2 ** S.Shift),
                     when Move_Keep =>
                       (X (S.D) and not (16#FFFF# * 2 ** S.Shift))
                       or S.Value * 2 ** S.Shift,
                     when High => Upper (N, M),
                     when Signed_High => Signed_Upper (N, M),
                     when Add => N + M / 2 ** S.Shift,
                     when Sub => N - M,
                     when Shift_Right => N / 2 ** Natural (S.Value),
                     when Shift_Signed =>
                       (if N >= 2 ** 63
                        then not ((not N) / 2 ** Natural (S.Value))
                        else N / 2 ** Natural (S.Value)),
                     when And_Mask => N and S.Value,
                     when Negate => 0 - N,
                     when Multiply_Subtract => X (S.A) - N * M,
                     when Copy => N,
                     when Extend_8 => Sign (N, 8),
                     when Extend_16 => Sign (N, 16),
                     when Extend_32 => Sign (N, 32));
            end;
         end loop;
         return X;
      end Run;

      procedure Divisor
        (Bits : R.Dividend_Bits; Signed : Boolean; Magnitude : Word;
         Negative : Boolean)
      is
         Mask : constant Word :=
           (if Bits = 64 then Word'Last else 2 ** Bits - 1);
         Placements : constant array (0 .. 2) of Natural := [20, 9, 20];
         Results : constant array (0 .. 2) of Natural := [21, 9, 9];
         Placement : constant Natural := Natural (Magnitude mod 3);
         Input : constant Natural := Placements (Placement);
         Output : constant Natural := Results (Placement);
         Divisor_Value : constant Wide :=
           (if not Signed then 0
            elsif Negative then -Wide (Magnitude - 1) - 1
            else Wide (Magnitude));
         Least : constant Word := (if Signed then 2 ** (Bits - 1) else 0);
         Programs : array (Boolean) of Steps;
         Lengths : array (Boolean) of Natural := [0, 0];
         Claims : array (Boolean) of Boolean := [False, False];

         procedure Try (Dividend : Word);

         procedure Try (Dividend : Word) is
            Pattern : constant Word := Dividend and Mask;
            Value : constant Wide :=
              (if Signed then As_Wide
                 ((if (Pattern and Least) /= 0 then Pattern - 2 * Least
                   else Pattern))
               else 0);
         begin
            for Remainder in Boolean loop
               declare
                  Final : constant Registers :=
                    Run (Programs (Remainder), Lengths (Remainder), Input,
                         Pattern);
                  Got : constant Word := Final (Output);
                  Expected : constant Word :=
                    (if not Signed
                     then (if Remainder then Pattern mod Magnitude
                           else Pattern / Magnitude)
                     else As_Word
                       (if Remainder then Value rem Divisor_Value
                        else Value / Divisor_Value)) and Mask;
               begin
                  Checked := Checked + 1;
                  if (Got and Mask) /= Expected
                    or else (Claims (Remainder) and then Got /= Expected)
                  then
                     Fail ((if Signed then "i" else "u")
                           & R.Dividend_Bits'Image (Bits)
                           & (if Remainder then " %" else " /")
                           & (if Negative then " -" else " ")
                           & Word'Image (Magnitude) & " of"
                           & Word'Image (Pattern) & " gave"
                           & Word'Image (Got));
                  end if;
               end;
            end loop;
         end Try;
      begin
         if not Selection.Divides_By_Constant
           (Bits, Signed, Magnitude, Negative, Reciprocal => True)
         then
            return;
         end if;
         for Remainder in Boolean loop
            declare
               Lines : US.Unbounded_String;
            begin
               Selection.Divide_By_Constant
                 (Bits, Signed, Remainder, Magnitude, Negative,
                  "x" & Ada.Strings.Fixed.Trim
                    (Natural'Image (Input), Ada.Strings.Both),
                  "x" & Ada.Strings.Fixed.Trim
                    (Natural'Image (Output), Ada.Strings.Both),
                  Lines, Claims (Remainder));
               Parse (US.To_String (Lines), Programs (Remainder),
                      Lengths (Remainder), Output);
               Sequences := Sequences + 1;
            end;
         end loop;
         if Bits = 8 then
            for Dividend in Word range 0 .. 255 loop
               Try (Dividend);
            end loop;
            return;
         end if;
         for Edge of Word_Array'
           [0, 1, 2, Mask, Mask - 1, Mask / 2, Mask / 2 + 1,
            Magnitude - 1, Magnitude, Magnitude + 1,
            2 * Magnitude - 1, Mask / Magnitude * Magnitude,
            Mask / Magnitude * Magnitude - 1,
            0 - Magnitude, 1 - Magnitude, 0 - 2 * Magnitude]
         loop
            Try (Edge);
         end loop;
         for Spread in 1 .. 40 loop
            Try (Next);
         end loop;
      end Divisor;

      procedure Divisors (Bits : R.Dividend_Bits; Signed : Boolean) is
         Width : constant Natural := (if Signed then Bits - 1 else Bits);
         Largest : constant Word :=
           (if Width = 64 then Word'Last else 2 ** Width - 1);

         procedure Both (Magnitude : Word);

         procedure Both (Magnitude : Word) is
         begin
            if Magnitude in 1 .. Largest then
               Divisor (Bits, Signed, Magnitude, Negative => False);
            end if;
            if Signed and then Magnitude in 1 .. Largest + 1 then
               Divisor (Bits, Signed, Magnitude, Negative => True);
            end if;
         end Both;
      begin
         if Bits = 8 then
            for Magnitude in Word range 1 .. Largest + 1 loop
               Both (Magnitude);
            end loop;
            return;
         end if;
         for Magnitude in Word range 1 .. 1_100 loop
            Both (Magnitude);
         end loop;
         for Power in 11 .. Width loop
            Both (2 ** Power - 1);
            Both (2 ** Power);
            Both (2 ** Power + 1);
            Both (2 ** Power + 2 ** (Power - 1));
         end loop;
         Both (Largest);
         Both (Largest - 1);
         for Spread in 1 .. 32 loop
            Both (Next and Largest);
         end loop;
      end Divisors;
   begin
      for Bits in R.Dividend_Bits loop
         Divisors (Bits, Signed => False);
         Divisors (Bits, Signed => True);
      end loop;
      Landin.Testing.Check
        (Item, Failed = 0 and then Checked > 1_000_000
         and then Sequences > 10_000,
         "every selected quotient and remainder is the division's;"
         & Natural'Image (Failed) & " of" & Natural'Image (Checked)
         & " differ, first " & US.To_String (First_Failure));
   end Reciprocals_Select_Exactly;

   --  Size and speed compute where the result lives with immediates that
   --  fit: the checked u32 product of fasta's generator is one widening
   --  multiply and a test of its upper half, its sum one flag-setting add
   --  in the 32-bit view.  Speed multiplies by the modulus's reciprocal.
   --  The reference profile keeps its placed constants, the accumulator
   --  and the 64-bit fit test.
   procedure Arithmetic_Shapes (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower
        (Item, Work,
         "public step: (inout seed: u32) -> (value: u32) = "
         & "seed = (seed * 3877 + 29573) % 139968 value = seed end step "
         & "public bits: (a: u64, b: u8) -> (r: u64) = "
         & "r = (a & 255) | u64(b) r = r ^ 4294967295 end bits "
         & "public count: (n: i32) -> (r: i32) = mut i: i32 = 0 "
         & "while i < n do inc i end while r = i - 5 end count");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, Objective);
         begin
            if Objective = Opt.None then
               Landin.Testing.Check
                 (Item, Contains (Text, HT & "udiv x11, x9, x10")
                  and then Contains (Text, HT & "mul x9, x9, x10")
                  and then Contains (Text, HT & "movz x9, #255" & LF)
                  and then not Contains (Text, "umull")
                  and then not Contains (Text, "#0xff"),
                  "none keeps the accumulator, placed constants and the"
                  & " 64-bit fit test");
            else
               Landin.Testing.Check
                 (Item, Contains (Text, "umull x")
                  and then Contains (Text, ", #0xffffffff00000000")
                  and then Contains (Text, HT & "adds w")
                  and then Contains (Text, ", #0xff" & LF)
                  and then Contains (Text, ", #0xffffffff" & LF)
                  and then Contains (Text, ", #1" & LF & HT & "b.vs ")
                  and then Contains (Text, HT & "subs w")
                  and then not Contains (Text, "movz x9, #255" & LF)
                  and then not Contains (Text, "movz x9, #1" & LF),
                  "size and speed compute in the result's view with"
                  & " immediates and the widening multiply");
               Landin.Testing.Check
                 (Item, Contains (Text, "udiv") = (Objective = Opt.Size)
                  and then Contains (Text, "umulh") = (Objective = Opt.Speed),
                  "only speed multiplies by the modulus's reciprocal");
            end if;
         end;
      end loop;
      --  D2251: a product by a power of two no check reads, a wrapping
      --  one here as a proved one, is a shift at size and speed, its
      --  constant made nowhere.
      declare
         Wrapping : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_Arm64);
      begin
         Lower
           (Item, Wrapping,
            "public scaled: (n: u64) -> (r: u64) = r = n *% 8 end scaled");
         for Objective in Opt.Objective loop
            declare
               Text : constant String := Emitted (Wrapping, Objective);
            begin
               Landin.Testing.Check
                 (Item, Objective = Opt.None
                  or else (Contains (Text, HT & "lsl x")
                           and then Contains (Text, ", #3" & LF)
                           and then not Contains (Text, HT & "mul ")),
                  "a product by eight no check reads is a shift at size "
                  & "and speed");
            end;
         end loop;
      end;
   end Arithmetic_Shapes;

   --  D4156: u32 of a u64 shifted right by 32 or more is read where the
   --  shift left it at size and speed, with no mov or ubfx; by 31 the
   --  conversion still tests the value, and none keeps its sequence.
   procedure Narrowed_Shifts_Move_Nothing
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);

      --  The lines of Name's routine in Text, or none.
      function Routine (Text, Name : String) return String;

      function Routine (Text, Name : String) return String is
         First : constant Natural :=
           Ada.Strings.Fixed.Index (Text, LF & Name & ":" & LF);
         Last : constant Natural :=
           Ada.Strings.Fixed.Index (Text, ".size " & Name & ",");
      begin
         return (if First = 0 or else Last <= First then ""
                 else Text (First .. Last));
      end Routine;
   begin
      Lower
        (Item, Work,
         "public high: (x: u64) -> (r: u32) = r = u32(x >> 32) end high "
         & "public top: (x: u64) -> (r: u32) = r = u32(x >> 63) end top "
         & "public wide: (x: u64) -> (r: u32) = r = u32(x >> 31) end wide");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, Objective);
            High : constant String := Routine (Text, "high");
            Top : constant String := Routine (Text, "top");
            Wide : constant String := Routine (Text, "wide");
         begin
            Landin.Testing.Check
              (Item, High'Length > 0 and then Top'Length > 0
               and then Contains (Wide, "ubfx x14, x9, #0, #32")
               and then
                 (if Objective = Opt.None
                  then Contains (High, "ubfx") and then Contains (Top, "ubfx")
                  else Contains (High, HT & "lsr x")
                    and then Contains (High, ", #32" & LF)
                    and then Contains (Top, ", #63" & LF)
                    and then not Contains (High, "ubfx")
                    and then not Contains (Top, "ubfx")
                    and then not Contains (High, "x9")
                    and then not Contains (Top, "x9")),
               "a shift by 32 or more narrows with no mov or ubfx at size "
               & "and speed; a shift by 31 still tests the value");
         end;
      end loop;
   end Narrowed_Shifts_Move_Nothing;

   --  Speed divides by every known divisor without a divide instruction
   --  or the division's traps, at every width; size and none keep the
   --  divide for any divisor that is not a power of two, and size and
   --  speed shift or mask for one that is.
   procedure Speed_Multiplies_Known_Divisors
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower
        (Item, Work,
         "public a: (n: u8) -> (r: u8) = r = n / 10 end a "
         & "public b: (n: i16) -> (r: i16) = r = n % -7 end b "
         & "public c: (n: u32) -> (r: u32) = r = n % 139968 end c "
         & "public d: (n: i32) -> (r: i32) = r = n / -1000 end d "
         & "public e: (n: u64) -> (r: u64) = r = n / 7 end e "
         & "public f: (n: i64) -> (r: i64) = r = n % 641 end f "
         & "public g: (n: u32) -> (r: u32) = r = n / 16 end g "
         & "public h: (n: i64) -> (r: i64) = r = n % -8 end h");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, Objective);
            Divides : constant Natural :=
              Count (Text, HT & "udiv ") + Count (Text, HT & "sdiv ");
            Traps : constant Natural := Count (Text, "_trap" & LF);
         begin
            if Objective = Opt.Speed then
               Landin.Testing.Check
                 (Item, Divides = 0 and then Traps = 0
                  and then Count (Text, HT & "umulh ") = 3
                  and then Count (Text, HT & "smulh ") = 3
                  and then Contains (Text, HT & "lsr x")
                  and then Contains (Text, ", #0xfffffffffffffff8" & LF),
                  "speed multiplies by six reciprocals, shifts and masks"
                  & " for two powers of two, and keeps no trap");
            else
               Landin.Testing.Check
                 (Item, Divides = (if Objective = Opt.None then 8 else 6)
                  and then not Contains (Text, "mulh"),
                  "size and none divide by known divisors, size by no"
                  & " power of two");
            end if;
         end;
      end loop;
   end Speed_Multiplies_Known_Divisors;

   --  An optimized comparison that the next branch tests is a cmp or fcmp
   --  and one conditional branch, inverted to fall through to the block
   --  that follows; an fcmp's conditions each split an unordered pair as
   --  D162 does, so no NaN test is added.  The reference profile makes
   --  every verdict a bool first and tests it.
   procedure Comparisons_Branch_On_Flags
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower
        (Item, Work,
         "public probe: (a: f64, b: f32, c: f32, n: u32) -> (r: u32) = "
         & "r = 0 "
         & "if a < 1.0 then r = 1 end if "
         & "if a >= 2.0 then r = 2 end if "
         & "if b <= c then r = 3 end if "
         & "if b > c then r = 4 end if "
         & "if a == 0.0 then r = 5 end if "
         & "if b <> c then r = 6 end if "
         & "while r < n do inc r end while end probe "
         & "public value: (a: f64, b: f64) -> (r: bool) = r = a < b "
         & "end value");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, Objective);
            Probe : constant String := Routine (Text, "probe");
         begin
            if Objective = Opt.None then
               Landin.Testing.Check
                 (Item, Count (Probe, HT & "cset w9, ") = 7
                  and then Count (Probe, HT & "cbnz w9, ") = 7,
                  "the reference profile stores each verdict and tests it");
            else
               Landin.Testing.Check
                 (Item, Probe /= "" and then not Contains (Probe, "cset")
                  and then not Contains (Probe, "cbnz")
                  and then Count (Probe, HT & "fcmp d") = 3
                  and then Count (Probe, ", #0.0" & LF) = 1
                  and then Count (Probe, HT & "fcmp s") = 3
                  and then Count (Probe, HT & "b.vs") = 0
                  and then Contains (Probe, HT & "b.pl ")
                  and then Contains (Probe, HT & "b.lt ")
                  and then Contains (Probe, HT & "b.hi ")
                  and then Contains (Probe, HT & "b.le ")
                  and then Contains (Probe, HT & "b.ne ")
                  and then Contains (Probe, HT & "b.eq ")
                  and then Contains (Probe, HT & "b.hs "),
                  "size and speed branch on the comparisons' own flags,"
                  & " each inverted to fall through");
               Landin.Testing.Check
                 (Item, Contains (Routine (Text, "value"), "cset w"),
                  "a comparison that is a value still sets one");
            end if;
         end;
      end loop;
   end Comparisons_Branch_On_Flags;

   --  Size and speed place no constant that only selection reads: an
   --  f64 two or four is fmov's immediate and any other float goes
   --  through x9 straight into its register.  None stores each to a frame
   --  home and reloads it.
   procedure Constants_Live_Nowhere (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower
        (Item, Work,
         "public scale: (a: f64) -> (r: f64) = "
         & "mut x: f64 = 0.0 x = a * 2.0 r = x / 4.0 + 0.1 end scale");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, Objective);
         begin
            if Objective = Opt.None then
               Landin.Testing.Check
                 (Item, not Contains (Text, "#2.0")
                  and then Contains (Text, HT & "movz x9, #0" & LF
                                     & HT & "stur x9, "),
                  "none places every constant");
            else
               Landin.Testing.Check
                 (Item, Contains (Text, HT & "fmov d17, #2.0" & LF)
                  and then Contains (Text, HT & "fmov d17, #4.0" & LF)
                  and then Contains (Text, HT & "fmov d17, x9" & LF)
                  and then not Contains (Text, "movz x9, #0" & LF),
                  "size and speed put constants straight where they are"
                  & " used");
            end if;
         end;
      end loop;
   end Constants_Live_Nowhere;

   --  Speed moves a fixed extent of up to 64 bytes as straight pairs of
   --  words and a narrower tail, with no alignment test or loop; a longer
   --  one, and every one at size and none, keeps the loop.
   procedure Speed_Unrolls_Transfers
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower
        (Item, Work,
         "mut pair: [2]usize mut other: [2]usize "
         & "mut odd: [61]u8 mut copy: [61]u8 "
         & "mut wide: [9]usize mut wider: [9]usize "
         & "public move: () -> none = other = pair copy = odd "
         & "wider = wide pair = zeroed end move");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, Objective);
            Loops : constant Natural := Count (Text, "_words:");
         begin
            if Objective = Opt.Speed then
               Landin.Testing.Check
                 (Item, Loops = 1
                  and then Contains (Text, HT & "ldp x12, x13, [x10]" & LF)
                  and then Contains (Text, HT & "stp x12, x13, [x9, #32]")
                  and then Contains (Text, HT & "ldr w12, [x10, #56]")
                  and then Contains (Text, HT & "ldrb w12, [x10, #60]")
                  and then Contains (Text, HT & "stp xzr, xzr, [x9]" & LF),
                  "speed moves sixteen and sixty-one bytes straight,"
                  & " seventy-two in a loop");
            else
               Landin.Testing.Check
                 (Item, Loops = 4,
                  "size and none keep one loop per transfer");
            end if;
         end;
      end loop;
   end Speed_Unrolls_Transfers;

   --  Size and speed reach a frame cell with one subtraction from the
   --  frame pointer, and save and restore the callee-saved registers two
   --  adjacent homes at a time, from x15 set once when the homes lie past
   --  the unscaled range.  None builds every offset in a register first.
   procedure Frames_Reach_Homes (Item : in out Landin.Testing.Context) is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower
        (Item, Work,
         "weigh: (value: u64) -> (r: u64) = r = value * 3 + 1 end weigh "
         & "public sum: (values: [64]u64, n: usize) -> (r: u64) = "
         & "mut total: u64 = 0 mut at: usize = 0 "
         & "while at < n do total = total + weigh(values[at]) inc at "
         & "end while r = total end sum");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, Objective);
         begin
            if Objective = Opt.None then
               Landin.Testing.Check
                 (Item, Contains (Text, HT & "movz x9, #512" & LF
                                  & HT & "sub x9, x29, x9" & LF)
                  and then not Contains (Text, HT & "stp x20, x19"),
                  "none builds each frame offset in a register");
            else
               Landin.Testing.Check
                 (Item, Contains (Text, HT & "sub x9, x29, #512" & LF)
                  and then not Contains (Text, "sub x9, x29, x9"),
                  "size and speed subtract a frame offset directly");
            end if;
            if Objective = Opt.Speed then
               Landin.Testing.Check
                 (Item, Contains (Text, HT & "sub x15, x29, #")
                  and then Contains (Text, HT & "stp x20, x19, [x15")
                  and then Contains (Text, HT & "ldp x20, x19, [x15")
                  and then not Contains (Text, HT & "movz x15, "),
                  "speed saves pairs of registers from one base");
            end if;
         end;
      end loop;
   end Frames_Reach_Homes;

   --  D1404: size runs the allocator as speed does, so a loop's count
   --  and running total stay in registers across its iterations, which
   --  store nothing to the frame.  None keeps every one in its home.
   procedure Size_Keeps_Loops_In_Registers
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower
        (Item, Work,
         "public sum: (values: []u64) -> (r: u64) = "
         & "mut total: u64 = 0 first: usize = 0 "
         & "for i in first..<lenof values do total = total + values[i] "
         & "end for r = total end sum");
      for Objective in Opt.Objective loop
         declare
            Text : constant String :=
              Routine (Emitted (Work, Objective), "sum");
            Head : constant Natural := Ada.Strings.Fixed.Index
              (Text, LF & ".L1_2:" & LF);
            Exit_Block : constant Natural :=
              (if Head = 0 then 0
               else Ada.Strings.Fixed.Index
                 (Text (Head .. Text'Last), LF & ".L1_4:" & LF));
            Body_Text : constant String :=
              (if Exit_Block = 0 then "" else Text (Head .. Exit_Block));
         begin
            Landin.Testing.Check
              (Item, Body_Text /= ""
               and then Contains (Body_Text, "stur") = (Objective = Opt.None),
               "the loop stores to its frame only without optimization at "
               & Opt.Objective'Image (Objective));
         end;
      end loop;
   end Size_Keeps_Loops_In_Registers;

   --  D2164: at speed a value whose last use stores it into a slot
   --  held in a register is made in that register when nothing reads
   --  the slot's old contents in between, so a loop's rotation of
   --  three words adds into one and moves only the others.  D2165: a
   --  32-bit complement is one `mvn` in the 32-bit view.
   procedure Stores_Into_Slot_Registers
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower
        (Item, Work,
         "public spin: (n: usize, k: u32) -> (r: u32) = "
         & "mut a: u32 = k mut b: u32 = 1 mut c: u32 = 2 "
         & "for i in usize(0)..<n do "
         & "t: u32 = (a & b) ^ (~a & c) "
         & "c = b b = a a = t +% c end for r = a +% b +% c end spin");
      declare
         Whole : constant String :=
           Routine (Emitted (Work, Opt.Speed), "spin");
         --  The loop's body ends by jumping to its step; the line before
         --  that jump makes a's new value.
         Jump : constant Natural := Ada.Strings.Fixed.Index
           (Whole, LF & HT & "b .L1_5" & LF);
         Line : constant Natural :=
           (if Jump = 0 then 0
            else Ada.Strings.Fixed.Index
              (Whole (Whole'First .. Jump - 1), LF & HT,
               Going => Ada.Strings.Backward));
      begin
         Landin.Testing.Check
           (Item, Contains (Whole, HT & "mvn w")
            and then not Contains (Whole, "ubfx"),
            "a 32-bit complement is one mvn in the 32-bit view");
         Landin.Testing.Check
           (Item, Line /= 0
            and then Whole (Line + 2 .. Line + 6) = "add w",
            "the sum is made in a's register, not moved into it:" & LF
            & Whole);
      end;
   end Stores_Into_Slot_Registers;

   --  D2714: a value read after its store is made in its slot's
   --  register too: the decremented index, the loaded byte, whose slot
   --  opens at its store, and the incremented count, each read after
   --  its store, are made where they are kept, and the loop moves
   --  nothing between registers.
   procedure Stores_Early_Into_Slot_Registers
     (Item : in out Landin.Testing.Context)
   is
      Whole : constant String := Routine
        (Converted
           (Item,
            "public scan: (s: []u8, t: [256]u8) -> (n: usize) = "
            & "mut at: usize = lenof s mut w: usize = 0 "
            & "mut sum: usize = 0 "
            & "while at > 0 do dec at b: u8 = s[at] "
            & "continue when b == 10 "
            & "sum = sum +% usize(t[usize(b)]) inc w "
            & "if w == 60 then sum = sum +% w end if end while "
            & "n = w +% sum end scan",
            Opt.Speed),
         "scan");
      First : constant Natural :=
        Ada.Strings.Fixed.Index (Whole, LF & ".L1_2:" & LF);
      Last : constant Natural :=
        Ada.Strings.Fixed.Index (Whole, LF & ".L1_4:" & LF);
   begin
      Landin.Testing.Check
        (Item, First /= 0 and then Last > First
         and then not Contains (Whole (First .. Last), HT & "mov "),
         "the loop makes each stored value in its slot's register:"
         & LF & Whole);
   end Stores_Early_Into_Slot_Registers;

   --  A slice element is the inclusive range from its index to itself:
   --  size and speed check the upper edge and leave out the lower one,
   --  the index against itself, which cannot fail.  None checks both.
   procedure Slice_Elements_Check_Once
     (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower
        (Item, Work,
         "public probe: (words: []u64, i: usize) -> (r: u64) = "
         & "r = words[i] end probe");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, Objective);
            Guards : constant Natural :=
              Count (Text, "_trap" & LF);
         begin
            Landin.Testing.Check_Equal
              (Item, Guards, (if Objective = Opt.None then 2 else 1),
               "a slice element's guards at "
               & Opt.Objective'Image (Objective));
         end;
      end loop;
   end Slice_Elements_Check_Once;

   --  D5457: an atom check compares with immediates, a run of codes in
   --  one unsigned test, and its last test branches to the trap rather
   --  than over a jump to it.  D5459: a search's verdict, whose one use is
   --  the branch after it, is that branch on the greatest byte.
   procedure Checks_Branch_Short (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "a: atom b: atom c: atom d: atom e: atom "
        & "three: type = b | c | d two: type = a | e "
        & "public probe: (cells: []three, i: usize) -> (r: bool) = "
        & "r = cells[i] == c end probe "
        & "public pick: (cells: []two, i: usize) -> (r: bool) = "
        & "r = cells[i] == a end pick "
        & "public find: (s: []u8, b: u8) -> (at: usize) = at = 0 "
        & "while at < lenof s do return when s[at] == b inc at end while "
        & "end find";

      function Laid_Out (Objective : Opt.Objective) return String;
      function Laid_Out (Objective : Opt.Objective) return String is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_Arm64);
         Report : Landin.Build_Reports.Report;
      begin
         Lower (Item, Work, Source);
         Landin.IR.Pipeline.Run_On_Verified
           (Landin.Stages.Code (Work).all, Landin.Targets.Linux_Arm64,
            (Objective, Opt.Off), Report);
         return Emitted (Work, Objective);
      end Laid_Out;
   begin
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Laid_Out (Objective);
            Probe : constant String := Routine (Text, "probe");
            Pick : constant String := Routine (Text, "pick");
            Find : constant String := Routine (Text, "find");
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            Landin.Testing.Check
              (Item, Probe /= "" and then Pick /= ""
               and then not Contains (Probe & Pick, "movz x14")
               and then Contains (Probe, ", #2" & LF & HT & "b.hi ")
               and then Contains (Probe, HT & "sub x14, x")
               and then not Contains (Probe, "b.lo")
               and then Contains (Pick, HT & "b.eq ")
               and then Contains (Pick, HT & "b.ne "),
               "an atom check compares with immediates and branches to"
               & " its trap" & Where);
            if Objective = Opt.Speed then
               Landin.Testing.Check
                 (Item, Contains (Find, HT & "umaxv ")
                  and then (Contains (Find, "umov w9, v16.b[0]" & LF & HT
                                      & "cbnz w9, ")
                            or else Contains
                              (Find, "umov w9, v16.b[0]" & LF & HT
                               & "cbz w9, ")),
                  "a search branches on its lanes' greatest byte");
            end if;
         end;
      end loop;
   end Checks_Branch_Short;

   function Converted
     (Item : in out Landin.Testing.Context;
      Source : String;
      Objective : Opt.Objective) return String
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Linux_Arm64);
   begin
      Lower (Item, Work, Source);
      Landin.IR.Simplification.Run
        (Landin.Stages.Code (Work).all, Landin.Targets.Linux_Arm64,
         Objective);
      Landin.IR.If_Conversion.Run
        (Landin.Stages.Code (Work).all, Landin.Targets.Linux_Arm64,
         Objective);
      return Emitted (Work, Objective);
   end Converted;

   procedure Carry_Flags (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "public carry: (a: u64,b: u64,h: u64) -> (r: u64) = "
        & "s: u64 = a +% b mut k: u64 = h "
        & "if s < a then k = k +% 1 end if r = k end carry "
        & "public borrow: (a: u64,b: u64,h: u64) -> (r: u64) = "
        & "s: u64 = a -% b mut k: u64 = h "
        & "if a < b then k = k -% 1 end if r = k +% s end borrow "
        & "public broken: (a: u64,b: u64,h: u64) -> (r: u64) = "
        & "s: u64 = a +% b mut k: u64 = h *% b "
        & "if s < a then k = k +% 1 end if r = k end broken";
      Text : constant String := Converted (Item, Source, Opt.Speed);
      Sum : constant String := Routine (Text, "carry");
      Difference : constant String := Routine (Text, "borrow");
   begin
      Landin.Testing.Check
        (Item, Contains (Sum, "adds ")
               and then Contains (Sum, ", hs")
               and then not Contains (Sum, "cmp "),
         "a wrapping sum supplies its carry");
      Landin.Testing.Check
        (Item, Contains (Difference, "subs ")
               and then Contains (Difference, "sbc x")
               and then not Contains (Difference, "cmp "),
         "a wrapping difference supplies its borrow");
      Landin.Testing.Check
        (Item, Contains (Routine (Text, "broken"), "cmp "),
         "an intervening product keeps the comparison");
   end Carry_Flags;

   --  D338: counting the elements a comparison holds for adds the flag
   --  cset takes from the comparison, and keeps the addition's check.
   --  A `usize` count that never passes its `usize` loop's counter has
   --  no check left (D2817), so it is cinc, as a wrapping count is.
   procedure Counted_Flag_Adds (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "public floats: (t: []f64, v: f64) -> (n: usize) = "
        & "mut k: usize = 0 first: usize = 0 "
        & "for i in first..<lenof t do if v >= t[i] then inc k end if "
        & "end for n = k end floats "
        & "public signed: (t: []i32, v: i32) -> (n: u32) = "
        & "mut k: u32 = 0 first: usize = 0 "
        & "for i in first..<lenof t do if t[i] < v then inc k end if "
        & "end for n = k end signed "
        & "public wrapped: (t: []u64, v: u64) -> (n: u64) = "
        & "mut k: u64 = 0 first: usize = 0 "
        & "for i in first..<lenof t do if t[i] > v then k = k +% 1 end if "
        & "end for n = k end wrapped";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
            Floats : constant String := Routine (Text, "floats");
            Signed : constant String := Routine (Text, "signed");
            Wrapped : constant String := Routine (Text, "wrapped");
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            Landin.Testing.Check
              (Item, Contains (Floats, HT & "fcmp d")
                     and then Contains (Floats, HT & "cinc x")
                     and then Contains (Floats, ", ge" & LF)
                     and then not Contains (Floats, "cset")
                     and then not Contains (Floats, "cbnz")
                     and then not Contains (Floats, "b.ge ")
                     and then not Contains (Floats, "b.lt "),
               "a float count proved below its counter is cinc" & Where);
            Landin.Testing.Check
              (Item, Contains (Signed, HT & "cset w")
                     and then Contains (Signed, ", lt" & LF)
                     and then Contains (Signed, HT & "adds w")
                     and then not Contains (Signed, "cbnz"),
               "a signed count adds cset's flag and keeps its check"
               & Where);
            Landin.Testing.Check
              (Item, Contains (Wrapped, HT & "cinc x")
                     and then Contains (Wrapped, ", hi" & LF)
                     and then not Contains (Wrapped, "cset"),
               "a count that cannot overflow is cinc" & Where);
         end;
      end loop;
      Landin.Testing.Check
        (Item, Contains
           (Routine (Converted (Item, Source, Opt.None), "floats"), "cbnz"),
         "none counts with a branch");
   end Counted_Flag_Adds;

   --  D2573: an element address carried to its accesses by temporaries,
   --  each element of a swap read and written, is not formed at size and
   --  speed while its base and index hold: every access reads through
   --  them, the array's own and a slice's alike, and no `add` of two
   --  registers is left.  At none each address is formed.
   procedure Addresses_Reach_Accesses
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "public swap: (inout values: [16]u8, i: usize, j: usize) -> none "
        & "= saved: u8 = values[i] values[i] = values[j] "
        & "values[j] = saved end swap "
        & "public swap_words: (words: []mut u32, i: usize, j: usize) "
        & "-> none = saved: u32 = words[i] words[i] = words[j] "
        & "words[j] = saved end swap_words";

      --  Whether some line of Text adds two registers.
      function Adds_Registers (Text : String) return Boolean;

      function Adds_Registers (Text : String) return Boolean is
         At_Line : Natural := Text'First;
      begin
         while At_Line <= Text'Last loop
            declare
               Stop : Natural :=
                 Ada.Strings.Fixed.Index (Text (At_Line .. Text'Last), [LF]);
            begin
               if Stop = 0 then
                  Stop := Text'Last + 1;
               end if;
               declare
                  Line : constant String := Text (At_Line .. Stop - 1);
               begin
                  if Contains (Line, HT & "add x")
                    and then not Contains (Line, "#")
                  then
                     return True;
                  end if;
               end;
               At_Line := Stop + 1;
            end;
         end loop;
         return False;
      end Adds_Registers;
   begin
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
            Swap : constant String := Routine (Text, "swap");
            Words : constant String := Routine (Text, "swap_words");
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            if Objective = Opt.None then
               Landin.Testing.Check
                 (Item, Adds_Registers (Swap),
                  "none forms an element's address" & Where);
            else
               Landin.Testing.Check
                 (Item, not Adds_Registers (Swap)
                        and then Count (Swap, "ldrb w") = 2
                        and then Count (Swap, "strb w") = 2
                        and then Count (Swap, ", x1]") = 2
                        and then Count (Swap, ", x2]") = 2,
                  "a swapped array element is read and written through "
                  & "its base and index" & Where);
               Landin.Testing.Check
                 (Item, not Adds_Registers (Words)
                        and then Count (Words, ", lsl #2]") = 4,
                  "a swapped slice element is read and written through "
                  & "its base and scaled index" & Where);
            end if;
         end;
      end loop;
   end Addresses_Reach_Accesses;

   --  D4520: at size and speed a field of an element, whose address the
   --  lowering stores in an address slot, is read and written at its
   --  offset from the slot's register rather than through an address
   --  formed for it; one past the scaled immediate's reach is still
   --  formed.  At speed the slot holds the element address's own
   --  register, so no move copies it.
   procedure Fields_Reached_At_Offsets
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "body: type = struct x: f64 vx: f64 pad: [40000]u8 far: u64 "
        & "end body "
        & "public kick: (inout b: [4]body, dt: f64) -> none = "
        & "first: usize = 0 n: usize = 4 "
        & "for i in first..<n do b[i].vx -= dt * b[i].x b[i].far += 1 "
        & "end for end kick";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
            Kick : constant String := Routine (Text, "kick");
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            Landin.Testing.Check
              (Item, Count (Kick, "ldr d") = 2
                     and then Count (Kick, ", #8]") = 2
                     and then Count (Kick, "str d") = 1
                     and then not Contains (Kick, "add x5, x5, #8")
                     and then not Contains (Kick, ", #8" & LF),
               "a field is read and written at its offset from its "
               & "element's register" & Where);
            Landin.Testing.Check
              (Item, Contains (Kick, "#40016"),
               "a field past the immediate's reach is formed" & Where);
            if Objective = Opt.Speed then
               Landin.Testing.Check
                 (Item, Count (Kick, HT & "mov x")
                          - Count (Kick, HT & "mov x29, sp") = 1,
                  "the address slots hold the element's register, and "
                  & "only the far field's address is copied" & Where);
            end if;
         end;
      end loop;
   end Fields_Reached_At_Offsets;

   --  D4720: an array of 16 bytes is held whole in a V register, its
   --  element-wise float and wrapping arithmetic one NEON instruction a
   --  lane operation, and a 64-bit lane's wrapping multiply and checked
   --  integer arithmetic keep D209's element loop.  A loop's sums stay in
   --  their register across it, at size and speed; sums a call is made
   --  among stay in their frame cell, never in v8-v15, whose upper halves
   --  a call does not keep.
   procedure Arrays_In_V_Registers (Item : in out Landin.Testing.Context)
   is
      function Image (N : Natural) return String
        is (Ada.Strings.Fixed.Trim (Natural'Image (N), Ada.Strings.Both));

      --  Keep 28 independent sums live on the back edge, with one
      --  register left for the scalar result.
      function Pressure return String;
      function Pressure return String is
         Text : US.Unbounded_String;
      begin
         US.Append (Text, "public pressure: (n: usize) -> (r: f64) =" & LF);
         for I in 1 .. 28 loop
            US.Append (Text, "    mut s" & Image (I)
                       & ": [2]f64 = zeroed" & LF);
         end loop;
         US.Append (Text, "    for k in 0..<n do" & LF);
         for I in 1 .. 28 loop
            declare
               S : constant String := "s" & Image (I);
            begin
               US.Append (Text, "        " & S & " = " & S & " + " & S & LF);
            end;
         end loop;
         US.Append (Text, "    end for" & LF & "    r = s1[0]");
         for I in 2 .. 28 loop
            US.Append (Text, " + s" & Image (I) & "[0]");
         end loop;
         return US.To_String (Text) & LF & "end pressure" & LF;
      end Pressure;

      Source : constant String :=
        "public lanes: (a: [2]f64, b: [4]f32, c: [16]u8, e: [4]i32,"
        & " h: [8]u16, l: [2]i64) -> (r: f64) =" & LF
        & "    f := a * 2.0 + a" & LF
        & "    g := -b - b" & LF
        & "    k := c +% c" & LF
        & "    m := e *% e" & LF
        & "    n := h *% h" & LF
        & "    q := l *% l" & LF
        & "    w := e + e" & LF
        & "    r = f[1] + f64(g[3]) + f64(k[15]) + f64(m[0]) + f64(n[7])"
        & " + f64(q[1]) + f64(w[2])" & LF
        & "end lanes" & LF
        & "public sums: (a: []f64, n: usize) -> (r: f64) =" & LF
        & "    mut s: [2]f64 = zeroed" & LF
        & "    for p in 0..<n do" & LF
        & "        s = s + a[p]" & LF
        & "    end for" & LF
        & "    r = s[0] + s[1]" & LF
        & "end sums" & LF
        & "twice: (x: f64) -> (y: f64) =" & LF
        & "    y = x * 2.0" & LF
        & "end twice" & LF
        & "public across: (a: []f64, n: usize) -> (r: f64) =" & LF
        & "    mut s: [2]f64 = zeroed" & LF
        & "    t := twice" & LF
        & "    for p in 0..<n do" & LF
        & "        s = s + t(a[p])" & LF
        & "    end for" & LF
        & "    r = s[0] + s[1]" & LF
        & "end across" & LF
        & Pressure
        & "public indexed: (a: [][2]f64, b: [][4]f32) -> (r: f64) =" & LF
        & "    x := a[0]" & LF
        & "    y := b[0]" & LF
        & "    cols := a[1]" & LF
        & "    rows := b[1]" & LF
        & "    n: usize = 2" & LF
        & "    m: usize = 4" & LF
        & "    u: [2]f64 = [of cols[n - 1]]" & LF
        & "    v: [4]f32 = [of rows[m - 1]]" & LF
        & "    f := compiler.fused_multiply_add(x, u, x)" & LF
        & "    g := compiler.fused_multiply_add(v, y, y)" & LF
        & "    r = f[0] + f64(g[1])" & LF
        & "end indexed" & LF;

      function Held_Whole (Text : String) return Boolean
        is (Contains (Text, "ldr q") or else Contains (Text, "ldur q")
            or else Contains (Text, "str q")
            or else Contains (Text, "stur q"));

      procedure Check_Target
        (Target : Landin.Targets.Target_Facts; Prefix, System : String;
         Objective : Opt.Objective);
      procedure Check_Target
        (Target : Landin.Targets.Target_Facts; Prefix, System : String;
         Objective : Opt.Objective) is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Target);
         Where : constant String :=
           System & " at " & Opt.Objective'Image (Objective);
      begin
         Lower (Item, Work, Source);
         declare
            Evidence : Landin.Build_Reports.Report;
         begin
            Landin.IR.Pipeline.Run_On_Verified
              (Landin.Stages.Code (Work).all,
               Landin.Stages.Target (Work), (Objective, Opt.Off),
               Evidence);
         end;
         declare
            Text : constant String := Emitted (Work, Objective);
            function Body_Of (Name : String) return String;
            function Body_Of (Name : String) return String is
               Start : constant Positive := Ada.Strings.Fixed.Index
                 (Text, LF & Prefix & Name & ":" & LF);
               Last : constant Positive := Ada.Strings.Fixed.Index
                 (Text (Start .. Text'Last), HT & "brk #1");
            begin
               return Text (Start .. Last);
            end Body_Of;
            Hot : constant String := Body_Of ("pressure");
            Fused : constant String := Body_Of ("indexed");
            Lanes : constant String := Body_Of ("lanes");
            Sums : constant String := Body_Of ("sums");
            Across : constant String := Body_Of ("across");
            Added : Boolean := False;
         begin
            Landin.Testing.Check
              (Item, Contains (Lanes, HT & "fmul v")
                       and then Contains (Lanes, ".2d, v")
                       and then Contains (Lanes, HT & "fadd v")
                       and then Contains (Lanes, HT & "fneg v")
                       and then Contains (Lanes, HT & "fsub v")
                       and then Contains (Lanes, ".4s, v")
                       and then Contains (Lanes, HT & "add v")
                       and then Contains (Lanes, ".16b, v")
                       and then Count (Lanes, HT & "mul v") = 2
                       and then Contains (Lanes, ".8h, v"),
               "16-byte arrays are NEON arithmetic" & Where);
            Landin.Testing.Check
              (Item, Count (Lanes, HT & "add v") = 1
                       and then Contains (Lanes, HT & "mul x"),
               "a 64-bit lane's multiply and a checked add keep their "
               & "element loops" & Where);
            Landin.Testing.Check
              (Item, Contains (Sums, HT & "fadd v")
                       and then not Held_Whole (Sums),
               "a loop's sums stay in a V register" & Where);
            if Objective = Opt.Speed then
               Landin.Testing.Check
                 (Item, Count (Hot, HT & "fadd v") = 28
                  and then not Held_Whole (Hot)
                  and then Contains (Hot, "fadd v6."),
                  "28 live sums without a vector spill" & Where);
               for I in 0 .. 3 loop
                  declare
                     Pair : constant String :=
                       " d" & Image (9 + 2 * I) & ", d" & Image (8 + 2 * I);
                  begin
                     Landin.Testing.Check
                       (Item, Contains (Hot, "stp" & Pair)
                        and then Contains (Hot, "ldp" & Pair),
                        "save and restore" & Pair & Where);
                  end;
               end loop;
               Landin.Testing.Check
                 (Item, Count (Fused, HT & "fmla v") = 2
                  and then Contains (Fused, ".d[1]")
                  and then Contains (Fused, ".s[3]")
                  and then not Contains (Fused, HT & "dup "),
                  "both widths use indexed fmla" & Where);
            end if;
            for Number in 0 .. 15 loop
               Added := Added
                 or else Contains
                   (Across, " v" & Ada.Strings.Fixed.Trim
                      (Natural'Image (Number), Ada.Strings.Both) & ".");
            end loop;
            Landin.Testing.Check
              (Item, Contains (Across, HT & "fadd v")
                       and then Held_Whole (Across)
                       and then not Added,
               "sums a call is made among stay in their cell" & Where);
         end;
      end Check_Target;
   begin
      Check_Target (Landin.Targets.Linux_Arm64, "", " Linux", Opt.Size);
      Check_Target (Landin.Targets.Linux_Arm64, "", " Linux", Opt.Speed);
      Check_Target (Landin.Targets.Darwin_Arm64, "_", " Darwin", Opt.Speed);
      Check_Target (Landin.Targets.Windows_Arm64, "", " Windows", Opt.Speed);
   end Arrays_In_V_Registers;

   --  D4711: at speed a float difference stored in a variable read in
   --  another block is made in that variable's register when the only
   --  value holding the register is an operand dying at the difference:
   --  `fsub` reads its operands before it writes, so no `fmov` copies it
   --  there.  The arm stores a module variable, so if-conversion leaves
   --  its block.
   procedure Results_In_Dying_Registers
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "public spread: (a: []f64, b: []f64) -> (s: f64) = "
        & "mut acc: f64 = 0.0 first: usize = 0 "
        & "for i in first..<lenof a do dx: f64 = a[i] - b[i] "
        & "if dx > 1.0 then acc = acc + dx * dx seen = 1 end if "
        & "end for s = acc end spread "
        & "mut seen: u32 = 0";
      Text : constant String := Converted (Item, Source, Opt.Speed);
      Spread : constant String := Routine (Text, "spread");
      At_Sub : constant Natural :=
        Ada.Strings.Fixed.Index (Spread, HT & "fsub d");
      Line_End : constant Natural :=
        (if At_Sub = 0 then 0
         else Ada.Strings.Fixed.Index (Spread, [1 => LF], At_Sub + 1));
      --  `fsub dA, dB, dC` with A = B.
      Same : Boolean := False;
   begin
      if At_Sub /= 0 and then Line_End > At_Sub then
         declare
            Line : constant String :=
              Spread (At_Sub + 6 .. Line_End - 1);
            Comma : constant Natural := Ada.Strings.Fixed.Index (Line, ",");
         begin
            Same := Comma > Line'First
              and then Ada.Strings.Fixed.Index
                (Line (Comma + 1 .. Line'Last),
                 " " & Line (Line'First .. Comma - 1) & ",") = Comma + 1;
         end;
      end if;
      Landin.Testing.Check
        (Item, Same,
         "a stored difference is made in its dying operand's register: "
         & Spread);
   end Results_In_Dying_Registers;

   --  D338: a choice is csel or fcsel on the flags of the comparison right
   --  before it, or on a stored bool; fcmp leaves an unordered pair's
   --  flags so that `mi` is false for it, choosing the second value.
   --  D1624: two shifts of one unsigned value whose constant amounts sum
   --  to its width are one `ror` by the width less the left amount, at
   --  size and speed; a pair that does not sum to it keeps its shifts.
   procedure Shifts_Rotate (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "public turns: (a: u32, b: u64) -> (r: u32, s: u64) = "
        & "r = (a << 13) | (a >> 19) s = (b >> 51) ^ (b << 13) end turns "
        & "public misses: (a: u32) -> (r: u32) = "
        & "r = (a << 5) | (a >> 26) end misses";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
            Turns : constant String := Routine (Text, "turns");
            Misses : constant String := Routine (Text, "misses");
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            Landin.Testing.Check
              (Item, Contains (Turns, ", #19" & LF)
                     and then Contains (Turns, ", #51" & LF)
                     and then Ada.Strings.Fixed.Count (Turns, HT & "ror ") = 2
                     and then not Contains (Turns, HT & "lsl ")
                     and then not Contains (Turns, HT & "lsr "),
               "each pair that sums to the width is one ror" & Where);
            Landin.Testing.Check
              (Item, Contains (Misses, HT & "lsl ")
                     and then Contains (Misses, HT & "lsr ")
                     and then not Contains (Misses, HT & "ror "),
               "a pair that does not keeps its shifts" & Where);
         end;
      end loop;
      Landin.Testing.Check
        (Item, not Contains (Converted (Item, Source, Opt.None), "ror "),
         "none keeps every shift");
   end Shifts_Rotate;

   --  D6101: an element whose stride no shift makes, reached from an
   --  address a register holds, is one madd at size and speed.
   procedure Strides_Multiply_Add (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "p: type = struct a: f64 b: f64 c: f64 end p "
        & "public pick: (inout s: [4]p, i: usize) -> (r: f64) = "
        & "r = s[i].b + s[i].c end pick";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Pick : constant String :=
              Routine (Converted (Item, Source, Objective), "pick");
         begin
            Landin.Testing.Check
              (Item, Contains (Pick, HT & "madd ")
                     and then not Contains (Pick, HT & "mul "),
               "a 24-byte stride is one madd at "
               & Opt.Objective'Image (Objective));
         end;
      end loop;
      Landin.Testing.Check
        (Item, not Contains (Converted (Item, Source, Opt.None), "madd "),
         "none keeps its mul and add");
   end Strides_Multiply_Add;

   --  D4820: core/bits' high word of a u64 product, four products of
   --  32-bit halves, is one umulh at size and speed.
   procedure High_Products (Item : in out Landin.Testing.Context) is
      M : constant String := "0xffffffff";
      Source : constant String :=
        "public high: (x: u64, y: u64) -> (h: u64) = h = "
        & "(x >> 32) * (y >> 32) + (((x >> 32) * (y & " & M & ") + "
        & "(((x & " & M & ") * (y & " & M & ")) >> 32)) >> 32) + "
        & "(((((x >> 32) * (y & " & M & ") + (((x & " & M & ") * (y & "
        & M & ")) >> 32)) & " & M & ") + (x & " & M & ") * (y >> 32)) "
        & ">> 32) end high";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            High : constant String :=
              Routine (Converted (Item, Source, Objective), "high");
         begin
            Landin.Testing.Check
              (Item, Ada.Strings.Fixed.Count (High, HT & "umulh ") = 1
                     and then not Contains (High, HT & "mul ")
                     and then not Contains (High, HT & "lsr "),
               "the four products are one umulh at "
               & Opt.Objective'Image (Objective));
         end;
      end loop;
      Landin.Testing.Check
        (Item, Ada.Strings.Fixed.Count
                 (Routine (Converted (Item, Source, Opt.None), "high"),
                  HT & "mul ") >= 4,
         "none keeps every product");
   end High_Products;

   --  D5140: a fused multiply-add is one fmadd where it is written, at
   --  every objective.  D5141: a float's bits read through its address,
   --  and a word read as a float, are one fmov between register banks at
   --  size and speed, with no address, check or load.
   procedure Fused_Products_And_Bits
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "public fused: (x: f64, y: f64, z: f64) -> (r: f64) = "
        & "r = compiler.fused_multiply_add(x, y, z) end fused "
        & "public single: (x: f32, y: f32, z: f32) -> (r: f32) = "
        & "r = compiler.fused_multiply_add(x, y, z) end single "
        & "public bits: (x: f64) -> (b: u64) = "
        & "view: ptr u64 = ptr(usize(addr x)) b = view.val end bits "
        & "public float: (b: u32) -> (x: f32) = "
        & "view: ptr f32 = ptr(usize(addr b)) x = view.val end float";
   begin
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
            Fused : constant String := Routine (Text, "fused");
            Single : constant String := Routine (Text, "single");
            Bits : constant String := Routine (Text, "bits");
            Float : constant String := Routine (Text, "float");
         begin
            Landin.Testing.Check
              (Item, Contains (Fused, HT & "fmadd d")
                     and then Contains (Single, HT & "fmadd s")
                     and then not Contains (Fused, HT & "bl ")
                     and then not Contains (Single, HT & "bl "),
               "the fused multiply-add is one fmadd inline at "
               & Opt.Objective'Image (Objective));
            if Objective /= Opt.None then
               Landin.Testing.Check
                 (Item, Contains (Bits, HT & "fmov x")
                        and then Contains (Float, HT & "fmov s")
                        and then not Contains (Bits, HT & "ldr ")
                        and then not Contains (Float, HT & "ldr ")
                        and then not Contains (Bits, HT & "cmp ")
                        and then not Contains (Float, HT & "cmp "),
                  "the bits are one fmov between banks at "
                  & Opt.Objective'Image (Objective) & ": " & Bits & Float);
            end if;
         end;
      end loop;
   end Fused_Products_And_Bits;

   procedure Choices_Select_Conditionally
     (Item : in out Landin.Testing.Context)
   is
      Source : constant String :=
        "public least: (a: i64, b: i64) -> (r: i64) = "
        & "if a < b then r = a else r = b end if end least "
        & "public fleast: (a: f64, b: f64) -> (r: f64) = "
        & "if a < b then r = a else r = b end if end fleast "
        & "public pick: (c: bool, a: u32, b: u32) -> (r: u32) = "
        & "if c then r = a else r = b end if end pick";
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String := Converted (Item, Source, Objective);
            Least : constant String := Routine (Text, "least");
            Float_Least : constant String := Routine (Text, "fleast");
            Pick : constant String := Routine (Text, "pick");
            Where : constant String :=
              " at " & Opt.Objective'Image (Objective);
         begin
            Landin.Testing.Check
              (Item, Contains (Least, HT & "csel x")
                     and then Contains (Least, ", lt" & LF)
                     and then not Contains (Least, "cset"),
               "a signed minimum selects on the comparison's flags"
               & Where);
            Landin.Testing.Check
              (Item, Contains (Float_Least, HT & "fcmp d")
                     and then Contains (Float_Least, HT & "fcsel d")
                     and then Contains (Float_Least, ", mi" & LF),
               "a float minimum selects on mi" & Where);
            Landin.Testing.Check
              (Item, Contains (Pick, ", #0" & LF)
                     and then Contains (Pick, HT & "csel x")
                     and then Contains (Pick, ", ne" & LF),
               "a stored bool is compared before the selection" & Where);
         end;
      end loop;
      Landin.Testing.Check
        (Item, not Contains (Converted (Item, Source, Opt.None), "csel"),
         "none chooses with a branch");
   end Choices_Select_Conditionally;

   --  D3177: at speed a loop tested at its foot starts its body on a
   --  32-byte line, after the jump to its test, so the padding never
   --  runs; size pads nothing.
   procedure Loop_Heads_Start_Lines (Item : in out Landin.Testing.Context);
   procedure Loop_Heads_Start_Lines (Item : in out Landin.Testing.Context) is
      Source : constant String :=
        "public total: (n: u32) -> (r: u32) =" & LF
        & "    mut i: u32 = 0" & LF
        & "    mut s: u32 = 0" & LF
        & "    while i < n do" & LF
        & "        s = s +% i" & LF
        & "        i = i + 1" & LF
        & "    end while" & LF
        & "    r = s" & LF
        & "end total" & LF;

      --  The driver's whole pipeline, whose block layout tests a hosted
      --  loop at its foot (D2096).
      function Laid_Out (Objective : Opt.Objective) return String;
      function Laid_Out (Objective : Opt.Objective) return String is
         Work : Landin.Stages.Compilation :=
           Landin.Stages.Create (Landin.Targets.Linux_Arm64);
         Report : Landin.Build_Reports.Report;
      begin
         Lower (Item, Work, Source);
         Landin.IR.Pipeline.Run_On_Verified
           (Landin.Stages.Code (Work).all, Landin.Targets.Linux_Arm64,
            (Objective, Opt.Off), Report);
         return Emitted (Work, Objective);
      end Laid_Out;
   begin
      for Objective in Opt.Size .. Opt.Speed loop
         declare
            Text : constant String :=
              Routine (Laid_Out (Objective), "total");
            Aligned : constant Natural :=
              Ada.Strings.Fixed.Index (Text, HT & ".p2align 5" & LF);
         begin
            if Objective = Opt.Speed then
               Landin.Testing.Check
                 (Item, Aligned > 0
                    and then Ada.Strings.Fixed.Index
                      (Text (Text'First .. Aligned), HT & "b ",
                       Ada.Strings.Backward) > 0
                    and then Text (Aligned + 12 .. Aligned + 13) = ".L",
                  "speed starts the loop's head on a line after a jump");
            else
               Landin.Testing.Check
                 (Item, Text'Length > 0 and then Aligned = 0,
                  "size aligns no loop");
            end if;
         end;
      end loop;
   end Loop_Heads_Start_Lines;

   --  D5701: on Windows each routine's teardown of its frame record is an
   --  epilogue scope of its unwind table, the prologue's codes undone, so
   --  every return is preceded by one, at every objective.
   procedure Windows_Epilogue_Scopes (Item : in out Landin.Testing.Context)
   is
      Work : Landin.Stages.Compilation :=
        Landin.Stages.Create (Landin.Targets.Windows_Arm64);
      Scope : constant String :=
        HT & ".seh_startepilogue" & LF & HT & "mov sp, x29" & LF
        & HT & ".seh_set_fp" & LF & HT & "ldp x29, x30, [sp], #16" & LF
        & HT & ".seh_save_fplr_x 16" & LF & HT & ".seh_endepilogue" & LF
        & HT & "ret" & LF;
   begin
      Lower
        (Item, Work,
         "weigh: (value: u64) -> (r: u64) = r = value * 3 + 1 end weigh "
         & "public pick: (value: u64) -> (r: u64) = "
         & "if value > 9 then r = weigh(value) return end if "
         & "r = weigh(value + 1) end pick");
      for Objective in Opt.Objective loop
         declare
            Text : constant String := Emitted (Work, Objective);
         begin
            Landin.Testing.Check
              (Item, Count (Text, Scope) >= 1
               and then Count (Text, HT & "ret" & LF)
                 = Count (Text, ".seh_endepilogue" & LF & HT & "ret" & LF),
               "every Windows return ends an epilogue scope at "
               & Opt.Objective'Image (Objective) & ":" & LF & Text);
         end;
      end loop;
   end Windows_Epilogue_Scopes;

   procedure Register (Into : in out Landin.Testing.Registry) is
   begin
      Landin.Testing.Register
        (Into, "arm64 selection", "immediates are the encodings'",
         Selection_Immediates'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "reciprocals select exactly",
         Reciprocals_Select_Exactly'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "arithmetic shapes",
         Arithmetic_Shapes'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a narrowed shift moves nothing",
         Narrowed_Shifts_Move_Nothing'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "shifts that rotate",
         Shifts_Rotate'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "carry flags", Carry_Flags'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "high products", High_Products'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "fused products and bits",
         Fused_Products_And_Bits'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "speed multiplies by known divisors",
         Speed_Multiplies_Known_Divisors'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "comparisons branch on their flags",
         Comparisons_Branch_On_Flags'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a counted comparison is a flag add",
         Counted_Flag_Adds'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "an address reaches every access",
         Addresses_Reach_Accesses'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a stride no shift makes is one madd",
         Strides_Multiply_Add'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a field is reached at its offset",
         Fields_Reached_At_Offsets'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "arrays are held in V registers",
         Arrays_In_V_Registers'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a choice is a conditional move",
         Choices_Select_Conditionally'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a result takes a dying operand's register",
         Results_In_Dying_Registers'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a loop head starts a line at speed",
         Loop_Heads_Start_Lines'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "constants live nowhere",
         Constants_Live_Nowhere'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "speed unrolls small transfers",
         Speed_Unrolls_Transfers'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "frames reach homes directly",
         Frames_Reach_Homes'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "size keeps a loop in registers",
         Size_Keeps_Loops_In_Registers'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a stored value is made in its slot",
         Stores_Into_Slot_Registers'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a value read again is made in its slot",
         Stores_Early_Into_Slot_Registers'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "slice elements check once",
         Slice_Elements_Check_Once'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "checks branch short",
         Checks_Branch_Short'Access);
      Landin.Testing.Register
        (Into, "arm64 selection", "a Windows epilogue is an unwind scope",
         Windows_Epilogue_Scopes'Access);
   end Register;

end Landin.Tests.Arm64_Selection_Suite;
