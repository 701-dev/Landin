with Ada.Strings.Fixed;
with Ada.Strings.Unbounded;

package body Landin.Modules.Removed is

   use Ada.Strings.Unbounded;

   function "+" (Item : String) return Unbounded_String
     renames To_Unbounded_String;

   type Entry_Row is record
      Module     : Unbounded_String;
      Owner      : Unbounded_String;  --  a field's type or concept
      Name       : Unbounded_String;
      New_Module : Unbounded_String;
      New_Name   : Unbounded_String;
      How        : Rewrite;
      Decision   : Unbounded_String;
      Advice     : Unbounded_String;  --  By_Hand: what to write
   end record;

   function R
     (Module, Name, New_Module, New_Name, Decision : String;
      How : Rewrite := Rename) return Entry_Row
   is (Module => +Module, Owner => Null_Unbounded_String, Name => +Name,
       New_Module => +New_Module, New_Name => +New_Name, How => How,
       Decision => +Decision, Advice => Null_Unbounded_String);

   --  A rename whose note is Advice rather than "old is new".
   function A
     (Module, Name, New_Module, New_Name, Decision, Advice : String)
      return Entry_Row
   is (Module => +Module, Owner => Null_Unbounded_String, Name => +Name,
       New_Module => +New_Module, New_Name => +New_Name, How => Rename,
       Decision => +Decision, Advice => +Advice);

   function H (Module, Name, Decision, Advice : String) return Entry_Row
   is (Module => +Module, Owner => Null_Unbounded_String, Name => +Name,
       New_Module => Null_Unbounded_String,
       New_Name => Null_Unbounded_String, How => By_Hand,
       Decision => +Decision, Advice => +Advice);

   function F
     (Module, Owner, Name, New_Name, Decision : String) return Entry_Row
   is (Module => +Module, Owner => +Owner, Name => +Name,
       New_Module => +Module, New_Name => +New_Name, How => Rename,
       Decision => +Decision, Advice => Null_Unbounded_String);

   --  A member of `compiler` in place of a module's routine (D4280).
   function C (Module, Name, Member, Decision : String) return Entry_Row
   is (Module => +Module, Owner => Null_Unbounded_String, Name => +Name,
       New_Module => Null_Unbounded_String, New_Name => +Member,
       How => Compiler_Member, Decision => +Decision,
       Advice => Null_Unbounded_String);

   --  R20's breaking list, by its sections, a module's members first.
   --  The first is how a capability is received (D1954): D2128 renamed
   --  the one reorder that left old calls well typed.
   Members : constant array (Positive range <>) of Entry_Row :=
     [R ("core/mem", "transfer_prefix", "core/mem", "copy_prefix",
         "D2128", Swap_First),
      --  Layers (D2008)
      R ("platform/posix", "internet_address", "hosted/system",
         "internet_address", "D2008"),
      R ("platform/posix", "address_of", "hosted/system", "address_of",
         "D2008"),
      R ("platform/posix", "reason", "hosted/system", "reason", "D2008"),
      --  Absence (D2028)
      R ("core/map", "missing", "core/mem", "not_found", "D2028"),
      R ("core/tree", "no_such_node", "core/mem", "not_found", "D2028"),
      R ("core/io", "not_found", "core/mem", "not_found", "D2028"),
      R ("core/text", "not_found", "core/mem", "not_found", "D2028"),
      R ("core/io", "no_argument", "core/mem", "not_found", "D2028"),
      R ("core/io", "no_variable", "core/mem", "not_found", "D2028"),
      R ("platform/posix", "no_account", "core/mem", "not_found", "D2028"),
      R ("platform/posix", "no_symbol", "core/mem", "not_found", "D2028"),
      R ("core/text", "past_end", "core/mem", "out_of_bounds", "D2028"),
      --  Running out of room (D2029)
      R ("core/mem", "full", "core/mem", "out_of_memory", "D2029"),
      R ("core/text", "no_space", "core/mem", "out_of_memory", "D2029"),
      R ("core/io", "line_too_long", "core/mem", "out_of_memory", "D2029"),
      --  The end of an iteration (D2030)
      H ("core/map", "end_of_entries", "D2030",
         "`map.next_entry` no longer fails at the end of the walk; ask"
         & " `map.at_end(value, position)` before taking the next entry,"
         & " or walk the map with `for entry in value`"),
      R ("core/text", "done", "core/text", "utf8_at_end", "D2030"),
      --  A length (D2031)
      R ("core/io", "argument_count", "core/io", "arguments_length",
         "D2031"),
      R ("core/io", "variable_count", "core/io", "variables_length",
         "D2031"),
      R ("core/io", "pending", "core/io", "buffered_length", "D2031"),
      R ("core/arena", "used", "core/arena", "length", "D2031"),
      R ("core/text", "width", "core/text", "scalar_length", "D2031"),
      R ("core/tree", "count_leaves", "core/tree", "leaves", "D2031",
         Leaves_Of),
      --  Giving storage back, and closing (D2032)
      R ("core/mem", "free", "core/mem", "release", "D2032"),
      R ("core/mem", "new", "core/mem", "allocate_item", "D2032"),
      R ("core/mem", "delete", "core/mem", "release_item", "D2032"),
      R ("core/mem", "new_bytes", "core/mem", "allocate_bytes", "D2032"),
      R ("core/mem", "delete_bytes", "core/mem", "release_bytes", "D2032"),
      R ("core/mem", "dispose", "core/mem", "detach", "D2032"),
      R ("core/arena", "reset", "core/arena", "release", "D2032"),
      R ("core/net", "close_socket", "core/net", "close", "D2032"),
      --  `host` (D2033)
      R ("core/text", "host_string", "core/text", "os_string", "D2033"),
      R ("core/text", "host_over", "core/text", "os_string_over", "D2033"),
      R ("core/text", "host_bytes", "core/text", "os_string_bytes",
         "D2033"),
      R ("core/text", "host_equal", "core/text", "os_string_equal",
         "D2033"),
      R ("core/text", "from_host", "core/text", "from_os_string", "D2033"),
      R ("core/text", "append_host", "core/text", "append_os_string",
         "D2033"),
      R ("core/text", "host_variable", "core/text", "os_variable", "D2033"),
      --  Names with one meaning each (D2034)
      R ("core/io", "argument_at", "core/io", "argument", "D2034"),
      R ("core/io", "variable_at", "core/io", "variable", "D2034"),
      R ("core/fibre", "space", "core/fibre", "record", "D2034"),
      R ("core/map", "cursor", "core/map", "position", "D2034"),
      R ("core/text", "cursor", "core/text", "from_offset", "D2034"),
      --  Concepts (D2050)
      H ("core/io", "writer_of", "D2050",
         "an `any io.world` converts to `any io.writer`; pass the world"
         & " itself where a writer is wanted"),
      H ("core/io", "lent_writer", "D2050",
         "an `any io.world` converts to `any io.writer`; pass the world"
         & " itself where a writer is wanted"),
      --  Words from their atoms (D4280): an atom's phrase is the summary
      --  of its doc comment, so no module words a failure.
      C ("core/args", "words", "summary", "D4280"),
      C ("strings/regex", "words", "summary", "D4280"),
      C ("platform/posix", "words", "summary", "D4280"),
      C ("hosted/system", "words", "summary", "D4280"),
      H ("hosted/system", "reason", "D4280",
         "name the set a value may hold, `problem: type = posix.errno |"
         & " mem.not_found`, or make the routine generic over it,"
         & " `(failure_type: type, problem: failure_type)`; an errno and a"
         & " library failure are worded alike by `compiler.summary`"),
      --  No core module in a cycle (D5061): the readers of digits into
      --  limbs fail `text.invalid_number`, so they moved up to `core/big`
      --  and the limbs import no `core/text`, which imports them.
      R ("core/big/limbs", "read_decimal", "core/big", "read_decimal",
         "D5061"),
      R ("core/big/limbs", "read_hex", "core/big", "read_hex", "D5061")];

   --  Fields of a library type, and entries of a library concept.
   Fields : constant array (Positive range <>) of Entry_Row :=
     [F ("core/io", "line", "finished", "at_end", "D2030"),
      F ("core/io", "directory", "finished", "at_end", "D2030"),
      F ("core/io", "directory", "cursor", "consumed", "D2034"),
      F ("core/io", "process", "argument_count", "arguments_length",
         "D2031"),
      F ("core/io", "environment", "variable_count", "variables_length",
         "D2031"),
      F ("core/io", "environment", "variable_at", "variable", "D2034"),
      F ("core/net", "network", "close_socket", "close", "D2032")];

   --  Parameters a routine kept and the list renamed, by the routine, and
   --  the label a call wrote: D2034's `entries`, now `fibres`.
   Labels : constant array (Positive range <>) of Entry_Row :=
     [F ("core/fibre/stacks", "round_over", "entries", "fibres", "D2034"),
      F ("hosted/events", "over", "entries", "fibres", "D2034")];

   --  A type the list moved whose old name now means something that is no
   --  type (D2008, D2033): the record `io.variable` was is
   --  `text.os_variable`, and `io.variable` is the routine that lends one.
   Types : constant array (Positive range <>) of Entry_Row :=
     [1 => A ("core/io", "variable", "core/text", "os_variable", "D2033",
              "the record of an environment variable is `text.os_variable`;"
              & " `io.variable` lends the variable at an index")];

   --  D2180: the routines and the entry D1954 reordered under their own
   --  names, as R20's breaking list gives them.  Each letter is the kind
   --  of value at a moved position, in the old order: S a struct, L a
   --  slice or an array lent as one, E an erased `any` value and I an
   --  integer.  Goes gives the new place of each old position.
   type Order_Row is record
      Module   : Unbounded_String;
      Owner    : Unbounded_String;
      Name     : Unbounded_String;
      Shapes   : Unbounded_String;
      Goes     : Unbounded_String;
      Decision : Unbounded_String;
      Advice   : Unbounded_String;
   end record;

   function O (Module, Owner, Name, Shapes, Goes, Decision, Advice : String)
      return Order_Row
   is (Module => +Module, Owner => +Owner, Name => +Name,
       Shapes => +Shapes, Goes => +Goes, Decision => +Decision,
       Advice => +Advice);

   Orders : constant array (Positive range <>) of Order_Row :=
     [O ("core/mem", "", "transfer", "SIS", "231", "D1954",
         "`mem.transfer` takes the target first, then the source and the"
         & " index, as `mem.copy` takes `into` first"),
      O ("core/random", "", "shuffle", "SL", "21", "D1954",
         "`random.shuffle` takes the values first and the generator"
         & " second"),
      O ("core/fibre/stacks", "", "round_over", "LE", "21", "D1954",
         "`stacks.round_over` takes the state, then `when_idle`, then the"
         & " fibres; a capability comes before the inputs"),
      O ("core/io/fake", "", "network_over_turns", "LE", "21", "D1954",
         "`fake.network_over_turns` takes the state, then `runs`, then the"
         & " sockets; a capability comes before the inputs"),
      O ("core/io", "file_system", "make_temporary", "SEL", "213", "D1954",
         "`make_temporary` of `io.file_system` takes `names` before"
         & " `directory`, then `into`; a capability comes before the inputs")];

   --  D4239: modules moved whole.  The first two left `core` in
   --  19b8d3e43 (D267's split of the hosted and platform layers) after
   --  releases 0.2.0 to 0.2.7 had shipped them, and were not changed in
   --  the move; each later move adds its own.
   type Move_Row is record
      Old_Path : Unbounded_String;
      New_Path : Unbounded_String;
      Decision : Unbounded_String;
      Why      : Unbounded_String;
   end record;

   function M (Old_Path, New_Path, Decision, Why : String) return Move_Row
   is (Old_Path => +Old_Path, New_Path => +New_Path, Decision => +Decision,
       Why => +Why);

   --  D4340: the numerical methods, and the complex and fractional
   --  numbers they are written over, left `core` for a namespace of their
   --  own, available wherever `core` is.
   Numeric : constant String :=
     "the numerical libraries are a subject of their own, `numeric`,"
     & " available wherever `core` is";

   --  D4800: Unicode, the encodings, the locales and the patterns left
   --  `core` for a namespace of their own, available wherever `core` is.
   Strings : constant String :=
     "Unicode, encodings, locales and patterns are a subject of their own,"
     & " `strings`, available wherever `core` is";

   Moves : constant array (Positive range <>) of Move_Row :=
     [M ("core/c", "platform/c", "D4239",
         "C's types are available where a C ABI is (D267)"),
      M ("core/heap", "hosted/heap", "D4239",
         "the system's heap needs a hosted target (D267)"),
      M ("core/dense", "numeric/dense", "D4340", Numeric),
      M ("core/sparse", "numeric/sparse", "D4340", Numeric),
      M ("core/calculus", "numeric/calculus", "D4340", Numeric),
      M ("core/ode", "numeric/ode", "D4340", Numeric),
      M ("core/pde", "numeric/pde", "D4340", Numeric),
      M ("core/optimize", "numeric/optimize", "D4340", Numeric),
      M ("core/interpolation", "numeric/interpolation", "D4340", Numeric),
      M ("core/polynomial", "numeric/polynomial", "D4340", Numeric),
      M ("core/fourier", "numeric/fourier", "D4340", Numeric),
      M ("core/filter", "numeric/filter", "D4340", Numeric),
      M ("core/statistics", "numeric/statistics", "D4340", Numeric),
      M ("core/distribution", "numeric/distribution", "D4340", Numeric),
      M ("core/learn", "numeric/learn", "D4340", Numeric),
      M ("core/special", "numeric/special", "D4340", Numeric),
      M ("core/geometry", "numeric/geometry", "D4340", Numeric),
      M ("core/complex", "numeric/complex", "D4340", Numeric),
      M ("core/fractional", "numeric/fractional", "D4340", Numeric),
      M ("core/unicode", "strings/unicode", "D4800", Strings),
      M ("core/encoding", "strings/encoding", "D4800", Strings),
      M ("core/locale", "strings/locale", "D4800", Strings),
      M ("core/regex", "strings/regex", "D4800", Strings)];

   --  The row whose old path is Module or a parent of it, or 0.
   function Move_Of (Module : String) return Natural;
   function Move_Of (Module : String) return Natural is
   begin
      for Index in Moves'Range loop
         declare
            Old : constant String := To_String (Moves (Index).Old_Path);
         begin
            if Module = Old
              or else (Module'Length > Old'Length
                       and then Module
                         (Module'First .. Module'First + Old'Length) =
                           Old & "/")
            then
               return Index;
            end if;
         end;
      end loop;
      return 0;
   end Move_Of;

   function Moved_To (Module : String) return String is
      Index : constant Natural := Move_Of (Module);
   begin
      if Index = 0 then
         return "";
      end if;
      return To_String (Moves (Index).New_Path)
        & Module (Module'First + Length (Moves (Index).Old_Path)
                  .. Module'Last);
   end Moved_To;

   function Moved_Note (Module : String) return String is
      This : constant Move_Row := Moves (Move_Of (Module));
   begin
      return To_String (This.Decision) & ": `" & To_String (This.Old_Path)
        & "` is `" & To_String (This.New_Path) & "`; "
        & To_String (This.Why);
   end Moved_Note;

   --  D4280: modules removed whole.  `core/failure` listed every failure
   --  atom of the library to word it; each atom's doc comment words it
   --  now, and a group of fibres or threads names its own failure set.
   function Removed_Module (Module : String) return Boolean is
     (Module = "core/failure");

   function Removed_Note (Module : String) return String is
     ("D4280: `" & Module & "` was removed; an atom's words are the"
      & " summary of its doc comment, `compiler.summary(problem)`, text for"
      & " any set of atoms, the program's own and a library's alike, whose"
      & " bytes `failure.words` gave as `[]u8(...)`; and where"
      & " `failure.reason` stood, name the set a value may hold, or make"
      & " the routine generic over it, as a fibre or thread group is");

   function Words_Of (Module, Name : String) return String is
     (if Module = "core/failure" and then Name = "words" then "summary"
      else "");

   function Member (Module, Name : String) return Row is
   begin
      for Index in Members'Range loop
         if To_String (Members (Index).Module) = Module
           and then To_String (Members (Index).Name) = Name
         then
            return (Index => Index, Table => Members_Table);
         end if;
      end loop;
      return No_Row;
   end Member;

   function Field (Module, Owner, Name : String) return Row is
   begin
      for Index in Fields'Range loop
         if To_String (Fields (Index).Module) = Module
           and then To_String (Fields (Index).Owner) = Owner
           and then To_String (Fields (Index).Name) = Name
         then
            return (Index => Index, Table => Fields_Table);
         end if;
      end loop;
      return No_Row;
   end Field;

   function Label (Module, Name, Label : String) return Row is
   begin
      for Index in Labels'Range loop
         if To_String (Labels (Index).Module) = Module
           and then To_String (Labels (Index).Owner) = Name
           and then To_String (Labels (Index).Name) = Label
         then
            return (Index => Index, Table => Labels_Table);
         end if;
      end loop;
      return No_Row;
   end Label;

   function Type_Member (Module, Name : String) return Row is
   begin
      for Index in Types'Range loop
         if To_String (Types (Index).Module) = Module
           and then To_String (Types (Index).Name) = Name
         then
            return (Index => Index, Table => Types_Table);
         end if;
      end loop;
      return No_Row;
   end Type_Member;

   function Found (Item : Row) return Boolean is (Item.Index /= 0);

   function Get (Item : Row) return Entry_Row
   is (case Item.Table is
          when Members_Table  => Members (Item.Index),
          when Fields_Table   => Fields (Item.Index),
          when Labels_Table   => Labels (Item.Index),
          when Types_Table    => Types (Item.Index));

   function New_Module (Item : Row) return String
   is (To_String (Get (Item).New_Module));

   function New_Name (Item : Row) return String
   is (To_String (Get (Item).New_Name));

   function How (Item : Row) return Rewrite is (Get (Item).How);

   --  The last segment of a logical path: the name a plain import binds.
   function Short (Path : String) return String;
   function Short (Path : String) return String is
      Slash : constant Natural :=
        Ada.Strings.Fixed.Index (Path, "/", Ada.Strings.Backward);
   begin
      return Path (Slash + 1 .. Path'Last);
   end Short;

   function Note (Item : Row) return String is
      This : constant Entry_Row := Get (Item);
      Old  : constant String :=
        (if Item.Table in Fields_Table | Labels_Table
         then Short (To_String (This.Module)) & "." & To_String (This.Owner)
              & "'s `" & To_String (This.Name) & "`"
         else "`" & Short (To_String (This.Module)) & "."
              & To_String (This.Name) & "`");
   begin
      case This.How is
         when By_Hand =>
            return To_String (This.Decision) & ": " & Old
              & " was removed; " & To_String (This.Advice);
         when Rename =>
            case Item.Table is
               when Types_Table =>
                  return To_String (This.Decision) & ": "
                    & To_String (This.Advice);
               when Members_Table | Fields_Table | Labels_Table =>
                  null;
            end case;
            return To_String (This.Decision) & ": " & Old & " is "
              & (if Item.Table in Fields_Table | Labels_Table
                 then "`" & To_String (This.New_Name) & "`"
                 else "`" & Short (To_String (This.New_Module)) & "."
                      & To_String (This.New_Name) & "`");
         when Swap_First =>
            return To_String (This.Decision) & ": " & Old & " is `"
              & Short (To_String (This.New_Module)) & "."
              & To_String (This.New_Name)
              & "`, which takes the target first and the source second";
         when Leaves_Of =>
            return To_String (This.Decision) & ": " & Old
              & " was removed; a node's leaves are `"
              & Short (To_String (This.New_Module)) & ".leaves("
              & Short (To_String (This.New_Module)) & ".get(value, id))`";
         when Compiler_Member =>
            return To_String (This.Decision) & ": " & Old
              & " was removed; an atom's words are the summary of its doc"
              & " comment, `compiler." & To_String (This.New_Name)
              & "(problem)`, text for any set of atoms, and"
              & " `[]u8(compiler." & To_String (This.New_Name)
              & "(problem))` the bytes " & Old & " gave";
      end case;
   end Note;

   function Reordered (Module, Owner, Name : String) return Order is
   begin
      for Index in Orders'Range loop
         if To_String (Orders (Index).Module) = Module
           and then To_String (Orders (Index).Owner) = Owner
           and then To_String (Orders (Index).Name) = Name
         then
            return (Index => Index);
         end if;
      end loop;
      return No_Order;
   end Reordered;

   function Reordered_Entry (Module, Name : String) return Order is
   begin
      for Index in Orders'Range loop
         if To_String (Orders (Index).Module) = Module
           and then Length (Orders (Index).Owner) > 0
           and then To_String (Orders (Index).Name) = Name
         then
            return (Index => Index);
         end if;
      end loop;
      return No_Order;
   end Reordered_Entry;

   function Found (Item : Order) return Boolean is (Item.Index /= 0);

   function Moved (Item : Order) return Positive
   is (Length (Orders (Item.Index).Shapes));

   function Shape_Of (Letter : Character) return Shape
   is (case Letter is
          when 'S' => Struct_Shape,
          when 'L' => Slice_Shape,
          when 'E' => Erased_Shape,
          when others => Integer_Shape);

   function Old_Shape (Item : Order; Position : Positive) return Shape
   is (Shape_Of (Element (Orders (Item.Index).Shapes, Position)));

   function Goes_To (Item : Order; Position : Positive) return Positive
   is (Character'Pos (Element (Orders (Item.Index).Goes, Position))
       - Character'Pos ('0'));

   function New_Shape (Item : Order; Position : Positive) return Shape is
   begin
      for Old in 1 .. Moved (Item) loop
         if Goes_To (Item, Old) = Position then
            return Old_Shape (Item, Old);
         end if;
      end loop;
      raise Program_Error with "a reorder leaves a position empty";
   end New_Shape;

   function Note (Item : Order) return String
   is (To_String (Orders (Item.Index).Decision) & ": "
       & To_String (Orders (Item.Index).Advice));

end Landin.Modules.Removed;
