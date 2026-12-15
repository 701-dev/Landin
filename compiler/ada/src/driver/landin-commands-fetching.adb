with Ada.Characters.Handling;
with Ada.Containers.Indefinite_Hashed_Sets;
with Ada.Strings.Fixed;
with Ada.Strings.Hash;
with Ada.Strings.Maps;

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
   use type Landin.Platform.Move_Status;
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
     --  Settings over every configuration file's: no hook, file-system
     --  monitor or submodule runs a program, no `ext::` transport runs a
     --  command, and no collection or maintenance is left running in the
     --  cache after Git.
     & " GIT_CONFIG_COUNT=7"
     & " GIT_CONFIG_KEY_0=gc.auto GIT_CONFIG_VALUE_0=0"
     & " GIT_CONFIG_KEY_1=maintenance.auto GIT_CONFIG_VALUE_1=false"
     & " GIT_CONFIG_KEY_2=core.hooksPath GIT_CONFIG_VALUE_2=/dev/null"
     & " GIT_CONFIG_KEY_3=core.fsmonitor GIT_CONFIG_VALUE_3=false"
     & " GIT_CONFIG_KEY_4=submodule.recurse GIT_CONFIG_VALUE_4=false"
     & " GIT_CONFIG_KEY_5=fetch.recurseSubmodules GIT_CONFIG_VALUE_5=false"
     & " GIT_CONFIG_KEY_6=protocol.ext.allow GIT_CONFIG_VALUE_6=never";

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
      --  D6390: the version each location was chosen at in the round
      --  before, at which this round reads it while every need of it this
      --  round is of its major and none higher: a floor, so no round reads
      --  a version a round before raised.  It is not a need: what only an
      --  earlier round's packages needed is forgotten with them.
      Floor_Locations, Floor_Versions : Landin.Platform.Path_List;
      --  This round's choices: each location once, at the highest version
      --  the packages read this round need.
      Round_Locations, Round_Versions : Landin.Platform.Path_List;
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

   --  The object format a commit's name belongs to: SHA-1's 40 digits or
   --  SHA-256's 64.
   function Format_Of (Commit : String) return String
     is (if Commit'Length = 64 then "sha256" else "sha1");

   --  D6394: the location's repository in the cache, made when it is not
   --  there, as a bare repository nothing is checked out of, in the object
   --  format Format names, or the one the server's refs are named in when
   --  Format is "" (Tag the ref asked for).  A directory there that Git
   --  does not take for a repository, as an interrupted fetch can leave,
   --  is made again.
   procedure Open_Repository
     (Source  : in out Fetch_Source;
      Location : String;
      Format : String;
      Tag : String;
      Repository : out US.Unbounded_String;
      Problem : out US.Unbounded_String);
   procedure Open_Repository
     (Source  : in out Fetch_Source;
      Location : String;
      Format : String;
      Tag : String;
      Repository : out US.Unbounded_String;
      Problem : out US.Unbounded_String)
   is
      Host : Landin.Platform.Filesystem'Class renames Source.Host.all;
      Path : constant String :=
        L.Repository_Directory (US.To_String (Source.Cache), Location);
      Result : Landin.Platform.Tool_Result;
      Ok : Boolean;
      Removed : Landin.Platform.Remove_Status;
      Chosen : US.Unbounded_String := US.To_Unbounded_String (Format);
   begin
      Problem := US.Null_Unbounded_String;
      Repository := US.To_Unbounded_String (Path);
      if Host.Is_Directory (Path) then
         Git_Run (Source, Args ("--git-dir=" & Path, "rev-parse",
                                 "--show-object-format"), Result, Ok);
         if Ok then
            declare
               Held : constant String :=
                 Trimmed (US.To_String (Result.Output));
            begin
               if Format /= "" and then Held /= Format then
                  Problem := US.To_Unbounded_String
                    ("the cache's repository " & Path & " holds " & Held
                     & " objects, and a " & Format & " commit is asked"
                     & " of it; one repository holds one object format,"
                     & " so the version names a commit of another"
                     & " repository, or the cache's is out of date:"
                     & " remove " & Path & " and fetch again");
               end if;
               return;
            end;
         end if;
         --  Not a repository: what an interrupted fetch left.
         Host.Remove_Tree (Path, Removed);
      end if;
      if US.Length (Chosen) = 0 then
         Git_Run (Source, Args ("ls-remote", "--refs",
                                 PV.Fetch_URL (Location),
                                 "refs/tags/" & Tag), Result, Ok);
         if not Ok then
            Problem := US.To_Unbounded_String
              ("Git could not list the tags of " & PV.Fetch_URL (Location)
               & ": " & Said (US.To_String (Result.Error_Output)));
            return;
         end if;
         declare
            Listed : constant String := Trimmed (US.To_String (Result.Output));
            Tab : constant Natural := Ada.Strings.Fixed.Index
              (Listed, [1 => ASCII.HT]);
         begin
            if Tab = 0 then
               Problem := US.To_Unbounded_String
                 (PV.Fetch_URL (Location) & " has no tag " & Tag);
               return;
            end if;
            Chosen := US.To_Unbounded_String
              (Format_Of (Listed (Listed'First .. Tab - 1)));
         end;
      end if;
      if Host.Exists (Path) or else Host.Is_Link (Path) then
         Problem := US.To_Unbounded_String
           ("cannot remove " & Path & ", which is no repository Git reads;"
            & " remove it and fetch again");
         return;
      end if;
      Make_Directories (Host, Path);
      Git_Run (Source, Args ("init", "--bare", "--quiet", "--template=",
                              "--object-format=" & US.To_String (Chosen),
                              Path), Result, Ok);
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
      Open_Repository (Source, Location, "", Tag, Repository, Problem);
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
      Open_Repository (Source, Location, Format_Of (Commit), "", Repository,
                       Problem);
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
      Chosen : Natural := Index (Source.Round_Locations, Location);
      Floor : constant Natural := Index (Source.Floor_Locations, Location);
      Read : constant Natural := Index (Source.Read_Locations, Location);
   begin
      Directory := US.Null_Unbounded_String;
      Code := DC.Fetch_Failed;
      Wanted (Source, Location, Version, Want, Problem);
      if Problem /= US.Null_Unbounded_String then
         return;
      end if;
      if Chosen = 0 then
         Source.Round_Locations.Append (Location);
         Source.Round_Versions.Append (US.To_String (Want));
         Chosen := Natural (Source.Round_Locations.Length);
      elsif not PV.Compatible (Source.Round_Versions (Chosen),
                               US.To_String (Want))
      then
         --  A conflict among the packages read this round; a round that
         --  then changes a version reads them again, and only the round
         --  that changes none reports it.
         Code := DC.Package_Unresolved;
         Problem := US.To_Unbounded_String
           (Location & " is needed at " & Version & " here and at "
            & Source.Round_Versions (Chosen) & " by another package; a"
            & " program holds one version of each package [1470], and"
            & (if PV.Is_Commit (Version)
                 or else PV.Is_Commit (Source.Round_Versions (Chosen))
               then " a commit stands for no other version"
               else " two major versions are two packages of one name")
            & ": make the needs lines agree, or choose one with an instead"
            & " line in the project's landin.package");
         return;
      else
         Source.Round_Versions.Replace_Element
           (Chosen, PV.Higher (Source.Round_Versions (Chosen),
                               US.To_String (Want)));
      end if;
      if Read /= 0 then
         Directory := US.To_Unbounded_String (Source.Read_Trees (Read));
         return;
      end if;
      declare
         --  Read at the floor when this round needs it no higher, so no
         --  round reads a version below one the round before chose; the
         --  choice stays what this round needs, and a package read above
         --  it is read again at it in the next round.
         Needed : constant String := Source.Round_Versions (Chosen);
         Picked : constant String :=
           (if Floor /= 0
              and then PV.Compatible (Source.Floor_Versions (Floor), Needed)
            then PV.Higher (Source.Floor_Versions (Floor), Needed)
            else Needed);
         Tree, Commit, Sum : US.Unbounded_String;
      begin
         Obtain (Source, Location, Picked, Tree, Commit, Sum, Problem);
         if Problem /= US.Null_Unbounded_String then
            return;
         end if;
         Source.Read_Locations.Append (Location);
         Source.Read_Versions.Append (Picked);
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
   --  deep: hosts, owners and names no entry of Entries has, and any
   --  entry that is not a directory where one belongs, whatever its kind.
   --  Problem says which directory could not be listed.
   procedure Stale
     (Host : Landin.Platform.Filesystem'Class; Project : String;
      Entries : L.Entry_Vectors.Vector;
      Result : out Landin.Platform.Path_List;
      Problem : out US.Unbounded_String);
   procedure Stale
     (Host : Landin.Platform.Filesystem'Class; Project : String;
      Entries : L.Entry_Vectors.Vector;
      Result : out Landin.Platform.Path_List;
      Problem : out US.Unbounded_String)
   is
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
         Host.List_Every_Entry (Path, Entries_Here, Status);
         if Status /= Landin.Platform.List_Ok then
            if Problem = US.Null_Unbounded_String then
               Problem := US.To_Unbounded_String (Path & " cannot be listed");
            end if;
            return;
         end if;
         for Name of Entries_Here loop
            declare
               Next : constant String :=
                 (if Below = "" then Name else Below & "/" & Name);
               Full : constant String :=
                 M.Joined (Project, L.Vendor_Name & "/" & Next);
            begin
               if Depth = 1 and then Name = L.Marker_Name
                 and then Host.Is_Regular_File (Full)
               then
                  null;
               elsif not Held (Next) or else Host.Is_Link (Full)
                 or else not Host.Is_Directory (Full)
               then
                  Result.Append (Next);
               elsif Depth < 3 then
                  Visit (Next, Depth + 1);
               end if;
            end;
         end loop;
      end Visit;
   begin
      Result.Clear;
      Problem := US.Null_Unbounded_String;
      Visit ("", 1);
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
      Built_For : String;
      Held      : Boolean := False) return Landin.Driver.Outcome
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
         if Vendor and then not Locked.Vendored then
            Refuse ("the project in " & Directory & " has no vendor/ that"
              & " refine fetch --vendor wrote, holding its "
              & L.Marker_Name & ", to check; refine fetch --vendor writes"
              & " it");
            return;
         end if;
         M.Load (Host, Directory, Locked, Sources, Found, Project, Status,
                 Problem);
         if Status = M.Missing then
            Refuse (US.To_String (Problem));
            return;
         elsif Status = M.Refused or else not Valid then
            Failed := True;
            return;
         elsif Locked.Vendored and then Locked.Vendor_Fault /= "" then
            Refuse_At (DC.Fetched_Unverified, Locked.Lock_Source,
              Landin.Source.Empty_Span, US.To_String (Locked.Vendor_Fault)
              & "; refine fetch --vendor writes it again");
         end if;
         if not Present then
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
            declare
               Extras : Landin.Platform.Path_List;
               Unlisted : US.Unbounded_String;
            begin
               Stale (Host, Directory, Kept, Extras, Unlisted);
               if Unlisted /= US.Null_Unbounded_String then
                  Refuse_At (DC.Fetched_Unverified, Locked.Lock_Source,
                    Landin.Source.Empty_Span, US.To_String (Unlisted)
                    & ", so what vendor/ holds cannot be checked; refine"
                    & " fetch --vendor writes it again");
               end if;
               for Extra of Extras loop
                  Refuse_At (DC.Fetched_Unverified, Locked.Lock_Source,
                    Landin.Source.Empty_Span,
                    M.Joined (Vendor_Path, Extra) & " is no package "
                    & L.Lock_Name & " holds; vendor/ holds what refine fetch"
                    & " --vendor wrote and nothing else, and refine fetch"
                    & " --vendor takes it out");
               end loop;
            end;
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
         --  D6397: a vendor/ without its marker is the project's own.
         Fetching.Vendored := L.Is_Vendored (Host, Directory);
         --  A marker refine did not write lets nothing replace vendor/.
         if Fetching.Vendored
           and then L.Vendor_Problem (Host, Directory, "") /= ""
         then
            Refuse (L.Vendor_Problem (Host, Directory, "")
              & "; refine fetch replaces only a vendor/ it wrote: move"
              & " vendor/ away, or remove the marker if vendor/ is the"
              & " project's own");
            return;
         end if;
         Vendoring := Vendor or else Fetching.Vendored;
         if Vendor and then not Fetching.Vendored
           and then (Host.Exists (Vendor_Path)
                     or else Host.Is_Link (Vendor_Path))
         then
            Refuse (Vendor_Path & " is there and holds no " & L.Marker_Name
              & ", so refine fetch --vendor did not write it, and it writes"
              & " only a vendor/ of its own: move that directory away, or"
              & " fetch without --vendor");
            return;
         end if;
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
            Fetching.Round_Locations.Clear;
            Fetching.Round_Versions.Clear;
            M.Load (Host, Directory, Fetching, Sources, Found, Project,
                    Status, Problem);
            if Status = M.Missing then
               Refuse (US.To_String (Problem));
               return;
            end if;
            declare
               Changed : Boolean := False;
            begin
               --  A version raised after its package was read this round
               --  is read again in the next, from the floor this round
               --  leaves; a round that raises none read every package at
               --  the version it chose, and the next would read the same.
               for Index in 1 .. Natural (Fetching.Read_Locations.Length) loop
                  if Fetching.Round_Versions
                       (Index_Of_Seen (Fetching.Round_Locations,
                                       Fetching.Read_Locations (Index)))
                     /= Fetching.Read_Versions (Index)
                  then
                     Changed := True;
                  end if;
               end loop;
               Fetching.Floor_Locations := Fetching.Round_Locations;
               Fetching.Floor_Versions := Fetching.Round_Versions;
               exit when not Changed;
               if Round = Most_Rounds then
                  Refuse ("the versions the project's packages need did not"
                    & " settle in" & Natural'Image (Most_Rounds) & " rounds:"
                    & " a version chosen only because another raised it"
                    & " needs what lowers it again; make the needs lines"
                    & " agree, or choose with an instead line in the"
                    & " project's landin.package");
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

         --  D6391, D6397: what changes is staged in the project's .landin/
         --  first, then given its name by renaming, so nothing is written
         --  through a link or another name of a file.  One fetch at a time
         --  holds .landin/ while it decides, stages and renames; vendor/ is
         --  renamed before landin.lock, and a rename that fails puts back
         --  what was renamed before it, so a failure leaves landin.lock and
         --  vendor/ as they were.
         declare
            Text : constant String := L.Render (Entries);
            Private_Place : constant String := M.Joined (Directory, ".landin");
            Staged_Vendor : constant String :=
              M.Joined (Private_Place, "vendor.new");
            Old_Vendor : constant String :=
              M.Joined (Private_Place, "vendor.old");
            Staged_Lock : constant String :=
              M.Joined (Private_Place, L.Lock_Name & ".new");
            Might_Write_Lock : constant Boolean :=
              Present or else not Entries.Is_Empty;
            Write_Lock : Boolean := False;
            Restage : Boolean := False;
            Made : Landin.Platform.Write_Status;
            Removed : Landin.Platform.Remove_Status;
            Moved : Landin.Platform.Move_Status;
            Why : US.Unbounded_String;

            --  Path removed, and gone; otherwise refused.
            function Cleared (Path : String) return Boolean;
            function Cleared (Path : String) return Boolean is
            begin
               if Host.Is_Directory (Path) and then not Host.Is_Link (Path)
               then
                  Host.Remove_Tree (Path, Removed);
               else
                  Host.Remove_File (Path, Removed);
               end if;
               if Host.Exists (Path) or else Host.Is_Link (Path) then
                  Refuse ("cannot remove " & Path & ", which an earlier"
                    & " fetch left; remove it and fetch again");
                  return False;
               end if;
               return True;
            end Cleared;

            --  Whether landin.lock on disk is other than Text, read again
            --  now that .landin/ is held.
            function Lock_Differs return Boolean;
            function Lock_Differs return Boolean is
               Now : US.Unbounded_String;
               Read : Landin.Platform.Read_Status;
            begin
               if not Host.Exists (Lock_Path) then
                  return not Entries.Is_Empty;
               end if;
               Host.Read_File (Lock_Path, Now, Read);
               return Read /= Landin.Platform.Read_Ok
                 or else US.To_String (Now) /= Text;
            end Lock_Differs;

            --  Up to date when it was written for this lock, holds nothing
            --  else, and served every tree, verified.
            function Vendor_Stale return Boolean;
            function Vendor_Stale return Boolean is
               Extras : Landin.Platform.Path_List;
               Unlisted : US.Unbounded_String;
            begin
               if not L.Is_Vendored (Host, Directory)
                 or else L.Vendor_Problem (Host, Directory, Text) /= ""
               then
                  return True;
               end if;
               Stale (Host, Directory, Entries, Extras, Unlisted);
               if Unlisted /= US.Null_Unbounded_String
                 or else not Extras.Is_Empty
               then
                  return True;
               end if;
               for Index in 1 .. Natural (Entries.Length) loop
                  if Fetching.Read_Trees (Index)
                    /= L.Vendor_Directory
                      (Directory, US.To_String (Entries (Index).Location))
                  then
                     return True;
                  end if;
               end loop;
               return False;
            end Vendor_Stale;

            --  Stage what changed and rename it into place, or refuse.
            procedure Publish;
            procedure Publish is
               Had_Vendor : constant Boolean := Host.Exists (Vendor_Path);
            begin
               Write_Lock := Might_Write_Lock and then Lock_Differs;
               Restage := Vendoring and then Vendor_Stale;
               if Vendoring
                 and then (Host.Is_Link (Vendor_Path)
                           or else (Restage and then Had_Vendor
                                    and then (not L.Is_Vendored
                                                (Host, Directory)
                                              or else L.Vendor_Problem
                                                (Host, Directory, "")
                                                /= "")))
               then
                  Refuse (Vendor_Path & " changed while refine fetch held"
                    & " it, or is a link; vendor/ is a directory of the"
                    & " project's own, which refine fetch --vendor writes");
                  return;
               end if;
               if Restage then
                  if not Cleared (Staged_Vendor) then
                     return;
                  end if;
                  Host.Make_Directory (Staged_Vendor, Made);
                  if Made /= Landin.Platform.Write_Ok then
                     Refuse ("cannot make " & Staged_Vendor);
                     return;
                  end if;
                  for Index in 1 .. Natural (Entries.Length) loop
                     declare
                        Location : constant String :=
                          US.To_String (Entries (Index).Location);
                        Target : constant String :=
                          M.Joined (Staged_Vendor, Location);
                     begin
                        Make_Directories (Host, Target);
                        Copy_Tree (Host, Fetching.Read_Trees (Index), Target,
                                   Why);
                        if Why /= US.Null_Unbounded_String
                          or else not Verifies
                            (Host, Target, US.To_String (Entries (Index).Sum))
                        then
                           Refuse ("cannot write " & Target & " whole"
                             & (if Why = US.Null_Unbounded_String then ""
                                else ": " & US.To_String (Why))
                             & "; " & L.Lock_Name & " and vendor/ are as"
                             & " they were");
                           return;
                        end if;
                     end;
                  end loop;
                  Host.Write_File
                    (M.Joined (Staged_Vendor, L.Marker_Name),
                     L.Marker_Text (Text), Made, Why);
                  if Made /= Landin.Platform.Write_Ok then
                     Refuse ("cannot write " & M.Joined
                       (Staged_Vendor, L.Marker_Name) & ": "
                       & US.To_String (Why));
                     return;
                  end if;
                  if not Cleared (Old_Vendor) then
                     return;
                  end if;
               end if;
               if Write_Lock then
                  if not Cleared (Staged_Lock) then
                     return;
                  end if;
                  Host.Write_File (Staged_Lock, Text, Made, Why);
                  if Made /= Landin.Platform.Write_Ok then
                     Refuse ("cannot write " & Staged_Lock & ": "
                       & US.To_String (Why) & "; " & L.Lock_Name
                       & " and vendor/ are as they were");
                     return;
                  end if;
               end if;

               --  Everything is staged; the renames follow.
               if Restage then
                  if Had_Vendor then
                     Host.Rename (Vendor_Path, Old_Vendor, Moved, Why);
                     if Moved /= Landin.Platform.Moved then
                        Refuse ("cannot move " & Vendor_Path & " aside to "
                          & Old_Vendor & ": " & US.To_String (Why) & "; "
                          & L.Lock_Name & " and vendor/ are as they were");
                        return;
                     end if;
                  end if;
                  Host.Rename (Staged_Vendor, Vendor_Path, Moved, Why);
                  if Moved /= Landin.Platform.Moved then
                     declare
                        Reason : constant String := US.To_String (Why);
                     begin
                        if Had_Vendor then
                           Host.Rename (Old_Vendor, Vendor_Path, Moved, Why);
                        end if;
                        Refuse ("cannot rename " & Staged_Vendor & " to "
                          & Vendor_Path & ": " & Reason & "; "
                          & (if Moved = Landin.Platform.Moved
                               or else not Had_Vendor
                             then L.Lock_Name & " and vendor/ are as they"
                               & " were"
                             else "the vendor/ that was is " & Old_Vendor
                               & ", and cannot be put back: "
                               & US.To_String (Why)));
                     end;
                     return;
                  end if;
               end if;
               if Write_Lock then
                  Host.Rename (Staged_Lock, Lock_Path, Moved, Why);
                  if Moved /= Landin.Platform.Moved then
                     declare
                        Reason : constant String := US.To_String (Why);
                        Back : Boolean := True;
                     begin
                        if Restage then
                           Host.Rename (Vendor_Path, Staged_Vendor, Moved,
                                        Why);
                           Back := Moved = Landin.Platform.Moved;
                           if Back and then Had_Vendor then
                              Host.Rename (Old_Vendor, Vendor_Path, Moved,
                                           Why);
                              Back := Moved = Landin.Platform.Moved;
                           end if;
                        end if;
                        Refuse ("cannot write " & Lock_Path & ": " & Reason
                          & "; "
                          & (if Back
                             then "it and vendor/ are as they were"
                             else "it is as it was, but vendor/ cannot be"
                               & " put back (" & US.To_String (Why)
                               & "): the vendor/ that was is "
                               & Old_Vendor));
                     end;
                     return;
                  end if;
               end if;
               if Restage and then Had_Vendor then
                  Host.Remove_Tree (Old_Vendor, Removed);
               end if;
            end Publish;
         begin
            if not (Vendoring or else Might_Write_Lock) then
               null;
            elsif Free_Of_Links (Host, Directory, ".landin") /= "" then
               Refuse (Free_Of_Links (Host, Directory, ".landin")
                 & " is a link; refine fetch stages what it writes in the"
                 & " project's own .landin/");
               return;
            else
               Host.Make_Directory (Private_Place, Made);
               if Made /= Landin.Platform.Write_Ok then
                  Refuse ("cannot make " & Private_Place);
                  return;
               end if;
               Publish;
               if Misused or else Failed then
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
         --  D6397: a fetch holds the project's .landin/ from before it
         --  reads the lock and vendor/ until it has renamed what it wrote,
         --  so a fetch queued behind another reads what that one left.
         declare
            Private_Place : constant String := M.Joined (Directory, ".landin");
            Made : Landin.Platform.Write_Status;
            Hold : Integer := -1;
         begin
            if not Check and then not Held
              and then Host.Exists (M.Joined (Directory, "landin.package"))
              and then not Host.Is_Directory
                (M.Joined (Directory, "landin.package"))
            then
               if Free_Of_Links (Host, Directory, ".landin") /= "" then
                  Refuse (Free_Of_Links (Host, Directory, ".landin")
                    & " is a link; refine fetch stages what it writes in"
                    & " the project's own .landin/");
               else
                  Host.Make_Directory (Private_Place, Made);
                  if Made /= Landin.Platform.Write_Ok then
                     Refuse ("cannot make " & Private_Place);
                  else
                     Host.Lock_Output
                       (M.Joined (Private_Place, Hold_Name), Hold);
                     if Hold < 0 then
                        Refuse ("cannot hold " & Private_Place & ", where"
                          & " refine fetch stages what it writes, against"
                          & " another fetch");
                     end if;
                  end if;
               end if;
            end if;
            if not Misused then
               Read_Lock;
            end if;
            if not Misused then
               if Check then
                  Check_Project;
               else
                  Fetch_Project;
               end if;
            end if;
            if Hold >= 0 then
               Host.Unlock_Output (Hold);
            end if;
         end;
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

   procedure Newest_Release
     (Location  : String;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Version   : out US.Unbounded_String;
      Problem   : out US.Unbounded_String)
   is
      Listed : Landin.Platform.Tool_Result;
      First : Positive := 1;
   begin
      Version := US.Null_Unbounded_String;
      Problem := US.Null_Unbounded_String;
      if not Tools.Available (Git) then
         Problem := US.To_Unbounded_String
           ("refine add asks Git for the newest release, and no git is on"
            & " PATH; install Git, or name the version: refine add "
            & Location & " v1.2.3");
         return;
      end if;
      begin
         Tools.Run_In_Environment
           (Git, Args ("ls-remote", "--tags", "--refs",
                       PV.Fetch_URL (Location)),
            Git_Environment, Listed, Landin.Platform.Output_Only);
      exception
         when Failure : External_Tool_Failed =>
            Problem := US.To_Unbounded_String
              ("Git could not be run: "
               & Landin.Platform.Tool_Failure_Reason (Tools, Failure));
            return;
      end;
      if Listed.Ended /= Landin.Platform.Exited
        or else Listed.Exit_Code /= 0
      then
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
               if Tag /= "" and then PV.Is_Version (Tag)
                 and then not PV.Is_Commit (Tag)
                 and then Ada.Strings.Fixed.Index (Tag, "-") = 0
                 and then (Version = US.Null_Unbounded_String
                           or else PV.Less (US.To_String (Version), Tag))
               then
                  Version := US.To_Unbounded_String (Tag);
               end if;
            end;
            First := Last + 1;
         end;
      end loop;
      if Version = US.Null_Unbounded_String then
         Problem := US.To_Unbounded_String
           (PV.Fetch_URL (Location) & " has no release tag,"
            & " vMAJOR.MINOR.PATCH; name the version or the commit to"
            & " need: refine add " & Location & " VERSION");
      end if;
   end Newest_Release;

end Landin.Commands.Fetching;
