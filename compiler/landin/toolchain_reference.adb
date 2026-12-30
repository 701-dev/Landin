--  Test only. With no arguments, answer the same batch as the Landin
--  probe. With --levels, enumerate the production target families.
with Ada.Command_Line;
with Ada.Text_IO;
with Interfaces.C;
with Landin.Backend.Toolchain;
with Landin.Platform;
with Landin.Targets.Firmware;
with Landin.Targets.Levels;

procedure Toolchain_Reference is
   package T renames Landin.Targets;
   package L renames T.Levels;
   package F renames T.Firmware;
   package Tools renames Landin.Backend.Toolchain;
   subtype Paths is Landin.Platform.Path_List;
   subtype Int is Interfaces.C.int;
   use type Int;
   use type T.Target_Facts;

   Targets : constant array (Positive range <>) of T.Target_Facts :=
     [T.Linux_X86_64, T.Linux_Arm64, T.Linux_RV64,
      T.FreeBSD_X86_64, T.FreeBSD_Arm64, T.Darwin_Arm64,
      T.Windows_X86_64, T.Windows_Arm64, T.Cortex_M, T.RV32, T.Xtensa,
      T.Wasm32, T.Wasm32_Wasi, T.Wasm32_Browser];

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

   function Read return String;
   function Read return String is
   begin
      return Text : String (1 .. Half) do
         for Ch of Text loop
            Ch := Character'Val (Getchar);
         end loop;
      end return;
   end Read;

   function Read_List return Paths;
   function Read_List return Paths is
   begin
      return List : Paths do
         for I in 1 .. Half loop
            List.Append (Read);
         end loop;
      end return;
   end Read_List;

   function Target (Name : String) return T.Target_Facts;
   function Target (Name : String) return T.Target_Facts is
   begin
      for Facts of Targets loop
         if T.Name (Facts) = Name then
            return Facts;
         end if;
      end loop;
      raise Program_Error;
   end Target;

   procedure Put (Ch : Character);
   procedure Put (Ch : Character) is
   begin
      if Putchar (Character'Pos (Ch)) < 0 then
         raise Program_Error;
      end if;
   end Put;

   procedure Argument (Text : String);
   procedure Argument (Text : String) is
   begin
      for Ch of Text loop
         Put (Ch);
      end loop;
      Put (ASCII.NUL);
   end Argument;

   procedure Vector (List : Paths);
   procedure Vector (List : Paths) is
   begin
      for Text of List loop
         Argument (Text);
      end loop;
      Put (ASCII.NUL);
   end Vector;

   procedure One;
   procedure One is
      Capacity : constant Natural := Half;
      pragma Unreferenced (Capacity);
      Flags : constant Natural := Half;
      Facts : constant T.Target_Facts := Target (Read);
      Level : constant L.Feature_Level := L.Level_Named (Facts, Read);
      Driver : constant String := Read;
      Linker : constant String := Read;
      Assembly : constant String := Read;
      Output : constant String := Read;
      Directory : constant String := Read;
      Script : constant String := Read;
      Identity : constant String := Read;
      Directories : constant Paths := Read_List;
      Libraries : constant Paths := Read_List;
      Native : constant Boolean := Flags mod 2 = 1;
      Debug : constant Boolean := Flags / 2 mod 2 = 1;
      Static : constant Boolean := Flags / 4 mod 2 = 1;
      Threads : constant Boolean := Flags / 8 mod 2 = 1;
      Unit : constant F.Float_Unit :=
        (if Flags / 16 mod 2 = 1 then F.FPv5_D16 else F.No_Float_Unit);
      Object : constant Boolean := Flags / 32 mod 2 = 1;
      Drivers : constant Paths :=
        Tools.Driver_Candidates (Facts, Driver, Native, L.Name (Level));
   begin
      Vector (Drivers);
      if Drivers.Is_Empty then
         return;
      end if;
      Argument (Tools.Install_Advice (Facts, Driver, Native, L.Name (Level)));
      Put (ASCII.NUL);
      Vector (Tools.Link_Settings (Facts, Static));
      Argument (Tools.Linked_Image (Output, Facts, Driver));
      Put (ASCII.NUL);
      Vector (Tools.Library_Files (Facts, "peer", Driver));
      if T.Is_Firmware (Facts) or else Facts = T.Darwin_Arm64 then
         Vector (Tools.Assemble_Arguments
           (Assembly, Output & ".o", Facts, Debug, Level, Unit));
      else
         Put (ASCII.NUL);
      end if;
      Vector (Tools.Link_Arguments
        ((if Object then Output & ".o" else Assembly),
         Output, Linker, Identity, Libraries, Facts, Debug, Level,
         Static, Threads, Directories, Script, Unit, Object, Driver,
         Directory));
      if Facts = T.Darwin_Arm64 and then Debug then
         Argument (Tools.Darwin_Debug_Bundle_Tool);
         Vector (Tools.Debug_Bundle_Arguments (Output, Output & ".dSYM"));
      else
         Put (ASCII.NUL);
      end if;
   end One;
begin
   if Ada.Command_Line.Argument_Count = 1
     and then Ada.Command_Line.Argument (1) = "--levels"
   then
      for Facts of Targets loop
         for Level of L.Family_Levels (Facts) loop
            Ada.Text_IO.Put_Line (T.Name (Facts) & " " & L.Name (Level));
         end loop;
      end loop;
   else
      for I in 1 .. Half loop
         One;
      end loop;
      if Getchar >= 0 then
         raise Program_Error;
      end if;
   end if;
end Toolchain_Reference;
