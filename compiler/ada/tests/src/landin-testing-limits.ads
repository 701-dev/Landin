--  How long a compiled program took against its time limit, and the one
--  program an emulated lane runs again when it met that limit (D4384, D4395).
--
--  A fixture's program runs under the fixture execution suite's limit,
--  two minutes, and a lane under user-mode emulation runs it several
--  times slower than the host would: a slow runner has taken programs past
--  that limit that pass on the next run.  So each program's wall time is
--  kept beside its result, a program past half its limit is named, and on
--  an emulated lane a program that met its limit is run again, at most
--  the retries the gate allows and none that would end past the job's
--  own limit, and recorded in the shared record scripts/noise.py reads.
--  Durations are never in the transcript, which is the same on every host.

with Ada.Containers.Vectors;
with Ada.Strings.Unbounded;
with Landin.Platform;

package Landin.Testing.Limits is

   --  The most retries a part may take, scripts/noise.py's MAX_RETRIES.
   Max_Retries : constant := 2;

   --  LANDIN_NOISE_RETRIES's text as the retries a part may take: 0 for
   --  an empty or unreadable value, never more than Max_Retries.
   function Retries_From (Value : String) return Natural;

   --  Seconds to the millisecond, as the records write them: "12.345".
   function Seconds_Image (Seconds : Duration) return String;

   function Past_Half (Seconds, Limit : Duration) return Boolean is
     (Seconds * 2 > Limit);

   --  How one attempt ended, in the words the records use:
   --  "exited 0 after 12.345 s", "timed out after 120.000 s".
   function Result_Text
     (Outcome : Landin.Platform.Tool_Result; Seconds : Duration)
      return String;

   --  The line naming a program past half its limit:
   --  "program: LABEL: 71.200 s of its 120 s limit, past half".
   function Limit_Line (Label : String; Seconds, Limit : Duration)
      return String;

   --  One program's wall time beside its result, a line of JSON:
   --  {"attempt": N, "limit": L, "past_half": B, "program": LABEL,
   --   "result": TEXT, "seconds": S}
   function Time_Record
     (Label : String; Attempt : Positive;
      Outcome : Landin.Platform.Tool_Result; Seconds, Limit : Duration)
      return String;

   type Attempt is record
      Outcome : Landin.Platform.Tool_Result;
      Seconds : Duration := 0.0;
   end record;

   package Attempt_Vectors is new Ada.Containers.Vectors
     (Index_Type => Positive, Element_Type => Attempt);

   --  scripts/noise.py's record of one retried part, a line of JSON:
   --  {"first": TEXT, "lane": LANE, "part": PART, "passed": B,
   --   "retries": [TEXT, ...], "seconds": [S, ...]}
   function Noise_Record
     (Lane, Part : String; Tried : Attempt_Vectors.Vector) return String
     with Pre => Natural (Tried.Length) >= 2;

   --  The line naming it in the log as it happens, noise.py's words:
   --  "noise: LANE, PART: first TEXT; retried TEXT; passed on retry 1".
   function Noise_Line
     (Lane, Part : String; Tried : Attempt_Vectors.Vector) return String
     with Pre => Natural (Tried.Length) >= 2;

   --  Add LINE and a line feed to the file at PATH, through HOST, under
   --  one lock for every worker of the run; Problem is "" or why not.
   procedure Append
     (Host    : Landin.Platform.Filesystem'Class;
      Path    : String;
      Line    : String;
      Problem : out Ada.Strings.Unbounded.Unbounded_String);

   --  Run ATTEMPT, and while it meets its limit run it again, at most
   --  RETRIES times and none that would end past TIME_LEFT, counted from
   --  the call.  A program retried is recorded in the file at RECORD_AT
   --  (none when it is ""), under LANE, and named on standard error when
   --  TELL.  Tried holds every attempt, the last the one that counts; its
   --  checks are the only ones Item takes, so a program that passes on its
   --  retry passes.
   generic
      with procedure Run_Once
        (Outcome : out Landin.Platform.Tool_Result;
         Item    : in out Landin.Testing.Context);
   procedure Retried
     (Host      : Landin.Platform.Filesystem'Class;
      Lane      : String;
      Part      : String;
      Retries   : Natural;
      Time_Left : Duration;
      Record_At : String;
      Tell      : Boolean;
      Tried     : out Attempt_Vectors.Vector;
      Item      : in out Landin.Testing.Context);

   --  The run's program times, kept until Flush writes them.
   procedure Keep_Time (Line : String);

   --  Every kept time added to the file at PATH, and forgotten; nothing
   --  when PATH is "".
   procedure Flush
     (Host    : Landin.Platform.Filesystem'Class;
      Path    : String;
      Problem : out Ada.Strings.Unbounded.Unbounded_String);

end Landin.Testing.Limits;
