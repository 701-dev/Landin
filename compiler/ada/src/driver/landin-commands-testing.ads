--  `refine test`: a module's tests, compiled with it and run (D6362-D6367).
--
--  A module's tests are the `test_` routines of its `*_test.ldn` files,
--  which join the module only here (D6362).  Each operand names one
--  module.  Its test files are read and parsed to find the tests, and two
--  sources are written for the run and held in memory, never on disk: a
--  file of the module that calls each selected test in turn, and an entry
--  module that imports the module and starts the run (D6365).  The
--  program is compiled as `refine run` compiles one, into a private
--  directory, and run on this compiler's host, or by `--runner` for
--  another target; what core/test wrote on its standard output is read
--  back and reported test by test, each failure at the file and line of
--  the check that failed, which the source map beside the program names.
--
--  Every host effect goes through Host and Tools, so the whole command
--  runs against a fake filesystem and a fake tool runner.

with Landin.Diagnostics.Warning_Policy;
with Landin.Driver;
with Landin.Platform;

package Landin.Commands.Testing is

   --  The module file written for a run, and the routine it declares.
   --  A module that holds a file of that name already keeps it: the run's
   --  takes the first of `refine-test-harness-2.ldn`, `-3` and on that
   --  the directory does not hold.
   Harness_Name : constant String := "refine-test-harness.ldn";
   Run_Routine  : constant String := "refine_test_run";

   --  What a firmware test image starts at (D6367).
   Firmware_Entry_Name : constant String := "refine_test_main";

   --  What every report line core/test writes begins with.
   Report_Prefix : constant String := "@landin-test ";

   --  Operands are the modules; Forwarded the compilation options as the
   --  driver reads them, `--target`, `--root` and `--library` among them;
   --  Filters the texts `--filter` gave, of which a test's name must
   --  contain one; Runner `--runner`'s command, or "".  With List_Only the
   --  tests are named and nothing is compiled.  Verbose shows what a
   --  passing test wrote too.  Protected_Inputs and Protected_Identities
   --  are the response files the request was read from, which no output
   --  of the run may replace.
   --
   --  D6374: when the working directory holds a `landin.package`, its
   --  project is read as `refine build` reads it: every package is a
   --  mapped root searched after the command line's roots, imports are
   --  held to what the manifests need, the root package's options and the
   --  profile Profile names come before the command line's, which replace
   --  them, and the profile's runner is the runner when --runner gives
   --  none.  With no operand, every module of the package that holds a
   --  test file is tested.
   function Execute
     (Operands  : Landin.Platform.Path_List;
      Forwarded : Landin.Platform.Path_List;
      Filters   : Landin.Platform.Path_List;
      Runner    : String;
      List_Only : Boolean;
      Verbose   : Boolean;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Meter     : Landin.Platform.Resource_Meter'Class;
      Built_For : String;
      Policy    : Landin.Diagnostics.Warning_Policy.Policy;
      Protected_Inputs : Landin.Platform.Path_List :=
        Landin.Platform.No_Arguments;
      Protected_Identities : Landin.Platform.Identity_List :=
        Landin.Platform.Identity_Vectors.Empty_Vector;
      Profile   : String := "")
      return Landin.Driver.Outcome;

end Landin.Commands.Testing;
