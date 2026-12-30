--  Test only. Feed the bootstrap reporter the same description, layout
--  selection and file bytes as the Landin probe, including absent files.
with Ada.Strings.Unbounded;
with Interfaces.C;
with Landin.Build_Reports.Firmware;
with Landin.Targets.Firmware;
with Landin.Testing.Fakes;

procedure Firmware_Measure_Reference is
   package F renames Landin.Targets.Firmware;
   package Reports renames Landin.Build_Reports.Firmware;
   package U renames Ada.Strings.Unbounded;
   subtype Count is Landin.Targets.Byte_Count;
   subtype Int is Interfaces.C.int;
   use type Count;
   use type Int;

   function Getchar return Int with Import, Convention => C,
     External_Name => "getchar";
   function Putchar (Byte : Int) return Int with Import, Convention => C,
     External_Name => "putchar";

   function Half return Natural;
   function Half return Natural is
      High : constant Natural := Natural (Getchar);
   begin
      return High * 256 + Natural (Getchar);
   end Half;

   function Word return Count;
   function Word return Count is
      High : constant Count := Count (Half);
   begin
      return High * 65_536 + Count (Half);
   end Word;

   function Field return String;
   function Field return String is
   begin
      return Data : String (1 .. Natural (Word)) do
         for Ch of Data loop
            Ch := Character'Val (Getchar);
         end loop;
      end return;
   end Field;

   procedure Send (Text : String);
   procedure Send (Text : String) is
   begin
      for Ch of Text loop
         if Putchar (Character'Pos (Ch)) < 0 then
            raise Program_Error;
         end if;
      end loop;
   end Send;

   Mode : constant Int := Getchar;
   P : F.Profile;
   Layout : F.Layout_Kind := F.Boot_Layout;
   Host : Landin.Testing.Fakes.Fake_Filesystem;
   Valid : Boolean;
   Result, Fault : U.Unbounded_String;
begin
   P.Present := True;
   P.Device := F.To_Name (Field);
   P.Core := F.Core_Kind'Val (Getchar);
   P.Boot := F.Boot_Kind'Val (Getchar);
   P.Reference := Getchar = 1;
   if Getchar = 1 then
      Layout := F.RAM_Layout;
   end if;
   if Getchar = 1 then
      P.Float := F.FPv5_D16;
   end if;
   if Getchar = 1 then
      P.Cache := F.Armv7M_L1;
   end if;
   declare
      Stage : constant String := Field;
   begin
      P.Has_Stage := Stage /= "";
      P.Vector_Count := Half;
      P.Stack_Size := Word;
      P.ESP_Chip := Half;
      P.ESP_Minimum := Half;
      P.ESP_Maximum := Half;
      P.ESP_Offset := Word;
      P.Count := Natural (Getchar);
      for I in 1 .. P.Count loop
         P.Regions (I).Name := F.To_Name (Field);
         P.Regions (I).Origin := Word;
         P.Regions (I).Length := Word;
         P.Regions (I).Mode := F.Access_Kind'Val (Getchar);
      end loop;
      for Section in F.Section_Kind loop
         P.Placed (Section) := Natural (Getchar) + 1;
      end loop;
      P := F.For_Layout (P, Layout);
      declare
         ESP : constant String := Field;
         ELF : constant String := Field;
         Map : constant String := Field;
      begin
         if Getchar /= -1 then
            raise Program_Error;
         end if;
         if Mode = 0 then
            Send ("{""firmware"":" & Reports.Limits (P) & "}");
            return;
         end if;
         if Mode /= 2 then
            Host.Add_File ("p.elf", ELF);
         end if;
         if Mode /= 3 then
            Host.Add_File ("p.elf.map", Map);
         end if;
         Reports.Measure
           (Host, "p.elf", "p.elf.map", P, Stage, Result, Valid, Fault, ESP);
         if Valid then
            Send ("{""firmware"":" & U.To_String (Result) & "}");
         else
            Send ("!" & U.To_String (Fault));
         end if;
      end;
   end;
end Firmware_Measure_Reference;
