package body Landin.Modules is

   package Unbounded renames Ada.Strings.Unbounded;

   function Module_Count (Of_Table : Table) return Natural
     is (Natural (Of_Table.Modules.Length));

   function Source_Count (Of_Table : Table) return Natural
     is (Natural (Of_Table.Sources.Length));

   procedure Initialize (Into : in out Table) is
   begin
      Into.Modules.Append
        (Module_Record'
           (Logical    => Unbounded.Null_Unbounded_String,
            Directory  => Unbounded.Null_Unbounded_String,
            Root_Index => 0,
            Implicit   => False,
            Package_Name => Unbounded.Null_Unbounded_String));
      Into.Logical_Index.Insert ("", Entry_Module);
   end Initialize;

   procedure Set_Entry_Directory
     (Into     : in out Table;
      Directory : String) is
   begin
      Into.Modules.Replace_Element
        (Positive (Entry_Module),
         Module_Record'
           (Logical    => Unbounded.Null_Unbounded_String,
            Directory  => Unbounded.To_Unbounded_String (Directory),
            Root_Index => 0,
            Implicit   => False,
            Package_Name => Unbounded.Null_Unbounded_String));
   end Set_Entry_Directory;

   function Find_Logical (Of_Table : Table; Logical : String) return Module_Id
   is
      Found : constant Logical_Maps.Cursor :=
        Of_Table.Logical_Index.Find (Logical);
   begin
      return (if Logical_Maps.Has_Element (Found)
              then Logical_Maps.Element (Found) else No_Module);
   end Find_Logical;

   function Find_Directory
     (Of_Table : Table; Directory : String) return Module_Id
   is
   begin
      for Index in 1 .. Module_Count (Of_Table) loop
         if Unbounded.To_String
              (Of_Table.Modules.Element (Index).Directory) = Directory
         then
            return Module_Id (Index);
         end if;
      end loop;
      return No_Module;
   end Find_Directory;

   function Add_Module
     (Into       : in out Table;
      Logical    : String;
      Directory  : String;
      Root_Index : Positive;
      Package_Name : String := "") return Module_Id
   is
   begin
      Into.Modules.Append
        (Module_Record'
           (Logical    => Unbounded.To_Unbounded_String (Logical),
            Directory  => Unbounded.To_Unbounded_String (Directory),
            Root_Index => Root_Index,
            Implicit   => False,
            Package_Name => Unbounded.To_Unbounded_String (Package_Name)));
      Into.Logical_Index.Insert (Logical, Module_Id (Into.Modules.Length));
      return Module_Id (Into.Modules.Length);
   end Add_Module;

   function Logical_Path (Of_Table : Table; Id : Module_Id) return String
     is (Unbounded.To_String
           (Of_Table.Modules.Element (Positive (Id)).Logical));

   function Directory_Path (Of_Table : Table; Id : Module_Id) return String
     is (Unbounded.To_String
           (Of_Table.Modules.Element (Positive (Id)).Directory));

   procedure Declare_Package (Into : in out Table; Name : String) is
   begin
      Into.Packages.Include (Name, Entry_Module);
   end Declare_Package;

   procedure Declare_Need (Into : in out Table; Name, Needed : String) is
   begin
      Into.Needs.Include (Name & " " & Needed, Entry_Module);
   end Declare_Need;

   procedure Set_Entry_Package (Into : in out Table; Name : String) is
   begin
      Into.Entry_Package := Unbounded.To_Unbounded_String (Name);
   end Set_Entry_Package;

   function Has_Packages (Of_Table : Table) return Boolean
     is (not Of_Table.Packages.Is_Empty);

   function Is_Declared (Of_Table : Table; Name : String) return Boolean
     is (Of_Table.Packages.Contains (Name));

   function Package_Of (Of_Table : Table; Id : Module_Id) return String
     is (if Id = Entry_Module then Unbounded.To_String (Of_Table.Entry_Package)
         else Unbounded.To_String
                (Of_Table.Modules.Element (Positive (Id)).Package_Name));

   function Admits (Of_Table : Table; From, Target : Module_Id)
     return Boolean
   is
      From_Package : constant String := Package_Of (Of_Table, From);
      Target_Package : constant String := Package_Of (Of_Table, Target);
   begin
      return not Has_Packages (Of_Table)
        or else From_Package = ""
        or else Target_Package = ""
        or else From_Package = Target_Package
        or else Of_Table.Needs.Contains
                  (From_Package & " " & Target_Package);
   end Admits;

   procedure Mark_Implicit (Into : in out Table; Id : Module_Id) is
   begin
      Into.Modules (Positive (Id)).Implicit := True;
   end Mark_Implicit;

   function Is_Implicit (Of_Table : Table; Id : Module_Id) return Boolean
     is (Of_Table.Modules.Element (Positive (Id)).Implicit);

   procedure Note_Supplied (Into : in out Table; Logical : String) is
   begin
      Into.Supplied.Include (Logical, Entry_Module);
   end Note_Supplied;

   function Supplies (Of_Table : Table; Logical : String) return Boolean
     is (Find_Logical (Of_Table, Logical) /= No_Module
         or else Of_Table.Supplied.Contains (Logical));

   procedure Attach_Source
     (Into   : in out Table;
      Source : Landin.Source.Source_Id;
      Module : Module_Id) is
   begin
      Into.Sources.Append (Module);
   end Attach_Source;

   function Module_Of
     (Of_Table : Table; Source : Landin.Source.Source_Id) return Module_Id
     is (Of_Table.Sources.Element (Positive (Source)));

   function Hash (Key : Import_Key) return Ada.Containers.Hash_Type is
      use type Ada.Containers.Hash_Type;
   begin
      return Ada.Containers.Hash_Type (Key.Source) * 16#9E37_79B1#
        + Ada.Containers.Hash_Type (Key.Node);
   end Hash;

   function Imported_Module
     (Of_Table : Table;
      Source   : Landin.Source.Source_Id;
      Node     : Landin.Syntax.Node_Id) return Module_Id
   is
      Found : constant Import_Maps.Cursor :=
        Of_Table.Imports.Find (Import_Key'(Source => Source, Node => Node));
   begin
      return (if Import_Maps.Has_Element (Found)
              then Import_Maps.Element (Found) else No_Module);
   end Imported_Module;

   procedure Record_Import
     (Into   : in out Table;
      Source : Landin.Source.Source_Id;
      Node   : Landin.Syntax.Node_Id;
      Target : Module_Id) is
   begin
      Into.Imports.Insert
        (Import_Key'(Source => Source, Node => Node), Target);
   end Record_Import;

end Landin.Modules;
