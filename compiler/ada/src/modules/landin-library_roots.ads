--  The roots of the repository-owned library, one row each (D4238).
--
--  A root is the first segment of a library module's logical path:
--  `core/text` is under `core`.  An import under a root is read from the
--  library alone (D275), the loader lists each root's modules, the
--  availability check scopes them by the root's availability (D267), the
--  import suggestions and the debug adapter recognise them, and
--  `scripts/library_roots.py` reads this table for the scripts that name
--  them.  A new root is one row of Rows, and the compiler, the debug
--  adapter and the scripts follow it; D4238 says what a subject
--  namespace's row promises.

package Landin.Library_Roots is

   --  Where a root's modules are available.
   --  Everywhere: every target, freestanding included: `core`, and a
   --  subject namespace (D4238): `numeric` (D4340) and `strings` (D4800).
   --  Hosted: a target with a hosted system (D267).  Scoped: each module
   --  where Landin.Modules.Availability scopes it, and nowhere when it is
   --  not scoped (D1022).
   type Availability is (Everywhere, Hosted, Scoped);

   type Row is record
      Name      : not null access constant String;
      Available : Availability;
   end record;

   Core_Name     : aliased constant String := "core";
   Hosted_Name   : aliased constant String := "hosted";
   Platform_Name : aliased constant String := "platform";
   Numeric_Name  : aliased constant String := "numeric";
   Strings_Name  : aliased constant String := "strings";

   --  The table, in the order the loader lists the roots and a message
   --  names them.  `scripts/library_roots.py` reads its rows from this
   --  aggregate, a name's constant and an availability a line.
   Rows : constant array (Positive range <>) of Row :=
     [(Core_Name'Access,     Everywhere),
      (Hosted_Name'Access,   Hosted),
      (Platform_Name'Access, Scoped),
      (Numeric_Name'Access,  Everywhere),
      (Strings_Name'Access,  Everywhere)];

   subtype Root_Index is Positive range Rows'First .. Rows'Last;

   function Name (Root : Root_Index) return String
     is (Rows (Root).Name.all);

   function Available (Root : Root_Index) return Availability
     is (Rows (Root).Available);

   --  The root whose name is the first segment of Logical, or 0 when that
   --  segment names none.
   function Root_Of (Logical : String) return Natural;

   --  Whether Logical's first segment is a root: an import of the library.
   function Is_Library_Path (Logical : String) return Boolean
     is (Root_Of (Logical) /= 0);

   --  The roots' names as prose joins them: "core, hosted, platform,
   --  numeric and strings", or with Conjunction "or", "core, hosted,
   --  platform, numeric or strings".
   function Listed (Conjunction : String := "and") return String;

end Landin.Library_Roots;
