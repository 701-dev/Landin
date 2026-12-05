with Ada.Containers.Indefinite_Hashed_Maps;
with Ada.Containers.Indefinite_Vectors;
with Ada.Containers.Vectors;
with Ada.Strings.Fixed;
with Ada.Strings.Hash;
with Ada.Strings.Unbounded;
with Ada.Unchecked_Deallocation;
with Interfaces;

package body Landin.Backend.RiscV_Compaction is

   package Unbounded renames Ada.Strings.Unbounded;

   LF : constant Character := Character'Val (10);
   HT : constant Character := Character'Val (9);

   package Line_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, String);
   subtype Lines is Line_Vectors.Vector;

   type Mask is new Interfaces.Unsigned_32;

   function Bit (Number : Natural) return Mask is
     (Mask (Interfaces.Shift_Left (Interfaces.Unsigned_32'(1), Number)));

   function Trimmed (Text : String) return String
     is (Ada.Strings.Fixed.Trim (Text, Ada.Strings.Both));

   function Image (Value : Integer) return String
     is (Trimmed (Integer'Image (Value)));

   function Starts (Text, Prefix : String) return Boolean is
     (Text'Length >= Prefix'Length
      and then Text (Text'First .. Text'First + Prefix'Length - 1) = Prefix);

   No_Register : constant Integer := -1;
   Frame_Pointer : constant := 8;
   Stack_Pointer : constant := 2;

   --  An integer register's number, by either spelling; No_Register for
   --  anything else, a float register included.
   function Register_Of (Text : String) return Integer;
   function Register_Of (Text : String) return Integer is
      function Numbered (Digits_Text : String) return Integer is
        (if Digits_Text'Length in 1 .. 2
           and then (for all C of Digits_Text => C in '0' .. '9')
         then Integer'Value (Digits_Text) else No_Register);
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
      elsif Text'Length < 2 then
         return No_Register;
      end if;
      declare
         Rest : constant Integer :=
           Numbered (Text (Text'First + 1 .. Text'Last));
      begin
         if Rest = No_Register then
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
      end;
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

   type Parsed is record
      Kind : Line_Kind := Opaque;
      Mnemonic : Unbounded.Unbounded_String;
      --  The integer register written, if any.
      Dest : Integer := No_Register;
      --  The integer registers read.
      Reads : Mask := 0;
      --  A load's or store's data operand, as spelled and as a number
      --  (No_Register for a float register), base, offset and width.
      Value_Text : Unbounded.Unbounded_String;
      Value : Integer := No_Register;
      Base : Integer := No_Register;
      Offset : Integer := 0;
      Width : Natural := 0;
      --  The label or symbol a branch, jump or address names.
      Target : Unbounded.Unbounded_String;
      --  For `mv D, S` and `addi D, S, K`: S and K.
      Source : Integer := No_Register;
      Addend : Integer := 0;
      Adds : Boolean := False;
   end record;

   package Operand_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, String);

   function Operands (Text : String) return Operand_Vectors.Vector;
   function Operands (Text : String) return Operand_Vectors.Vector is
      Result : Operand_Vectors.Vector;
      Start : Positive := Text'First;
   begin
      if Trimmed (Text) = "" then
         return Result;
      end if;
      for Index in Text'Range loop
         if Text (Index) = ',' then
            Result.Append (Trimmed (Text (Start .. Index - 1)));
            Start := Index + 1;
         end if;
      end loop;
      Result.Append (Trimmed (Text (Start .. Text'Last)));
      return Result;
   end Operands;

   function Is_Number (Text : String) return Boolean is
     (Text'Length > 0
      and then (for all Index in Text'Range =>
                  Text (Index) in '0' .. '9'
                  or else (Index = Text'First and then Text (Index) = '-'))
      and then Text /= "-"
      and then Text'Length <= 9);

   function Parse (Line : String) return Parsed;
   function Parse (Line : String) return Parsed is
      Result : Parsed;
   begin
      if Line'Length = 0 then
         Result.Kind := Blank;
         return Result;
      elsif Line (Line'First) /= HT then
         Result.Kind :=
           (if Line (Line'Last) = ':'
              and then Ada.Strings.Fixed.Index (Line, " ") = 0
            then Label else Opaque);
         return Result;
      elsif Line'Length > 1 and then Line (Line'First + 1) = '.' then
         Result.Kind := Directive;
         return Result;
      elsif Ada.Strings.Fixed.Index (Line, ";") /= 0
        or else Ada.Strings.Fixed.Index (Line, "#") /= 0
      then
         return Result;
      end if;
      declare
         Body_Text : constant String := Line (Line'First + 1 .. Line'Last);
         Space : constant Natural := Ada.Strings.Fixed.Index (Body_Text, " ");
         Word : constant String :=
           (if Space = 0 then Body_Text
            else Body_Text (Body_Text'First .. Space - 1));
         List : constant Operand_Vectors.Vector :=
           (if Space = 0 then Operand_Vectors.Empty_Vector
            else Operands (Body_Text (Space + 1 .. Body_Text'Last)));
         Count : constant Natural := Natural (List.Length);

         function Op (N : Positive) return String is (List (N));
         function Reg (N : Positive) return Integer is
           (Register_Of (List (N)));
         procedure Read (N : Positive);
         procedure Read (N : Positive) is
         begin
            if Reg (N) /= No_Register then
               Result.Reads := Result.Reads or Bit (Reg (N));
            end if;
         end Read;

         --  `K(R)` as offset and base; False for any other operand.
         function Memory_Operand
           (Text : String; Offset : out Integer; Base : out Integer)
           return Boolean;
         function Memory_Operand
           (Text : String; Offset : out Integer; Base : out Integer)
           return Boolean
         is
            Open : constant Natural := Ada.Strings.Fixed.Index (Text, "(");
         begin
            Offset := 0;
            Base := No_Register;
            if Open = 0 or else Text (Text'Last) /= ')' then
               return False;
            end if;
            Base := Register_Of (Text (Open + 1 .. Text'Last - 1));
            if Base = No_Register then
               return False;
            elsif Open = Text'First then
               return True;
            elsif not Is_Number (Text (Text'First .. Open - 1)) then
               return False;
            end if;
            Offset := Integer'Value (Text (Text'First .. Open - 1));
            return True;
         end Memory_Operand;

         function Width_Of (Mnemonic : String) return Natural is
           (if Mnemonic in "lb" | "lbu" | "sb" then 1
            elsif Mnemonic in "lh" | "lhu" | "sh" then 2
            elsif Mnemonic in "lw" | "lwu" | "flw" | "sw" | "fsw" then 4
            elsif Mnemonic in "ld" | "fld" | "sd" | "fsd" then 8
            else 0);

         Has_Memory : constant Boolean :=
           (for some Index in 1 .. Count =>
              Ada.Strings.Fixed.Index (List (Index), "(") /= 0);
      begin
         Result.Mnemonic := Unbounded.To_Unbounded_String (Word);
         if Width_Of (Word) /= 0 then
            if Count /= 2
              or else not Memory_Operand
                (Op (2), Result.Offset, Result.Base)
            then
               return (Result with delta Kind => Opaque);
            end if;
            Result.Width := Width_Of (Word);
            Result.Value_Text := Unbounded.To_Unbounded_String (Op (1));
            Result.Value := Reg (1);
            Result.Reads := Bit (Result.Base);
            if Word (Word'First) = 's'
              or else (Word'Length > 1 and then Word (Word'First .. Word'First
                       + 1) = "fs")
            then
               Result.Kind := Store;
               Read (1);
            else
               Result.Kind := Load;
               Result.Dest := Result.Value;
            end if;
            return Result;
         elsif (Word'Length > 3 and then Word (Word'First .. Word'First + 2)
                = "amo")
           or else (Word'Length > 3
                    and then Word (Word'First .. Word'First + 2)
                      in "lr." | "sc.")
         then
            Result.Kind := Atomic;
            if Count >= 1 then
               Result.Dest := Reg (1);
            end if;
            for Index in 2 .. Count loop
               declare
                  Text : constant String := Op (Index);
               begin
                  if Text'Length > 2 and then Text (Text'First) = '('
                    and then Text (Text'Last) = ')'
                  then
                     Result.Base :=
                       Register_Of (Text (Text'First + 1 .. Text'Last - 1));
                     if Result.Base = No_Register then
                        return (Result with delta Kind => Opaque);
                     end if;
                     Result.Reads := Result.Reads or Bit (Result.Base);
                  else
                     Read (Index);
                  end if;
               end;
            end loop;
            return Result;
         elsif Has_Memory then
            return (Result with delta Kind => Opaque);
         elsif Word in "beqz" | "bnez" | "blez" | "bgez" | "bltz" | "bgtz"
         then
            if Count /= 2 then
               return (Result with delta Kind => Opaque);
            end if;
            Read (1);
            Result.Target := Unbounded.To_Unbounded_String (Op (2));
            Result.Kind := Branch;
            return Result;
         elsif Word in "beq" | "bne" | "blt" | "bge" | "bltu" | "bgeu"
           | "bgt" | "ble" | "bgtu" | "bleu"
         then
            if Count /= 3 then
               return (Result with delta Kind => Opaque);
            end if;
            Read (1);
            Read (2);
            Result.Target := Unbounded.To_Unbounded_String (Op (3));
            Result.Kind := Branch;
            return Result;
         elsif Word = "j" then
            if Count /= 1 then
               return (Result with delta Kind => Opaque);
            end if;
            Result.Target := Unbounded.To_Unbounded_String (Op (1));
            Result.Kind := Leave;
            return Result;
         elsif Word = "jal" then
            if Count = 2 and then Reg (1) = 0 then
               Result.Target := Unbounded.To_Unbounded_String (Op (2));
               Result.Kind := Leave;
            elsif Count in 1 .. 2 then
               Result.Target := Unbounded.To_Unbounded_String (Op (Count));
               Result.Kind := Call;
            else
               Result.Kind := Opaque;
            end if;
            return Result;
         elsif Word = "jr" then
            if Count = 1 and then Reg (1) = 1 then
               Result.Kind := Leave;
            else
               Result.Kind := Indirect;
            end if;
            return Result;
         elsif Word = "jalr" then
            Result.Kind := (if Count = 1 then Call else Indirect);
            return Result;
         elsif Word in "ret" | "mret" | "sret" | "unimp" | "tail" then
            Result.Kind := Leave;
            return Result;
         elsif Word in "call" | "ecall" | "ebreak" then
            Result.Kind := Call;
            if Count = 1 then
               Result.Target := Unbounded.To_Unbounded_String (Op (1));
            end if;
            return Result;
         elsif Word in "la" | "lla" then
            if Count /= 2 or else Reg (1) = No_Register then
               return (Result with delta Kind => Opaque);
            end if;
            Result.Dest := Reg (1);
            Result.Target := Unbounded.To_Unbounded_String (Op (2));
            Result.Kind := Plain;
            return Result;
         elsif Word = "sfence.vma" then
            return Result;
         end if;
         --  Every other instruction writes the register its first operand
         --  names, if that is a register, and reads the rest.
         Result.Kind := Plain;
         if Count >= 1 then
            Result.Dest := Reg (1);
         end if;
         for Index in 2 .. Count loop
            Read (Index);
         end loop;
         if Word = "mv" and then Count = 2 then
            Result.Source := Reg (2);
         elsif Word = "addi" and then Count = 3 and then Is_Number (Op (3))
         then
            Result.Source := Reg (2);
            Result.Addend := Integer'Value (Op (3));
            Result.Adds := True;
         end if;
         if Result.Dest = 0 then
            Result.Dest := No_Register;
         end if;
         return Result;
      end;
   end Parse;

   function Split (Text : String) return Lines;
   function Split (Text : String) return Lines is
      Result : Lines;
      Start : Positive := Text'First;
   begin
      for Index in Text'Range loop
         if Text (Index) = LF then
            Result.Append (Text (Start .. Index - 1));
            Start := Index + 1;
         end if;
      end loop;
      if Start <= Text'Last then
         Result.Append (Text (Start .. Text'Last));
      end if;
      return Result;
   end Split;

   function Joined (Text : Lines; Ended : Boolean) return String;
   function Joined (Text : Lines; Ended : Boolean) return String is
      Result : Unbounded.Unbounded_String;
   begin
      for Index in Text.First_Index .. Text.Last_Index loop
         Unbounded.Append (Result, Text (Index));
         if Index < Text.Last_Index or else Ended then
            Unbounded.Append (Result, LF);
         end if;
      end loop;
      return Unbounded.To_String (Result);
   end Joined;

   function Access_Line
     (Of_Line : Parsed; Base : Integer; Offset : Integer) return String
     is (HT & Unbounded.To_String (Of_Line.Mnemonic) & " "
         & Unbounded.To_String (Of_Line.Value_Text) & ", " & Image (Offset)
         & "(" & (if Base = Stack_Pointer then "sp"
                  else "x" & Image (Base)) & ")");

   --  1: fold a scratch address into its one access.
   procedure Fold_Addresses (Text : in out Lines);
   procedure Fold_Addresses (Text : in out Lines) is
      Result : Lines;
      Index : Positive := Text.First_Index;
      type Marks is array (Positive range <>) of Boolean;
      type Marks_Access is access Marks;
      procedure Free is new Ada.Unchecked_Deallocation (Marks, Marks_Access);
      Dropped_Marks : Marks_Access :=
        new Marks'(1 .. Natural (Text.Length) => False);
      Dropped : Marks renames Dropped_Marks.all;

      --  Whether T is written before it is read after line From.
      function Dead_After (From : Positive; T : Natural) return Boolean;
      function Dead_After (From : Positive; T : Natural) return Boolean is
         Seen : Natural := 0;
      begin
         for Next in From .. Text.Last_Index loop
            declare
               Line : constant Parsed := Parse (Text (Next));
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
   begin
      while Index <= Text.Last_Index loop
         declare
            First : constant Parsed := Parse (Text (Index));
            T : constant Integer := First.Dest;
            B : constant Integer := First.Source;
            Sum : Integer := First.Addend;
            Next : Positive := Index + 1;
         begin
            if First.Kind = Plain and then B not in No_Register | 0
              and then T not in No_Register | 0 | Stack_Pointer
                | Frame_Pointer
              and then T /= B
              and then (First.Adds
                        or else Unbounded.To_String (First.Mnemonic) = "mv")
            then
               while Next <= Text.Last_Index loop
                  declare
                     Step : constant Parsed := Parse (Text (Next));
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
               for Use_At in Next .. Natural'Min (Next + 8, Text.Last_Index)
               loop
                  declare
                     Use_Line : constant Parsed := Parse (Text (Use_At));
                  begin
                     if Use_Line.Kind in Load | Store
                       and then Use_Line.Base = T
                     then
                        if Sum + Use_Line.Offset in -2048 .. 2047
                          and then (if Use_Line.Kind = Store
                                    then Use_Line.Value /= T)
                          and then (Use_Line.Dest = T
                                    or else Dead_After (Use_At + 1, T))
                        then
                           Text.Replace_Element
                             (Use_At,
                              Access_Line
                                (Use_Line, B, Sum + Use_Line.Offset));
                           for Gone in Index .. Next - 1 loop
                              Dropped (Gone) := True;
                           end loop;
                        end if;
                        exit Find_Use;
                     end if;
                     exit Find_Use when Use_Line.Kind not in Load | Store
                         | Plain | Directive | Blank
                       or else (Use_Line.Reads and Bit (T)) /= 0
                       or else Use_Line.Dest in T | B;
                  end;
               end loop Find_Use;
            end if;
            Index := Natural'Max (Index + 1, (if Dropped (Index) then Next
                                               else Index + 1));
         end;
      end loop;
      for Line in Text.First_Index .. Text.Last_Index loop
         if not Dropped (Line) then
            Result.Append (Text (Line));
         end if;
      end loop;
      Text := Result;
      Free (Dropped_Marks);
   end Fold_Addresses;

   --  2: copies and reloads within a straight run.
   procedure Forward_Copies (Text : in out Lines);
   procedure Forward_Copies (Text : in out Lines) is
      type Home is record
         Held : Boolean := False;
         Register : Natural := 0;
      end record;
      package Home_Maps is new Ada.Containers.Indefinite_Hashed_Maps
        (String, Home, Ada.Strings.Hash, "=");
      --  Each word home at an x8 offset whose register holds its value,
      --  keyed by the offset's image.
      Homes : Home_Maps.Map;
      --  Equal (A) has bit B when A and B hold the same value.
      type Equalities is array (0 .. 31) of Mask;
      Equal : Equalities := [others => 0];
      Result : Lines;

      procedure Reset;
      procedure Reset is
      begin
         Homes.Clear;
         Equal := [others => 0];
      end Reset;

      procedure Written (Register : Integer);
      procedure Written (Register : Integer) is
         Gone : Home_Maps.Map;
      begin
         if Register in No_Register | 0 then
            return;
         end if;
         if Register = Frame_Pointer then
            Homes.Clear;
         end if;
         for Position in Homes.Iterate loop
            if Home_Maps.Element (Position).Register /= Register then
               Gone.Insert (Home_Maps.Key (Position),
                            Home_Maps.Element (Position));
            end if;
         end loop;
         Homes := Gone;
         for Other in Equal'Range loop
            Equal (Other) := Equal (Other) and not Bit (Register);
         end loop;
         Equal (Register) := 0;
      end Written;

      procedure Same (A, B : Natural);
      procedure Same (A, B : Natural) is
      begin
         Equal (A) := Equal (A) or Bit (B);
         Equal (B) := Equal (B) or Bit (A);
      end Same;

      --  A store at Offset of Width bytes ends what its bytes held.
      procedure Overwritten (Offset, Width : Integer);
      procedure Overwritten (Offset, Width : Integer) is
         Gone : Home_Maps.Map;
      begin
         for Position in Homes.Iterate loop
            declare
               At_Offset : constant Integer :=
                 Integer'Value (Home_Maps.Key (Position));
            begin
               if not (At_Offset < Offset + Width
                       and then Offset < At_Offset + 4)
               then
                  Gone.Insert (Home_Maps.Key (Position),
                               Home_Maps.Element (Position));
               end if;
            end;
         end loop;
         Homes := Gone;
      end Overwritten;
   begin
      for Line_Text of Text loop
         declare
            Line : constant Parsed := Parse (Line_Text);
            Word : constant String := Unbounded.To_String (Line.Mnemonic);
         begin
            case Line.Kind is
               when Blank =>
                  Result.Append (Line_Text);
               when Directive =>
                  --  Line and frame descriptions change no register.
                  if not Starts (Line_Text, HT & ".loc ")
                    and then not Starts (Line_Text, HT & ".cfi_")
                  then
                     Reset;
                  end if;
                  Result.Append (Line_Text);
               when Label | Branch | Leave | Indirect | Call | Atomic
                  | Opaque =>
                  Reset;
                  Result.Append (Line_Text);
               when Store =>
                  if Line.Base = Frame_Pointer then
                     Overwritten (Line.Offset, Line.Width);
                     if Word = "sw" and then Line.Value /= No_Register
                       and then Line.Value /= 0
                     then
                        Homes.Include
                          (Image (Line.Offset), (True, Line.Value));
                     end if;
                  else
                     Homes.Clear;
                  end if;
                  Result.Append (Line_Text);
               when Load =>
                  if Word = "lw" and then Line.Base = Frame_Pointer
                    and then Line.Dest /= No_Register
                    and then Homes.Contains (Image (Line.Offset))
                  then
                     declare
                        Held : constant Natural :=
                          Homes (Image (Line.Offset)).Register;
                     begin
                        if Held /= Line.Dest then
                           Written (Line.Dest);
                           Same (Line.Dest, Held);
                           Result.Append
                             (HT & "mv x" & Image (Line.Dest) & ", x"
                              & Image (Held));
                        end if;
                     end;
                  else
                     Written (Line.Dest);
                     if Word = "lw" and then Line.Base = Frame_Pointer
                       and then Line.Dest not in No_Register
                         | Frame_Pointer
                     then
                        Homes.Include
                          (Image (Line.Offset), (True, Line.Dest));
                     end if;
                     Result.Append (Line_Text);
                  end if;
               when Plain =>
                  if Word = "mv" and then Line.Dest /= No_Register
                    and then Line.Source not in No_Register | 0
                    and then (Line.Dest = Line.Source
                              or else (Equal (Line.Dest)
                                       and Bit (Line.Source)) /= 0)
                  then
                     null;
                  elsif Word = "mv" and then Line.Dest /= No_Register
                    and then Line.Source not in No_Register | 0
                  then
                     Written (Line.Dest);
                     Same (Line.Dest, Line.Source);
                     Result.Append (Line_Text);
                  else
                     Written (Line.Dest);
                     Result.Append (Line_Text);
                  end if;
            end case;
         end;
      end loop;
      Text := Result;
   end Forward_Copies;

   --  What is known at a line of x8 and sp: whether x8 holds this
   --  routine's frame address and, if so, whether sp lies Depth bytes
   --  below it.  Unreached is the meet's identity.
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
   subtype State_Array is State_Vectors.Vector;
   package Parsed_Vectors is new Ada.Containers.Vectors (Positive, Parsed);

   --  The state before each line, or False where the routine's labels
   --  cannot all be followed.
   function Follow (Text : Lines; States : out State_Array) return Boolean;
   function Follow (Text : Lines; States : out State_Array) return Boolean
   is
      subtype Line_Range is Positive range Text.First_Index .. Text.Last_Index;
      package State_Maps is new Ada.Containers.Indefinite_Hashed_Maps
        (String, Frame_State, Ada.Strings.Hash, "=");
      At_Label : State_Maps.Map;
      Changed : Boolean := True;
      Rounds : Natural := 0;
      Parsed_Lines : Parsed_Vectors.Vector;
   begin
      States.Clear;
      for Index in Line_Range loop
         Parsed_Lines.Append (Parse (Text (Index)));
         States.Append (Unknown);
         if Parsed_Lines (Index).Kind = Label then
            declare
               Line_Text : constant String := Text (Index);
            begin
               At_Label.Include
                 (Line_Text (Line_Text'First .. Line_Text'Last - 1),
                  (others => <>));
            end;
         end if;
      end loop;
      --  An address taken of a label, or a jump through a register, is a
      --  way in this cannot follow.
      for Line of Parsed_Lines loop
         if Line.Kind = Indirect
           or else (Line.Kind = Plain
                    and then At_Label.Contains
                      (Unbounded.To_String (Line.Target)))
         then
            return False;
         end if;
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
            for Index in Line_Range loop
               declare
                  Line : constant Parsed := Parsed_Lines (Index);
               begin
                  if Line.Kind = Label then
                     declare
                        Line_Text : constant String := Text (Index);
                        Name : constant String :=
                          Line_Text (Line_Text'First .. Line_Text'Last - 1);
                        Joined_State : constant Frame_State :=
                          Meet ((if Falls then Current else (others => <>)),
                                At_Label (Name));
                     begin
                        Current := Joined_State;
                        Falls := True;
                     end;
                  end if;
                  States.Replace_Element (Index, Current);
                  if Line.Kind in Branch | Leave
                    and then At_Label.Contains
                      (Unbounded.To_String (Line.Target))
                  then
                     declare
                        Name : constant String :=
                          Unbounded.To_String (Line.Target);
                        Merged : constant Frame_State :=
                          Meet (At_Label (Name), Current);
                     begin
                        if Merged /= At_Label (Name) then
                           At_Label.Replace (Name, Merged);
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
   procedure Drop_Unread (Text : in out Lines; States : State_Array);
   procedure Drop_Unread (Text : in out Lines; States : State_Array) is
      Lowest : constant Integer := -4096;
      type Byte_Marks is array (Lowest .. 0) of Boolean;
      Read : Byte_Marks := [others => False];
      Result : Lines;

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
      --  stored while it is still the caller's.
      function Escapes return Boolean;
      function Escapes return Boolean is
      begin
         for Index in States.First_Index .. States.Last_Index loop
            declare
               Line : constant Parsed := Parse (Text (Index));
               Frame : constant Mask :=
                 Bit (Frame_Pointer) or Bit (Stack_Pointer);
               Moves_Frame : constant Boolean :=
                 Line.Kind = Plain and then Line.Adds
                 and then Line.Dest in Frame_Pointer | Stack_Pointer
                 and then Line.Source in Frame_Pointer | Stack_Pointer;
            begin
               case Line.Kind is
                  when Load =>
                     null;
                  when Store =>
                     if Line.Value = Stack_Pointer
                       or else (Line.Value = Frame_Pointer
                                and then States (Index).Ours)
                     then
                        return True;
                     end if;
                  when Atomic | Opaque | Indirect =>
                     if Line.Kind /= Atomic
                       or else (Line.Reads and Frame) /= 0
                     then
                        return True;
                     end if;
                  when Plain | Branch | Call =>
                     if (Line.Reads and Frame) /= 0 and then not Moves_Frame
                     then
                        return True;
                     end if;
                  when Blank | Label | Directive | Leave =>
                     null;
               end case;
            end;
         end loop;
         return False;
      end Escapes;
   begin
      if Escapes then
         return;
      end if;
      for Index in States.First_Index .. States.Last_Index loop
         declare
            Line : constant Parsed := Parse (Text (Index));
         begin
            if Line.Kind = Load and then Line.Base = Frame_Pointer then
               Mark (Line.Offset, Line.Width);
            elsif Line.Kind = Load and then Line.Base = Stack_Pointer then
               if not States (Index).Known then
                  return;
               end if;
               Mark (Line.Offset - States (Index).Depth, Line.Width);
            end if;
         end;
      end loop;
      for Index in States.First_Index .. States.Last_Index loop
         declare
            Line : constant Parsed := Parse (Text (Index));
         begin
            if Line.Kind = Store and then Line.Base = Frame_Pointer
              and then States (Index).Ours
              and then Line.Offset >= Lowest
              and then Line.Offset + Line.Width <= -16
              and then (for all Byte in Line.Offset
                          .. Line.Offset + Line.Width - 1 => not Read (Byte))
            then
               null;
            else
               Result.Append (Text (Index));
            end if;
         end;
      end loop;
      Text := Result;
   end Drop_Unread;

   --  4: x8 homes from sp.
   procedure Address_From_Stack (Text : in out Lines; States : State_Array);
   procedure Address_From_Stack (Text : in out Lines; States : State_Array)
   is
   begin
      for Index in States.First_Index .. States.Last_Index loop
         declare
            Line : constant Parsed := Parse (Text (Index));
            State : constant Frame_State := States (Index);
            Word : constant String := Unbounded.To_String (Line.Mnemonic);
            Offset : constant Integer := State.Depth + Line.Offset;
         begin
            if Line.Kind in Load | Store and then Line.Base = Frame_Pointer
              and then State.Ours and then State.Known
              and then
                ((Word in "lw" | "sw" | "flw" | "fsw"
                  and then Offset in 0 .. 252 and then Offset mod 4 = 0)
                 or else (Word in "fld" | "fsd"
                          and then Offset in 0 .. 504
                          and then Offset mod 8 = 0))
            then
               Text.Replace_Element
                 (Index, Access_Line (Line, Stack_Pointer, Offset));
            end if;
         end;
      end loop;
   end Address_From_Stack;

   function Compact (Text : String; Keep_Stores : Boolean) return String is
      Ended : constant Boolean :=
        Text'Length > 0 and then Text (Text'Last) = LF;
      Work : Lines := Split (Text);
   begin
      --  Each of the two makes work for the other.
      Fold_Addresses (Work);
      Forward_Copies (Work);
      Fold_Addresses (Work);
      Forward_Copies (Work);
      Fold_Addresses (Work);
      if Work.Is_Empty then
         return Joined (Work, Ended);
      end if;
      if not Keep_Stores then
         declare
            States : State_Array;
         begin
            if Follow (Work, States) then
               Drop_Unread (Work, States);
            end if;
         end;
      end if;
      declare
         States : State_Array;
      begin
         if Follow (Work, States) then
            Address_From_Stack (Work, States);
         end if;
      end;
      return Joined (Work, Ended);
   end Compact;

end Landin.Backend.RiscV_Compaction;
