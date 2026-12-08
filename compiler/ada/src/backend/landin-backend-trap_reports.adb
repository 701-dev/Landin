with Ada.Strings.Fixed;
with Landin.Backend.Dwarf;

package body Landin.Backend.Trap_Reports is
   package US renames Ada.Strings.Unbounded;

   function Image (Value : Natural) return String;
   function Image (Value : Natural) return String
     is (Ada.Strings.Fixed.Trim (Natural'Image (Value), Ada.Strings.Left));

   --  The entry holding Text, added when it is new.
   function Entry_Of (Into : in out Table; Text : String) return Natural;

   function Entry_Of (Into : in out Table; Text : String) return Natural is
      Found : constant Index_Maps.Cursor := Into.Seen.Find (Text);
   begin
      if Index_Maps.Has_Element (Found) then
         return Index_Maps.Element (Found);
      end if;
      Into.Strings.Append (Text);
      Into.Seen.Insert (Text, Into.Strings.Last_Index);
      return Into.Strings.Last_Index;
   end Entry_Of;

   function Site_Of
     (Into : in out Table; Of_Plan : Landin.Panics.Plan;
      Origin : Landin.Provenance.Origin; Reason : Landin.Panics.Kind)
      return Site
   is
      At_Site : constant Landin.Panics.Report_Position :=
        Landin.Panics.Position (Of_Plan, Origin);
      Whole : constant String :=
        Landin.Panics.Report (Of_Plan, Origin, Reason);
      Name : constant String := US.To_String (At_Site.Name);
      Kind : constant Natural := Landin.Panics.Kind'Pos (Reason);
      Spelled : constant US.Unbounded_String :=
        US.To_Unbounded_String (Whole (Whole'First .. Whole'Last - 1));
   begin
      Into.Sites := Into.Sites + 1;
      if At_Site.Known
        and then At_Site.Line in 1 .. Line_Limit - 1
        and then At_Site.Column in 1 .. Column_Limit - 1
        and then Name'Length in 1 .. Name_Limit
        and then (Into.Seen.Contains (Name)
                  or else Natural (Into.Strings.Length) < File_Limit)
      then
         declare
            File : constant Natural := Entry_Of (Into, Name);
         begin
            Into.Strings.Replace_Element
              (Kind, ": trap: " & Landin.Panics.Kind_Name (Reason)
                 & ASCII.LF);
            return (Word => US.To_Unbounded_String
                      (Image (At_Site.Line) & "*" & Image (Column_Limit)
                       & "+" & Image (At_Site.Column)),
                    Half => US.To_Unbounded_String
                      (Image (File) & "+" & Image (Kind) & "*"
                       & Image (File_Limit)),
                    Line => Spelled);
         end;
      end if;
      declare
         Held : constant Natural := Entry_Of (Into, Whole);
      begin
         return (Word => US.To_Unbounded_String
                   (Image (Held mod Line_Limit) & "*" & Image (Column_Limit)),
                 Half => US.To_Unbounded_String (Image (Held / Line_Limit)),
                 Line => Spelled);
      end;
   end Site_Of;

   function Word (Of_Site : Site) return String
     is (US.To_String (Of_Site.Word));

   function Half (Of_Site : Site) return String
     is (US.To_String (Of_Site.Half));

   function Line (Of_Site : Site) return String
     is (US.To_String (Of_Site.Line));

   function Comment (Text : String) return String is
      Shown : String := Text;
   begin
      for Byte of Shown loop
         if Character'Pos (Byte) not in 32 .. 126 or else Byte = ';' then
            Byte := '?';
         end if;
      end loop;
      return Shown;
   end Comment;

   function Used (Of_Table : Table) return Boolean
     is (Of_Table.Sites > 0);

   function Count (Of_Table : Table) return Natural
     is (Natural (Of_Table.Strings.Length));

   function Text (Of_Table : Table; Index : Natural) return String
     is (Of_Table.Strings (Index));

   function Quoted (Bytes : String) return String
     is (Landin.Backend.Dwarf.Quoted (Bytes));

end Landin.Backend.Trap_Reports;
