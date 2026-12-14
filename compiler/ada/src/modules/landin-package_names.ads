--  A package's name and a mapped root's text, with no host behind them.
--
--  A package is named `owner/name` [1470]: two import segments [1420],
--  the first neither one of the library's roots nor `landin`, whose
--  modules come from the compiler alone [1480] [1560].  A root written
--  `owner/name=DIR` is mapped (D6370): DIR is that package's directory,
--  and it serves the imports of `owner/name` and the paths below it and
--  nothing else.  Any other root is a directory searched for every
--  import, as before.  `landin.package`, `refine build`, `refine test`
--  and the loader read both through this one package.

package Landin.Package_Names is

   --  Whether Text is an import path [1420]: segments of a lower-case
   --  letter followed by lower-case letters, digits and `_`, joined by
   --  single `/`s.
   function Is_Import_Path (Text : String) return Boolean;

   --  Whether Text names a package: an import path of exactly two
   --  segments whose first is no library root and not `landin`.
   function Is_Package_Name (Text : String) return Boolean;

   --  Why Text names no package, as a refusal says it after "NAME is no
   --  package name: ", or "" when it names one.
   function Package_Name_Problem (Text : String) return String;

   --  Whether a root's text is mapped: an `=` whose text before it is an
   --  import path.  A directory whose name holds `=` is written with `./`
   --  in front, which no import path begins with.
   function Is_Mapped_Root (Root : String) return Boolean;

   --  A mapped root's package, the text before its first `=`, and its
   --  directory, the text after it; for a plain root "" and the root.
   function Root_Package (Root : String) return String;
   function Root_Directory (Root : String) return String;

   --  Whether the root serves Logical: a plain root serves every import,
   --  a mapped one its package and the paths below it.
   function Serves (Root : String; Logical : String) return Boolean;

   --  Logical's path below a mapped root's package: "" for the package
   --  itself, `x/y` for `owner/name/x/y`.  Pre: Serves.
   function Below_Package (Root : String; Logical : String) return String;

end Landin.Package_Names;
