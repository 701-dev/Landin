--  Private stream construction stays in this experimental child. Both
--  paths use the real host, snapshot, name table, parser and renderers.
with Ada.Command_Line;
with Ada.Containers.Indefinite_Hashed_Maps;
with Ada.Real_Time;
with Ada.Strings.Hash;
with Ada.Strings.Unbounded;
with Ada.Text_IO;
with Landin.Diagnostics.Lexical;
with Landin.Diagnostics.Text;
with Landin.Platform.Native;
with Landin.Source.Sets;
with Landin.Syntax.Dump;
with Landin.Syntax.Parser;
with Landin.Tokens.Lexer;

procedure Landin.Tokens.Trial is
   use type Ada.Real_Time.Time;
   use type Landin.Platform.Read_Status;
   use type Landin.Source.Byte_Offset;
   use type Landin.Source.Source_Id;
   use type Landin.Source.Position;
   use type Landin.Source.Names.Name_Id;
   use Ada.Text_IO;
   package Names renames Landin.Source.Names;
   package D renames Landin.Diagnostics;

   function Read (Path : String) return String;
   function Read (Path : String) return String is
      Host : Landin.Platform.Native.Native_Filesystem;
      Data : Ada.Strings.Unbounded.Unbounded_String;
      Status : Landin.Platform.Read_Status;
   begin
      Host.Read_File (Path, Data, Status);
      if Status /= Landin.Platform.Read_Ok then
         raise Program_Error with Path;
      end if;
      return Ada.Strings.Unbounded.To_String (Data);
   end Read;

   Quiet : constant Boolean := Ada.Command_Line.Argument_Count = 3;
   Sources : aliased Landin.Source.Sets.Source_Set;
   Id : constant Landin.Source.Source_Id :=
     Sources.Add ("input.ldn", Read (Ada.Command_Line.Argument (1)));
   Table : Names.Table;
   Report : D.Diagnostic_List;

   procedure Import_Stream (Data : String; Into : out Token_Stream);
   procedure Import_Stream (Data : String; Into : out Token_Stream) is
      --  Derive the vocabulary once per import. Spelling converts the
      --  enumeration image for each keyword, even on a failed match.
      package Vocabulary is new Ada.Containers.Indefinite_Hashed_Maps
        (String, Token_Kind, Ada.Strings.Hash, "=");
      Words : Vocabulary.Map;
      Cursor : Positive := Data'First;
      function Byte return Natural;
      function Byte return Natural is
         Value : constant Natural := Character'Pos (Data (Cursor));
      begin
         Cursor := Cursor + 1;
         return Value;
      end Byte;

      function Offset return Landin.Source.Byte_Offset;
      function Offset return Landin.Source.Byte_Offset is
         Low : constant Natural := Byte;
         Mid : constant Natural := Byte;
         High : constant Natural := Byte;
      begin
         return Landin.Source.Byte_Offset (Low + 256 * Mid + 65536 * High);
      end Offset;

      Previous : Landin.Source.Byte_Offset := 0;
   begin
      for K in Spelled_Kind loop
         Words.Insert (Spelling (K), K);
      end loop;
      Into.Source := Id;
      loop
         declare
            Tag : constant Natural := Byte;
            First : constant Landin.Source.Byte_Offset := Offset;
            Last : constant Landin.Source.Byte_Offset := Offset;
            Item : Token;
         begin
            Item.Where := (First, Last);
            if First /= Previous or else Last < First
              or else Last > Landin.Source.Length (Sources.Get (Id))
              or else (Tag = 0) /= (First = Last)
            then
               raise Program_Error with "bad trial span";
            end if;
            Previous := Last;
            if Tag in 128 .. 131 then
               Into.Spaces.Append
                 (Space'(Space_Kind'Val (Tag - 128), Item.Where));
            else
               declare
                  Line : constant Landin.Source.Byte_Offset := Offset;
                  Column : constant Landin.Source.Byte_Offset := Offset;
               begin
                  if Landin.Source.Position_Of (Sources.Get (Id), First) /=
                    (Landin.Source.Line_Number (Line),
                     Landin.Source.Column_Number (Column))
                  then
                     raise Program_Error with "location mismatch";
                  end if;
               end;
               case Tag is
                  when 0 =>
                     if Last /= Landin.Source.Length (Sources.Get (Id))
                       or else Cursor <= Data'Last
                     then
                        raise Program_Error with "bad trial EOF";
                     end if;
                  when 2 =>
                     Item.Kind := Integer_Literal;
                     Item.Digit_Run := Item.Where;
                  when 3 =>
                     Item.Kind := Text_Literal;
                  when 4 =>
                     raise Program_Error with "unsupported trial lexeme";
                  when others =>
                     declare
                        Word : constant String :=
                          Landin.Source.Slice (Sources.Get (Id), Item.Where);
                        Found : constant Vocabulary.Cursor :=
                          Words.Find (Word);
                     begin
                        if Vocabulary.Has_Element (Found) then
                           Item.Kind := Vocabulary.Element (Found);
                        else
                           Item.Kind := Identifier;
                           if Tag /= 1 then
                              raise Program_Error with "unknown sign " & Word;
                           end if;
                           Item.Name := Names.Intern (Table, Word);
                        end if;
                     end;
               end case;
               Into.Items.Append (Item);
               exit when Tag = 0;
            end if;
         end;
      end loop;
   end Import_Stream;

   --  Report monotonic seconds separately from the compared output.
   Read_Time, Stream_Time, Parse_Time : Duration := 0.0;

   function Parse return Landin.Syntax.Tree;
   function Parse return Landin.Syntax.Tree is
      Stream : Token_Stream;
      Start : Ada.Real_Time.Time := Ada.Real_Time.Clock;
   begin
      if Ada.Command_Line.Argument_Count >= 2
        and then Ada.Command_Line.Argument (2) /= "-"
      then
         declare
            Data : constant String := Read (Ada.Command_Line.Argument (2));
         begin
            Read_Time := Ada.Real_Time.To_Duration
              (Ada.Real_Time.Clock - Start);
            Start := Ada.Real_Time.Clock;
            Import_Stream (Data, Stream);
         end;
      else
         Lexer.Lex (Sources.Get (Id), Table, Stream);
      end if;
      Stream_Time := Ada.Real_Time.To_Duration (Ada.Real_Time.Clock - Start);
      if not Quiet then
         for Item of Stream.Items loop
            Put_Line ("T " & Item.Kind'Image & Item.Where.First'Image
                      & Item.Where.Last'Image
                      & Landin.Source.Position_Of
                        (Sources.Get (Id), Item.Where.First)'Image
                      & (if Item.Kind = Identifier
                         then Names.Spelling (Table, Item.Name)
                         elsif Item.Kind = Integer_Literal
                         then Item.Base'Image & Item.Digit_Run'Image
                         else ""));
         end loop;
         for Piece of Stream.Spaces loop
            Put_Line ("S " & Piece.Kind'Image & Piece.Where.First'Image
                      & Piece.Where.Last'Image);
         end loop;
      end if;
      D.Lexical.Report (Stream, Report);
      Start := Ada.Real_Time.Clock;
      return Result : constant Landin.Syntax.Tree :=
        Landin.Syntax.Parser.Parse
          (Stream, Table, Report, Sources.Get (Id).Element)
      do
         Parse_Time := Ada.Real_Time.To_Duration (Ada.Real_Time.Clock - Start);
      end return;
   end Parse;

   Tree : constant Landin.Syntax.Tree := Parse;
   Before : constant String :=
     (if Quiet then "" else Landin.Syntax.Dump.Text (Tree, Table));
   Messages : constant String := D.Text.Render (Report, Sources);
begin
   if Quiet then
      Put_Line (Standard_Error, Read_Time'Image & " " & Stream_Time'Image
                & " " & Parse_Time'Image);
      Put_Line (Landin.Syntax.Node_Count (Tree)'Image);
      Put (Messages);
      return;
   end if;
   --  The stream has been finalized. Add entries to both owning tables
   --  before reading the old tree, names and diagnostic excerpts again.
   for I in 1 .. 256 loop
      declare
         Key : constant String := "later" & I'Image;
         Other : constant Landin.Source.Source_Id := Sources.Add (Key, Key);
         Name : constant Names.Name_Id := Names.Intern (Table, Key);
      begin
         if Other = Id or else Name = Names.No_Name then
            raise Program_Error;
         end if;
      end;
   end loop;
   if Landin.Syntax.Source_Of (Tree) /= Id
     or else Before /= Landin.Syntax.Dump.Text (Tree, Table)
     or else Messages /= D.Text.Render (Report, Sources)
   then
      raise Program_Error with "stale table reference";
   end if;
   Put_Line ("nodes" & Landin.Syntax.Node_Count (Tree)'Image);
   Put (Before);
   Put_Line ("diagnostics" & D.Count (Report)'Image);
   for I in 1 .. D.Count (Report) loop
      Put_Line (D.Span_Of (D.Primary (D.Get (Report, I)))'Image);
   end loop;
   Put (Messages);
end Landin.Tokens.Trial;
