package body Landin.Library_Roots is

   function Root_Of (Logical : String) return Natural is
      Last : Natural := Logical'Last;
   begin
      for Position in Logical'Range loop
         if Logical (Position) = '/' then
            Last := Position - 1;
            exit;
         end if;
      end loop;
      for Root in Root_Index loop
         if Logical (Logical'First .. Last) = Name (Root) then
            return Natural (Root);
         end if;
      end loop;
      return 0;
   end Root_Of;

   function Listed (Conjunction : String := "and") return String is
      function From (First : Root_Index) return String
        is (if First = Root_Index'Last then Name (First)
            elsif First + 1 = Root_Index'Last
            then Name (First) & " " & Conjunction & " " & Name (First + 1)
            else Name (First) & ", " & From (First + 1));
   begin
      return From (Root_Index'First);
   end Listed;

end Landin.Library_Roots;
