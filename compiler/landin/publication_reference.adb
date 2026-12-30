--  Exercise the real Ada publication policy in a disposable directory.
with Ada.Command_Line;
with Ada.Strings.Unbounded;
with Ada.Text_IO;
with Interfaces.C;
with Landin.Platform.Native;
with Landin.Platform.Publication;

procedure Publication_Reference is
   package P renames Landin.Platform;
   package Grouped renames P.Publication;
   package U renames Ada.Strings.Unbounded;
   use type Interfaces.C.int;
   use type P.Write_Status;
   function Start return Interfaces.C.int with Import, Convention => C,
     External_Name => "landin_cancellation_begin";
   procedure Stop with Import, Convention => C,
     External_Name => "landin_cancellation_end";
   Host : P.Native.Native_Filesystem;
   Group : Grouped.Transaction;
   Status, Cleanup : P.Write_Status;
   Reason, Why : U.Unbounded_String;
begin
   if Start /= 0 then
      raise Program_Error;
   end if;
   Grouped.Protect (Group, Host, "program.s");
   for Index in 1 .. Ada.Command_Line.Argument_Count loop
      Grouped.Prepare (Group, Host, Ada.Command_Line.Argument (Index),
                       Status, Reason);
      exit when Status /= P.Write_Ok;
   end loop;
   if Status = P.Write_Ok then
      for Index in 1 .. Ada.Command_Line.Argument_Count loop
         declare
            Name : constant String := Ada.Command_Line.Argument (Index);
         begin
            Host.Write_File (Grouped.Stage_Path (Group, Name),
                             (if Name = "program.ld" then "script" else "new"),
                             Status, Reason);
            exit when Status /= P.Write_Ok;
         end;
      end loop;
   end if;
   if Status = P.Write_Ok then
      Grouped.Commit (Group, Host, Status, Reason);
   end if;
   Grouped.Finish (Group, Host, Cleanup, Why);
   Stop;
   if Status /= P.Write_Ok or else Cleanup /= P.Write_Ok then
      Ada.Text_IO.Put_Line (U.To_String (Reason) & U.To_String (Why));
      Ada.Command_Line.Set_Exit_Status (Ada.Command_Line.Failure);
   end if;
end Publication_Reference;
