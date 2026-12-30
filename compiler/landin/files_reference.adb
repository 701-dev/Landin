--  Exercise the real bootstrap interfaces on a private native directory
--  or an in-memory tree. Emit outcomes, never host-specific inode numbers.
with Ada.Strings.Unbounded;
with Interfaces.C;
with Landin.Platform.Native;
with Landin.Platform.Overlays;
with Landin.Testing.Fakes;

procedure Files_Reference is
   package P renames Landin.Platform;
   package U renames Ada.Strings.Unbounded;
   subtype Int is Interfaces.C.int;
   use type Int;
   use type P.File_Identity;
   use type P.Link_Status;
   use type P.List_Status;
   use type P.Move_Status;
   use type P.Read_Status;
   use type P.Remove_Status;
   use type P.Write_Status;

   function Getchar return Int with Import, Convention => C,
     External_Name => "getchar";
   function Putchar (Byte : Int) return Int with Import, Convention => C,
     External_Name => "putchar";
   function Start return Int with Import, Convention => C,
     External_Name => "landin_cancellation_begin";
   procedure Hold with Import, Convention => C,
     External_Name => "landin_cancellation_hold";
   procedure Release with Import, Convention => C,
     External_Name => "landin_cancellation_release";
   procedure Finish with Import, Convention => C,
     External_Name => "landin_cancellation_end";
   function Interrupt (Number : Int) return Int with Import, Convention => C,
     External_Name => "raise";

   Real : constant Boolean := Getchar = Character'Pos ('N');
   Native : aliased P.Native.Native_Filesystem;
   Fake : aliased Landin.Testing.Fakes.Fake_Filesystem;
   Host : constant access P.Filesystem'Class :=
     (if Real then Native'Access else Fake'Access);
   Editor : P.Overlays.Overlay (Host);
   Content, Why : U.Unbounded_String;
   Lease : P.Update_Handle;
   Read : P.Read_Status;
   Write : P.Write_Status;
   Move : P.Move_Status;
   Remove : P.Remove_Status;
   Initial : P.File_Identity;
   Lock, Other : Integer;
   Present : Boolean;

   procedure Show
     (Status : Natural := 0; Flag, Valid : Boolean := False;
      Bytes : String := "");
   procedure Show
     (Status : Natural := 0; Flag, Valid : Boolean := False;
      Bytes : String := "")
   is
      Text : constant String :=
        Character'Val (48 + Status) & (if Flag then '1' else '0')
        & (if Valid then '1' else '0') & Bytes & ASCII.LF;
   begin
      for Ch of Text loop
         if Putchar (Character'Pos (Ch)) < 0 then
            raise Program_Error;
         end if;
      end loop;
   end Show;

   procedure Written;
   procedure Written is
   begin
      Show ((if Write = P.Write_Ok then 0 else 2),
            Bytes => U.To_String (Why));
   end Written;

   procedure List (H : P.Filesystem'Class; Path : String;
                   Every : Boolean := False);
   procedure List (H : P.Filesystem'Class; Path : String;
                   Every : Boolean := False)
   is
      Entries : P.Path_List;
      Status : P.List_Status;
      Names : U.Unbounded_String;
   begin
      if Every then
         H.List_Every_Entry (Path, Entries, Status);
      else
         H.List_Directory (Path, Entries, Status);
      end if;
      for Name of Entries loop
         U.Append (Names, Name & ASCII.NUL);
      end loop;
      Show ((if Status = P.List_Ok then 0
             elsif Status = P.Directory_Not_Found then 1
             elsif Status = P.Not_A_Directory then 3 else 2),
            Bytes => U.To_String (Names));
   end List;

   procedure Inspect (Path : String);
   procedure Inspect (Path : String) is
      Status : P.Link_Status;
   begin
      Host.Inspect_Link (Path, Status, Content);
      Show ((if Status = P.Uninspectable then 2 else 0), Status = P.A_Link,
            Bytes => U.To_String (Content));
   end Inspect;

   procedure Observe (Path : String);
   procedure Observe (Path : String) is
      Seen : constant P.Identity_Observation := Host.Observe_Identity (Path);
   begin
      Show (P.Read_Status'Pos (Seen.Status), Seen.Parent_Resolved,
            Seen.Identity.Valid);
   end Observe;

   procedure Load (H : P.Filesystem'Class; Path : String);
   procedure Load (H : P.Filesystem'Class; Path : String) is
      Id : P.File_Identity;
   begin
      H.Read_Snapshot (Path, Content, Id, Read);
      Show (P.Read_Status'Pos (Read), Valid => Id.Valid,
            Bytes => U.To_String (Content));
   end Load;

   procedure Open (H : P.Filesystem'Class; Path : String);
   procedure Open (H : P.Filesystem'Class; Path : String) is
   begin
      H.Read_For_Update (Path, Content, Lease, Read, Why);
      Show (P.Read_Status'Pos (Read),
            Valid => Read = P.Read_Ok,
            Bytes => U.To_String (Content) & U.To_String (Why));
   end Open;

   procedure Update (Value : String);
   procedure Update (Value : String) is
   begin
      Host.Replace_Update (Lease, Value, Write, Why);
      Written;
      Host.Close_Update (Lease);
      Show;
   end Update;

   procedure Native_Checks;
   procedure Native_Checks is
   begin
      List (Host.all, "many");
      Inspect ("d/broken");
      Show (Flag => Host.Is_Link ("d/broken"));
      Show (Flag => Host.Is_Regular_File ("d/sym"));
      Observe ("d/broken");
      Observe ("absent/child");
      Show (Flag => Host.Paths_Overlap ("alias/new", "d/new"));
      Show (Flag => Host.Paths_Overlap ("alias/../d/file", "d/hard"));
      Host.Create_New_File ("d/broken", "blocked", Write, Present, Why);
      Show ((if Write = P.Write_Ok then 0 else 2), Present,
            Bytes => U.To_String (Why));
      Host.Make_New_Directory ("work", Write);
      Show ((if Write = P.Write_Ok then 0 else 2));
      Host.Make_Directory ("work", Write);
      Show ((if Write = P.Write_Ok then 0 else 2));
      Host.Create_New_File ("work/tmp", "peer", Write, Present, Why);
      Written;
      Host.Remove_Empty_Directory ("work", Remove);
      Show ((if Remove = P.Removed then 0 else 2));
      Host.Move_File ("work/tmp", "d/file", Move);
      Show ((if Move = P.Moved then 0 else 2));
      Host.Move_File ("work/tmp", "work/new", Move);
      Show ((if Move = P.Moved then 0 else 2));
      Open (Host.all, "d/file");
      Host.Rename ("work/new", "d/file", Move, Why);
      Show ((if Move = P.Moved then 0 else 2), Bytes => U.To_String (Why));
      Update ("lost");
      Host.Remove_Empty_Directory ("work", Remove);
      Show ((if Remove = P.Removed then 0 else 2));
      Show (Flag => Host.Same_File ("d/file", "d/hard"));
      Host.Replace_File ("d/sym", "final", Write, Why);
      Written;
      Load (Host.all, "d/file" & ASCII.NUL & "suffix");
      Host.Move_File ("d/file" & ASCII.NUL & "suffix", "d/new", Move);
      Show (P.Move_Status'Pos (Move));
      Host.Move_File ("d/file", "d/new" & ASCII.NUL & "suffix", Move);
      Show (P.Move_Status'Pos (Move));
      Observe ("");
      Host.Lock_Output ("absent/out", Other);
      Show ((if Other < 0 then 2 else 0));
      Host.Write_File ("absent/out", "lost", Write, Why);
      Written;
      for Attempt in 1 .. 2 loop
         Host.Make_Private_Directory ("probe", Content, Write);
         if Write /= P.Write_Ok then
            raise Program_Error;
         end if;
         Host.Remove_Tree (U.To_String (Content), Remove);
         Show ((if Remove = P.Removed then 0 else 2));
      end loop;
      Host.Create_New_File ("d/empty", "", Write, Present, Why);
      Written;
      Load (Host.all, "d/empty");
      Host.Remove_File ("d/empty", Remove);
      Show (P.Remove_Status'Pos (Remove));
      Host.Remove_File ("d/empty", Remove);
      Show (P.Remove_Status'Pos (Remove));
      if Start /= 0 then
         raise Program_Error;
      end if;
      Hold;
      if Interrupt (2) /= 0 then
         raise Program_Error;
      end if;
      Host.Replace_File ("d/file", "lost", Write, Why);
      Written;
   end Native_Checks;
begin
   if not Real then
      Fake.Set_Variable ("LANDIN_HOST_TEST", "value");
      Fake.Add_Directory ("d");
      Fake.Number_Identities_From (4_294_967_297);
      Fake.Add_File ("d/file", "old" & ASCII.CR & ASCII.LF & ASCII.NUL & "!");
      Fake.Add_Hard_Link ("d/hard", "d/file");
      Fake.Add_Symbolic_Link ("d/sym", "file");
      Fake.Add_Symbolic_Link ("alias", "d");
      Fake.Add_Unreadable ("d/denied");
      Fake.Add_Special ("d/pipe");
   end if;
   Show (Bytes => Host.Environment_Value ("LANDIN_HOST_TEST"));
   Show (Bytes => Host.Environment_Value ("LANDIN_HOST_UNSET"));
   List (Host.all, "d");
   List (Host.all, "d", True);
   List (Host.all, "d/file");
   List (Host.all, "absent");
   Inspect ("d/sym");
   Inspect ("d/file");
   Observe ("d/missing");
   Observe ("d/file");
   Show (Flag => Host.Same_File ("d/sym", "d/hard"));
   Show (Flag => Host.Paths_Overlap ("d/file", "d/hard"));
   Show (Flag => Host.Paths_Overlap ("d/file", "d/other"));
   Load (Host.all, "d/missing");
   Load (Host.all, "d/denied");
   Open (Host.all, "d/missing");
   Initial := Host.Identity_Of ("d/sym");
   Load (Host.all, "d/sym");
   Editor.Hold ("d/new", "fresh");
   Editor.Hold ("d/dir/nested", "nested");
   Editor.Hold ("d/file", "edited");
   List (Editor, "d");
   List (Editor, "d/dir");
   Show (Flag => Editor.Is_Directory ("d/dir"));
   Load (Editor, "d/hard");
   Load (Editor, "alias/new");
   Open (Editor, "d/file");
   Editor.Rename ("d/file", "d/hard", Move, Why);
   Show ((if Move = P.Moved then 0 else 2), Bytes => U.To_String (Why));
   Editor.Replace_File ("d/file", "discard", Write, Why);
   Written;
   Load (Editor, "d/file");
   Editor.Release ("d/file");
   Load (Editor, "d/file");
   Host.Lock_Output ("d/out", Lock);
   Show ((if Lock < 0 then 2 else 0));
   if not Real then
      Host.Lock_Output ("d/out", Other);
      Show ((if Other < 0 then 2 else 0));
   end if;
   Host.Unlock_Output (Lock);
   Show;
   Host.Lock_Output ("d/out", Lock);
   Show ((if Lock < 0 then 2 else 0));
   Host.Unlock_Output (Lock);
   Show;
   Open (Host.all, "d/file");
   Show (Valid => Host.Update_Identity (Lease) = Initial);
   Update ("next");
   Load (Host.all, "d/hard");
   Open (Host.all, "d/file");
   Host.Write_File ("d/hard", "peer", Write, Why);
   Written;
   Update ("lost");
   Load (Host.all, "d/file");
   Show (Flag => Host.Cancellation_Requested);
   if Real then
      Native_Checks;
   else
      Fake.Refuse_Writes;
      Host.Replace_File ("d/file", "lost", Write, Why);
      Written;
      Fake.Request_Cancellation;
   end if;
   Show (Flag => Host.Cancellation_Requested);
   Load (Host.all, "d/file");
   if Real then
      Finish;
      Release;
   end if;
end Files_Reference;
