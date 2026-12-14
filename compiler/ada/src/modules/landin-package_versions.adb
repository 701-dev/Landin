with Ada.Characters.Handling;
with Ada.Strings.Fixed;

with Landin.Package_Names;

package body Landin.Package_Versions is

   function Slash_At (Text : String; Which : Positive) return Natural;
   --  The index of Text's Which-th `/`, or 0.
   function Slash_At (Text : String; Which : Positive) return Natural is
      Seen : Natural := 0;
   begin
      for Position in Text'Range loop
         if Text (Position) = '/' then
            Seen := Seen + 1;
            if Seen = Which then
               return Position;
            end if;
         end if;
      end loop;
      return 0;
   end Slash_At;

   --  Why Text is no host: lower-case DNS labels of letters, digits and
   --  `-`, neither beginning nor ending with `-`, at least two of them.
   function Host_Problem (Text : String) return String;
   function Host_Problem (Text : String) return String is
      Label_First : Positive := Text'First;
      Dots : Natural := 0;
   begin
      if Text'Length = 0 then
         return "it begins with its host, as example.com/owner/name does";
      end if;
      for Position in Text'First .. Text'Last + 1 loop
         if Position > Text'Last or else Text (Position) = '.' then
            if Position = Label_First then
               return "its host " & Text & " has an empty label";
            elsif Text (Label_First) = '-' or else Text (Position - 1) = '-'
            then
               return "a label of its host " & Text & " begins or ends"
                 & " with -";
            end if;
            if Position <= Text'Last then
               Dots := Dots + 1;
            end if;
            Label_First := Position + 1;
         elsif Text (Position) not in 'a' .. 'z' | '0' .. '9' | '-' then
            return "its host " & Text & " is a lower-case DNS name: letters,"
              & " digits, - and ., and no port, user or scheme";
         end if;
      end loop;
      if Dots = 0 then
         return "its host " & Text & " is a DNS name with a . in it, as"
           & " example.com is; a package on this machine is a needs path,"
           & " ./DIR or ../DIR";
      end if;
      return "";
   end Host_Problem;

   function Is_Windows_Device (Name : String) return Boolean is
      Dot : constant Natural := Ada.Strings.Fixed.Index (Name, ".");
      Stem : constant String := Ada.Characters.Handling.To_Upper
        (if Dot = 0 then Name else Name (Name'First .. Dot - 1));
   begin
      return Stem in "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$"
        or else (Stem'Length = 4
                 and then Stem (Stem'First .. Stem'First + 2) in "COM" | "LPT"
                 and then Stem (Stem'Last) in '0' .. '9');
   end Is_Windows_Device;

   function Location_Problem (Text : String) return String is
      First_Slash : constant Natural := Slash_At (Text, 1);
      Second_Slash : constant Natural := Slash_At (Text, 2);
   begin
      if Text'Length > Most_Location then
         return "a remote package's location is at most"
           & Natural'Image (Most_Location) & " bytes";
      elsif First_Slash = 0 or else Second_Slash = 0
        or else Slash_At (Text, 3) /= 0
      then
         return "a remote package is named HOST/OWNER/NAME, three segments,"
           & " as example.com/owner/name is";
      end if;
      declare
         Host_Problem_Text : constant String :=
           Host_Problem (Text (Text'First .. First_Slash - 1));
         Name : constant String := Text (First_Slash + 1 .. Text'Last);
         Owner : constant String := Text (First_Slash + 1 .. Second_Slash - 1);
         Last : constant String := Text (Second_Slash + 1 .. Text'Last);
         Host : constant String := Text (Text'First .. First_Slash - 1);
      begin
         if Host_Problem_Text /= "" then
            return Host_Problem_Text;
         elsif not Landin.Package_Names.Is_Package_Name (Name) then
            return "its last two segments, " & Name & ", are the package's"
              & " name, and " & Landin.Package_Names.Package_Name_Problem
                (Name);
         end if;
         --  D6392: each segment is a directory of vendor/ and the cache,
         --  which every host must be able to hold.
         if Is_Windows_Device (Host) or else Is_Windows_Device (Owner)
           or else Is_Windows_Device (Last)
         then
            return "a segment of it is a name Windows gives a device, as "
              & (if Is_Windows_Device (Host) then Host
                 elsif Is_Windows_Device (Owner) then Owner else Last)
              & " is, and vendor/ could not hold it there";
         end if;
      end;
      return "";
   end Location_Problem;

   function Host_Of (Location : String) return String
     is (Location (Location'First .. Slash_At (Location, 1) - 1));

   function Identity (Location : String) return String
     is (Location (Slash_At (Location, 1) + 1 .. Location'Last));

   function Is_Commit (Text : String) return Boolean
     is (Text'Length in 40 | 64
         and then (for all Letter of Text =>
                     Letter in '0' .. '9' | 'a' .. 'f'));

   --  The parts of a tag: its three numbers' texts and its pre-release,
   --  "" when it has none.
   type Parts is record
      Numbers : String (1 .. 3 * 10) := [others => ' '];
      Pre_First, Pre_Last : Natural := 0;
   end record;

   --  Why Text, after its `v`, is no MAJOR.MINOR.PATCH[-PRE], or "".
   function Tag_Problem (Text : String) return String;
   function Tag_Problem (Text : String) return String is
      Position : Natural := Text'First + 1;
      Dash : constant Natural := Ada.Strings.Fixed.Index (Text, "-");
      Core_Last : constant Natural :=
        (if Dash = 0 then Text'Last else Dash - 1);
   begin
      if Ada.Strings.Fixed.Index (Text, "+") /= 0 then
         return "a release tag carries no build metadata, +..., which"
           & " Semantic Versioning does not order";
      elsif Text'Length < 2 or else Text (Text'First) /= 'v' then
         return "a version is a release tag, v1.2.3, or a commit, 40 or 64"
           & " lower-case hexadecimal digits";
      end if;
      for Number in 1 .. 3 loop
         declare
            First : constant Natural := Position;
         begin
            while Position <= Core_Last
              and then Text (Position) in '0' .. '9'
            loop
               Position := Position + 1;
            end loop;
            if Position = First then
               return "a release tag is vMAJOR.MINOR.PATCH, three decimal"
                 & " numbers, as v1.2.3 is";
            elsif Position - First > 9 then
               return "a number of a release tag has at most nine digits";
            elsif Text (First) = '0' and then Position - First > 1 then
               return "a number of a release tag has no leading zero";
            end if;
            if Number < 3 then
               if Position > Core_Last or else Text (Position) /= '.' then
                  return "a release tag is vMAJOR.MINOR.PATCH, three decimal"
                    & " numbers, as v1.2.3 is";
               end if;
               Position := Position + 1;
            end if;
         end;
      end loop;
      if Position <= Core_Last then
         return "a release tag is vMAJOR.MINOR.PATCH, three decimal numbers,"
           & " with an optional -PRERELEASE and nothing else";
      end if;
      if Dash /= 0 then
         declare
            Identifier_First : Positive := Dash + 1;
         begin
            for Index in Dash + 1 .. Text'Last + 1 loop
               if Index > Text'Last or else Text (Index) = '.' then
                  if Index = Identifier_First then
                     return "a pre-release is dot-separated identifiers, none"
                       & " empty, as rc.1 is";
                  elsif (for all I in Identifier_First .. Index - 1 =>
                           Text (I) in '0' .. '9')
                    and then Text (Identifier_First) = '0'
                    and then Index - Identifier_First > 1
                  then
                     return "a numeric pre-release identifier has no leading"
                       & " zero";
                  end if;
                  Identifier_First := Index + 1;
               elsif Text (Index) not in
                 'a' .. 'z' | 'A' .. 'Z' | '0' .. '9' | '-'
               then
                  return "a pre-release holds letters, digits and - in"
                    & " dot-separated identifiers, and no build metadata";
               end if;
            end loop;
         end;
      end if;
      return "";
   end Tag_Problem;

   function Version_Problem (Text : String) return String is
   begin
      if Text'Length > 128 then
         return "a version is at most 128 bytes";
      elsif Is_Commit (Text) then
         return "";
      elsif Text'Length > 0
        and then Text (Text'First) in '0' .. '9' | 'a' .. 'f'
        and then (for all Letter of Text =>
                    Letter in '0' .. '9' | 'a' .. 'f' | 'A' .. 'F')
      then
         return "a commit is written whole, 40 or 64 lower-case hexadecimal"
           & " digits, so it names one commit on every host";
      end if;
      return Tag_Problem (Text);
   end Version_Problem;

   --  The three numbers and the pre-release of a tag.
   function Split (Tag : String) return Parts;
   function Split (Tag : String) return Parts is
      Result : Parts;
      Position : Positive := Tag'First + 1;
   begin
      for Number in 1 .. 3 loop
         declare
            First : constant Positive := Position;
         begin
            while Position <= Tag'Last and then Tag (Position) in '0' .. '9'
            loop
               Position := Position + 1;
            end loop;
            --  Right-aligned in ten columns, so text order is number order.
            Result.Numbers (Number * 10 - (Position - First) + 1
                            .. Number * 10) := Tag (First .. Position - 1);
            Result.Numbers ((Number - 1) * 10 + 1
                            .. Number * 10 - (Position - First)) :=
              [others => '0'];
            Position := Position + 1;
         end;
      end loop;
      if Position - 1 <= Tag'Last and then Tag (Position - 1) = '-' then
         Result.Pre_First := Position;
         Result.Pre_Last := Tag'Last;
      end if;
      return Result;
   end Split;

   function Major (Tag : String) return String is
      Dot : constant Natural := Ada.Strings.Fixed.Index (Tag, ".");
   begin
      return Tag (Tag'First .. Dot - 1);
   end Major;

   --  Semantic Versioning 2.0's precedence of two pre-releases.
   function Pre_Less (Left, Right : String) return Boolean;
   function Pre_Less (Left, Right : String) return Boolean is
      L : Positive := Left'First;
      R : Positive := Right'First;

      function Numeric (Text : String) return Boolean
        is (for all Letter of Text => Letter in '0' .. '9');
   begin
      loop
         if L > Left'Last + 1 then
            --  Left's identifiers ran out first: fewer is lower.
            return R <= Right'Last + 1;
         elsif R > Right'Last + 1 then
            return False;
         end if;
         declare
            L_End : Natural := Ada.Strings.Fixed.Index
              (Left (L .. Left'Last), ".");
            R_End : Natural := Ada.Strings.Fixed.Index
              (Right (R .. Right'Last), ".");
         begin
            if L_End = 0 then
               L_End := Left'Last + 1;
            end if;
            if R_End = 0 then
               R_End := Right'Last + 1;
            end if;
            declare
               A : constant String := Left (L .. L_End - 1);
               B : constant String := Right (R .. R_End - 1);
            begin
               if A /= B then
                  if Numeric (A) and then Numeric (B) then
                     return A'Length < B'Length
                       or else (A'Length = B'Length and then A < B);
                  elsif Numeric (A) /= Numeric (B) then
                     return Numeric (A);
                  else
                     return A < B;
                  end if;
               end if;
            end;
            L := L_End + 1;
            R := R_End + 1;
         end;
      end loop;
   end Pre_Less;

   function Less (Left, Right : String) return Boolean is
      A : constant Parts := Split (Left);
      B : constant Parts := Split (Right);
   begin
      if A.Numbers /= B.Numbers then
         return A.Numbers < B.Numbers;
      elsif A.Pre_First = 0 then
         return False;
      elsif B.Pre_First = 0 then
         return True;
      else
         return Pre_Less (Left (A.Pre_First .. A.Pre_Last),
                          Right (B.Pre_First .. B.Pre_Last));
      end if;
   end Less;

   function Compatible (Left, Right : String) return Boolean is
   begin
      if Is_Commit (Left) or else Is_Commit (Right) then
         return Left = Right;
      end if;
      return Major (Left) = Major (Right);
   end Compatible;

   function Higher (Left, Right : String) return String is
   begin
      if Is_Commit (Left) or else not Less (Left, Right) then
         return Left;
      end if;
      return Right;
   end Higher;

end Landin.Package_Versions;
