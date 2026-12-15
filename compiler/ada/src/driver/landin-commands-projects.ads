--  The everyday project commands: `refine init`, `refine add` and
--  `refine tree` (D6398-D6400).
--
--  `refine init OWNER/NAME [DIR]` writes a new package: its
--  `landin.package`, a module with a test beside it and, for a program, a
--  program that uses the module.  It writes only names that are not there,
--  staged in DIR's `.landin/` and moved into place without replacing
--  anything, and takes back what it wrote when one cannot be.
--
--  `refine add NEED [VERSION]` puts a `needs` line into the package's
--  `landin.package`, keeping every other byte of it, gives the file its
--  new text by renaming a staged copy over it, and then fetches as
--  `refine fetch` does; when the fetch fails the file is renamed back to
--  the bytes it had.
--
--  `refine tree [DIR]` reads the project as `refine build` does, from its
--  lock and offline, and prints each package's needs beneath it.
--
--  Every host effect goes through Host and Tools.

with Ada.Strings.Unbounded;

with Landin.Driver;
with Landin.Platform;

package Landin.Commands.Projects is

   --  What `refine init` names a package's starter module and its test.
   Module_Name : constant String := "greeting";

   function Initialize
     (Operands : Landin.Platform.Path_List;
      Kind     : String;
      Host     : Landin.Platform.Filesystem'Class)
      return Landin.Driver.Outcome;

   function Add
     (Operands  : Landin.Platform.Path_List;
      Project   : String;
      Verbose   : Boolean;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Built_For : String) return Landin.Driver.Outcome;

   function Tree
     (Operands  : Landin.Platform.Path_List;
      Host      : Landin.Platform.Filesystem'Class;
      Built_For : String) return Landin.Driver.Outcome;

   --  D6399: Text, a landin.package's bytes, with the needs line for Need
   --  (a path, or a location and Version) in it: a remote need already
   --  there takes Version in place of its own, and a new line goes after
   --  the last top-level needs line, or else after the last statement
   --  before the first profile, written as that line is laid out.  Every
   --  other byte is kept.  Changed is false when the line is there as
   --  asked; Said, what was done, as `added needs ../util`.
   procedure Edit_Needs
     (Text    : String;
      Need    : String;
      Version : String;
      Result  : out Ada.Strings.Unbounded.Unbounded_String;
      Changed : out Boolean;
      Said    : out Ada.Strings.Unbounded.Unbounded_String);

end Landin.Commands.Projects;
