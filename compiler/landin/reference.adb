--  Test only. Use binary stdio so every byte survives the comparison.
with Interfaces.C;
with Landin.Source.Sets;
with Landin.Source.Names;
with Landin.Tokens.Lexer;

procedure Reference is
   package S renames Landin.Source;
   subtype Int is Interfaces.C.int;

   function Getchar return Int with Import, Convention => C,
     External_Name => "getchar";
   function Putchar (Byte : Int) return Int with Import, Convention => C,
     External_Name => "putchar";

   procedure Put (Ch : Character);
   procedure Put (Ch : Character) is
      use type Int;
   begin
      if Putchar (Character'Pos (Ch)) < 0 then
         raise Program_Error;
      end if;
   end Put;

   function Size return Natural;
   function Size return Natural is
      High : constant Natural := Natural (Getchar);
      Low  : constant Natural := Natural (Getchar);
   begin
      return High * 256 + Low;
   end Size;

   function Read return String;
   function Read return String is
   begin
      return Text : String (1 .. Size) do
         for Ch of Text loop
            Ch := Character'Val (Getchar);
         end loop;
      end return;
   end Read;

   procedure Number (N : Natural);
   procedure Number (N : Natural) is
   begin
      for Ch of Natural'Image (N) loop
         Put (Ch);
      end loop;
   end Number;

   procedure Dump (Text : String);
   procedure Dump (Text : String) is
   begin
      Number (Text'Length);
      Put (':');
      for Ch of Text loop
         Put (Ch);
      end loop;
   end Dump;

   procedure Show (Item : S.Snapshot);
   procedure Show (Item : S.Snapshot) is
   begin
      Number (Natural (S.Id (Item)));
      Dump (S.Name (Item));
      Dump (S.Text (Item));
      Number (Natural (S.Line_Count (Item)));
      for Offset in 0 .. S.Length (Item) loop
         declare
            P : constant S.Position := S.Position_Of (Item, Offset);
            use type S.Column_Number;
         begin
            Number (Natural (P.Line));
            Number (Natural (P.Column));
            if P.Column = 1 then
               declare
                  Full : constant S.Span := S.Line_Span (Item, P.Line);
                  Trim : constant S.Span := S.Line_Text_Span (Item, P.Line);
               begin
                  Number (Natural (Full.First));
                  Number (Natural (Full.Last));
                  Number (Natural (Trim.First));
                  Number (Natural (Trim.Last));
                  Dump (S.Line_Text (Item, P.Line));
               end;
            end if;
         end;
      end loop;
      Put (ASCII.LF);
   end Show;

   package T renames Landin.Tokens;
   package N renames Landin.Source.Names;
   Names : N.Table;

   procedure Scan (Item : S.Snapshot);
   procedure Scan (Item : S.Snapshot) is
      Stream : T.Token_Stream;

      procedure Extent (Part : S.Span);
      procedure Extent (Part : S.Span) is
         A : constant S.Position := S.Position_Of (Item, Part.First);
         B : constant S.Position := S.Position_Of (Item, Part.Last);
      begin
         Number (Natural (Part.First));
         Number (Natural (Part.Last));
         Number (Natural (A.Line));
         Number (Natural (A.Column));
         Number (Natural (B.Line));
         Number (Natural (B.Column));
      end Extent;

      procedure Name (Id : N.Name_Id);
      procedure Name (Id : N.Name_Id) is
      begin
         Number (Natural (N.Hash (Id)));
         Dump (Names.Spelling (Id));
      end Name;
      use type T.Token_Kind;
   begin
      T.Lexer.Lex (Item, Names, Stream);
      Number (Natural (T.Source_Of (Stream)));
      Number (Natural (T.Count (Stream)));
      Number (T.Space_Count (Stream));
      Number (T.Fault_Count (Stream));
      Number (Names.Count);
      Put (ASCII.LF);
      for Index in 1 .. T.Count (Stream) loop
         declare
            Tok : constant T.Token := T.Token_At (Stream, Index);
            Kind : constant T.Token_Kind := T.Kind (Tok);
         begin
            Put ('T');
            Number (T.Token_Kind'Pos (Kind));
            Extent (T.Where (Tok));
            if Kind = T.Identifier then
               Name (T.Name (Tok));
            elsif Kind = T.Integer_Literal then
               Number (T.Integer_Base'Pos (T.Base (Tok)));
               Extent (T.Digit_Span (Tok));
            elsif Kind in T.Compound_Assign | T.Equal then
               Number
                 (T.Assignment_Operator'Pos (T.Assignment_Operation (Tok)));
            end if;
            Put (ASCII.LF);
         end;
      end loop;
      for Index in 1 .. T.Space_Count (Stream) loop
         declare
            Part : constant T.Space := T.Nth_Space (Stream, Index);
         begin
            Put ('S');
            Number (T.Space_Kind'Pos (T.Kind (Part)));
            Extent (T.Where (Part));
            Put (ASCII.LF);
         end;
      end loop;
      for Index in 1 .. T.Fault_Count (Stream) loop
         declare
            F : constant T.Fault := T.Nth_Fault (Stream, Index);
         begin
            Put ('F');
            Number (T.Fault_Kind'Pos (T.Kind (F)));
            Extent (T.Where (F));
            case T.Kind (F) is
               when T.Unknown_Byte_Run =>
                  Number (Character'Pos (T.First_Byte (F)));
               when T.Capitalised_Identifier =>
                  Name (T.Word (F));
               when T.Malformed_Integer_Run =>
                  Number (Boolean'Pos (T.In_Import_Path (F)));
               when T.Malformed_Float_Literal_Run =>
                  Number (Boolean'Pos (T.Lacks_Point (F)));
                  if T.Lacks_Point (F) then
                     Extent (T.Point_At (F));
                  end if;
               when T.Unterminated_Block_Comment =>
                  Extent (T.Opened_At (F));
               when T.Unterminated_Literal =>
                  Extent (T.Opened_At (F));
                  Number (T.Token_Kind'Pos (T.Refused (F)));
               when others => null;
            end case;
            Put (ASCII.LF);
         end;
      end loop;
   end Scan;

   Sources : aliased S.Sets.Source_Set;
   Count   : constant Natural := Size;
begin
   for Index in 1 .. Count loop
      declare
         Name : constant String := Read;
         Id   : constant S.Source_Id := Sources.Add (Name, Read);
      begin
         if Natural (Id) /= Index then
            raise Program_Error;
         end if;
      end;
   end loop;
   for Index in 1 .. Sources.Count loop
      Show (Sources.Get (Sources.Nth (Index)));
      Scan (Sources.Get (Sources.Nth (Index)));
   end loop;
end Reference;
