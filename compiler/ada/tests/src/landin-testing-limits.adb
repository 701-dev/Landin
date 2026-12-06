with Ada.Calendar;
with Ada.Strings.Fixed;
with Ada.Text_IO;
with Landin.Json;

package body Landin.Testing.Limits is

   package Unbounded renames Ada.Strings.Unbounded;

   use type Ada.Calendar.Time;
   use type Landin.Platform.Termination;

   function Retries_From (Value : String) return Natural is
      Wanted : Integer;
   begin
      if Value = "" then
         return 0;
      end if;
      Wanted := Integer'Value (Value);
      return (if Wanted < 0 then 0 else Integer'Min (Wanted, Max_Retries));
   exception
      when Constraint_Error =>
         return 0;
   end Retries_From;

   function Seconds_Image (Seconds : Duration) return String is
      Thousandths : constant Long_Long_Integer :=
        Long_Long_Integer (Seconds * 1000);
      Whole    : constant String :=
        Long_Long_Integer'Image (abs Thousandths / 1000);
      Fraction : constant String :=
        Long_Long_Integer'Image (1000 + abs Thousandths mod 1000);
   begin
      return (if Thousandths < 0 then "-" else "")
        & Whole (Whole'First + 1 .. Whole'Last) & "."
        & Fraction (Fraction'First + 2 .. Fraction'Last);
   end Seconds_Image;

   function Limit_Image (Limit : Duration) return String;

   function Limit_Image (Limit : Duration) return String is
      Text : constant String := Integer'Image (Integer (Limit));
   begin
      return Text (Text'First + 1 .. Text'Last);
   end Limit_Image;

   function Result_Text
     (Outcome : Landin.Platform.Tool_Result; Seconds : Duration)
      return String
   is
      After : constant String := " after " & Seconds_Image (Seconds) & " s";
   begin
      case Outcome.Ended is
         when Landin.Platform.Exited =>
            declare
               Code : constant String := Integer'Image (Outcome.Exit_Code);
            begin
               return "exited "
                 & Ada.Strings.Fixed.Trim (Code, Ada.Strings.Left) & After;
            end;
         when Landin.Platform.Signaled =>
            return "ended by a signal" & After;
         when Landin.Platform.Timed_Out =>
            return "timed out" & After;
      end case;
   end Result_Text;

   function Limit_Line (Label : String; Seconds, Limit : Duration)
      return String
   is ("program: " & Label & ": " & Seconds_Image (Seconds) & " s of its "
       & Limit_Image (Limit) & " s limit, past half");

   function Time_Record
     (Label : String; Attempt : Positive;
      Outcome : Landin.Platform.Tool_Result; Seconds, Limit : Duration)
      return String
   is
      Number : constant String := Positive'Image (Attempt);
   begin
      return "{""attempt"": " & Number (Number'First + 1 .. Number'Last)
        & ", ""limit"": " & Limit_Image (Limit)
        & ", ""past_half"": "
        & (if Past_Half (Seconds, Limit) then "true" else "false")
        & ", ""program"": " & Landin.Json.Quoted (Label)
        & ", ""result"": "
        & Landin.Json.Quoted (Result_Text (Outcome, Seconds))
        & ", ""seconds"": " & Seconds_Image (Seconds) & "}";
   end Time_Record;

   function Passed (Tried : Attempt_Vectors.Vector) return Boolean is
     (Tried.Last_Element.Outcome.Ended /= Landin.Platform.Timed_Out);

   function Noise_Record
     (Lane, Part : String; Tried : Attempt_Vectors.Vector) return String
   is
      Retries : Unbounded.Unbounded_String;
      Seconds : Unbounded.Unbounded_String :=
        Unbounded.To_Unbounded_String
          (Seconds_Image (Tried.First_Element.Seconds));
   begin
      for Index in Tried.First_Index + 1 .. Tried.Last_Index loop
         Unbounded.Append
           (Retries,
            (if Index > Tried.First_Index + 1 then ", " else "")
            & Landin.Json.Quoted
                (Result_Text (Tried (Index).Outcome, Tried (Index).Seconds)));
         Unbounded.Append
           (Seconds, ", " & Seconds_Image (Tried (Index).Seconds));
      end loop;
      return "{""first"": "
        & Landin.Json.Quoted
            (Result_Text (Tried.First_Element.Outcome,
                          Tried.First_Element.Seconds))
        & ", ""lane"": " & Landin.Json.Quoted (Lane)
        & ", ""part"": " & Landin.Json.Quoted (Part)
        & ", ""passed"": " & (if Passed (Tried) then "true" else "false")
        & ", ""retries"": [" & Unbounded.To_String (Retries) & "]"
        & ", ""seconds"": [" & Unbounded.To_String (Seconds) & "]}";
   end Noise_Record;

   function Noise_Line
     (Lane, Part : String; Tried : Attempt_Vectors.Vector) return String
   is
      Retries : Unbounded.Unbounded_String;
      Count   : constant String :=
        Natural'Image (Natural (Tried.Length) - 1);
   begin
      for Index in Tried.First_Index + 1 .. Tried.Last_Index loop
         Unbounded.Append
           (Retries,
            (if Index > Tried.First_Index + 1 then "; " else "")
            & Result_Text (Tried (Index).Outcome, Tried (Index).Seconds));
      end loop;
      return "noise: " & Lane & ", " & Part & ": first "
        & Result_Text (Tried.First_Element.Outcome,
                       Tried.First_Element.Seconds)
        & "; retried " & Unbounded.To_String (Retries) & "; "
        & (if Passed (Tried) then "passed on retry" & Count
           else "failed on every retry");
   end Noise_Line;

   --  One writer at a time, every worker of the run: a lock rather than a
   --  protected procedure, whose body may not write a file.
   protected Writer is
      entry Seize;
      procedure Release;
   private
      Held : Boolean := False;
   end Writer;

   protected body Writer is
      entry Seize when not Held is
      begin
         Held := True;
      end Seize;

      procedure Release is
      begin
         Held := False;
      end Release;
   end Writer;

   procedure Append_Held
     (Host    : Landin.Platform.Filesystem'Class;
      Path    : String;
      Text    : String;
      Problem : out Unbounded.Unbounded_String);

   procedure Append_Held
     (Host    : Landin.Platform.Filesystem'Class;
      Path    : String;
      Text    : String;
      Problem : out Unbounded.Unbounded_String)
   is
      use type Landin.Platform.Read_Status;
      use type Landin.Platform.Write_Status;
      Content : Unbounded.Unbounded_String;
      Read    : Landin.Platform.Read_Status;
      Wrote   : Landin.Platform.Write_Status;
   begin
      Problem := Unbounded.Null_Unbounded_String;
      Host.Read_File (Path, Content, Read);
      if Read = Landin.Platform.Not_Readable then
         Problem := Unbounded.To_Unbounded_String (Path & " is unreadable");
         return;
      elsif Read = Landin.Platform.Not_Found then
         Content := Unbounded.Null_Unbounded_String;
      end if;
      Host.Write_File
        (Path, Unbounded.To_String (Content) & Text, Wrote, Problem);
      if Wrote /= Landin.Platform.Write_Ok
        and then Unbounded.Length (Problem) = 0
      then
         Problem := Unbounded.To_Unbounded_String
           (Path & " could not be written");
      end if;
   end Append_Held;

   procedure Append
     (Host    : Landin.Platform.Filesystem'Class;
      Path    : String;
      Line    : String;
      Problem : out Unbounded.Unbounded_String) is
   begin
      Writer.Seize;
      begin
         Append_Held (Host, Path, Line & ASCII.LF, Problem);
      exception
         when others =>
            Writer.Release;
            raise;
      end;
      Writer.Release;
   end Append;

   procedure Tell_Error (Line : String);

   procedure Tell_Error (Line : String) is
   begin
      Ada.Text_IO.Put_Line (Ada.Text_IO.Standard_Error, Line);
      Ada.Text_IO.Flush (Ada.Text_IO.Standard_Error);
   end Tell_Error;

   procedure Retried
     (Host      : Landin.Platform.Filesystem'Class;
      Lane      : String;
      Part      : String;
      Retries   : Natural;
      Time_Left : Duration;
      Record_At : String;
      Tell      : Boolean;
      Tried     : out Attempt_Vectors.Vector;
      Item      : in out Landin.Testing.Context)
   is
      Called : constant Ada.Calendar.Time := Ada.Calendar.Clock;
   begin
      Tried.Clear;
      loop
         declare
            Attempt_Item : Landin.Testing.Context;
            Outcome      : Landin.Platform.Tool_Result;
            Began        : constant Ada.Calendar.Time := Ada.Calendar.Clock;
            Last         : Boolean;
         begin
            Run_Once (Outcome, Attempt_Item);
            Tried.Append (Attempt'(Outcome, Ada.Calendar.Clock - Began));
            Last := Outcome.Ended /= Landin.Platform.Timed_Out
              or else Natural (Tried.Length) > Retries;
            if not Last
              and then (Ada.Calendar.Clock - Called)
                         + Tried.Last_Element.Seconds > Time_Left
            then
               if Tell then
                  Tell_Error ("noise: " & Lane & " " & Part
                              & ": no retry, it would end past the"
                              & " job's limit");
               end if;
               Last := True;
            end if;
            if Last then
               Landin.Testing.Absorb (Item, Attempt_Item);
               exit;
            end if;
         end;
      end loop;

      if Natural (Tried.Length) > 1 then
         if Tell then
            Tell_Error (Noise_Line (Lane, Part, Tried));
         end if;
         if Record_At /= "" then
            declare
               Problem : Unbounded.Unbounded_String;
            begin
               Append
                 (Host, Record_At, Noise_Record (Lane, Part, Tried), Problem);
               if Unbounded.Length (Problem) /= 0 then
                  --  The retry is still named in the log and in the
                  --  case's verdict; a record that could not be kept
                  --  fails the check that the retry was recorded.
                  Landin.Testing.Fail
                    (Item, Part & ": the retry could not be recorded: "
                     & Unbounded.To_String (Problem));
               end if;
            end;
         end if;
      end if;
   end Retried;

   protected Kept_Times is
      procedure Add (Line : String);
      procedure Take (Lines : out Unbounded.Unbounded_String);
   private
      Held : Unbounded.Unbounded_String;
   end Kept_Times;

   protected body Kept_Times is
      procedure Add (Line : String) is
      begin
         Unbounded.Append (Held, Line & ASCII.LF);
      end Add;

      procedure Take (Lines : out Unbounded.Unbounded_String) is
      begin
         Lines := Held;
         Held := Unbounded.Null_Unbounded_String;
      end Take;
   end Kept_Times;

   procedure Keep_Time (Line : String) is
   begin
      Kept_Times.Add (Line);
   end Keep_Time;

   procedure Flush
     (Host    : Landin.Platform.Filesystem'Class;
      Path    : String;
      Problem : out Unbounded.Unbounded_String)
   is
      Lines : Unbounded.Unbounded_String;
   begin
      Problem := Unbounded.Null_Unbounded_String;
      Kept_Times.Take (Lines);
      if Path = "" or else Unbounded.Length (Lines) = 0 then
         return;
      end if;
      Writer.Seize;
      begin
         Append_Held (Host, Path, Unbounded.To_String (Lines), Problem);
      exception
         when others =>
            Writer.Release;
            raise;
      end;
      Writer.Release;
   end Flush;

end Landin.Testing.Limits;
