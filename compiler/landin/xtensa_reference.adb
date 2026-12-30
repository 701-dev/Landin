--  Binary test driver. Modes zero and one take a direct selector
--  request with no bindings. Mode two takes a placement request,
--  independently buffering the same logical words and raw lines.
with Ada.Strings.Unbounded;
with Interfaces.C;
with Landin.Backend.Xtensa_Machine;
with Landin.Targets;

procedure Xtensa_Reference is
   package U renames Ada.Strings.Unbounded;
   package X renames Landin.Backend.Xtensa_Machine;
   subtype Bytes is Landin.Targets.Byte_Count;
   subtype Int is Interfaces.C.int;
   use type Bytes;
   use type Int;

   function Getchar return Int with Import, Convention => C,
     External_Name => "getchar";
   function Putchar (Byte : Int) return Int with Import, Convention => C,
     External_Name => "putchar";

   function Octet return Natural is (Natural (Getchar));

   function Half return Natural;
   function Half return Natural is
      High : constant Natural := Octet;
   begin
      return High * 256 + Octet;
   end Half;

   function Word return Natural;
   function Word return Natural is
      High : constant Natural := Half;
   begin
      return High * 65_536 + Half;
   end Word;

   function Read return String;
   function Read return String is
   begin
      return Text : String (1 .. Half) do
         for Ch of Text loop
            Ch := Character'Val (Octet);
         end loop;
      end return;
   end Read;

   procedure Put (N : Natural);
   procedure Put (N : Natural) is
   begin
      if Putchar (Int (N mod 256)) < 0 then
         raise Program_Error;
      end if;
   end Put;

   procedure Put_Word (N : Natural);
   procedure Put_Word (N : Natural) is
   begin
      Put (N / 16_777_216);
      Put (N / 65_536);
      Put (N / 256);
      Put (N);
   end Put_Word;

   Mode : constant Natural := Octet;
   Assembly : U.Unbounded_String;

   procedure Direct;
   procedure Direct is
      Flags : constant Natural := Octet;
      Frame : constant Bytes := Bytes (Word);
      Serial : Natural := Word;
      Count : constant Natural := Word;
   begin
      for Index in 1 .. Count loop
         declare
            Kind : constant Natural := Octet;
            Text : constant String := Read;
         begin
            if Kind = 0 then
               U.Append (Assembly, Text & ASCII.LF);
            elsif Kind = 1 and then Octet = 0 then
               X.Select_Word (Text, Assembly, Serial, Frame, Mode = 1);
            else
               raise Program_Error;
            end if;
         end;
      end loop;
      if Flags = 2 then
         X.Compact_Jumps (Assembly, 1);
      end if;
   end Direct;

   procedure Buffered;
   procedure Buffered is
      Serial : Natural := Word;
      Extent : constant Bytes := Bytes (Word);
      Homes : constant Natural := Word;
      Routine : X.Routine;
      Registers : Natural;
      Frame : Bytes := 0;

      --  Capture the actual allocator's prologue arguments. Answer
      --  with the same aligned frame contract as the placement probe.
      procedure Prologue
        (Low_Bytes : Bytes; Saves_A7 : Boolean; A7_Home : Bytes;
         Frame_Bytes : out Bytes);
      procedure Prologue
        (Low_Bytes : Bytes; Saves_A7 : Boolean; A7_Home : Bytes;
         Frame_Bytes : out Bytes) is
      begin
         Put_Word (Natural (Low_Bytes));
         Put (Boolean'Pos (Saves_A7));
         Put_Word (Natural (A7_Home));
         Frame := (Low_Bytes + Extent + 48 + 15) / 16 * 16;
         Frame_Bytes := Frame;
      end Prologue;
   begin
      X.Begin_Routine (Routine);
      for Index in 1 .. Homes loop
         declare
            Width : constant Natural := Octet;
         begin
            if Width /= 0 then
               X.Declare_Home (Routine, X.First_Value_Word + Index - 1, Width);
            end if;
         end;
      end loop;
      for Index in 1 .. Word loop
         case Octet is
            when 0 => X.Add_Line (Routine, Read);
            when 1 => X.Add (Routine, Read);
            when others => raise Program_Error;
         end case;
      end loop;
      X.Finish_Routine
        (Routine, Assembly, Serial, Registers, Prologue'Access);
      X.Compact_Jumps (Assembly, 1);
      Put_Word (Registers);
      Put_Word (Natural (Frame));
   end Buffered;
begin
   case Mode is
      when 0 | 1 => Direct;
      when 2 => Buffered;
      when others => raise Program_Error;
   end case;
   if Getchar >= 0 then
      raise Program_Error;
   end if;
   for Ch of U.To_String (Assembly) loop
      Put (Character'Pos (Ch));
   end loop;
end Xtensa_Reference;
