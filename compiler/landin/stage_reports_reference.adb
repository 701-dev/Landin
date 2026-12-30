--  In a disposable directory, exercise the Ada driver with a deterministic
--  meter and the native publication adapter (including injected failures).
with Ada.Command_Line;
with Ada.Strings.Unbounded;
with Ada.Text_IO;
with Landin.Driver;
with Landin.Platform.Native.Tools;

procedure Stage_Reports_Reference is
   package P renames Landin.Platform;
   type Counting_Meter is limited new P.Resource_Meter with null record;
   overriding function Sample (Host : Counting_Meter) return P.Resource_Sample;
   Calls : Long_Long_Integer := 0;
   overriding function Sample (Host : Counting_Meter) return P.Resource_Sample
   is
      pragma Unreferenced (Host);
   begin
      Calls := Calls + 1;
      return (Processor_Microseconds => Calls * 10,
              Peak_Resident_KiB => 100 + Calls, Allocated_Bytes => 0);
   end Sample;

   Meter : Counting_Meter;
   Disk : P.Native.Native_Filesystem;
   Tools : P.Native.Tools.Native_Tool_Runner;
   Args : P.Path_List;
   Result : Landin.Driver.Outcome;
begin
   for Index in 1 .. Ada.Command_Line.Argument_Count loop
      Args.Append (Ada.Command_Line.Argument (Index));
   end loop;
   Result := Landin.Driver.Execute (Args, Disk, Tools, Meter);
   Ada.Text_IO.Put (Ada.Strings.Unbounded.To_String (Result.Report));
   Ada.Command_Line.Set_Exit_Status
     (Ada.Command_Line.Exit_Status (Result.Status));
end Stage_Reports_Reference;
