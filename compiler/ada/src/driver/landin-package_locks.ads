--  A project's `landin.lock`, the trees it pins, and where they are kept
--  (D6391-D6395).
--
--  `refine fetch` writes `landin.lock` beside the project's own
--  `landin.package`: for each remote package the project reaches, the
--  version chosen, the commit it named and the SHA-256 of the tree that
--  commit holds.  The trees are kept in the user's cache, one directory a
--  commit, or in the project's `vendor/`, one directory a location.
--  `refine build`, `refine test` and `refine fetch --check` read them
--  from there and nowhere else: a tree is verified against its lock line
--  each time a project is read, and nothing here reaches the network.
--
--  Every host effect goes through Host.

with Ada.Containers.Indefinite_Vectors;
with Ada.Strings.Unbounded;

with Landin.Diagnostics;
with Landin.Diagnostics.Catalogue;
with Landin.Manifests;
with Landin.Platform;
with Landin.Source;
with Landin.Source.Sets;

package Landin.Package_Locks is

   package US renames Ada.Strings.Unbounded;

   Lock_Name : constant String := "landin.lock";
   Vendor_Name : constant String := "vendor";

   --  D6397: the file in vendor/ that says refine fetch --vendor wrote
   --  it, holding Marker_Heading and then the text of the landin.lock it
   --  was written for.  A
   --  vendor/ without it is the project's own: no build reads it and no
   --  fetch changes it.  Its name has no `.`, so no host's is the same.
   Marker_Name : constant String := "locked";

   --  The first line of every marker, so a file of that name refine did
   --  not write is never taken for one that lets a fetch replace vendor/.
   Marker_Heading : constant String :=
     "refine fetch --vendor wrote this vendor/ from this landin.lock:";

   --  What the marker of a vendor/ written from Lock_Text holds.
   function Marker_Text (Lock_Text : String) return String
   is (Marker_Heading & Character'Val (10) & Lock_Text);

   --  Whether Project's vendor/ is one refine fetch --vendor wrote: a
   --  directory, or a link, holding a Marker_Name.
   function Is_Vendored
     (Host : Landin.Platform.Filesystem'Class; Project : String)
      return Boolean;

   --  Why Project's vendor/, which Is_Vendored, cannot serve a lock, or
   --  "": it is a link, or its marker is not a readable file opening with
   --  Marker_Heading, or, when Lock_Text is not "", the marker was not
   --  written from Lock_Text.
   function Vendor_Problem
     (Host : Landin.Platform.Filesystem'Class;
      Project, Lock_Text : String) return String;

   --  The variable that names the cache, over the host's own place.
   Cache_Variable : constant String := "LANDIN_CACHE";

   --  The bounds a lock and a tree are held to, so each means the same
   --  and costs the same on every host.
   Most_Lock_Bytes : constant := 131_072;
   Most_Tree_Files : constant := 10_000;
   Most_Tree_Bytes : constant := 64 * 1024 * 1024;
   Most_Tree_Depth : constant := 32;
   Most_Path : constant := 1_024;

   --  One `fetched LOCATION VERSION COMMIT SUM` line.
   type Lock_Entry is record
      Location : US.Unbounded_String;
      Version  : US.Unbounded_String;
      Commit   : US.Unbounded_String;
      Sum      : US.Unbounded_String;
      Span     : Landin.Source.Span := Landin.Source.Empty_Span;
   end record;

   package Entry_Vectors is new Ada.Containers.Indefinite_Vectors
     (Positive, Lock_Entry);

   --  Text, the lock at Path, read into Entries.  Every line out of the
   --  form is an L0706 in Found; Valid says whether there was none.
   procedure Parse
     (Text    : String;
      Path    : String;
      Sources : in out Landin.Source.Sets.Source_Set;
      Found   : in out Landin.Diagnostics.Diagnostic_List;
      Entries : out Entry_Vectors.Vector;
      Valid   : out Boolean);

   --  The lock refine fetch writes for Entries: its form, one line a
   --  location in byte order, so two fetches of one project write the
   --  same bytes on every host.
   function Render (Entries : Entry_Vectors.Vector) return String;

   --  The entry for Location, or 0.
   function Index_Of
     (Entries : Entry_Vectors.Vector; Location : String) return Natural;

   --  Why Path, a file's path below a fetched tree with `/` between its
   --  names, may not be one: a name no host's files can all hold, `.git`,
   --  a Windows device's name, or too long; "" when it may.
   function Path_Problem (Path : String) return String;

   --  D6392: the SHA-256 of the tree in Directory, `sha256:HEX`: of the
   --  lines `HEX  PATH`, each file's own SHA-256 and its path below
   --  Directory, in the byte order of the paths.  Problem says why there
   --  is none: a link, a file Path_Problem refuses, two paths that differ
   --  only in case, a file that cannot be read, or the bounds.
   procedure Tree_Sum
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Sum       : out US.Unbounded_String;
      Problem   : out US.Unbounded_String);

   --  The SHA-256 of Text in lower-case hexadecimal.
   function Digest (Text : String) return String;

   --  D6393: the user's cache directory, or "" when the host says none:
   --  LANDIN_CACHE, or else the host's own place for caches, the one
   --  Built_For, the compiler's own triplet, runs on.
   function Cache_Directory
     (Host : Landin.Platform.Filesystem'Class; Built_For : String)
      return String;

   --  Where a location's Git repository and a commit's tree are kept in
   --  the cache, and where `vendor/` holds a location's tree.
   function Repository_Directory (Cache, Location : String) return String;
   function Tree_Directory (Cache, Location, Commit : String) return String;
   function Vendor_Directory (Project, Location : String) return String;

   --  D6395: the remote source of a project read from its lock: each need
   --  is served by the lock's entry for its location, from `vendor/` when
   --  the project has one and from the cache otherwise, and its tree is
   --  verified against the entry's sum when first reached.
   type Locked_Source
     (Host : not null access constant Landin.Platform.Filesystem'Class)
   is limited new Landin.Manifests.Remote_Source with record
      Project   : US.Unbounded_String;
      Cache     : US.Unbounded_String;
      Has_Lock  : Boolean := False;
      Vendored  : Boolean := False;
      --  Why vendor/ cannot serve the lock, when Vendored.
      Vendor_Fault : US.Unbounded_String;
      Entries   : Entry_Vectors.Vector;
      --  The lock's source, where a refusal of one of its lines points.
      Lock_Source : Landin.Source.Source_Id := Landin.Source.No_Source;
      --  The locations reached, each once, in the order first reached.
      Reached   : Landin.Platform.Path_List;
      Verified  : Landin.Platform.Path_List;
   end record;

   overriding procedure Find
     (Source    : in out Locked_Source;
      Location  : String;
      Version   : String;
      Directory : out US.Unbounded_String;
      Problem   : out US.Unbounded_String;
      Code      : out Landin.Diagnostics.Catalogue.Code_Name);

   --  Read the lock of the project in Directory, if it has one, into
   --  Source, refusing it with L0706 in Found when it is out of form.
   --  Valid says whether it was read, or absent.
   procedure Open
     (Source    : in out Locked_Source;
      Directory : String;
      Built_For : String;
      Sources   : in out Landin.Source.Sets.Source_Set;
      Found     : in out Landin.Diagnostics.Diagnostic_List;
      Valid     : out Boolean);

   --  Landin.Manifests.Load for `refine build` and `refine test`: the
   --  project in Directory with its remote packages from its lock.
   procedure Load
     (Host      : Landin.Platform.Filesystem'Class;
      Directory : String;
      Built_For : String;
      Sources   : in out Landin.Source.Sets.Source_Set;
      Found     : in out Landin.Diagnostics.Diagnostic_List;
      Result    : out Landin.Manifests.Project;
      Status    : out Landin.Manifests.Load_Status;
      Problem   : out US.Unbounded_String);

end Landin.Package_Locks;
