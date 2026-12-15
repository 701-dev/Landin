--  `refine fetch`: a project's remote packages fetched, locked and, on
--  request, vendored (D6389-D6397).
--
--  The operand, or the working directory when there is none, holds the
--  project's own `landin.package`.  Its packages are read as `refine
--  build` reads them, and each `needs HOST/OWNER/NAME VERSION` line is
--  served by Git: `https://HOST/OWNER/NAME` is fetched into the user's
--  cache, the version's tag or commit found, and its tree written into the
--  cache, every file and name checked, under its commit.  Each package is
--  taken at the highest version any package read needs, within one major
--  version, and read again until the choice holds (D6390); the choices,
--  their commits and their trees' SHA-256 are written into `landin.lock`
--  (D6391).  `--vendor` keeps the trees in the project's `vendor/` too,
--  `--update` takes the newest release of each major version a package is
--  needed at, and `--check` reaches no network and writes nothing: it says
--  whether the lock and the trees are those a fetch would leave.
--
--  Every host effect goes through Host and Tools, so the whole command
--  runs against a fake filesystem and a fake tool runner.

with Ada.Strings.Unbounded;

with Landin.Driver;
with Landin.Platform;

package Landin.Commands.Fetching is

   --  The program a fetch runs.
   Git : constant String := "git";

   function Execute
     (Operands  : Landin.Platform.Path_List;
      Vendor    : Boolean;
      Check     : Boolean;
      Update    : Boolean;
      Verbose   : Boolean;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Built_For : String;
      Held      : Boolean := False) return Landin.Driver.Outcome;
   --  Held says the caller, `refine add`, already holds the project's
   --  `.landin/` against another fetch (D6397, D6399), and has made it.

   --  D6399: the newest release, not a pre-release, among the tags Git
   --  lists for Location, or "" with Problem saying why there is none.
   procedure Newest_Release
     (Location  : String;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Version   : out Ada.Strings.Unbounded.Unbounded_String;
      Problem   : out Ada.Strings.Unbounded.Unbounded_String);

   --  The first part of Below, a path under Project, that is a link, or
   --  "" when none is.
   function Free_Of_Links
     (Host : Landin.Platform.Filesystem'Class; Project, Below : String)
      return String;

   --  The file in the project's `.landin/` a fetch holds.
   Hold_Name : constant String := "fetching";

end Landin.Commands.Fetching;
