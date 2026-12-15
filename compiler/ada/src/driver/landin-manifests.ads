--  A project's `landin.package` files (D6369, D6372).
--
--  A package's directory holds its manifest: data, never executed, one
--  statement a line, each begun by its keyword.  This reads one manifest
--  into a record, refusing every line out of the form with L0702 at the
--  word that is wrong, and reads a project: the manifest of the directory
--  named and of every package its `needs` lines reach, each read once,
--  with L0703 for a `needs` line that reaches no package and for two
--  directories that claim one package name.  What a project is then given
--  to the compiler as is computed here too: a mapped root for each
--  package (D6370), the rules the loader holds imports to (D6371), and a
--  profile's options (D6373).
--
--  Every host effect goes through Host, and the manifests read join
--  Sources, so their refusals render with the line they are about.

with Ada.Containers.Indefinite_Vectors;
with Ada.Containers.Vectors;
with Ada.Strings.Unbounded;

with Landin.Diagnostics;
with Landin.Diagnostics.Catalogue;
with Landin.Driver;
with Landin.Platform;
with Landin.Source;
with Landin.Source.Sets;

package Landin.Manifests is

   --  The bounds every manifest is held to, so a file means the same and
   --  costs the same on every host.
   Most_Bytes    : constant := 65_536;
   Most_Line     : constant := 1_024;
   Most_Word     : constant := 255;
   Most_Statements : constant := 64;
   Most_Options  : constant := 128;
   Most_Packages : constant := 256;

   --  The directory a build writes into, under the package's own
   --  directory, and the profile a build that names none writes for.
   Build_Directory : constant String := ".landin/build";
   Default_Profile : constant String := "default";

   package US renames Ada.Strings.Unbounded;

   package Span_Vectors is new Ada.Containers.Vectors
     (Positive, Landin.Source.Span, Landin.Source."=");

   type Program is record
      Name   : US.Unbounded_String;
      --  The module the program starts in, below the package: `.` for
      --  the package's directory itself.
      Module : US.Unbounded_String;
   end record;

   package Program_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, Program);

   --  A profile's settings, each as the compilation option it gives,
   --  `--target=T` and the rest, and the runner `refine test` takes.
   type Profile is record
      Name     : US.Unbounded_String;
      Settings : Landin.Platform.Path_List;
      Runner   : US.Unbounded_String;
   end record;

   package Profile_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, Profile);

   --  D6389: `needs HOST/OWNER/NAME VERSION`, a package fetched by
   --  `refine fetch`, and where its location word is.
   type Remote_Need is record
      Location : US.Unbounded_String;
      Version  : US.Unbounded_String;
      Span     : Landin.Source.Span := Landin.Source.Empty_Span;
   end record;

   package Remote_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, Remote_Need);

   --  D6396: `instead LOCATION ./DIR`, a local directory standing for a
   --  remote package, or `instead LOCATION OTHER VERSION`, another
   --  location, a fork, standing for it.  Only the project's own
   --  package's take effect.
   type Instead is record
      Location   : US.Unbounded_String;
      Path       : US.Unbounded_String;
      By_Location : US.Unbounded_String;
      By_Version : US.Unbounded_String;
      Span       : Landin.Source.Span := Landin.Source.Empty_Span;
   end record;

   package Instead_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, Instead);

   type Manifest is record
      --  Where it was read: the package's directory as it was reached,
      --  and its manifest's path there.
      Directory : US.Unbounded_String;
      Path      : US.Unbounded_String;
      Source    : Landin.Source.Source_Id := Landin.Source.No_Source;
      Name      : US.Unbounded_String;
      --  Where the `package` line names it.
      Name_Span : Landin.Source.Span := Landin.Source.Empty_Span;
      Is_Library : Boolean := False;
      Licence   : US.Unbounded_String;
      Programs  : Program_Vectors.Vector;
      --  Each `needs` line's path as written, and the span it is at.
      Needs     : Landin.Platform.Path_List;
      Need_Spans : Span_Vectors.Vector;
      --  Each `program` line's MODULE word, in the order of Programs.
      Program_Spans : Span_Vectors.Vector;
      --  `--option=NAME=VALUE`, one for each top-level `option` line.
      Options   : Landin.Platform.Path_List;
      Profiles  : Profile_Vectors.Vector;
      Remotes   : Remote_Vectors.Vector;
      Insteads  : Instead_Vectors.Vector;
      --  The location the package was fetched for, and the directory of
      --  the tree fetched, for a package read from a fetched tree, a
      --  package a local needs line of one reaches among them; "" for a
      --  package of this machine.
      Fetched_From : US.Unbounded_String;
      Tree_Root : US.Unbounded_String;
   end record;

   package Manifest_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, Manifest);

   --  Text, the manifest at Path, read into Result.  Every line out of
   --  the form is an L0702 in Found; Valid says whether there was none.
   procedure Parse
     (Text    : String;
      Path    : String;
      Sources : in out Landin.Source.Sets.Source_Set;
      Found   : in out Landin.Diagnostics.Diagnostic_List;
      Result  : out Manifest;
      Valid   : out Boolean);

   --  One needs line as it was followed: the package that writes it
   --  and the package it reached, by their indexes in Packages, the line
   --  as written, `../util` or `HOST/OWNER/NAME VERSION`, and, for a
   --  remote need the root package's `instead` line replaced, what stood
   --  in, `../dir` or `HOST/OWNER/NAME VERSION` (D6396).
   type Edge is record
      From, To   : Positive := 1;
      Written    : US.Unbounded_String;
      Location   : US.Unbounded_String;
      Stood_In   : US.Unbounded_String;
   end record;

   package Edge_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, Edge);

   type Project is record
      --  The first is the package of the directory named; the rest in the
      --  order their `needs` lines were reached, each once.
      Packages : Manifest_Vectors.Vector;
      --  `NAME NEEDED` for each package and one its `needs` lines name.
      Needs    : Landin.Platform.Path_List;
      --  D6400: every needs line followed, in the order it was.
      Edges    : Edge_Vectors.Vector;
   end record;

   --  Where a project's remote packages come from (D6395): Find gives the
   --  directory of the tree that serves a need of Location at Version, or
   --  says in Problem why none does, the refusal Code at the needs line.
   --  It is asked once for each needs line reached, so a source sees
   --  every version a project asks for; it answers one directory for a
   --  location throughout one read.
   type Remote_Source is limited interface;
   procedure Find
     (Source    : in out Remote_Source;
      Location  : String;
      Version   : String;
      Directory : out US.Unbounded_String;
      Problem   : out US.Unbounded_String;
      Code      : out Landin.Diagnostics.Catalogue.Code_Name) is abstract;

   --  How a project read went: Read, every manifest read and valid;
   --  Missing, the directory holds no `landin.package`, which Problem
   --  says; Refused, an L0702 or L0703 in Found.
   type Load_Status is (Read, Missing, Refused);

   --  D6372, D6389: a remote need is given to Remote, after the root
   --  package's `instead` lines (D6396), and the package its tree holds
   --  must be the one its location names; a fetched package's local
   --  needs stay inside the tree fetched.
   procedure Load
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Remote    : in out Remote_Source'Class;
      Sources   : in out Landin.Source.Sets.Source_Set;
      Found     : in out Landin.Diagnostics.Diagnostic_List;
      Result    : out Project;
      Status    : out Load_Status;
      Problem   : out US.Unbounded_String);

   --  D6370: each program of the root package whose MODULE lies in a
   --  directory, its own or one between it and the package's, holding a
   --  `landin.package` of its own, which is another package's: an L0705
   --  in Found at its program line.  Valid says whether there was none.
   procedure Check_Programs
     (Host       : Landin.Platform.Filesystem'Class;
      Of_Project : Project;
      Found      : in out Landin.Diagnostics.Diagnostic_List;
      Valid      : out Boolean);

   --  The project's packages as mapped roots, `--root=NAME=DIR`, in the
   --  order of Packages.
   function Roots (Of_Project : Project) return Landin.Platform.Path_List;

   --  The rules the loader holds every import to, the first package the
   --  entry's.
   function Rules (Of_Project : Project) return Landin.Driver.Package_Rules;

   --  The root package's profile Name, or a profile with no settings and
   --  Found false.  "" is the default profile, which is always found.
   function Profile_Of
     (Of_Project : Project; Name : String; Found : out Boolean)
      return Profile;

   --  The profile names the root package declares, "a, b and c", or
   --  "none".
   function Profile_Names (Of_Project : Project) return String;

   --  D6373: the compilation options of a build: the root package's
   --  options, then the profile's settings, each replacing an earlier one
   --  of its option, `--option` by name, and then Given, the command
   --  line's, which replace both.  Given's roots are left out: the caller
   --  puts them before the project's own.
   function Options
     (Of_Project : Project;
      Chosen     : Profile;
      Given      : Landin.Platform.Path_List) return Landin.Platform.Path_List;

   --  D6372: Child joined to Directory with `.` segments left out and
   --  each `..` taking away the segment before it, as a needs path is
   --  read.
   function Joined (Directory, Child : String) return String;

   --  Whether Name may name a program's executable: letters, digits, `.`,
   --  `_` and `-`, beginning with a letter or digit, not ending with `.`,
   --  and no name a Windows device has.
   function Is_Program_Name (Name : String) return Boolean;

end Landin.Manifests;
