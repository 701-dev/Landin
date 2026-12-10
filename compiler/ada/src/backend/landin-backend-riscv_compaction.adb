with Ada.Containers.Indefinite_Hashed_Maps;
with Ada.Containers.Indefinite_Vectors;
with Ada.Containers.Vectors;
with Ada.Strings.Hash;
with Ada.Unchecked_Deallocation;

package body Landin.Backend.RiscV_Compaction is

   LF : constant Character := Character'Val (10);
   HT : constant Character := Character'Val (9);

   type Mask is mod 2 ** 32;

   function Bit (Number : Natural) return Mask is (2 ** Number);

   No_Register : constant Integer := -1;
   Frame_Pointer : constant := 8;
   Stack_Pointer : constant := 2;

   function Image (Value : Integer) return String;
   function Image (Value : Integer) return String is
      Text : constant String := Integer'Image (Value);
   begin
      return (if Text (Text'First) = ' '
              then Text (Text'First + 1 .. Text'Last) else Text);
   end Image;

   --  A decimal integer of at most nine digits, perhaps negative.
   function Number_Of
     (Text : String; Value : out Integer) return Boolean;
   function Number_Of
     (Text : String; Value : out Integer) return Boolean
   is
      First : Natural := Text'First;
      Negative : Boolean := False;
   begin
      Value := 0;
      if Text'Length > 0 and then Text (First) = '-' then
         Negative := True;
         First := First + 1;
      end if;
      if First > Text'Last or else Text'Last - First >= 9 then
         return False;
      end if;
      for Index in First .. Text'Last loop
         if Text (Index) not in '0' .. '9' then
            return False;
         end if;
         Value := Value * 10
           + (Character'Pos (Text (Index)) - Character'Pos ('0'));
      end loop;
      if Negative then
         Value := -Value;
      end if;
      return True;
   end Number_Of;

   --  An integer register's number, by either spelling; No_Register for
   --  anything else, a float register included.
   function Register_Of (Text : String) return Integer;
   function Register_Of (Text : String) return Integer is
      Rest : Integer;
   begin
      if Text = "zero" then
         return 0;
      elsif Text = "ra" then
         return 1;
      elsif Text = "sp" then
         return 2;
      elsif Text = "gp" then
         return 3;
      elsif Text = "tp" then
         return 4;
      elsif Text = "fp" then
         return 8;
      elsif Text'Length not in 2 .. 3
        or else Text (Text'First + 1) not in '0' .. '9'
        or else not Number_Of (Text (Text'First + 1 .. Text'Last), Rest)
      then
         return No_Register;
      end if;
      case Text (Text'First) is
         when 'x' => return (if Rest <= 31 then Rest else No_Register);
         when 't' =>
            return (if Rest <= 2 then 5 + Rest
                    elsif Rest <= 6 then 25 + Rest else No_Register);
         when 'a' => return (if Rest <= 7 then 10 + Rest else No_Register);
         when 's' =>
            return (if Rest <= 1 then 8 + Rest
                    elsif Rest <= 11 then 16 + Rest else No_Register);
         when others => return No_Register;
      end case;
   end Register_Of;

   type Line_Kind is
     (Blank,
      Label,
      Directive,
      Load,
      Store,
      --  An atomic access: it reads and writes memory.
      Atomic,
      --  A conditional branch to Target.
      Branch,
      --  Control does not continue to the next line: an unconditional
      --  jump to Target when Target is not empty.
      Leave,
      --  A jump whose destination is a register.
      Indirect,
      --  A call: it returns, with every caller-saved register changed.
      Call,
      Plain,
      --  Anything this does not read.
      Opaque);

   --  Part of a line, by its bounds in the line; empty when Last < First.
   type Span is record
      First : Positive := 1;
      Last : Natural := 0;
   end record;

   subtype Word_Text is String (1 .. 12);

   --  One line as the passes read it.  Nothing in it is on the heap.
   type Parsed is record
      Kind : Line_Kind := Opaque;
      Word : Word_Text := [others => ' '];
      Word_Length : Natural := 0;
      --  The integer register written, if any.
      Dest : Integer := No_Register;
      --  The integer registers read.
      Reads : Mask := 0;
      --  A load's or store's data operand and its number (No_Register for
      --  a float register), base, offset and width.
      Value_Span : Span;
      Value : Integer := No_Register;
      Base : Integer := No_Register;
      Offset : Integer := 0;
      Width : Natural := 0;
      --  The label or symbol a branch, jump or address names.
      Target : Span;
      --  For `mv D, S` and `addi D, S, K`: S and K.
      Source : Integer := No_Register;
      Addend : Integer := 0;
      Adds : Boolean := False;
   end record;

   function Word (Line : Parsed) return String
     is (Line.Word (1 .. Line.Word_Length));

   function Part (Text : String; Of_Text : Span) return String
     is (Text (Of_Text.First .. Of_Text.Last));

   function Parse (Line : String) return Parsed;
   function Parse (Line : String) return Parsed is
      Result : Parsed;
      Operands : array (1 .. 4) of Span;
      Count : Natural := 0;
      Space : Natural := 0;
   begin
      if Line'Length = 0 then
         Result.Kind := Blank;
         return Result;
      elsif Line (Line'First) /= HT then
         if Line (Line'Last) = ':'
           and then (for all C of Line => C not in ' ' | HT)
         then
            Result.Kind := Label;
         end if;
         return Result;
      elsif Line'Length > 1 and then Line (Line'First + 1) = '.' then
         Result.Kind := Directive;
         return Result;
      end if;
      for Index in Line'First + 1 .. Line'Last loop
         if Line (Index) in ';' | '#' | HT then
            return Result;
         elsif Line (Index) = ' ' and then Space = 0 then
            Space := Index;
         end if;
      end loop;
      declare
         Word_Last : constant Natural :=
           (if Space = 0 then Line'Last else Space - 1);
      begin
         if Word_Last - Line'First not in 1 .. Word_Text'Length then
            return Result;
         end if;
         Result.Word_Length := Word_Last - Line'First;
         Result.Word (1 .. Result.Word_Length) :=
           Line (Line'First + 1 .. Word_Last);
      end;
      --  The operands, each without the spaces about it.
      if Space /= 0 then
         declare
            Start : Positive := Space + 1;
         begin
            for Index in Space + 1 .. Line'Last + 1 loop
               if Index > Line'Last or else Line (Index) = ',' then
                  if Count = Operands'Last then
                     return Result;
                  end if;
                  Count := Count + 1;
                  declare
                     First : Positive := Start;
                     Last : Natural := Index - 1;
                  begin
                     while First <= Last and then Line (First) = ' ' loop
                        First := First + 1;
                     end loop;
                     while Last >= First and then Line (Last) = ' ' loop
                        Last := Last - 1;
                     end loop;
                     if Last < First then
                        return Result;
                     end if;
                     Operands (Count) := (First, Last);
                  end;
                  Start := Index + 1;
               end if;
            end loop;
         end;
      end if;
      declare
         Mnemonic : constant String := Word (Result);

         function Op (N : Positive) return String
           is (Line (Operands (N).First .. Operands (N).Last));
         function Reg (N : Positive) return Integer
           is (Register_Of (Op (N)));
         procedure Read (N : Positive);
         procedure Read (N : Positive) is
            Number : constant Integer := Reg (N);
         begin
            if Number /= No_Register then
               Result.Reads := Result.Reads or Bit (Number);
            end if;
         end Read;

         --  `K(R)` or `(R)` as offset and base; False for any other
         --  operand.
         function Memory_Operand (N : Positive) return Boolean;
         function Memory_Operand (N : Positive) return Boolean is
            Text : constant String := Op (N);
            Open : Natural := 0;
         begin
            for Index in Text'Range loop
               if Text (Index) = '(' then
                  Open := Index;
                  exit;
               end if;
            end loop;
            Result.Offset := 0;
            if Open = 0 or else Text (Text'Last) /= ')' then
               return False;
            end if;
            Result.Base := Register_Of (Text (Open + 1 .. Text'Last - 1));
            return Result.Base /= No_Register
              and then (Open = Text'First
                        or else Number_Of
                          (Text (Text'First .. Open - 1), Result.Offset));
         end Memory_Operand;

         function Has_Memory return Boolean is
           (for some N in 1 .. Count =>
              (for some C of Op (N) => C = '('));

         Width : constant Natural :=
           (if Mnemonic in "lb" | "lbu" | "sb" then 1
            elsif Mnemonic in "lh" | "lhu" | "sh" then 2
            elsif Mnemonic in "lw" | "lwu" | "flw" | "sw" | "fsw" then 4
            elsif Mnemonic in "ld" | "fld" | "sd" | "fsd" then 8
            else 0);
      begin
         if Width /= 0 then
            if Count /= 2 or else not Memory_Operand (2) then
               return (Result with delta Kind => Opaque);
            end if;
            Result.Width := Width;
            Result.Value_Span := Operands (1);
            Result.Value := Reg (1);
            Result.Reads := Bit (Result.Base);
            if Mnemonic (Mnemonic'First) = 's'
              or else Mnemonic (Mnemonic'First .. Mnemonic'First + 1) = "fs"
            then
               Result.Kind := Store;
               Read (1);
            else
               Result.Kind := Load;
               Result.Dest := Result.Value;
            end if;
         elsif Mnemonic'Length > 3
           and then Mnemonic (Mnemonic'First .. Mnemonic'First + 2)
             in "amo" | "lr." | "sc."
         then
            Result.Kind := Atomic;
            if Count >= 1 then
               Result.Dest := Reg (1);
            end if;
            for N in 2 .. Count loop
               if Op (N) (Op (N)'First) = '(' then
                  if not Memory_Operand (N) then
                     return (Result with delta Kind => Opaque);
                  end if;
                  Result.Reads := Result.Reads or Bit (Result.Base);
               else
                  Read (N);
               end if;
            end loop;
         elsif Has_Memory then
            null;
         elsif Mnemonic in "beqz" | "bnez" | "blez" | "bgez" | "bltz" | "bgtz"
         then
            if Count = 2 then
               Read (1);
               Result.Target := Operands (2);
               Result.Kind := Branch;
            end if;
         elsif Mnemonic in "beq" | "bne" | "blt" | "bge" | "bltu" | "bgeu"
           | "bgt" | "ble" | "bgtu" | "bleu"
         then
            if Count = 3 then
               Read (1);
               Read (2);
               Result.Target := Operands (3);
               Result.Kind := Branch;
            end if;
         elsif Mnemonic = "j" then
            if Count = 1 then
               Result.Target := Operands (1);
               Result.Kind := Leave;
            end if;
         elsif Mnemonic = "jal" then
            if Count = 2 and then Reg (1) = 0 then
               Result.Target := Operands (2);
               Result.Kind := Leave;
            elsif Count in 1 .. 2 then
               Result.Kind := Call;
            end if;
         elsif Mnemonic = "jr" then
            Result.Kind :=
              (if Count = 1 and then Reg (1) = 1 then Leave else Indirect);
         elsif Mnemonic = "jalr" then
            Result.Kind := (if Count = 1 then Call else Indirect);
         elsif Mnemonic in "ret" | "mret" | "sret" | "unimp" | "tail" then
            Result.Kind := Leave;
         elsif Mnemonic in "call" | "ecall" | "ebreak" then
            Result.Kind := Call;
         elsif Mnemonic in "la" | "lla" then
            if Count = 2 and then Reg (1) /= No_Register then
               Result.Dest := Reg (1);
               Result.Target := Operands (2);
               Result.Kind := Plain;
            end if;
         elsif Mnemonic in "fsflags" | "fsrm" | "fscsr" and then Count = 1
         then
            --  The pseudo-instruction's one register is its source.
            Result.Kind := Plain;
            Read (1);
         elsif Mnemonic /= "sfence.vma" then
            --  Every other instruction writes the register its first
            --  operand names, if that is a register, and reads the rest.
            Result.Kind := Plain;
            if Count >= 1 then
               Result.Dest := Reg (1);
            end if;
            for N in 2 .. Count loop
               Read (N);
            end loop;
            if Mnemonic = "mv" and then Count = 2 then
               Result.Source := Reg (2);
            elsif Mnemonic = "addi" and then Count = 3
              and then Number_Of (Op (3), Result.Addend)
            then
               Result.Source := Reg (2);
               Result.Adds := True;
            end if;
            if Result.Dest = 0 then
               Result.Dest := No_Register;
            end if;
         end if;
         return Result;
      end;
   end Parse;

   package Line_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, String);
   package Parsed_Vectors is new Ada.Containers.Vectors (Positive, Parsed);

   type String_Access is access String;
   procedure Free is new Ada.Unchecked_Deallocation (String, String_Access);

   --  Where a line's text is: its bounds in the routine's buffer, or the
   --  rewritten line Replaced numbers.
   type Place is record
      First : Positive := 1;
      Last : Natural := 0;
      Replaced : Natural := 0;
   end record;
   package Place_Vectors is new Ada.Containers.Vectors (Positive, Place);

   --  A routine's lines and each one read.  The text the emitter wrote is
   --  one buffer, so a routine of a million lines is not a million
   --  allocations; only a rewritten line has a string of its own.
   type Routine is record
      Buffer : String_Access;
      Places : Place_Vectors.Vector;
      Replacements : Line_Vectors.Vector;
      Lines : Parsed_Vectors.Vector;
   end record;

   --  Read, not referenced: a reference is a controlled object, which a
   --  million lines would finalize a million times.
   function Line_At (Work : Routine; Index : Positive) return Parsed
     is (Parsed_Vectors.Element (Work.Lines, Index));

   function Line_Of (Work : Routine; Index : Positive) return String;
   function Line_Of (Work : Routine; Index : Positive) return String is
      At_Index : constant Place := Place_Vectors.Element (Work.Places, Index);
   begin
      if At_Index.Replaced = 0 then
         return Work.Buffer (At_Index.First .. At_Index.Last);
      else
         return Work.Replacements (At_Index.Replaced);
      end if;
   end Line_Of;

   procedure Set (Work : in out Routine; Index : Positive; Text : String);
   procedure Set (Work : in out Routine; Index : Positive; Text : String) is
   begin
      Work.Replacements.Append (Text);
      Work.Places.Replace_Element
        (Index, (1, 0, Work.Replacements.Last_Index));
      Work.Lines.Replace_Element (Index, Parse (Text));
   end Set;

   function Last (Work : Routine) return Natural
     is (Work.Places.Last_Index);

   function Access_Line
     (Text : String; Line : Parsed; Base : Natural; Offset : Integer)
     return String
     is (HT & Word (Line) & " " & Part (Text, Line.Value_Span) & ", "
         & Image (Offset) & "("
         & (if Base = Stack_Pointer then "sp" else "x" & Image (Base))
         & ")");

   type Marks is array (Positive range <>) of Boolean;
   type Marks_Access is access Marks;
   procedure Free is new Ada.Unchecked_Deallocation (Marks, Marks_Access);

   --  Count marks, all False, on the heap: in a loop, so that no aggregate
   --  of a routine's length is built on the stack on its way there.
   function New_Marks (Count : Natural) return Marks_Access;
   function New_Marks (Count : Natural) return Marks_Access is
      Result : constant Marks_Access := new Marks (1 .. Count);
   begin
      for Mark of Result.all loop
         Mark := False;
      end loop;
      return Result;
   end New_Marks;

   --  Work without the lines Dropped marks.
   procedure Remove (Work : in out Routine; Dropped : Marks);
   procedure Remove (Work : in out Routine; Dropped : Marks) is
      Kept : Natural := 0;
   begin
      for Index in 1 .. Last (Work) loop
         if not Dropped (Index) then
            Kept := Kept + 1;
            if Kept /= Index then
               Work.Places.Swap (Kept, Index);
               Work.Lines.Swap (Kept, Index);
            end if;
         end if;
      end loop;
      Work.Places.Set_Length (Ada.Containers.Count_Type (Kept));
      Work.Lines.Set_Length (Ada.Containers.Count_Type (Kept));
   end Remove;

   --  Whether T is written before it is read after line From.
   function Dead_After
     (Work : Routine; From : Positive; T : Natural) return Boolean;
   function Dead_After
     (Work : Routine; From : Positive; T : Natural) return Boolean is
      Seen : Natural := 0;
   begin
      for Next in From .. Last (Work) loop
         declare
            Line : constant Parsed := Line_At (Work, Next);
         begin
            case Line.Kind is
               when Blank | Directive =>
                  null;
               when Load | Store | Plain =>
                  if (Line.Reads and Bit (T)) /= 0 then
                     return False;
                  elsif Line.Dest = T then
                     return True;
                  end if;
                  Seen := Seen + 1;
                  if Seen > 40 then
                     return False;
                  end if;
               when others =>
                  return False;
            end case;
         end;
      end loop;
      return False;
   end Dead_After;

   --  1: fold a scratch address into its one access.
   procedure Fold_Addresses (Work : in out Routine);
   procedure Fold_Addresses (Work : in out Routine) is
      Index : Positive := 1;
      Dropped_Marks : Marks_Access := New_Marks (Last (Work));
      Dropped : Marks renames Dropped_Marks.all;

   begin
      while Index <= Last (Work) loop
         declare
            First : constant Parsed := Line_At (Work, Index);
            T : constant Integer := First.Dest;
            B : constant Integer := First.Source;
            Sum : Integer := First.Addend;
            Next : Positive := Index + 1;
         begin
            if First.Kind = Plain and then B not in No_Register | 0
              and then T not in No_Register | 0 | Stack_Pointer
                | Frame_Pointer
              and then T /= B
              and then (First.Adds or else Word (First) = "mv")
            then
               while Next <= Last (Work) loop
                  declare
                     Step : constant Parsed := Line_At (Work, Next);
                  begin
                     exit when not (Step.Kind = Plain and then Step.Adds
                                    and then Step.Dest = T
                                    and then Step.Source = T
                                    and then abs Sum < 2 ** 20);
                     Sum := Sum + Step.Addend;
                     Next := Next + 1;
                  end;
               end loop;
               --  The access may follow a few lines that neither read nor
               --  write T and leave B as it was.
               Find_Use :
               for Use_At in Next .. Natural'Min (Next + 8, Last (Work)) loop
                  declare
                     Use_Line : constant Parsed := Line_At (Work, Use_At);
                  begin
                     if Use_Line.Kind in Load | Store
                       and then Use_Line.Base = T
                     then
                        if Sum + Use_Line.Offset in -2048 .. 2047
                          and then (if Use_Line.Kind = Store
                                    then Use_Line.Value /= T)
                          and then (Use_Line.Dest = T
                                    or else Dead_After (Work, Use_At + 1, T))
                        then
                           Set (Work, Use_At,
                                Access_Line
                                  (Line_Of (Work, Use_At), Use_Line, B,
                                   Sum + Use_Line.Offset));
                           for Gone in Index .. Next - 1 loop
                              Dropped (Gone) := True;
                           end loop;
                        end if;
                        exit Find_Use;
                     end if;
                     exit Find_Use when Use_Line.Kind not in Load | Store
                         | Plain | Directive | Blank
                       or else (Use_Line.Reads and Bit (T)) /= 0
                       or else Use_Line.Dest = T or else Use_Line.Dest = B;
                  end;
               end loop Find_Use;
            end if;
            Index := (if Dropped (Index) then Next else Index + 1);
         end;
      end loop;
      Remove (Work, Dropped);
      Free (Dropped_Marks);
   end Fold_Addresses;

   --  5: a register write no instruction reads before the register is
   --  written again, of an instruction that does nothing else.
   procedure Drop_Dead_Writes (Work : in out Routine);
   procedure Drop_Dead_Writes (Work : in out Routine) is
      Dropped_Marks : Marks_Access := New_Marks (Last (Work));
      Dropped : Marks renames Dropped_Marks.all;
   begin
      for Index in 1 .. Last (Work) loop
         declare
            Line : constant Parsed := Line_At (Work, Index);
            Mnemonic : constant String := Word (Line);
         begin
            Dropped (Index) :=
              Line.Kind = Plain
              and then Line.Dest not in No_Register | Stack_Pointer
                | Frame_Pointer
              and then Mnemonic in "mv" | "li" | "la" | "lla" | "lui"
                | "auipc" | "addi" | "add" | "sub" | "and" | "andi" | "or"
                | "ori" | "xor" | "xori" | "sll" | "slli" | "srl" | "srli"
                | "sra" | "srai" | "slt" | "slti" | "sltu" | "sltiu" | "neg"
                | "not" | "seqz" | "snez" | "mul" | "addiw" | "addw" | "subw"
                | "slliw" | "srliw" | "sraiw" | "sllw" | "srlw" | "sraw"
                | "sext.w" | "negw" | "mulw"
              and then (Line.Reads and Bit (Line.Dest)) = 0
              and then Dead_After (Work, Index + 1, Line.Dest);
         end;
      end loop;
      Remove (Work, Dropped);
      Free (Dropped_Marks);
   end Drop_Dead_Writes;

   --  2: copies and reloads within a straight run.
   procedure Forward_Copies (Work : in out Routine; Wide : Boolean);
   procedure Forward_Copies (Work : in out Routine; Wide : Boolean) is
      subtype Frame_Offset is Integer range -2048 .. 2047;
      type Home_Array is array (Frame_Offset) of Integer;
      type Home_Access is access Home_Array;
      procedure Free is new Ada.Unchecked_Deallocation
        (Home_Array, Home_Access);
      --  The register holding each word home at an x8 offset; the
      --  offsets set since the run began, each once; and the offsets each
      --  register was stored to, so that writing a register is not a walk
      --  over every home of a long run.
      Held_Data : Home_Access := new Home_Array;
      Held : Home_Array renames Held_Data.all;
      Listed_Data : Home_Access := new Home_Array;
      Listed : Home_Array renames Listed_Data.all;
      --  D5417: what the register holding a home has of it.  Exact: the
      --  register is what `lw` from the home gives, as every word register
      --  is at XLEN 32.  Low: at XLEN 64, a word stored by `sw`, which is
      --  only the register's low half.  Double: the eight bytes from the
      --  offset, stored by `sd` or loaded by `ld`, whose low half `lw` at
      --  the same offset reads, the target being little-endian.
      type Hold_Kind is (Exact, Low, Double);
      type Kind_Array is array (Frame_Offset) of Hold_Kind;
      type Kind_Access is access Kind_Array;
      procedure Free is new Ada.Unchecked_Deallocation
        (Kind_Array, Kind_Access);
      Kinds_Data : Kind_Access := new Kind_Array;
      Kinds : Kind_Array renames Kinds_Data.all;
      package Offset_Vectors is new Ada.Containers.Vectors
        (Positive, Frame_Offset);
      Set_Offsets : Offset_Vectors.Vector;
      type Offset_Lists is array (0 .. 31) of Offset_Vectors.Vector;
      By_Register : Offset_Lists;
      --  The registers whose lists are not empty, and whether any two
      --  registers are known equal.
      Holding : Mask := 0;
      Equal_Any : Boolean := False;
      --  Equal (A) has bit B when A and B hold the same value.
      type Equalities is array (0 .. 31) of Mask;
      Equal : Equalities := [others => 0];
      Dropped_Marks : Marks_Access := New_Marks (Last (Work));
      Dropped : Marks renames Dropped_Marks.all;

      procedure Reset;
      procedure Reset is
      begin
         for Offset of Set_Offsets loop
            Held (Offset) := No_Register;
            Listed (Offset) := 0;
         end loop;
         Set_Offsets.Clear;
         for Register in By_Register'Range loop
            if (Holding and Bit (Register)) /= 0 then
               By_Register (Register).Clear;
            end if;
         end loop;
         Holding := 0;
         if Equal_Any then
            Equal := [others => 0];
            Equal_Any := False;
         end if;
      end Reset;

      procedure Clear_Homes;
      procedure Clear_Homes is
         Kept : constant Equalities := Equal;
         Kept_Any : constant Boolean := Equal_Any;
      begin
         Reset;
         Equal := Kept;
         Equal_Any := Kept_Any;
      end Clear_Homes;

      procedure Hold (Offset, Register : Integer; Kind : Hold_Kind);
      procedure Hold (Offset, Register : Integer; Kind : Hold_Kind) is
      begin
         Held (Offset) := Register;
         Kinds (Offset) := Kind;
         By_Register (Register).Append (Offset);
         Holding := Holding or Bit (Register);
         if Listed (Offset) = 0 then
            Listed (Offset) := 1;
            Set_Offsets.Append (Offset);
         end if;
      end Hold;

      procedure Written (Register : Integer);
      procedure Written (Register : Integer) is
      begin
         if Register in No_Register | 0 then
            return;
         elsif Register = Frame_Pointer then
            Clear_Homes;
         end if;
         if (Holding and Bit (Register)) /= 0 then
            for Offset of By_Register (Register) loop
               if Held (Offset) = Register then
                  Held (Offset) := No_Register;
               end if;
            end loop;
            By_Register (Register).Clear;
            Holding := Holding and not Bit (Register);
         end if;
         if Equal (Register) /= 0 then
            for Other in Equal'Range loop
               Equal (Other) := Equal (Other) and not Bit (Register);
            end loop;
            Equal (Register) := 0;
         end if;
      end Written;

      procedure Same (A, B : Natural);
      procedure Same (A, B : Natural) is
      begin
         Equal (A) := Equal (A) or Bit (B);
         Equal (B) := Equal (B) or Bit (A);
         Equal_Any := True;
      end Same;

      --  A store at Offset of Width bytes ends what its bytes held, a home
      --  of a register's width that begins below Offset included.
      procedure Overwritten (Offset, Width : Integer);
      procedure Overwritten (Offset, Width : Integer) is
      begin
         for At_Offset in Integer'Max (Offset - (if Wide then 7 else 3),
                                       Frame_Offset'First)
           .. Integer'Min (Offset + Width - 1, Frame_Offset'Last)
         loop
            Held (At_Offset) := No_Register;
         end loop;
      end Overwritten;
   begin
      for Home of Held loop
         Home := No_Register;
      end loop;
      for Mark of Listed loop
         Mark := 0;
      end loop;
      for Index in 1 .. Last (Work) loop
         declare
            Line : constant Parsed := Line_At (Work, Index);
            Mnemonic : constant String := Word (Line);
         begin
            case Line.Kind is
               when Blank =>
                  null;
               when Directive =>
                  --  Line and frame descriptions change no register.
                  declare
                     Text : constant String := Line_Of (Work, Index);
                  begin
                     if not (Text'Length > 5
                             and then (Text (Text'First .. Text'First + 4)
                                         = HT & ".loc"
                                       or else Text (Text'First
                                         .. Text'First + 4) = HT & ".cfi"))
                     then
                        Reset;
                     end if;
                  end;
                  null;
               when Label | Branch | Leave | Indirect | Call | Atomic
                  | Opaque =>
                  Reset;
                  null;
               when Store =>
                  if Line.Base = Frame_Pointer then
                     Overwritten (Line.Offset, Line.Width);
                     if Line.Value in No_Register | 0
                       or else Line.Offset not in Frame_Offset
                     then
                        null;
                     elsif Mnemonic = "sw" then
                        Hold (Line.Offset, Line.Value,
                              (if Wide then Low else Exact));
                     elsif Wide and then Mnemonic = "sd" then
                        Hold (Line.Offset, Line.Value, Double);
                     end if;
                  else
                     Clear_Homes;
                  end if;
                  null;
               when Load =>
                  declare
                     Word_Load : constant Boolean := Mnemonic = "lw";
                     Double_Load : constant Boolean :=
                       Wide and then Mnemonic = "ld";
                     Home : constant Boolean :=
                       (Word_Load or else Double_Load)
                       and then Line.Base = Frame_Pointer
                       and then Line.Dest /= No_Register
                       and then Line.Offset in Frame_Offset;
                     From : constant Integer :=
                       (if Home then Held (Line.Offset) else No_Register);
                  begin
                     if From /= No_Register
                       and then (Word_Load
                                 or else Kinds (Line.Offset) = Double)
                     then
                        if Word_Load and then Kinds (Line.Offset) /= Exact
                        then
                           --  The word is the low half of From: `lw`
                           --  sign-extends it.
                           Written (Line.Dest);
                           Set (Work, Index, HT & "sext.w x"
                                & Image (Line.Dest) & ", x" & Image (From));
                        elsif From /= Line.Dest then
                           Written (Line.Dest);
                           Same (Line.Dest, From);
                           Set (Work, Index, HT & "mv x" & Image (Line.Dest)
                                & ", x" & Image (From));
                        else
                           Dropped (Index) := True;
                        end if;
                     else
                        Written (Line.Dest);
                        if Home and then Line.Dest /= Frame_Pointer then
                           Hold (Line.Offset, Line.Dest,
                                 (if Double_Load then Double else Exact));
                        end if;
                     end if;
                  end;
               when Plain =>
                  if Mnemonic = "mv" and then Line.Dest /= No_Register
                    and then Line.Source not in No_Register | 0
                    and then (Line.Dest = Line.Source
                              or else (Equal (Line.Dest)
                                       and Bit (Line.Source)) /= 0)
                  then
                     Dropped (Index) := True;
                  else
                     Written (Line.Dest);
                     if Mnemonic = "mv" and then Line.Dest /= No_Register
                       and then Line.Source not in No_Register | 0
                     then
                        Same (Line.Dest, Line.Source);
                     end if;
                     null;
                  end if;
            end case;
         end;
      end loop;
      Free (Held_Data);
      Free (Listed_Data);
      Free (Kinds_Data);
      Remove (Work, Dropped);
      Free (Dropped_Marks);
   end Forward_Copies;

   --  What is known at a line of x8 and sp: whether x8 holds this
   --  routine's frame address and, if so, whether sp lies Depth bytes
   --  below it.  Unreached is the meet's identity: a line no way reaches
   --  stays unreached, and keeps its homes where they are.
   type Frame_State is record
      Reached : Boolean := False;
      Ours : Boolean := False;
      Known : Boolean := False;
      Depth : Integer := 0;
   end record;

   Unknown : constant Frame_State :=
     (Reached => True, Ours => False, Known => False, Depth => 0);

   function Meet (Left, Right : Frame_State) return Frame_State is
     (if not Left.Reached then Right
      elsif not Right.Reached then Left
      else (Reached => True,
            Ours => Left.Ours and then Right.Ours,
            Known => Left.Ours and then Right.Ours
              and then Left.Known and then Right.Known
              and then Left.Depth = Right.Depth,
            Depth => (if Left.Known and then Right.Known
                        and then Left.Depth = Right.Depth
                      then Left.Depth else 0)));

   function Transfer (Before : Frame_State; Line : Parsed)
     return Frame_State;
   function Transfer (Before : Frame_State; Line : Parsed)
     return Frame_State
   is
      After : Frame_State := Before;
   begin
      if not Before.Reached then
         return Before;
      elsif Line.Kind = Plain and then Line.Adds
        and then Line.Dest = Frame_Pointer
        and then Line.Source = Stack_Pointer
      then
         After := (True, True, True, Line.Addend);
      elsif Line.Dest = Frame_Pointer then
         After := Unknown;
      elsif Line.Dest = Stack_Pointer then
         if Line.Kind = Plain and then Line.Adds
           and then Line.Source = Stack_Pointer and then Before.Known
         then
            After.Depth := Before.Depth - Line.Addend;
         elsif Line.Kind = Plain and then Line.Adds
           and then Line.Source = Frame_Pointer and then Before.Ours
         then
            After.Known := True;
            After.Depth := -Line.Addend;
         else
            After.Known := False;
            After.Depth := 0;
         end if;
      elsif Line.Kind in Opaque | Indirect then
         After := Unknown;
      end if;
      return After;
   end Transfer;

   package State_Vectors is new Ada.Containers.Vectors
     (Positive, Frame_State);

   function State_At
     (States : State_Vectors.Vector; Index : Positive) return Frame_State
     renames State_Vectors.Element;

   --  The state before each line, or False where the routine's labels
   --  cannot all be followed.
   function Follow
     (Work : Routine; States : out State_Vectors.Vector) return Boolean;
   function Follow
     (Work : Routine; States : out State_Vectors.Vector) return Boolean
   is
      package Number_Maps is new Ada.Containers.Indefinite_Hashed_Maps
        (String, Positive, Ada.Strings.Hash, "=");
      package Number_Vectors is new Ada.Containers.Vectors
        (Positive, Natural);
      --  Each label's number, and for each line the number of the label it
      --  is or the one it branches or jumps to, zero for any other.
      Numbers : Number_Maps.Map;
      Label_At : Number_Vectors.Vector;
      At_Label : State_Vectors.Vector;
      Changed : Boolean := True;
      Rounds : Natural := 0;
   begin
      States.Clear;
      --  One at a time: appending Count at once builds them on the stack.
      States.Reserve_Capacity (Ada.Containers.Count_Type (Last (Work)));
      Label_At.Reserve_Capacity (Ada.Containers.Count_Type (Last (Work)));
      for Index in 1 .. Last (Work) loop
         States.Append (Unknown);
         Label_At.Append (Natural'(0));
         if Line_At (Work, Index).Kind = Label then
            declare
               Line : constant String := Line_Of (Work, Index);
               Name : constant String := Line (Line'First .. Line'Last - 1);
            begin
               if not Numbers.Contains (Name) then
                  At_Label.Append (Frame_State'(others => <>));
                  Numbers.Insert (Name, At_Label.Last_Index);
               end if;
               Label_At.Replace_Element (Index, Numbers (Name));
            end;
         end if;
      end loop;
      for Index in 1 .. Last (Work) loop
         declare
            Line : constant Parsed :=
              Line_At (Work, Index);
         begin
            --  A jump through a register, or an address taken of a label,
            --  is a way in this cannot follow.
            if Line.Kind = Indirect then
               return False;
            elsif Line.Target.Last /= 0
              and then Line.Kind in Plain | Branch | Leave
            then
               declare
                  Target : constant String :=
                    Part (Line_Of (Work, Index), Line.Target);
               begin
                  if Numbers.Contains (Target) then
                     if Line.Kind = Plain then
                        return False;
                     end if;
                     Label_At.Replace_Element (Index, Numbers (Target));
                  end if;
               end;
            end if;
         end;
      end loop;
      while Changed loop
         Changed := False;
         Rounds := Rounds + 1;
         if Rounds > 16 then
            return False;
         end if;
         declare
            Current : Frame_State := Unknown;
            Falls : Boolean := True;
         begin
            for Index in 1 .. Last (Work) loop
               declare
                  Line : constant Parsed :=
                    Line_At (Work, Index);
                  Number : constant Natural :=
                    Number_Vectors.Element (Label_At, Index);
               begin
                  if Line.Kind = Label then
                     Current :=
                       Meet ((if Falls then Current else (others => <>)),
                             State_Vectors.Element (At_Label, Number));
                     Falls := True;
                  end if;
                  States.Replace_Element (Index, Current);
                  if Line.Kind in Branch | Leave and then Number /= 0 then
                     declare
                        Before : constant Frame_State :=
                          State_Vectors.Element (At_Label, Number);
                        Merged : constant Frame_State :=
                          Meet (Before, Current);
                     begin
                        if Merged /= Before then
                           At_Label.Replace_Element (Number, Merged);
                           Changed := True;
                        end if;
                     end;
                  end if;
                  if Line.Kind not in Label | Blank | Directive then
                     Current := Transfer (Current, Line);
                     Falls := Line.Kind not in Leave | Indirect;
                  end if;
               end;
            end loop;
         end;
      end loop;
      return True;
   end Follow;

   --  3: stores to homes nothing reads.
   procedure Drop_Unread
     (Work : in out Routine; States : State_Vectors.Vector);
   procedure Drop_Unread
     (Work : in out Routine; States : State_Vectors.Vector)
   is
      Lowest : constant Integer := -2048;
      Read : array (Lowest .. 0) of Boolean := [others => False];
      Dropped_Marks : Marks_Access := New_Marks (Last (Work));
      Dropped : Marks renames Dropped_Marks.all;
      Frame : constant Mask := Bit (Frame_Pointer) or Bit (Stack_Pointer);

      procedure Mark (Offset, Width : Integer);
      procedure Mark (Offset, Width : Integer) is
      begin
         for Byte in Offset .. Offset + Width - 1 loop
            if Byte in Read'Range then
               Read (Byte) := True;
            end if;
         end loop;
      end Mark;

      --  Whether a frame address may leave in a register: x8 or sp read
      --  as a value other than to move sp or x8 by a constant, or x8
      --  stored while it is this routine's frame address.
      function Escapes return Boolean;
      function Escapes return Boolean is
      begin
         for Index in 1 .. Last (Work) loop
            declare
               Line : constant Parsed := Line_At (Work, Index);
               Moves_Frame : constant Boolean :=
                 Line.Kind = Plain and then Line.Adds
                 and then Line.Dest in Frame_Pointer | Stack_Pointer
                 and then Line.Source in Frame_Pointer | Stack_Pointer;
            begin
               case Line.Kind is
                  when Blank | Label | Directive | Leave | Load =>
                     null;
                  when Store =>
                     if Line.Value = Stack_Pointer
                       or else (Line.Value = Frame_Pointer
                                and then State_At (States, Index).Ours)
                     then
                        return True;
                     end if;
                  when Atomic | Plain | Branch | Call =>
                     if (Line.Reads and Frame) /= 0 and then not Moves_Frame
                     then
                        return True;
                     end if;
                  when Opaque | Indirect =>
                     return True;
               end case;
            end;
         end loop;
         return False;
      end Escapes;
   begin
      if Escapes then
         Free (Dropped_Marks);
         return;
      end if;
      for Index in 1 .. Last (Work) loop
         declare
            Line : constant Parsed := Line_At (Work, Index);
         begin
            if Line.Kind = Load and then Line.Base = Frame_Pointer then
               Mark (Line.Offset, Line.Width);
            elsif Line.Kind = Load and then Line.Base = Stack_Pointer then
               if not State_At (States, Index).Known then
                  Free (Dropped_Marks);
                  return;
               end if;
               Mark (Line.Offset - State_At (States, Index).Depth, Line.Width);
            end if;
         end;
      end loop;
      for Index in 1 .. Last (Work) loop
         declare
            Line : constant Parsed := Line_At (Work, Index);
         begin
            Dropped (Index) :=
              Line.Kind = Store and then Line.Base = Frame_Pointer
              and then State_At (States, Index).Ours
              and then Line.Offset >= Lowest
              and then Line.Offset + Line.Width <= -16
              and then (for all Byte in Line.Offset
                          .. Line.Offset + Line.Width - 1 => not Read (Byte));
         end;
      end loop;
      Remove (Work, Dropped);
      Free (Dropped_Marks);
   end Drop_Unread;

   --  4: x8 homes from sp.
   procedure Address_From_Stack
     (Work : in out Routine; States : State_Vectors.Vector; Wide : Boolean);
   procedure Address_From_Stack
     (Work : in out Routine; States : State_Vectors.Vector; Wide : Boolean)
   is
   begin
      for Index in 1 .. Last (Work) loop
         declare
            Line : constant Parsed := Line_At (Work, Index);
            State : constant Frame_State := State_At (States, Index);
            Mnemonic : constant String := Word (Line);
            Offset : constant Integer := State.Depth + Line.Offset;
         begin
            if Line.Kind in Load | Store and then Line.Base = Frame_Pointer
              and then State.Ours and then State.Known
              and then
                ((Mnemonic in "lw" | "sw" | "flw" | "fsw"
                  and then Offset in 0 .. 252 and then Offset mod 4 = 0)
                 or else ((Mnemonic in "fld" | "fsd"
                           or else (Wide and then Mnemonic in "ld" | "sd"))
                          and then Offset in 0 .. 504
                          and then Offset mod 8 = 0))
            then
               Set (Work, Index,
                    Access_Line
                      (Line_Of (Work, Index), Line, Stack_Pointer, Offset));
            end if;
         end;
      end loop;
   end Address_From_Stack;

   procedure Compact
     (Text : in out Ada.Strings.Unbounded.Unbounded_String;
      After : Natural; Keep_Stores : Boolean; XLEN : Positive)
   is
      Wide : constant Boolean := XLEN = 64;
      package U renames Ada.Strings.Unbounded;
      Length : constant Natural := U.Length (Text);
      Ended : constant Boolean :=
        Length > After and then U.Element (Text, Length) = LF;
      Work : Routine;
      States : State_Vectors.Vector;
      Start : Positive := After + 1;
   begin
      Work.Buffer := new String (1 .. Length - After);
      --  Copied a piece at a time, so that no slice of the routine's whole
      --  length is made on the way.
      while Start <= Length loop
         declare
            Stop : constant Natural := Natural'Min (Length, Start + 65_535);
         begin
            Work.Buffer (Start - After .. Stop - After) :=
              U.Slice (Text, Start, Stop);
            Start := Stop + 1;
         end;
      end loop;
      Start := 1;
      for Index in Work.Buffer'Range loop
         if Work.Buffer (Index) = LF or else Index = Work.Buffer'Last then
            declare
               Stop : constant Natural :=
                 (if Work.Buffer (Index) = LF then Index - 1 else Index);
            begin
               Work.Places.Append (Place'(Start, Stop, 0));
               Work.Lines.Append (Parse (Work.Buffer (Start .. Stop)));
               Start := Index + 1;
            end;
         end if;
      end loop;
      --  Each of the two makes work for the other.
      Fold_Addresses (Work);
      Forward_Copies (Work, Wide);
      Fold_Addresses (Work);
      Forward_Copies (Work, Wide);
      Drop_Dead_Writes (Work);
      Fold_Addresses (Work);
      if not Keep_Stores and then Follow (Work, States) then
         Drop_Unread (Work, States);
      end if;
      if Follow (Work, States) then
         Address_From_Stack (Work, States, Wide);
      end if;
      if Length > After then
         U.Delete (Text, After + 1, Length);
      end if;
      for Index in 1 .. Last (Work) loop
         U.Append (Text, Line_Of (Work, Index));
         if Index < Last (Work) or else Ended then
            U.Append (Text, LF);
         end if;
      end loop;
      Free (Work.Buffer);
   end Compact;

   function Compact
     (Text : String; Keep_Stores : Boolean; XLEN : Positive) return String
   is
      Work : Ada.Strings.Unbounded.Unbounded_String :=
        Ada.Strings.Unbounded.To_Unbounded_String (Text);
   begin
      Compact (Work, 0, Keep_Stores, XLEN);
      return Ada.Strings.Unbounded.To_String (Work);
   end Compact;

end Landin.Backend.RiscV_Compaction;
