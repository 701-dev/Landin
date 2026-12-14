with Ada.Strings.Fixed;

with Landin.Library_Roots;

package body Landin.Package_Names is

   function Is_Import_Path (Text : String) return Boolean is
      At_Start : Boolean := True;
   begin
      if Text = "" then
         return False;
      end if;
      for Letter of Text loop
         if Letter = '/' then
            if At_Start then
               return False;
            end if;
            At_Start := True;
         elsif At_Start then
            if Letter not in 'a' .. 'z' then
               return False;
            end if;
            At_Start := False;
         elsif Letter not in 'a' .. 'z' | '0' .. '9' | '_' then
            return False;
         end if;
      end loop;
      return not At_Start;
   end Is_Import_Path;

   function Slashes (Text : String) return Natural;
   function Slashes (Text : String) return Natural
     is (Ada.Strings.Fixed.Count (Text, "/"));

   function First_Segment (Text : String) return String;
   function First_Segment (Text : String) return String is
      Slash : constant Natural := Ada.Strings.Fixed.Index (Text, "/");
   begin
      return (if Slash = 0 then Text else Text (Text'First .. Slash - 1));
   end First_Segment;

   function Package_Name_Problem (Text : String) return String is
   begin
      if not Is_Import_Path (Text) then
         return "a package is named owner/name, each a lower-case letter"
           & " followed by lower-case letters, digits and _ [1420]";
      elsif Slashes (Text) /= 1 then
         return "a package is named by two segments, owner/name [1470]";
      elsif Landin.Library_Roots.Is_Library_Path (Text) then
         return First_Segment (Text) & " is a root of refine's library,"
           & " whose modules come from the library alone [1480]";
      elsif First_Segment (Text) = "landin" then
         return "landin holds the toolchain modules, which no package"
           & " supplies [1560]";
      else
         return "";
      end if;
   end Package_Name_Problem;

   function Is_Package_Name (Text : String) return Boolean
     is (Package_Name_Problem (Text) = "");

   function Equal_At (Root : String) return Natural;
   function Equal_At (Root : String) return Natural
     is (Ada.Strings.Fixed.Index (Root, "="));

   function Is_Mapped_Root (Root : String) return Boolean
     is (Equal_At (Root) > Root'First
         and then Is_Import_Path (Root (Root'First .. Equal_At (Root) - 1)));

   function Root_Package (Root : String) return String
     is (if Is_Mapped_Root (Root)
         then Root (Root'First .. Equal_At (Root) - 1) else "");

   function Root_Directory (Root : String) return String
     is (if Is_Mapped_Root (Root)
         then Root (Equal_At (Root) + 1 .. Root'Last) else Root);

   function Serves (Root : String; Logical : String) return Boolean is
      Name : constant String := Root_Package (Root);
   begin
      return Name = ""
        or else Logical = Name
        or else (Logical'Length > Name'Length
                 and then Logical
                   (Logical'First .. Logical'First + Name'Length - 1) = Name
                 and then Logical (Logical'First + Name'Length) = '/');
   end Serves;

   function Below_Package (Root : String; Logical : String) return String is
      Name : constant String := Root_Package (Root);
   begin
      if Name = "" then
         return Logical;
      elsif Logical = Name then
         return "";
      else
         return Logical (Logical'First + Name'Length + 1 .. Logical'Last);
      end if;
   end Below_Package;

end Landin.Package_Names;
