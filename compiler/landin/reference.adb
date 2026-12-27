--  Test only. Use binary stdio so every byte survives the comparison.
with Interfaces.C;
with Landin.Source.Sets;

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
   end loop;
end Reference;
