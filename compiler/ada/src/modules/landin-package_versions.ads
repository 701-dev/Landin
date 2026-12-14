--  Where a remote package is fetched from, and which version of it a
--  `needs` line asks for, with no host behind them (D6389, D6390).
--
--  A remote package is named by its location, `HOST/OWNER/NAME`, as Go
--  names a module: HOST a lower-case DNS name with a `.` in it, and
--  `OWNER/NAME` the package's own name [1470], which its `landin.package`
--  declares and its modules' imports begin with.  The host says where the
--  package is, never what it is: a source imports `owner/name/...` from
--  wherever it was fetched, and a program holds one package of each name
--  whichever host it came from.
--
--  A version is a release tag, `vMAJOR.MINOR.PATCH` with an optional
--  `-PRERELEASE`, compared as Semantic Versioning 2.0 compares them, or a
--  commit, 40 or 64 lower-case hexadecimal digits.  `landin.package`,
--  `landin.lock` and `refine fetch` read both through this one package.

package Landin.Package_Versions is

   --  The longest location and version a manifest or a lock admits.
   Most_Location : constant := 255;

   --  Why Text is no location, as a refusal says it after "TEXT is no
   --  remote package: ", or "" when it is one.
   function Location_Problem (Text : String) return String;
   function Is_Location (Text : String) return Boolean
     is (Location_Problem (Text) = "");

   --  D6392: whether Name, one segment of a path, is a name Windows
   --  gives a device whatever follows its first `.`: CON, PRN, AUX, NUL,
   --  CONIN$, CONOUT$, COM0-COM9 and LPT0-LPT9, in any case.
   function Is_Windows_Device (Name : String) return Boolean;

   --  A location's host and its package's name, `owner/name`.
   --  Pre: Is_Location.
   function Host_Of (Location : String) return String;
   function Identity (Location : String) return String;

   --  The URL Git fetches a location from: `https://HOST/OWNER/NAME`.
   --  A mirror or a local repository stands in for it through Git's own
   --  `url.BASE.insteadOf` setting.
   function Fetch_URL (Location : String) return String
     is ("https://" & Location);

   --  Why Text is no version, as a refusal says it after "TEXT is no
   --  version: ", or "" when it is one.
   function Version_Problem (Text : String) return String;
   function Is_Version (Text : String) return Boolean
     is (Version_Problem (Text) = "");

   --  Whether Text is a commit as Git names one: 40 or 64 lower-case
   --  hexadecimal digits, SHA-1's or SHA-256's.
   function Is_Commit (Text : String) return Boolean;

   --  A tag's major version, `v1` for `v1.4.2`.  Pre: a tag.
   function Major (Tag : String) return String;

   --  Semantic Versioning's precedence of two tags.  Pre: both tags.
   function Less (Left, Right : String) return Boolean;

   --  Whether Left and Right may name the same package in one program: two
   --  tags of one major, or one commit twice.  Two majors are two
   --  incompatible packages under one name, and a tag and a commit, or
   --  two commits, cannot be ordered, so each is a conflict (D6390).
   function Compatible (Left, Right : String) return Boolean;

   --  Of two compatible versions, the one chosen: the higher tag.
   function Higher (Left, Right : String) return String
     with Pre => Compatible (Left, Right);

   --  Whether Locked, a version a lock holds, serves a need of Needed:
   --  compatible with it and not lower.
   function Satisfies (Locked, Needed : String) return Boolean
     is (Compatible (Locked, Needed)
         and then (Is_Commit (Locked) or else not Less (Locked, Needed)));

end Landin.Package_Versions;
