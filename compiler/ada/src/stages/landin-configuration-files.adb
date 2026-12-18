with Landin.Source;
with Landin.Targets.Capabilities;

package body Landin.Configuration.Files is

   package Tok renames Landin.Tokens;
   package Caps renames Landin.Targets.Capabilities;
   use type Tok.Token_Kind;
   use type Tok.Space_Kind;
   use type Caps.Hosted_System;

   --  What a condition comes to: false, true, or a form this reading does
   --  not decide, which keeps the file.
   type Verdict is (Is_False, Is_True, Unknown);

   function Wholly_Inactive
     (Stream : Landin.Tokens.Token_Stream;
      Names  : Landin.Source.Names.Table;
      Facts  : Landin.Targets.Target_Facts) return Boolean
   is
      At_Index : Positive := 1;

      function Peek (Ahead : Natural := 0) return Tok.Token_Kind;
      function Word (Ahead : Natural := 0) return String;
      procedure Advance (By : Positive := 1);
      function Operand return Verdict;
      function Opens_Arm return Boolean;
      function Next_Begins_Line return Boolean;

      function Peek (Ahead : Natural := 0) return Tok.Token_Kind is
        (if At_Index + Ahead <= Natural (Tok.Count (Stream))
         then Tok.Kind (Stream, Tok.Token_Index (At_Index + Ahead))
         else Tok.End_Of_Input);

      function Word (Ahead : Natural := 0) return String is
        (if Peek (Ahead) = Tok.Identifier
         then Landin.Source.Names.Spelling
                (Names, Tok.Name (Tok.Token_At
                   (Stream, Tok.Token_Index (At_Index + Ahead))))
         else "");

      procedure Advance (By : Positive := 1) is
      begin
         At_Index := At_Index + By;
      end Advance;

      function Condition return Verdict;

      --  `compiler.os` or `compiler.arch`, `==` or `<>`, and an atom of
      --  that fact; or a parenthesised condition, possibly under `not`.
      function Operand return Verdict is
      begin
         if Peek = Tok.Kw_Not and then Peek (1) = Tok.Left_Paren then
            Advance;
            return
              (case Operand is
                 when Is_False => Is_True,
                 when Is_True => Is_False,
                 when Unknown => Unknown);
         elsif Peek = Tok.Left_Paren then
            Advance;
            declare
               Inner : constant Verdict := Condition;
            begin
               if Peek /= Tok.Right_Paren then
                  return Unknown;
               end if;
               Advance;
               return Inner;
            end;
         elsif Word = "compiler" and then Peek (1) = Tok.Dot
           and then Word (2) in "os" | "arch"
           and then Peek (3) in Tok.Equal_Equal | Tok.Less_Greater
           and then Peek (4) = Tok.Identifier
         then
            declare
               Fact  : constant String := Word (2);
               Equal : constant Boolean := Peek (3) = Tok.Equal_Equal;
               Atom  : constant String := Word (4);
               Holds : Boolean;
            begin
               Advance (5);
               if Fact = "os" then
                  if Atom = "linux" then
                     Holds := Caps.Hosted_System_Of (Facts) = Caps.Linux;
                  elsif Atom = "darwin" then
                     Holds := Caps.Hosted_System_Of (Facts) = Caps.Darwin;
                  elsif Atom = "freebsd" then
                     Holds := Caps.Hosted_System_Of (Facts) = Caps.FreeBSD;
                  elsif Atom = "windows" then
                     Holds := Caps.Hosted_System_Of (Facts) = Caps.Windows;
                  elsif Atom = "browser" then
                     Holds := Caps.Hosted_System_Of (Facts) = Caps.Browser;
                  elsif Atom = "wasi" then
                     Holds := Caps.Hosted_System_Of (Facts) = Caps.Wasi;
                  elsif Atom = "freestanding" then
                     Holds :=
                       Caps.Hosted_System_Of (Facts)
                         = Caps.No_Hosted_System;
                  else
                     return Unknown;
                  end if;
               elsif Landin.Targets.Is_Architecture_Atom (Atom) then
                  declare
                     use type Landin.Targets.Architecture;
                  begin
                     Holds := Landin.Targets.Architecture_Of (Facts)
                       = Landin.Targets.Architecture_Named (Atom);
                  end;
               else
                  return Unknown;
               end if;
               return (if Holds = Equal then Is_True else Is_False);
            end;
         end if;
         return Unknown;
      end Operand;

      --  Operands joined by one of `and` and `or`: a mixture without
      --  parentheses is left to the configuration stage.
      function Condition return Verdict is
         Result : Verdict := Operand;
      begin
         if Peek in Tok.Kw_And | Tok.Kw_Or then
            declare
               Joiner : constant Tok.Token_Kind := Peek;
            begin
               while Peek = Joiner loop
                  Advance;
                  declare
                     Next : constant Verdict := Operand;
                  begin
                     if Result = Unknown or else Next = Unknown then
                        Result := Unknown;
                     elsif Joiner = Tok.Kw_And then
                        Result :=
                          (if Result = Is_True and then Next = Is_True
                                   then Is_True else Is_False);
                     else
                        Result :=
                          (if Result = Is_True or else Next = Is_True
                                   then Is_True else Is_False);
                     end if;
                  end;
               end loop;
            end;
            if Peek in Tok.Kw_And | Tok.Kw_Or then
               return Unknown;
            end if;
         end if;
         return Result;
      end Condition;

      --  Whether the tokens after an `else` at the arm's own depth begin a
      --  declaration or close the conditional, which makes the `else` the
      --  conditional's own arm rather than a call's recovery [1030].
      function Opens_Arm return Boolean is
        (case Peek (1) is
           when Tok.Kw_End => Peek (2) = Tok.Kw_If,
           when Tok.Kw_Public | Tok.Kw_Fixed | Tok.Kw_Extern
              | Tok.Kw_Type => True,
           when Tok.Identifier =>
              Peek (2) in Tok.Colon | Tok.Comma | Tok.Identifier
              or else (Peek (2) = Tok.Dot
                       and then Word (1) in "compiler" | "assembler"
                                          | "linker"),
           when others => False);

      --  Whether the token after the one in hand is the first on its
      --  line: an `if` that is does not close the `end` before it, but
      --  begins a statement after a block's bare `end`, as the parser
      --  reads it.
      function Next_Begins_Line return Boolean is
         Pieces : constant Tok.Space_Range :=
           Tok.Leading (Stream, Tok.Token_Index (At_Index + 1));
      begin
         return (for some Piece in Pieces.First .. Pieces.Last =>
                   Tok.Kind (Tok.Nth_Space (Stream, Piece))
                     = Tok.Line_End);
      end Next_Begins_Line;

      Depth : Natural := 1;
   begin
      while Peek = Tok.Kw_Import loop
         Advance;
         if Peek /= Tok.Identifier then
            return False;
         end if;
         Advance;
         while Peek = Tok.Slash and then Peek (1) = Tok.Identifier loop
            Advance (2);
         end loop;
         if Word = "as" and then Peek (1) = Tok.Identifier then
            Advance (2);
         end if;
      end loop;

      if Peek /= Tok.Kw_Fixed or else Peek (1) /= Tok.Kw_If then
         return False;
      end if;
      Advance (2);
      if Condition /= Is_False or else Peek /= Tok.Kw_Then then
         return False;
      end if;
      Advance;

      --  To the arm's end: every `if` is closed by `end if`, and an
      --  `elsif` or a declaring `else` at this depth is another arm.
      loop
         case Peek is
            when Tok.End_Of_Input =>
               return False;
            when Tok.Kw_End =>
               if Peek (1) = Tok.Kw_If and then not Next_Begins_Line then
                  Depth := Depth - 1;
                  Advance (2);
                  if Depth = 0 then
                     return Peek = Tok.End_Of_Input;
                  end if;
               else
                  Advance;
               end if;
            when Tok.Kw_If =>
               Depth := Depth + 1;
               Advance;
            when Tok.Kw_Elsif =>
               if Depth = 1 then
                  return False;
               end if;
               Advance;
            when Tok.Kw_Else =>
               if Depth = 1 and then Opens_Arm then
                  return False;
               end if;
               Advance;
            when others =>
               Advance;
         end case;
      end loop;
   end Wholly_Inactive;

end Landin.Configuration.Files;
