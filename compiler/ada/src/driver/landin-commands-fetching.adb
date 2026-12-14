with Ada.Characters.Handling;
with Ada.Containers.Indefinite_Hashed_Sets;
with Ada.Strings.Fixed;
with Ada.Strings.Hash;
with Ada.Strings.Maps;
with Ada.Strings.Unbounded;

with Landin.Diagnostics;
with Landin.Diagnostics.Catalogue;
with Landin.Diagnostics.Text;
with Landin.Manifests;
with Landin.Package_Locks;
with Landin.Package_Versions;
with Landin.Source;
with Landin.Source.Sets;

package body Landin.Commands.Fetching is

   package US renames Ada.Strings.Unbounded;
   package DC renames Landin.Diagnostics.Catalogue;
   package M renames Landin.Manifests;
   package L renames Landin.Package_Locks;
   package PV renames Landin.Package_Versions;

   use type Landin.Manifests.Load_Status;
   use type Landin.Platform.List_Status;
   use type Landin.Platform.Read_Status;
   use type Landin.Platform.Remove_Status;
   use type Landin.Platform.Termination;
   use type Landin.Platform.Write_Status;
   use type US.Unbounded_String;

   LF : constant Character := ASCII.LF;

   --  Most rounds of choosing versions: each round raises a version, and
   --  there are only so many a project names.
   Most_Rounds : constant := 32;

   --  D6394: the environment Git runs in: what finds its configuration,
   --  credentials, certificates and proxies, and nothing that points it at
   --  another repository or work tree, with no prompt for a password.
   Git_Variables : constant String :=
     "HOME PATH USER LOGNAME TMPDIR TEMP TMP SYSTEMROOT USERPROFILE APPDATA"
     & " LOCALAPPDATA XDG_CONFIG_HOME GIT_CONFIG_GLOBAL GIT_CONFIG_SYSTEM"
     & " GIT_CONFIG_NOSYSTEM GIT_SSL_CAINFO GIT_SSL_CAPATH SSL_CERT_FILE"
     & " SSL_CERT_DIR NIX_SSL_CERT_FILE CURL_CA_BUNDLE http_proxy"
     & " https_proxy HTTP_PROXY HTTPS_PROXY no_proxy NO_PROXY all_proxy"
     & " ALL_PROXY GIT_ASKPASS DEVELOPER_DIR GIT_TERMINAL_PROMPT=0 LC_ALL=C"
     --  No collection or maintenance left running in the cache after Git.
     & " GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0=gc.auto GIT_CONFIG_VALUE_0=0"
     & " GIT_CONFIG_KEY_1=maintenance.auto GIT_CONFIG_VALUE_1=false";

   function Git_Environment return Landin.Platform.Path_List;
   function Git_Environment return Landin.Platform.Path_List is
      Result : Landin.Platform.Path_List;
      First : Positive := Git_Variables'First;
   begin
      for Position in Git_Variables'First .. Git_Variables'Last + 1 loop
         if Position > Git_Variables'Last
           or else Git_Variables (Position) = ' '
         then
            Result.Append (Git_Variables (First .. Position - 1));
            First := Position + 1;
         end if;
      end loop;
      return Result;
   end Git_Environment;

   Unset : constant String := [1 => ASCII.NUL];

   --  A tool run's arguments, those given.
   function Args
     (A1, A2, A3, A4, A5, A6, A7 : String := Unset)
      return Landin.Platform.Path_List;
   function Args
     (A1, A2, A3, A4, A5, A6, A7 : String := Unset)
      return Landin.Platform.Path_List
   is
      Result : Landin.Platform.Path_List;
      procedure Put (Item : String);
      procedure Put (Item : String) is
      begin
         if Item /= Unset then
            Result.Append (Item);
         end if;
      end Put;
   begin
      Put (A1); Put (A2); Put (A3); Put (A4); Put (A5); Put (A6); Put (A7);
      return Result;
   end Args;

   function Starts_With (Text, Prefix : String) return Boolean
     is (Text'Length >= Prefix'Length
         and then Text (Text'First .. Text'First + Prefix'Length - 1)
           = Prefix);

   function Trimmed (Text : String) return String
     is (Ada.Strings.Fixed.Trim
           (Text, Ada.Strings.Maps.To_Set (" " & LF & ASCII.CR & ASCII.HT),
            Ada.Strings.Maps.To_Set (" " & LF & ASCII.CR & ASCII.HT)));

   --  Git's own words, on one line and not too long to read.
   function Said (Text : String) return String;
   function Said (Text : String) return String is
      Line : String := Trimmed (Text);
   begin
      for Letter of Line loop
         if Letter in LF | ASCII.CR | ASCII.HT then
            Letter := ' ';
         end if;
      end loop;
      if Line'Length = 0 then
         return "Git said nothing";
      elsif Line'Length > 400 then
         return Line (Line'First .. Line'First + 399) & "...";
      end if;
      return Line;
   end Said;

   procedure Make_Directories
     (Host : Landin.Platform.Filesystem'Class; Path : String);
   procedure Make_Directories
     (Host : Landin.Platform.Filesystem'Class; Path : String)
   is
      Status : Landin.Platform.Write_Status;
   begin
      for Position in Path'First + 1 .. Path'Last loop
         if Path (Position) = '/' then
            Host.Make_Directory (Path (Path'First .. Position - 1), Status);
         end if;
      end loop;
      Host.Make_Directory (Path, Status);
   end Make_Directories;

   package Name_Sets is new Ada.Containers.Indefinite_Hashed_Sets
     (String, Ada.Strings.Hash, "=");

   ------------------------------------------------------------------
   --  The remote source a fetch reads a project through
   ------------------------------------------------------------------

   type Fetch_Source
     (Host  : not null access constant Landin.Platform.Filesystem'Class;
      Tools : not null access constant Landin.Platform.Tool_Runner'Class)
   is limited new M.Remote_Source with record
      Project  : US.Unbounded_String;
      Cache    : US.Unbounded_String;
      Vendored : Boolean := False;
      Update   : Boolean := False;
      Verbose  : Boolean := False;
      Old      : L.Entry_Vectors.Vector;
      --  The highest version each location is wanted at so far, kept
      --  from round to round.
      Seen_Locations, Seen_Versions : Landin.Platform.Path_List;
      --  D6390, under --update: the newest release of a location's major.
      Newest_Keys, Newest_Values : Landin.Platform.Path_List;
      --  What this round read: each location once, its version, commit,
      --  tree's sum and directory.
      Read_Locations, Read_Versions, Read_Commits, Read_Sums, Read_Trees :
        Landin.Platform.Path_List;
      Trace : US.Unbounded_String;
   end record;

   overriding procedure Find
     (Source    : in out Fetch_Source;
      Location  : String;
      Version   : String;
      Directory : out US.Unbounded_String;
      Problem   : out US.Unbounded_String;
      Code      : out Landin.Diagnostics.Catalogue.Code_Name);

   function Index (List : Landin.Platform.Path_List; Item : String)
     return Natural;
   function Index (List : Landin.Platform.Path_List; Item : String)
     return Natural is
   begin
      for Position in 1 .. Natural (List.Length) loop
         if List (Position) = Item then
            return Position;
         end if;
      end loop;
      return 0;
   end Index;

   function Index_Of_Seen
     (Seen_Locations : Landin.Platform.Path_List; Location : String)
     return Natural is (Index (Seen_Locations, Location));

   --  Run Git with Arguments; Ok when it ran and exited 0.
   procedure Git_Run
     (Source    : in out Fetch_Source;
      Arguments : Landin.Platform.Path_List;
      Result    : out Landin.Platform.Tool_Result;
      Ok        : out Boolean);
   procedure Git_Run
     (Source    : in out Fetch_Source;
      Arguments : Landin.Platform.Path_List;
      Result    : out Landin.Platform.Tool_Result;
      Ok        : out Boolean) is
   begin
      if Source.Verbose then
         US.Append (Source.Trace, "  git");
         for Word of Arguments loop
            US.Append (Source.Trace, " " & Word);
         end loop;
         US.Append (Source.Trace, LF);
      end if;
      Source.Tools.Run_In_Environment
        (Git, Arguments, Git_Environment, Result,
         Landin.Platform.Output_Only);
      Ok := Result.Ended = Landin.Platform.Exited
        and then Result.Exit_Code = 0;
   exception
      when Failure : External_Tool_Failed =>
         Result := (others => <>);
         Result.Error_Output := US.To_Unbounded_String
           (Landin.Platform.Tool_Failure_Reason (Source.Tools.all, Failure));
         Result.Ended := Landin.Platform.Exited;
         Result.Exit_Code := 127;
         Ok := False;
   end Git_Run;

   --  D6394: the location's repository in the cache, made when it is not
   --  there, as a bare repository nothing is checked out of.
   procedure Open_Repository
     (Source  : in out Fetch_Source;
      Location : String;
      Repository : out US.Unbounded_String;
      Problem : out US.Unbounded_String);
   procedure Open_Repository
     (Source  : in out Fetch_Source;
      Location : String;
      Repository : out US.Unbounded_String;
      Problem : out US.Unbounded_String)
   is
      Path : constant String :=
        L.Repository_Directory (US.To_String (Source.Cache), Location);
      Result : Landin.Platform.Tool_Result;
      Ok : Boolean;
   begin
      Problem := US.Null_Unbounded_String;
      Repository := US.To_Unbounded_String (Path);
      if Source.Host.Is_Directory (Path) then
         return;
      end if;
      Make_Directories (Source.Host.all, Path);
      Git_Run (Source, Args ("init", "--bare", "--quiet", Path), Result, Ok);
      if not Ok then
         Problem := US.To_Unbounded_String
           ("Git could not make the cache's repository " & Path & ": "
            & Said (US.To_String (Result.Error_Output)));
      end if;
   end Open_Repository;

   function Has_Commit
     (Source : in out Fetch_Source; Repository, Commit : String)
      return Boolean;
   function Has_Commit
     (Source : in out Fetch_Source; Repository, Commit : String)
      return Boolean
   is
      Result : Landin.Platform.Tool_Result;
      Ok : Boolean;
   begin
      Git_Run (Source, Args ("--git-dir=" & Repository, "cat-file", "-e",
                              Commit & "^{commit}"), Result, Ok);
      return Ok;
   end Has_Commit;

   --  The commit Tag names in Location's repository, fetched when the
   --  cache does not have it, or always under --update.
   procedure Resolve_Tag
     (Source   : in out Fetch_Source;
      Location : String;
      Tag      : String;
      Commit   : out US.Unbounded_String;
      Problem  : out US.Unbounded_String);
   procedure Resolve_Tag
     (Source   : in out Fetch_Source;
      Location : String;
      Tag      : String;
      Commit   : out US.Unbounded_String;
      Problem  : out US.Unbounded_String)
   is
      Repository : US.Unbounded_String;
      Result : Landin.Platform.Tool_Result;
      Ok : Boolean;

      procedure Look;
      procedure Look is
      begin
         Git_Run (Source, Args ("--git-dir=" & US.To_String (Repository),
                                 "rev-parse", "--verify", "--quiet",
                                 "refs/tags/" & Tag & "^{commit}"),
                  Result, Ok);
         if Ok and then PV.Is_Commit (Trimmed (US.To_String (Result.Output)))
         then
            Commit := US.To_Unbounded_String
              (Trimmed (US.To_String (Result.Output)));
         else
            Ok := False;
         end if;
      end Look;
   begin
      Commit := US.Null_Unbounded_String;
      Open_Repository (Source, Location, Repository, Problem);
      if Problem /= US.Null_Unbounded_String then
         return;
      end if;
      Ok := False;
      if not Source.Update then
         Look;
      end if;
      if not Ok then
         Git_Run (Source, Args ("--git-dir=" & US.To_String (Repository),
                                 "fetch", "--quiet", "--no-tags",
                                 PV.Fetch_URL (Location),
                                 "+refs/tags/" & Tag & ":refs/tags/" & Tag),
                  Result, Ok);
         if not Ok then
            Problem := US.To_Unbounded_String
              ("Git could not fetch tag " & Tag & " from "
               & PV.Fetch_URL (Location) & ": "
               & Said (US.To_String (Result.Error_Output)));
            return;
         end if;
         Look;
         if not Ok then
            Problem := US.To_Unbounded_String
              ("tag " & Tag & " of " & PV.Fetch_URL (Location)
               & " names no commit");
         end if;
      end if;
   end Resolve_Tag;

   --  Commit fetched into Location's repository when it is not there.
   procedure Fetch_Commit
     (Source   : in out Fetch_Source;
      Location : String;
      Commit   : String;
      Problem  : out US.Unbounded_String);
   procedure Fetch_Commit
     (Source   : in out Fetch_Source;
      Location : String;
      Commit   : String;
      Problem  : out US.Unbounded_String)
   is
      Repository : US.Unbounded_String;
      Result : Landin.Platform.Tool_Result;
      Ok : Boolean;
   begin
      Open_Repository (Source, Location, Repository, Problem);
      if Problem /= US.Null_Unbounded_String
        or else Has_Commit (Source, US.To_String (Repository), Commit)
      then
         return;
      end if;
      Git_Run (Source, Args ("--git-dir=" & US.To_String (Repository),
                              "fetch", "--quiet", "--no-tags",
                              PV.Fetch_URL (Location), Commit), Result, Ok);
      if not Has_Commit (Source, US.To_String (Repository), Commit) then
         --  A server that gives no commit by its name gives its branches
         --  and tags, among which the commit may be.
         Git_Run (Source, Args ("--git-dir=" & US.To_String (Repository),
                                 "fetch", "--quiet",
                                 PV.Fetch_URL (Location),
                                 "+refs/heads/*:refs/heads/*",
                                 "+refs/tags/*:refs/tags/*"), Result, Ok);
         if not Has_Commit (Source, US.To_String (Repository), Commit) then
            Problem := US.To_Unbounded_String
              ("Git found no commit " & Commit & " in "
               & PV.Fetch_URL (Location)
               & (if Ok then "" else ": "
                  & Said (US.To_String (Result.Error_Output))));
         end if;
      end if;
   end Fetch_Commit;

   --  D6392, D6394: the tree of Commit written into Tree, every path and
   --  file checked first; Code is L0708 for a tree a fetched package may
   --  not hold.
   procedure Extract
     (Source   : in out Fetch_Source;
      Location : String;
      Commit   : String;
      Tree     : String;
      Problem  : out US.Unbounded_String);
   procedure Extract
     (Source   : in out Fetch_Source;
      Location : String;
      Commit   : String;
      Tree     : String;
      Problem  : out US.Unbounded_String)
   is
      Repository : constant String :=
        L.Repository_Directory (US.To_String (Source.Cache), Location);
      Result : Landin.Platform.Tool_Result;
      Ok : Boolean;
      Paths, Objects, Sizes : Landin.Platform.Path_List;
      Folded : Name_Sets.Set;
      Total : Long_Long_Integer := 0;
      Listing : US.Unbounded_String;
      First : Positive := 1;
      Removed : Landin.Platform.Remove_Status;
   begin
      Problem := US.Null_Unbounded_String;
      Git_Run (Source, Args ("--git-dir=" & Repository, "ls-tree", "-r",
                              "-l", "--full-tree", Commit), Result, Ok);
      if not Ok then
         Problem := US.To_Unbounded_String
           ("Git could not list the tree of " & Commit & ": "
            & Said (US.To_String (Result.Error_Output)));
         return;
      end if;
      Listing := Result.Output;
      while First <= US.Length (Listing) loop
         declare
            Last : Natural := US.Index (Listing, [1 => LF], First);
         begin
            if Last = 0 then
               Last := US.Length (Listing) + 1;
            end if;
            declare
               Line : constant String := US.Slice (Listing, First, Last - 1);
               Tab : constant Natural := Ada.Strings.Fixed.Index
                 (Line, [1 => ASCII.HT]);
               Path : constant String :=
                 (if Tab = 0 then "" else Line (Tab + 1 .. Line'Last));
               Head : constant String :=
                 (if Tab = 0 then Line else Line (Line'First .. Tab - 1));
               S1 : constant Natural := Ada.Strings.Fixed.Index (Head, " ");
               S2 : constant Natural :=
                 (if S1 = 0 then 0
                  else Ada.Strings.Fixed.Index (Head (S1 + 1 .. Head'Last),
                                                " "));
               S3 : constant Natural :=
                 (if S2 = 0 then 0
                  else Ada.Strings.Fixed.Index (Head (S2 + 1 .. Head'Last),
                                                " "));
            begin
               First := Last + 1;
               if Line'Length = 0 then
                  goto Next;
               elsif Tab = 0 or else S3 = 0 then
                  Problem := US.To_Unbounded_String
                    ("Git listed the tree of " & Commit & " in a form this"
                     & " refine does not read: " & Said (Line));
                  return;
               end if;
               declare
                  Mode : constant String := Head (Head'First .. S1 - 1);
                  Object : constant String := Head (S2 + 1 .. S3 - 1);
                  Size : constant String :=
                    Trimmed (Head (S3 + 1 .. Head'Last));
               begin
                  if Path'Length > 0 and then Path (Path'First) = '"' then
                     Problem := US.To_Unbounded_String
                       ("the tree holds a name that is no printable ASCII, "
                        & Path & "; a fetched package's names are those"
                        & " every host's files can hold");
                     return;
                  elsif Mode = "120000" then
                     Problem := US.To_Unbounded_String
                       ("the tree holds a link, " & Path & "; a fetched"
                        & " package holds files and directories alone, so"
                        & " nothing in it reads outside it");
                     return;
                  elsif Mode = "160000" then
                     Problem := US.To_Unbounded_String
                       ("the tree holds a submodule, " & Path & "; a"
                        & " fetched package holds its own files, and one"
                        & " it needs is a needs line of its landin.package");
                     return;
                  elsif Mode not in "100644" | "100755" then
                     Problem := US.To_Unbounded_String
                       ("the tree holds " & Path & " of mode " & Mode
                        & ", which is no file");
                     return;
                  elsif L.Path_Problem (Path) /= "" then
                     Problem := US.To_Unbounded_String
                       (Path & ": " & L.Path_Problem (Path));
                     return;
                  elsif Folded.Contains
                    (Ada.Characters.Handling.To_Lower (Path))
                  then
                     Problem := US.To_Unbounded_String
                       (Path & " and another path of the tree differ only in"
                        & " case, which is one file on some hosts");
                     return;
                  elsif Size'Length = 0 or else Size'Length > 12
                    or else (for some Letter of Size =>
                               Letter not in '0' .. '9')
                  then
                     Problem := US.To_Unbounded_String
                       ("Git gave no size for " & Path);
                     return;
                  end if;
                  Folded.Insert (Ada.Characters.Handling.To_Lower (Path));
                  Total := Total + Long_Long_Integer'Value (Size);
                  if Natural (Paths.Length) >= L.Most_Tree_Files then
                     Problem := US.To_Unbounded_String
                       ("the tree holds more than"
                        & Natural'Image (L.Most_Tree_Files) & " files");
                     return;
                  elsif Total > L.Most_Tree_Bytes then
                     Problem := US.To_Unbounded_String
                       ("the tree holds more than"
                        & Natural'Image (L.Most_Tree_Bytes / 1024 / 1024)
                        & " MiB");
                     return;
                  end if;
                  Paths.Append (Path);
                  Objects.Append (Object);
                  Sizes.Append (Size);
               end;
            end;
            <<Next>>
         end;
      end loop;
      --  A directory a prefix of another path names as a file is caught
      --  where the file is written; Git keeps no such tree.
      if Source.Host.Exists (Tree) or else Source.Host.Is_Link (Tree) then
         Source.Host.Remove_Tree (Tree, Removed);
         if Removed = Landin.Platform.Not_Removable then
            Problem := US.To_Unbounded_String
              ("the cache's old tree " & Tree & " cannot be removed: "
               & Source.Host.Removal_Failure_Reason);
            return;
         end if;
      end if;
      Make_Directories (Source.Host.all, Tree);
      for Position in 1 .. Natural (Paths.Length) loop
         declare
            Path : constant String := Paths (Position);
            Target : constant String := M.Joined (Tree, Path);
            Slash : constant Natural := Ada.Strings.Fixed.Index
              (Target, "/", Ada.Strings.Backward);
            Written : Landin.Platform.Write_Status;
            Reason : US.Unbounded_String;
         begin
            if Slash > Target'First then
               Make_Directories
                 (Source.Host.all, Target (Target'First .. Slash - 1));
            end if;
            Git_Run (Source, Args ("--git-dir=" & Repository, "cat-file",
                                    "blob", Objects (Position)), Result, Ok);
            if not Ok then
               Problem := US.To_Unbounded_String
                 ("Git could not read " & Path & " of " & Commit & ": "
                  & Said (US.To_String (Result.Error_Output)));
               return;
            elsif US.Length (Result.Output) /= Natural'Value (Sizes (Position))
            then
               Problem := US.To_Unbounded_String
                 ("Git gave" & Natural'Image (US.Length (Result.Output))
                  & " bytes of " & Path & ", whose size is "
                  & Sizes (Position));
               return;
            end if;
            Source.Host.Write_File
              (Target, US.To_String (Result.Output), Written, Reason);
            if Written /= Landin.Platform.Write_Ok then
               Problem := US.To_Unbounded_String
                 ("cannot write " & Target & ": " & US.To_String (Reason));
               return;
            end if;
         end;
      end loop;
   end Extract;

   --  Whether no part of Below, a path under the project, is a link.
   function Free_Of_Links
     (Host : Landin.Platform.Filesystem'Class; Project, Below : String)
      return String;
   --  The first part that is a link, or "".
   function Free_Of_Links
     (Host : Landin.Platform.Filesystem'Class; Project, Below : String)
      return String is
   begin
      for Position in Below'Range loop
         if Position = Below'Last or else Below (Position + 1) = '/' then
            declare
               Part : constant String :=
                 M.Joined (Project, Below (Below'First .. Position));
            begin
               if Host.Is_Link (Part) then
                  return Part;
               end if;
            end;
         end if;
      end loop;
      return "";
   end Free_Of_Links;

   --  Whether the tree in Tree has the sum Sum.
   function Verifies
     (Host : Landin.Platform.Filesystem'Class; Tree, Sum : String)
      return Boolean;
   function Verifies
     (Host : Landin.Platform.Filesystem'Class; Tree, Sum : String)
      return Boolean
   is
      Found, Why : US.Unbounded_String;
   begin
      if not Host.Is_Directory (Tree) then
         return False;
      end if;
      L.Tree_Sum (Host, Tree, Found, Why);
      return Why = US.Null_Unbounded_String and then Found = Sum;
   end Verifies;

   --  D6390: the version a need of Location at Version asks to be chosen:
   --  a commit itself; the lock's version when it serves the need and no
   --  update was asked; under --update the newest release of its major.
   procedure Wanted
     (Source   : in out Fetch_Source;
      Location : String;
      Version  : String;
      Result   : out US.Unbounded_String;
      Problem  : out US.Unbounded_String);
   procedure Wanted
     (Source   : in out Fetch_Source;
      Location : String;
      Version  : String;
      Result   : out US.Unbounded_String;
      Problem  : out US.Unbounded_String)
   is
      Old : constant Natural := L.Index_Of (Source.Old, Location);
   begin
      Problem := US.Null_Unbounded_String;
      Result := US.To_Unbounded_String (Version);
      if PV.Is_Commit (Version) then
         return;
      elsif not Source.Update then
         if Old /= 0
           and then PV.Satisfies
             (US.To_String (Source.Old (Old).Version), Version)
         then
            Result := Source.Old (Old).Version;
         end if;
         return;
      end if;
      declare
         Key : constant String := Location & " " & PV.Major (Version);
         Known : constant Natural := Index (Source.Newest_Keys, Key);
         Listed : Landin.Platform.Tool_Result;
         Ok : Boolean;
         Best : US.Unbounded_String := US.To_Unbounded_String (Version);
         First : Positive := 1;
      begin
         if Known /= 0 then
            if PV.Less (Version, Source.Newest_Values (Known)) then
               Result := US.To_Unbounded_String (Source.Newest_Values (Known));
            end if;
            return;
         end if;
         Git_Run (Source, Args ("ls-remote", "--tags", "--refs",
                                 PV.Fetch_URL (Location)), Listed, Ok);
         if not Ok then
            Problem := US.To_Unbounded_String
              ("Git could not list the tags of " & PV.Fetch_URL (Location)
               & ": " & Said (US.To_String (Listed.Error_Output)));
            return;
         end if;
         while First <= US.Length (Listed.Output) loop
            declare
               Last : Natural := US.Index (Listed.Output, [1 => LF], First);
            begin
               if Last = 0 then
                  Last := US.Length (Listed.Output) + 1;
               end if;
               declare
                  Line : constant String :=
                    US.Slice (Listed.Output, First, Last - 1);
                  Mark : constant Natural :=
                    Ada.Strings.Fixed.Index (Line, "refs/tags/");
                  Tag : constant String :=
                    (if Mark = 0 then "" else Trimmed
                       (Line (Mark + 10 .. Line'Last)));
               begin
                  --  A release, not a pre-release, of the same major.
                  if Tag /= "" and then PV.Is_Version (Tag)
                    and then not PV.Is_Commit (Tag)
                    and then Ada.Strings.Fixed.Index (Tag, "-") = 0
                    and then PV.Major (Tag) = PV.Major (Version)
                    and then PV.Less (US.To_String (Best), Tag)
                  then
                     Best := US.To_Unbounded_String (Tag);
                  end if;
               end;
               First := Last + 1;
            end;
         end loop;
         Source.Newest_Keys.Append (Key);
         Source.Newest_Values.Append (US.To_String (Best));
         Result := Best;
      end;
   end Wanted;

   --  The tree of Location at Version: the lock's, from vendor/ or the
   --  cache, when it is the lock's version and still verifies; otherwise
   --  fetched, extracted afresh and summed.
   procedure Obtain
     (Source    : in out Fetch_Source;
      Location  : String;
      Version   : String;
      Tree      : out US.Unbounded_String;
      Commit    : out US.Unbounded_String;
      Sum       : out US.Unbounded_String;
      Problem   : out US.Unbounded_String);
   procedure Obtain
     (Source    : in out Fetch_Source;
      Location  : String;
      Version   : String;
      Tree      : out US.Unbounded_String;
      Commit    : out US.Unbounded_String;
      Sum       : out US.Unbounded_String;
      Problem   : out US.Unbounded_String)
   is
      Old : constant Natural := L.Index_Of (Source.Old, Location);
      Project : constant String := US.To_String (Source.Project);
      Expected : US.Unbounded_String;
      Why : US.Unbounded_String;
   begin
      Problem := US.Null_Unbounded_String;
      Tree := US.Null_Unbounded_String;
      Sum := US.Null_Unbounded_String;
      if Old /= 0 and then not Source.Update
        and then Source.Old (Old).Version = Version
      then
         Commit := Source.Old (Old).Commit;
         Expected := Source.Old (Old).Sum;
         if Source.Vendored
           and then Free_Of_Links (Source.Host.all, Project,
                                   L.Vendor_Name & "/" & Location) = ""
           and then Verifies (Source.Host.all,
                              L.Vendor_Directory (Project, Location),
                              US.To_String (Expected))
         then
            Tree := US.To_Unbounded_String
              (L.Vendor_Directory (Project, Location));
            Sum := Expected;
            return;
         elsif Source.Cache /= ""
           and then Verifies
             (Source.Host.all,
              L.Tree_Directory (US.To_String (Source.Cache), Location,
                                US.To_String (Commit)),
              US.To_String (Expected))
         then
            Tree := US.To_Unbounded_String
              (L.Tree_Directory (US.To_String (Source.Cache), Location,
                                 US.To_String (Commit)));
            Sum := Expected;
            return;
         end if;
      elsif PV.Is_Commit (Version) then
         Commit := US.To_Unbounded_String (Version);
      else
         Commit := US.Null_Unbounded_String;
      end if;
      if Source.Cache = "" then
         Problem := US.To_Unbounded_String
           ("this host names no cache directory to fetch into: neither "
            & L.Cache_Variable & " nor the host's own is set; set "
            & L.Cache_Variable);
         return;
      elsif not Source.Tools.Available (Git) then
         Problem := US.To_Unbounded_String
           ("refine fetch runs Git to fetch it, and no git is on PATH;"
            & " install Git, or take the package from a directory with an"
            & " instead line");
         return;
      end if;
      if Commit = US.Null_Unbounded_String then
         Resolve_Tag (Source, Location, Version, Commit, Problem);
      else
         Fetch_Commit (Source, Location, US.To_String (Commit), Problem);
      end if;
      if Problem /= US.Null_Unbounded_String then
         return;
      end if;
      declare
         Place : constant String := L.Tree_Directory
           (US.To_String (Source.Cache), Location, US.To_String (Commit));
      begin
         Extract (Source, Location, US.To_String (Commit), Place, Problem);
         if Problem /= US.Null_Unbounded_String then
            return;
         end if;
         L.Tree_Sum (Source.Host.all, Place, Sum, Why);
         if Why /= US.Null_Unbounded_String then
            Problem := US.To_Unbounded_String
              ("the tree written into " & Place & " cannot be summed: "
               & US.To_String (Why));
            return;
         elsif Expected /= US.Null_Unbounded_String and then Sum /= Expected
         then
            Problem := US.To_Unbounded_String
              ("the tree of " & US.To_String (Commit) & " has the SHA-256 "
               & US.To_String (Sum) & ", and " & L.Lock_Name & " holds "
               & US.To_String (Expected) & " for it; the lock was changed,"
               & " or the repository's history was; refine fetch --update"
               & " chooses afresh");
            return;
         end if;
         Tree := US.To_Unbounded_String (Place);
      end;
   end Obtain;

   overriding procedure Find
     (Source    : in out Fetch_Source;
      Location  : String;
      Version   : String;
      Directory : out US.Unbounded_String;
      Problem   : out US.Unbounded_String;
      Code      : out Landin.Diagnostics.Catalogue.Code_Name)
   is
      Want : US.Unbounded_String;
      Seen : Natural := Index (Source.Seen_Locations, Location);
      Read : constant Natural := Index (Source.Read_Locations, Location);
   begin
      Directory := US.Null_Unbounded_String;
      Code := DC.Fetch_Failed;
      Wanted (Source, Location, Version, Want, Problem);
      if Problem /= US.Null_Unbounded_String then
         return;
      end if;
      if Seen = 0 then
         Source.Seen_Locations.Append (Location);
         Source.Seen_Versions.Append (US.To_String (Want));
         Seen := Natural (Source.Seen_Locations.Length);
      elsif not PV.Compatible (Source.Seen_Versions (Seen),
                               US.To_String (Want))
      then
         Code := DC.Package_Unresolved;
         Problem := US.To_Unbounded_String
           (Location & " is needed at " & Version & " here and at "
            & Source.Seen_Versions (Seen) & " by another package; a program"
            & " holds one version of each package [1470], and"
            & (if PV.Is_Commit (Version)
                 or else PV.Is_Commit (Source.Seen_Versions (Seen))
               then " a commit stands for no other version"
               else " two major versions are two packages of one name")
            & ": make the needs lines agree, or choose one with an instead"
            & " line in the project's landin.package");
         return;
      else
         Source.Seen_Versions.Replace_Element
           (Seen, PV.Higher (Source.Seen_Versions (Seen),
                             US.To_String (Want)));
      end if;
      if Read /= 0 then
         Directory := US.To_Unbounded_String (Source.Read_Trees (Read));
         return;
      end if;
      declare
         Chosen : constant String := Source.Seen_Versions (Seen);
         Tree, Commit, Sum : US.Unbounded_String;
      begin
         Obtain (Source, Location, Chosen, Tree, Commit, Sum, Problem);
         if Problem /= US.Null_Unbounded_String then
            return;
         end if;
         Source.Read_Locations.Append (Location);
         Source.Read_Versions.Append (Chosen);
         Source.Read_Commits.Append (US.To_String (Commit));
         Source.Read_Sums.Append (US.To_String (Sum));
         Source.Read_Trees.Append (US.To_String (Tree));
         Directory := Tree;
      end;
   end Find;

   ------------------------------------------------------------------
   --  vendor/
   ------------------------------------------------------------------

   --  Every file of From written into To, which is made.
   procedure Copy_Tree
     (Host : Landin.Platform.Filesystem'Class; From, To : String;
      Problem : in out US.Unbounded_String);
   procedure Copy_Tree
     (Host : Landin.Platform.Filesystem'Class; From, To : String;
      Problem : in out US.Unbounded_String)
   is
      Entries : Landin.Platform.Path_List;
      Status : Landin.Platform.List_Status;
      Made : Landin.Platform.Write_Status;
   begin
      Host.Make_Directory (To, Made);
      Host.List_Directory (From, Entries, Status);
      if Status /= Landin.Platform.List_Ok then
         Problem := US.To_Unbounded_String (From & " cannot be listed");
         return;
      end if;
      for Name of Entries loop
         exit when Problem /= US.Null_Unbounded_String;
         declare
            Source_Path : constant String := M.Joined (From, Name);
            Target : constant String := M.Joined (To, Name);
         begin
            if Host.Is_Directory (Source_Path) then
               Copy_Tree (Host, Source_Path, Target, Problem);
            else
               declare
                  Content : US.Unbounded_String;
                  Read : Landin.Platform.Read_Status;
                  Written : Landin.Platform.Write_Status;
                  Reason : US.Unbounded_String;
               begin
                  Host.Read_File (Source_Path, Content, Read);
                  if Read /= Landin.Platform.Read_Ok then
                     Problem := US.To_Unbounded_String
                       (Source_Path & " cannot be read");
                     return;
                  end if;
                  Host.Write_File
                    (Target, US.To_String (Content), Written, Reason);
                  if Written /= Landin.Platform.Write_Ok then
                     Problem := US.To_Unbounded_String
                       ("cannot write " & Target & ": "
                        & US.To_String (Reason));
                     return;
                  end if;
               end;
            end if;
         end;
      end loop;
   end Copy_Tree;

   --  The paths under vendor/ that are no locked package's, three names
   --  deep: hosts, owners and names no entry of Entries has.
   function Stale
     (Host : Landin.Platform.Filesystem'Class; Project : String;
      Entries : L.Entry_Vectors.Vector) return Landin.Platform.Path_List;
   function Stale
     (Host : Landin.Platform.Filesystem'Class; Project : String;
      Entries : L.Entry_Vectors.Vector) return Landin.Platform.Path_List
   is
      Result : Landin.Platform.Path_List;

      --  Whether some locked location is Below or lies under it.
      function Held (Below : String) return Boolean;
      function Held (Below : String) return Boolean is
      begin
         for Each of Entries loop
            if US.To_String (Each.Location) = Below
              or else Starts_With (US.To_String (Each.Location), Below & "/")
            then
               return True;
            end if;
         end loop;
         return False;
      end Held;

      procedure Visit (Below : String; Depth : Positive);
      procedure Visit (Below : String; Depth : Positive) is
         Entries_Here : Landin.Platform.Path_List;
         Status : Landin.Platform.List_Status;
         Path : constant String := M.Joined
           (Project, L.Vendor_Name & (if Below = "" then "" else "/" & Below));
      begin
         Host.List_Directory (Path, Entries_Here, Status);
         if Status /= Landin.Platform.List_Ok then
            return;
         end if;
         for Name of Entries_Here loop
            declare
               Next : constant String :=
                 (if Below = "" then Name else Below & "/" & Name);
               Full : constant String :=
                 M.Joined (Project, L.Vendor_Name & "/" & Next);
            begin
               if not Held (Next) or else Host.Is_Link (Full)
                 or else (Depth < 3 and then not Host.Is_Directory (Full))
               then
                  Result.Append (Next);
               elsif Depth < 3 then
                  Visit (Next, Depth + 1);
               end if;
            end;
         end loop;
      end Visit;
   begin
      Visit ("", 1);
      return Result;
   end Stale;

   ------------------------------------------------------------------
   --  The command
   ------------------------------------------------------------------

   function Execute
     (Operands  : Landin.Platform.Path_List;
      Vendor    : Boolean;
      Check     : Boolean;
      Update    : Boolean;
      Verbose   : Boolean;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Built_For : String) return Landin.Driver.Outcome
   is
      Result : Landin.Driver.Outcome;
      Sources : Landin.Source.Sets.Source_Set;
      Found : Landin.Diagnostics.Diagnostic_List;
      Misused : Boolean := False;
      Failed : Boolean := False;
      Directory : constant String :=
        (if Operands.Is_Empty then "."
         else (declare
                 Named : constant String := Operands.First_Element;
               begin
                 (if Named'Length > 1 and then Named (Named'Last) = '/'
                  then Named (Named'First .. Named'Last - 1) else Named)));
      Lock_Path : constant String := M.Joined (Directory, L.Lock_Name);
      Vendor_Path : constant String := M.Joined (Directory, L.Vendor_Name);
      Project : M.Project;
      Status : M.Load_Status;
      Problem : US.Unbounded_String;

      procedure Refuse (Message : String);
      procedure Refuse (Message : String) is
      begin
         Found.Append
           (Landin.Diagnostics.Make
              (Code => DC.Code (DC.Unknown_Option),
               Level => Landin.Diagnostics.Error,
               Source => Landin.Source.No_Source,
               Where => Landin.Source.Empty_Span, Message => Message));
         Misused := True;
      end Refuse;

      --  A refusal of Code at Where in source Id.
      procedure Refuse_At
        (Code : DC.Code_Name; Id : Landin.Source.Source_Id;
         Where : Landin.Source.Span; Message : String);
      procedure Refuse_At
        (Code : DC.Code_Name; Id : Landin.Source.Source_Id;
         Where : Landin.Source.Span; Message : String) is
      begin
         Found.Append
           (Landin.Diagnostics.Make
              (Code => DC.Code (Code), Level => Landin.Diagnostics.Error,
               Source => Id, Where => Where, Message => Message));
         Failed := True;
      end Refuse_At;

      --  The lock's text as it stands on disk, when Present.
      Present : Boolean := False;
      Old_Text : US.Unbounded_String;

      procedure Read_Lock;
      procedure Read_Lock is
         Read : Landin.Platform.Read_Status;
      begin
         if Host.Is_Link (Lock_Path) then
            Refuse (Lock_Path & " is a link; refine fetch writes the lock in"
              & " the project's directory itself");
         elsif Host.Exists (Lock_Path) then
            if Host.Is_Directory (Lock_Path) then
               Refuse (Lock_Path & " is a directory, and refine fetch writes"
                 & " the project's lock there");
               return;
            end if;
            Host.Read_File (Lock_Path, Old_Text, Read);
            Present := Read = Landin.Platform.Read_Ok;
            if not Present then
               Refuse (Lock_Path & " cannot be read");
            end if;
         end if;
      end Read_Lock;

      --  D6395: --check, which reaches no network and writes nothing.
      procedure Check_Project;
      procedure Check_Project is
         Locked : L.Locked_Source (Host'Unchecked_Access);
         Valid : Boolean;
         Kept : L.Entry_Vectors.Vector;
      begin
         Locked.Open (Directory, Built_For, Sources, Found, Valid);
         M.Load (Host, Directory, Locked, Sources, Found, Project, Status,
                 Problem);
         if Status = M.Missing then
            Refuse (US.To_String (Problem));
            return;
         elsif Status = M.Refused or else not Valid then
            Failed := True;
            return;
         elsif Vendor and then not Locked.Vendored then
            Refuse ("the project in " & Directory & " has no vendor/ to"
              & " check; refine fetch --vendor writes it");
            return;
         elsif not Present then
            return;
         end if;
         for Each of Locked.Entries loop
            if Locked.Reached.Contains (US.To_String (Each.Location)) then
               Kept.Append (Each);
            else
               Refuse_At (DC.Fetched_Unverified, Locked.Lock_Source,
                 Each.Span, L.Lock_Name & " holds " & US.To_String
                   (Each.Location) & ", which no package of the project"
                 & " needs; refine fetch takes it out");
            end if;
         end loop;
         if not Failed and then L.Render (Kept) /= US.To_String (Old_Text)
         then
            Refuse_At (DC.Lock_Invalid, Locked.Lock_Source,
              Landin.Source.Empty_Span, L.Lock_Name & " holds what refine"
              & " fetch writes, but not in its order and form; refine fetch"
              & " writes it again");
         end if;
         if Locked.Vendored then
            for Extra of Stale (Host, Directory, Kept) loop
               Refuse_At (DC.Fetched_Unverified, Locked.Lock_Source,
                 Landin.Source.Empty_Span,
                 M.Joined (Vendor_Path, Extra) & " is no package "
                 & L.Lock_Name & " holds; vendor/ holds what refine fetch"
                 & " --vendor wrote and nothing else, and refine fetch"
                 & " --vendor takes it out");
            end loop;
         end if;
      end Check_Project;

      --  D6390: rounds of reading the project, each with the versions the
      --  rounds before chose, until no round raises one.
      procedure Fetch_Project;
      procedure Fetch_Project is
         Fetching : Fetch_Source (Host'Unchecked_Access,
                                  Tools'Unchecked_Access);
         Old_Found : Landin.Diagnostics.Diagnostic_List;
         Old_Sources : Landin.Source.Sets.Source_Set;
         Valid : Boolean;
         Entries : L.Entry_Vectors.Vector;
         Vendoring : Boolean;
         Fresh : Landin.Diagnostics.Diagnostic_List;
      begin
         Fetching.Project := US.To_Unbounded_String (Directory);
         Fetching.Cache := US.To_Unbounded_String
           (L.Cache_Directory (Host, Built_For));
         Fetching.Update := Update;
         Fetching.Verbose := Verbose;
         Fetching.Vendored := Host.Exists (Vendor_Path)
           or else Host.Is_Link (Vendor_Path);
         Vendoring := Vendor or else Fetching.Vendored;
         --  A lock out of its form is written again, not refused: its
         --  choices are kept only when it reads whole.
         if Present then
            L.Parse (US.To_String (Old_Text), Lock_Path, Old_Sources,
                     Old_Found, Fetching.Old, Valid);
            if not Valid then
               Fetching.Old.Clear;
            end if;
         end if;
         for Round in 1 .. Most_Rounds loop
            --  Each round's refusals are its own; the sources stay.
            Found := Fresh;
            Fetching.Read_Locations.Clear;
            Fetching.Read_Versions.Clear;
            Fetching.Read_Commits.Clear;
            Fetching.Read_Sums.Clear;
            Fetching.Read_Trees.Clear;
            M.Load (Host, Directory, Fetching, Sources, Found, Project,
                    Status, Problem);
            if Status = M.Missing then
               Refuse (US.To_String (Problem));
               return;
            end if;
            declare
               Changed : Boolean := False;
            begin
               for Index in 1 .. Natural (Fetching.Read_Locations.Length) loop
                  if Fetching.Seen_Versions
                       (Index_Of_Seen (Fetching.Seen_Locations,
                                       Fetching.Read_Locations (Index)))
                     /= Fetching.Read_Versions (Index)
                  then
                     Changed := True;
                  end if;
               end loop;
               exit when not Changed;
               if Round = Most_Rounds then
                  Refuse ("the versions the project's packages need did not"
                    & " settle in" & Natural'Image (Most_Rounds) & " rounds");
                  return;
               end if;
            end;
         end loop;
         if Status = M.Refused then
            Failed := True;
            return;
         end if;
         for Index in 1 .. Natural (Fetching.Read_Locations.Length) loop
            Entries.Append
              (L.Lock_Entry'
                 (Location => US.To_Unbounded_String
                    (Fetching.Read_Locations (Index)),
                  Version => US.To_Unbounded_String
                    (Fetching.Read_Versions (Index)),
                  Commit => US.To_Unbounded_String
                    (Fetching.Read_Commits (Index)),
                  Sum => US.To_Unbounded_String (Fetching.Read_Sums (Index)),
                  Span => Landin.Source.Empty_Span));
         end loop;

         --  D6397: vendor/ holds the locked trees and nothing else.
         if Vendoring then
            if Host.Is_Link (Vendor_Path) then
               Refuse (Vendor_Path & " is a link; vendor/ is a directory of"
                 & " the project's own, which refine fetch --vendor writes");
               return;
            end if;
            declare
               Made : Landin.Platform.Write_Status;
               Removed : Landin.Platform.Remove_Status;
            begin
               Host.Make_Directory (Vendor_Path, Made);
               if Made /= Landin.Platform.Write_Ok then
                  Refuse ("cannot make " & Vendor_Path);
                  return;
               end if;
               for Extra of Stale (Host, Directory, Entries) loop
                  Host.Remove_Tree (M.Joined (Vendor_Path, Extra), Removed);
                  if Removed = Landin.Platform.Not_Removable then
                     Host.Remove_File (M.Joined (Vendor_Path, Extra), Removed);
                  end if;
                  if Removed = Landin.Platform.Not_Removable then
                     Refuse ("cannot remove " & M.Joined (Vendor_Path, Extra)
                       & ", which no locked package is");
                     return;
                  end if;
               end loop;
               for Index in 1 .. Natural (Entries.Length) loop
                  declare
                     Location : constant String :=
                       US.To_String (Entries (Index).Location);
                     Target : constant String :=
                       L.Vendor_Directory (Directory, Location);
                     Linked : constant String := Free_Of_Links
                       (Host, Directory, L.Vendor_Name & "/" & Location);
                     Why : US.Unbounded_String;
                  begin
                     if Linked /= "" then
                        Refuse (Linked & " is a link; vendor/ holds the trees"
                          & " themselves");
                        return;
                     end if;
                     if Fetching.Read_Trees (Index) /= Target then
                        if Host.Exists (Target) then
                           Host.Remove_Tree (Target, Removed);
                        end if;
                        Make_Directories (Host, Target);
                        Copy_Tree (Host, Fetching.Read_Trees (Index), Target,
                                   Why);
                        if Why /= US.Null_Unbounded_String
                          or else not Verifies
                            (Host, Target, US.To_String (Entries (Index).Sum))
                        then
                           Refuse ("cannot write " & Target & " whole"
                             & (if Why = US.Null_Unbounded_String then ""
                                else ": " & US.To_String (Why)));
                           return;
                        end if;
                     end if;
                  end;
               end loop;
            end;
         end if;

         declare
            Text : constant String := L.Render (Entries);
            Written : Landin.Platform.Write_Status;
            Reason : US.Unbounded_String;
         begin
            if (Present or else not Entries.Is_Empty)
              and then Text /= US.To_String (Old_Text)
            then
               Host.Write_File (Lock_Path, Text, Written, Reason);
               if Written /= Landin.Platform.Write_Ok then
                  Refuse ("cannot write " & Lock_Path & ": "
                    & US.To_String (Reason));
                  return;
               end if;
            end if;
         end;
         declare
            Order : Landin.Platform.Path_List;
            package Sorting is
              new Landin.Platform.Path_Vectors.Generic_Sorting;
         begin
            for Each of Entries loop
               Order.Append (US.To_String (Each.Location) & " "
                 & US.To_String (Each.Version));
            end loop;
            Sorting.Sort (Order);
            for Line of Order loop
               US.Append (Result.Output, "locked " & Line & LF);
            end loop;
            if Entries.Is_Empty then
               US.Append (Result.Output, "the project needs no remote"
                 & " package" & LF);
            end if;
            if Vendoring then
               US.Append (Result.Output, "vendored"
                 & Natural'Image (Natural (Entries.Length))
                 & (if Natural (Entries.Length) = 1 then " package"
                    else " packages")
                 & " into " & Vendor_Path & LF);
            end if;
         end;
         Result.Trace := Fetching.Trace;
      end Fetch_Project;
   begin
      if Natural (Operands.Length) > 1 then
         Refuse ("fetch takes one project directory, which holds its"
           & " landin.package, or none for the working directory");
      elsif Check and then Update then
         Refuse ("--check writes nothing and --update chooses afresh;"
           & " give one of them");
      else
         Read_Lock;
         if not Misused then
            if Check then
               Check_Project;
            else
               Fetch_Project;
            end if;
         end if;
      end if;

      if Landin.Diagnostics.Count (Found) > 0 then
         Result.Report := US.To_Unbounded_String
           (Landin.Diagnostics.Text.Render (Found, Sources));
         Result.Found := Found;
         for Index in 1 .. Landin.Diagnostics.Count (Found) loop
            declare
               use type Landin.Source.Source_Id;
               Label : constant Landin.Diagnostics.Label :=
                 Landin.Diagnostics.Primary
                   (Landin.Diagnostics.Get (Found, Index));
               Id : constant Landin.Source.Source_Id :=
                 Landin.Diagnostics.Source_Of (Label);
            begin
               if Id /= Landin.Source.No_Source
                 and then Natural (Result.Named.Length) < Natural (Id)
               then
                  for Named in Natural (Result.Named.Length) + 1
                    .. Natural (Id)
                  loop
                     Result.Named.Append (Landin.Source.Name
                       (Sources.Get (Landin.Source.Source_Id (Named))));
                  end loop;
               end if;
               Result.Positions.Append
                 ((if Id /= Landin.Source.No_Source
                     and then Landin.Source.Is_Valid
                       (Sources.Get (Id), Landin.Diagnostics.Span_Of (Label))
                   then Landin.Source.Position_Of
                     (Sources.Get (Id),
                      Landin.Diagnostics.Span_Of (Label).First)
                   else (others => <>)));
            end;
         end loop;
      end if;
      Result.Status :=
        (if Misused then Landin.Driver.Status_Misuse
         elsif Failed or else Landin.Diagnostics.Has_Errors (Found)
         then Landin.Driver.Status_Reported
         else Landin.Driver.Status_Success);
      return Result;
   end Execute;

end Landin.Commands.Fetching;
