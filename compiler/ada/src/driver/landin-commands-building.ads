--  `refine build`: a project's packages built from their `landin.package`
--  files (D6373).
--
--  The operand, or the working directory when there is none, holds the
--  project's own `landin.package`.  It and every package its `needs`
--  lines reach are read (Landin.Manifests), each package is given to the
--  compiler as a mapped root, `--root=OWNER/NAME=DIR` (D6370), and every
--  import between two of them is held to what their manifests need
--  (D6371).  A package of kind program has each program compiled into
--  `.landin/build/PROFILE/NAME` under its directory; a package of kind
--  library has each of its modules checked.  `--profile=NAME` takes the
--  settings of the root package's profile NAME, and a compilation option
--  on the command line replaces the profile's and the package's.
--
--  Every host effect goes through Host and Tools, so the whole command
--  runs against a fake filesystem and a fake tool runner.

with Ada.Strings.Unbounded;

with Landin.Diagnostics.Warning_Policy;
with Landin.Driver;
with Landin.Platform;

package Landin.Commands.Building is

   --  Operands are the project's directory, at most one; Forwarded the
   --  compilation options as the driver reads them; Profile the name
   --  `--profile` gave, or "".  Protected_Inputs and Protected_Identities
   --  are the response files the request was read from, which no output
   --  may replace.
   function Execute
     (Operands  : Landin.Platform.Path_List;
      Forwarded : Landin.Platform.Path_List;
      Profile   : String;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Meter     : Landin.Platform.Resource_Meter'Class;
      Built_For : String;
      Policy    : Landin.Diagnostics.Warning_Policy.Policy;
      Protected_Inputs : Landin.Platform.Path_List :=
        Landin.Platform.No_Arguments;
      Protected_Identities : Landin.Platform.Identity_List :=
        Landin.Platform.Identity_Vectors.Empty_Vector)
      return Landin.Driver.Outcome;

   --  The modules of the package whose directory is Directory, each as
   --  its path below it: every directory under it whose name an import
   --  can spell and which holds a `.ldn` source that is not a test file,
   --  the directory itself as `.`, leaving out a directory that holds a
   --  `landin.package` of its own, which is another package (D6370).
   --  `refine test` with no operand tests the ones that hold test files.
   --  Complete is false when the walk met its bounds, 32 directories
   --  deep or 10,000 directories, or a directory it could not list, and
   --  stopped: Problem then says which,
   --  and a caller refuses rather than act on a part of the package.
   procedure Find_Modules
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Tests     : Boolean;
      Modules   : out Landin.Platform.Path_List;
      Complete  : out Boolean;
      Problem   : out Ada.Strings.Unbounded.Unbounded_String);

   --  Every file a build of the package in Directory reads: its
   --  `landin.package` and each `.ldn` source, test files included, of
   --  each of its modules, as paths under Directory.  A build protects
   --  them all, so no program it writes replaces one (D6373).
   procedure Package_Inputs
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Inputs    : in out Landin.Platform.Path_List;
      Complete  : out Boolean;
      Problem   : out Ada.Strings.Unbounded.Unbounded_String);

end Landin.Commands.Building;
