--  Test only. Run the real Ada host in the same disposable directory
--  as the Landin probe and emit status bytes followed by raw streams.
with Ada.Command_Line;
with Ada.Strings.Fixed;
with Ada.Strings.Unbounded;
with Interfaces.C;
with Landin.Backend.Toolchain;
with Landin.Platform.Native.Tools;
with Landin.Targets;

procedure Process_Reference is
   package P renames Landin.Platform;
   package T renames P.Native.Tools;
   package U renames Ada.Strings.Unbounded;
   package Plans renames Landin.Backend.Toolchain;
   subtype Int is Interfaces.C.int;
   use type Int;
   use type P.Write_Status;
   use type P.Remove_Status;

   procedure Interrupt with Import, Convention => C,
     External_Name => "probe_interrupt";
   function Clean return Int with Import, Convention => C,
     External_Name => "probe_clean";
   function Putchar (Byte : Int) return Int with Import, Convention => C,
     External_Name => "putchar";

   Mode : constant String := Ada.Command_Line.Argument (1);
   Host : T.Native_Tool_Runner;
   Disk : P.Native.Native_Filesystem;
   Channel : P.Native.Native_Channel;
   Meter : P.Native.Native_Meter;

   procedure Emit (Data : String);
   procedure Emit (Data : String) is
   begin
      for Ch of Data loop
         if Putchar (Character'Pos (Ch)) < 0 then
            raise Program_Error;
         end if;
      end loop;
   end Emit;

   procedure Channel_Test;
   procedure Channel_Test is
      Data : String (1 .. 64);
      Last : Natural;
   begin
      if not Channel.Pending then
         raise Program_Error;
      end if;
      Channel.Read (Data (1 .. 0), Last);
      if Last /= 0 then
         raise Program_Error;
      end if;
      Channel.Read (Data, Last);
      Channel.Write (Data (1 .. Last));
      Channel.Log ("line");
      if not Channel.Pending then
         raise Program_Error;
      end if;
      Channel.Read (Data, Last);
      if Last /= 0 then
         raise Program_Error;
      end if;
   end Channel_Test;

   procedure Sample_Test;
   procedure Sample_Test is
      A : constant P.Resource_Sample := Meter.Sample;
      B : constant P.Resource_Sample := Meter.Sample;
   begin
      if A.Processor_Microseconds < 0 or else A.Peak_Resident_KiB < 0
        or else A.Allocated_Bytes < 0
        or else B.Processor_Microseconds < A.Processor_Microseconds
        or else B.Peak_Resident_KiB < A.Peak_Resident_KiB
        or else (Mode = "counts" and then
                   (A.Processor_Microseconds /= 123
                    or else A.Peak_Resident_KiB /= 456
                    or else A.Allocated_Bytes /= 789))
      then
         raise Program_Error;
      end if;
      Emit ("sample");
   end Sample_Test;

   procedure Exercise;
   procedure Exercise is
      Args, Env : P.Path_List;
      Tool : P.Tool_Result;
      Program : P.Program_Result;
      Path : U.Unbounded_String;
      Write : P.Write_Status;
      Remove : P.Remove_Status;
      Status : Natural := 0;
      Signal : Natural := 0;
      procedure Invoke;
      procedure Invoke is
      begin
         Args.Append (Mode);
         if Mode = "private" then
            Disk.Make_Private_Directory ("probe", Path, Write);
            if Write /= P.Write_Ok then
               raise Program_Error;
            end if;
            Args.Append (U.To_String (Path));
         elsif Mode = "nul" then
            Args.Append ("bad" & ASCII.NUL & "argument");
         else
            Args.Append ("a b");
         end if;
         Args.Append ("");
         if Mode = "resolve" then
            Tool.Output := U.To_Unbounded_String
              (Host.Resolve_Program ("child"));
         elsif Mode = "list" then
            for Name of Host.Programs_On_Path ("refine-") loop
               U.Append (Tool.Output, Name & ASCII.NUL);
            end loop;
         elsif Mode = "driver" then
            for Name of Plans.Driver_Candidates
              (Landin.Targets.Linux_X86_64, "", True)
            loop
               if Host.Available (Name) then
                  Host.Run_With_Settings
                    (Name, Args, Plans.Link_Settings
                       (Landin.Targets.Linux_X86_64, True), Tool,
                     P.Output_Only);
                  return;
               end if;
            end loop;
            Status := 1;
         elsif Mode = "exact" or else Mode = "empty" then
            if Mode = "exact" then
               Env.Append ("KEEP");
               Env.Append ("BLANK");
               Env.Append ("ABSENT");
               Env.Append ("SET=a=b");
            end if;
            Host.Run_In_Environment ("child", Args, Env, Tool, P.Output_Only);
         elsif Mode = "description" then
            Host.Run_Within ("child", Args, 600.0, Tool, P.Output_Only);
         elsif Mode = "attached" or else Mode = "attached-signal"
           or else Mode = "forward" or else Mode = "command"
         then
            if Mode = "command" then
               Host.Run_Command ("./bin/child", Args, "LANDIN_REFINE=new",
                                 Program);
            else
               Host.Run_Attached ("./bin/child", Args, Program);
            end if;
            Signal := Program.Signal;
            Tool.Ended := Program.Ended;
            Tool.Exit_Code := Program.Exit_Code;
            Tool.Output := Program.Signal_Name;
         else
            if Mode = "input" then
               Host.Set_Input ("input");
            elsif Mode = "bad-input" then
               Host.Set_Input ("none");
            elsif Mode = "timeout" then
               Host.Set_Limit (0.25);
            end if;
            Host.Run
              ((if Mode = "missing" then "absent"
                elsif Mode = "bad-exec" then "bad" else "child"),
               Args, Tool, (if Mode = "merged" then P.Merged
                            else P.Output_Only));
         end if;
      exception
         when Failure : Landin.External_Tool_Failed =>
            Tool := (others => <>);
            declare
               Reason : constant String :=
                 P.Tool_Failure_Reason (Host, Failure);
            begin
               Status := (if Ada.Strings.Fixed.Index
                            (Reason, "tool not found on PATH: ") = 1
                          then 1 else 2);
               Tool.Output := U.To_Unbounded_String (Reason);
            end;
      end Invoke;
   begin
      if Mode = "channel" then
         Channel_Test;
      elsif Mode = "meter" or else Mode = "allocated" or else Mode = "counts"
      then
         Sample_Test;
      else
         T.Begin_Invocation;
         if Mode = "before" then
            Interrupt;
         end if;
         Invoke;
         if Mode = "private" then
            Disk.Remove_Tree (U.To_String (Path), Remove);
            if Remove /= P.Removed then
               raise Program_Error;
            end if;
         end if;
         Emit (Character'Val (Status)
               & Character'Val (P.Termination'Pos (Tool.Ended))
               & Character'Val (Tool.Exit_Code) & Character'Val (Signal)
               & Character'Val (T.Cancellation_Requested)
               & U.To_String (Tool.Output) & Character'Val (255)
               & U.To_String (Tool.Error_Output));
         T.End_Invocation;
         if T.Cancellation_Requested /= 0 then
            raise Program_Error;
         end if;
      end if;
   exception
      when Landin.Host_Exhausted => Emit ("unavailable");
   end Exercise;
begin
   Exercise;
   if Clean /= 1 then
      raise Program_Error;
   end if;
end Process_Reference;
