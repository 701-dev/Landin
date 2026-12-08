with Ada.Containers.Hashed_Maps;
with Ada.Containers.Hashed_Sets;
with Ada.Containers.Vectors;
with Ada.Strings.Unbounded;

with Landin.Memory;
with Landin.Configuration;
with Landin.Diagnostics.Checking;
with Landin.Diagnostics.Fixes;
with Landin.Diagnostics.Modules;
with Landin.Diagnostics.Resolution;
with Landin.Diagnostics.Suggestions;
with Landin.Modules;
with Landin.Modules.Removed;
with Landin.Provenance;
with Landin.Resolution;
with Landin.Source.Names;
with Landin.Source;
with Landin.Syntax.Forest;
with Landin.Types;
with Landin.Stages.Wanted_Imports;
with Landin.Syntax;

package body Landin.Stages.Resolution is

   package Unbounded renames Ada.Strings.Unbounded;
   package Modules_Report renames Landin.Diagnostics.Modules;
   package Names renames Landin.Diagnostics.Resolution;
   package Edit_Vectors is new Ada.Containers.Vectors
     (Positive, Landin.Diagnostics.Edit, Landin.Diagnostics."=");
   package Res renames Landin.Resolution;
   package Syn renames Landin.Syntax;

   use type Landin.Provenance.Declaration_Id;
   use type Landin.Modules.Module_Id;
   use type Landin.Configuration.Fact_Kind;
   use type Landin.Resolution.Application_Class;
   use type Landin.Resolution.Declaration_Sort;
   use type Landin.Resolution.Verdict;
   use type Landin.Resolution.Argument_Role;
   use type Landin.Resolution.Scope_Sort;
   use type Landin.Source.Names.Name_Id;
   use type Landin.Syntax.Node_Id;
   use type Landin.Syntax.Node_Kind;

   type Formal_Match is record
      Role     : Res.Argument_Role;
      Position : Positive;
   end record;

   package Formal_Maps is new Ada.Containers.Hashed_Maps
     (Key_Type        => Landin.Source.Names.Name_Id,
      Element_Type    => Formal_Match,
      Hash            => Landin.Source.Names.Hash,
      Equivalent_Keys => "=");

   package Name_Sets is new Ada.Containers.Hashed_Sets
     (Element_Type        => Landin.Source.Names.Name_Id,
      Hash                => Landin.Source.Names.Hash,
      Equivalent_Elements => "=");

   type Option_Refusal is record
      Module : Landin.Modules.Module_Id;
      Name   : Landin.Source.Names.Name_Id;
   end record;

   package Option_Refusal_Vectors is new Ada.Containers.Vectors
     (Index_Type => Positive, Element_Type => Option_Refusal);

   overriding function Name (Item : Instance) return String is
      pragma Unreferenced (Item);
   begin
      return "resolution";
   end Name;

   overriding procedure Run
     (Item    : Instance;
      Whole   : in out Compilation'Class;
      Outcome : out Stage_Outcome)
   is
      pragma Unreferenced (Item);
      --  The one view every helper below takes; see Landin.Stages.Run.
      Context : Compilation renames Compilation (Whole);

      Spellings : constant not null access Landin.Source.Names.Table :=
        Identities (Context);
      Written   : constant not null access Landin.Provenance.Table :=
        Sites (Context);
      Trees     : constant not null access Landin.Syntax.Forest.Table :=
        Landin.Stages.Trees (Context);
      Meanings  : constant not null access Landin.Resolution.Table :=
        Landin.Stages.Meanings (Context);
      Graph     : constant not null access Landin.Modules.Table :=
        Landin.Stages.Modules (Context);
      Activity : constant not null access Landin.Configuration.Table :=
        Configurations (Context);

      Found : Landin.Diagnostics.Diagnostic_List;
      Reported_Option_Conflicts : Name_Sets.Set;
      Refused_Module_Options : Option_Refusal_Vectors.Vector;

      --  How a name is written, for the sentence a user reads.  The
      --  resolver compares identities; only a message needs the bytes.
      function Spelled (Of_Name : Landin.Source.Names.Name_Id) return String
        is (Landin.Source.Names.Spelling (Spellings.all, Of_Name));

      function Reserved_Tool_Name
        (Named : Landin.Source.Names.Name_Id) return Boolean
        is (Spelled (Named) in "compiler" | "assembler" | "linker");

      package Wanted_Imports renames Landin.Stages.Wanted_Imports;


      --  Options are globally available to configuration expressions, but
      --  their ordinary declaration/import collision belongs to the module
      --  that declared the option, including every sibling source file.
      function Option_Declared_In_Module
        (Of_Tree : Syn.Tree; Named : Landin.Source.Names.Name_Id)
         return Boolean;

      function Option_Declared_In_Module
        (Of_Tree : Syn.Tree; Named : Landin.Source.Names.Name_Id)
         return Boolean
      is
         Origin : constant Landin.Provenance.Origin :=
           Landin.Configuration.Option_Origin (Activity.all, Named);
      begin
         return Landin.Provenance.Is_Known (Origin)
           and then Landin.Modules.Module_Of (Graph.all, Origin.Source)
             = Landin.Modules.Module_Of
                 (Graph.all, Syn.Source_Of (Of_Tree));
      end Option_Declared_In_Module;

      procedure Report_Option_Conflict
        (Of_Tree : Syn.Tree; Node : Syn.Node_Id; Binding : String);

      procedure Report_Option_Conflict
        (Of_Tree : Syn.Tree; Node : Syn.Node_Id; Binding : String)
      is
         Named : constant Landin.Source.Names.Name_Id :=
           Syn.Name (Of_Tree, Node);
         Option : constant Landin.Provenance.Origin :=
           Landin.Configuration.Option_Origin (Activity.all, Named);
      begin
         if Reported_Option_Conflicts.Contains (Named) then
            return;
         end if;
         Reported_Option_Conflicts.Insert (Named);
         Names.Report
           (Item => Names.Duplicate_Declaration,
            Source => Option.Source, Where => Option.Where,
            Message => "option `" & Spelled (Named)
                       & "` conflicts with "
                       & (if Binding = "import binding" then "an " else "a ")
                       & Binding,
            Note => "[1530]: an option and an active module/import binding"
                    & " in its declaring module cannot share a name;"
                    & " rename the option or the"
                    & " conflicting binding and retry",
            Related => Syn.Origin (Of_Tree, Node),
            Because => "the conflicting " & Binding,
            Into => Found);
      end Report_Option_Conflict;

      function Module_Option_Refused
        (Module : Landin.Modules.Module_Id;
         Named : Landin.Source.Names.Name_Id) return Boolean
        is (for some Refused of Refused_Module_Options =>
              Refused.Name = Named and then Refused.Module = Module);

      --  [1860]: a name that names nothing is a misspelling, so the report
      --  says which names in scope it is near.  Only names the position
      --  could have meant are offered: a type position is offered types
      --  and concepts, a concept position concepts, and a value position
      --  everything else.  Nothing out of scope is ever a candidate,
      --  because Each_Visible walks the scopes Visible would have.
      function Near_In_Scope
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id)
         return Landin.Diagnostics.Fix_List;

      function Near_In_Scope
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id)
         return Landin.Diagnostics.Fix_List
      is
         Written : constant String := Spelled (Syn.Name (Of_Tree, Node));
         Offered : Landin.Diagnostics.Suggestions.Ranking;

         procedure Visit (Id : Res.Declaration_Id; Depth : Natural);

         procedure Visit (Id : Res.Declaration_Id; Depth : Natural) is
            Sort : constant Res.Declaration_Sort :=
              Res.Sort_Of (Meanings.all, Id);
            Fits : constant Boolean :=
              (case Syn.Kind (Of_Tree, Node) is
                  when Syn.Type_Reference =>
                     Sort in Res.Module_Type | Res.Module_Concept
                           | Res.Type_Parameter,
                  when Syn.Concept_Reference =>
                     Sort = Res.Module_Concept,
                  when others =>
                     Sort not in Res.Module_Type | Res.Module_Concept
                               | Res.Type_Parameter);
         begin
            if Fits then
               Landin.Diagnostics.Suggestions.Consider
                 (Offered, Written,
                  Spelled (Res.Name_Of (Meanings.all, Id)), Depth);
            end if;
         end Visit;
      begin
         Res.Each_Visible (Meanings.all, Inside, Visit'Access);
         return Landin.Diagnostics.Fixes.Respellings
           (Syn.Source_Of (Of_Tree), Syn.Anchor (Of_Tree, Node), Offered);
      end Near_In_Scope;

      --  A scalar type written as a positional argument of a call to a
      --  generic routine: the call with every argument named, the type
      --  given to the routine's type formal, `make_buffer(capacity: 4,
      --  t: u8)`; "" when the call is not of that form.
      function Named_Call_Form
        (Of_Tree : Syn.Tree; Node : Syn.Node_Id) return String;

      function Named_Call_Form
        (Of_Tree : Syn.Tree; Node : Syn.Node_Id) return String
      is
         Call : constant Syn.Node_Id := Syn.Enclosing (Of_Tree, Node);
      begin
         if Call = Syn.No_Node
           or else Syn.Kind (Of_Tree, Call) /= Syn.Call
           or else Syn.Kind (Of_Tree, Syn.Callee_Of (Of_Tree, Call))
             not in Syn.Name_Reference | Syn.Member_Selection
           or else Res.Verdict_Of
             (Meanings.all, Of_Tree, Syn.Callee_Of (Of_Tree, Call))
               /= Res.Bound
         then
            return "";
         end if;
         declare
            Routine : constant Res.Declaration_Id :=
              Res.Bound_To
                (Meanings.all, Of_Tree, Syn.Callee_Of (Of_Tree, Call));
            Its_Tree : constant not null access constant Syn.Tree :=
              Landin.Syntax.Forest.Tree_Of
                (Trees.all, Res.Source_Of (Meanings.all, Routine));
            Its_Node : constant Syn.Node_Id :=
              Res.Node_Of (Meanings.all, Routine);
            Text : Landin.Source.Snapshot renames
              Source (Context, Syn.Source_Of (Of_Tree)).Element.all;
            Form : Ada.Strings.Unbounded.Unbounded_String;
            Next_Formal, Next_Parameter : Natural := 0;

            --  The next type formal's or runtime parameter's name, or
            --  No_Name when the routine has no more of them.
            function Next_Type_Formal return Landin.Source.Names.Name_Id;
            function Next_Type_Formal return Landin.Source.Names.Name_Id is
            begin
               while Next_Formal
                 < Syn.Generic_Formal_Count (Its_Tree.all, Its_Node)
               loop
                  Next_Formal := Next_Formal + 1;
                  if Syn.Kind
                    (Its_Tree.all,
                     Syn.Nth_Generic_Formal
                       (Its_Tree.all, Its_Node, Next_Formal))
                      = Syn.Type_Formal
                  then
                     return Syn.Name
                       (Its_Tree.all,
                        Syn.Nth_Generic_Formal
                          (Its_Tree.all, Its_Node, Next_Formal));
                  end if;
               end loop;
               return Landin.Source.Names.No_Name;
            end Next_Type_Formal;
         begin
            if Res.Sort_Of (Meanings.all, Routine) /= Res.Module_Function
              or else Syn.Kind (Its_Tree.all, Its_Node)
                /= Syn.Function_Declaration
              or else Syn.Generic_Formal_Count (Its_Tree.all, Its_Node) = 0
            then
               return "";
            end if;
            for Index in 1 .. Syn.Argument_Count (Of_Tree, Call) loop
               declare
                  Argument : constant Syn.Node_Id :=
                    Syn.Nth_Argument (Of_Tree, Call, Index);
                  Is_Type : constant Boolean :=
                    Syn.Kind (Of_Tree, Argument) = Syn.Name_Reference
                    and then
                      (for some Scalar in Landin.Types.Scalar_Name =>
                         Spelled (Syn.Name (Of_Tree, Argument))
                           = Landin.Types.Spelling (Scalar));
                  Label : Landin.Source.Names.Name_Id :=
                    Landin.Source.Names.No_Name;
               begin
                  if Is_Type then
                     Label := Next_Type_Formal;
                  elsif Next_Parameter
                    < Syn.Parameter_Count (Its_Tree.all, Its_Node)
                  then
                     Next_Parameter := Next_Parameter + 1;
                     Label := Syn.Name
                       (Its_Tree.all,
                        Syn.Nth_Parameter
                          (Its_Tree.all, Its_Node, Next_Parameter));
                  end if;
                  if Label = Landin.Source.Names.No_Name then
                     return "";
                  end if;
                  Ada.Strings.Unbounded.Append
                    (Form,
                     (if Index = 1 then "" else ", ") & Spelled (Label)
                     & ": " & Landin.Source.Slice
                       (Text, Syn.Where (Of_Tree, Argument)));
               end;
            end loop;
            return Landin.Source.Slice
                (Text, Syn.Where (Of_Tree, Syn.Callee_Of (Of_Tree, Call)))
              & "(" & Ada.Strings.Unbounded.To_String (Form) & ")";
         end;
      end Named_Call_Form;

      --  D2999: whether Named, unresolved in Of_Tree, is a system-call
      --  number a wrapper of `platform/linux` uses: a name ending in
      --  `_number` in a file of that module.
      function Is_Wrapped_Number
        (Of_Tree : Syn.Tree;
         Named   : Landin.Source.Names.Name_Id) return Boolean;

      function Is_Wrapped_Number
        (Of_Tree : Syn.Tree;
         Named   : Landin.Source.Names.Name_Id) return Boolean
      is
         Suffix : constant String := "_number";
         Text : constant String := Spelled (Named);
         Module : constant Landin.Modules.Module_Id :=
           Landin.Modules.Module_Of (Graph.all, Syn.Source_Of (Of_Tree));
      begin
         return Module /= Landin.Modules.No_Module
           and then Landin.Modules.Logical_Path (Graph.all, Module)
             = "platform/linux"
           and then Text'Length > Suffix'Length
           and then Text (Text'Last - Suffix'Length + 1 .. Text'Last)
             = Suffix;
      end Is_Wrapped_Number;

      --  `module.case` when a module this scope imports whole declares a
      --  public variant case called Named, or "" when none does.
      function Imported_Case
        (Named  : Landin.Source.Names.Name_Id;
         Inside : Landin.Resolution.Scope_Id) return String;

      function Imported_Case
        (Named  : Landin.Source.Names.Name_Id;
         Inside : Landin.Resolution.Scope_Id) return String
      is
         Found_As : Ada.Strings.Unbounded.Unbounded_String;

         procedure Visit_Module
           (Name : Landin.Source.Names.Name_Id;
            Module : Landin.Modules.Module_Id);

         procedure Visit_Module
           (Name : Landin.Source.Names.Name_Id;
            Module : Landin.Modules.Module_Id)
         is
            procedure Visit_Member (Id : Res.Declaration_Id);

            procedure Visit_Member (Id : Res.Declaration_Id) is
            begin
               if Ada.Strings.Unbounded.Length (Found_As) = 0
                 and then Res.Sort_Of (Meanings.all, Id) = Res.Case_Name
                 and then Res.Name_Of (Meanings.all, Id) = Named
               then
                  Found_As := Ada.Strings.Unbounded.To_Unbounded_String
                    (Spelled (Name) & "." & Spelled (Named));
               end if;
            end Visit_Member;
         begin
            Res.Each_Public_In_Module
              (Meanings.all, Module, Visit_Member'Access);
         end Visit_Module;
      begin
         if Res."=" (Inside, Res.No_Scope) then
            return "";
         end if;
         Res.Each_Imported_Module (Meanings.all, Inside, Visit_Module'Access);
         return Ada.Strings.Unbounded.To_String (Found_As);
      end Imported_Case;

      --  A member a qualified selection or a selected import could have
      --  named: public ones only, since a module-internal one would be
      --  refused as inaccessible [1410].
      function Near_In_Module
        (Source  : Landin.Source.Source_Id;
         Where   : Landin.Source.Span;
         Written : String;
         Module  : Landin.Modules.Module_Id)
         return Landin.Diagnostics.Fix_List;

      function Near_In_Module
        (Source  : Landin.Source.Source_Id;
         Where   : Landin.Source.Span;
         Written : String;
         Module  : Landin.Modules.Module_Id)
         return Landin.Diagnostics.Fix_List
      is
         Offered : Landin.Diagnostics.Suggestions.Ranking;

         procedure Visit (Id : Res.Declaration_Id);

         procedure Visit (Id : Res.Declaration_Id) is
         begin
            Landin.Diagnostics.Suggestions.Consider
              (Offered, Written, Spelled (Res.Name_Of (Meanings.all, Id)));
         end Visit;
      begin
         Res.Each_Public_In_Module (Meanings.all, Module, Visit'Access);
         return Landin.Diagnostics.Fixes.Respellings
           (Source, Where, Offered);
      end Near_In_Module;

      --  The note of a member `Module` does not have: Usual, unless it is
      --  another language's print asked of `core/io`, which has none
      --  because one call writes a template and its values to a file
      --  (D527).  That note shows the call, its members written after
      --  Prefix: the alias and a dot when the module is qualified, nothing
      --  when its members are selected, which must then select two more,
      --  and says where a hosted program's `host` comes from.
      function Missing_Member_Note
        (Module : Landin.Modules.Module_Id;
         Member : String;
         Prefix : String;
         Usual  : String) return String
        is (if Landin.Modules.Logical_Path (Graph.all, Module) = "core/io"
              and then Member in "print" | "println" | "printf" | "puts"
            then "D527: one call prints values, each `{}` taking the next"
                 & (if Prefix = "" then "; select `write_format` and `out`,"
                    & " and write" else ":")
                 & " `" & Prefix & "write_format(host, " & Prefix
                 & "out(host), ""{}\n"", [any(addr x)]) else none`"
                 & ", `host` being `blocking.new()` of `hosted/blocking`"
                 & " on a hosted system"
            else Usual);

      --  D2129: the exact fix for a use of a library name a breaking list
      --  removed, Node the selection `prefix.member` whose member Row
      --  names.  The member becomes the new name; a successor in another
      --  module takes the prefix the file binds that module to, or its
      --  import, added after the file's last, when nothing in the file
      --  binds the module's name.  No fix when that name is taken, or for
      --  a shape the rewrite does not know.
      function Removed_Member_Fixes
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Module  : Landin.Modules.Module_Id;
         Row     : Landin.Modules.Removed.Row)
         return Landin.Diagnostics.Fix_List;

      --  The last segment of a logical path, the name a plain import binds.
      function Short_Name (Path : String) return String;
      function Short_Name (Path : String) return String is
      begin
         for I in reverse Path'Range loop
            if Path (I) = '/' then
               return Path (I + 1 .. Path'Last);
            end if;
         end loop;
         return Path;
      end Short_Name;

      --  Whether the file imports the module whose logical path is Path.
      function Imports (Of_Tree : Syn.Tree; Path : String) return Boolean;
      function Imports (Of_Tree : Syn.Tree; Path : String) return Boolean is
      begin
         for Index in 1 .. Syn.Import_Count (Of_Tree) loop
            declare
               Target : constant Landin.Modules.Module_Id :=
                 Landin.Modules.Imported_Module
                   (Graph.all, Syn.Source_Of (Of_Tree),
                    Syn.Nth_Import (Of_Tree, Index));
            begin
               if Target /= Landin.Modules.No_Module
                 and then Landin.Modules.Logical_Path (Graph.all, Target)
                            = Path
               then
                  return True;
               end if;
            end;
         end loop;
         return False;
      end Imports;

      --  The first selection in the file, in source order, of a removed
      --  library name whose successor is in the module at Path.
      function First_Needing
        (Of_Tree : Syn.Tree; Path : String) return Syn.Node_Id;
      function First_Needing
        (Of_Tree : Syn.Tree; Path : String) return Syn.Node_Id
      is
         use type Landin.Source.Byte_Offset;
         Best : Syn.Node_Id := Syn.No_Node;
      begin
         for Each in 1 .. Syn.Last_Node (Of_Tree) loop
            if Syn.Kind (Of_Tree, Each) = Syn.Member_Selection
              and then Syn.Kind (Of_Tree, Syn.Target_Of (Of_Tree, Each))
                in Syn.Name_Reference | Syn.Type_Reference
                 | Syn.Concept_Reference
            then
               declare
                  Its : constant Landin.Modules.Module_Id :=
                    Res.Imported_Module_Of
                      (Meanings.all, Syn.Source_Of (Of_Tree),
                       Syn.Name (Of_Tree, Syn.Target_Of (Of_Tree, Each)));
                  Row : constant Landin.Modules.Removed.Row :=
                    (if Its = Landin.Modules.No_Module
                     then Landin.Modules.Removed.No_Row
                     else Landin.Modules.Removed.Member
                       (Landin.Modules.Logical_Path (Graph.all, Its),
                        Spelled (Syn.Name (Of_Tree, Each))));
               begin
                  if Landin.Modules.Removed.Found (Row)
                    and then Landin.Modules.Removed.New_Module (Row) = Path
                    and then (Best = Syn.No_Node
                              or else Syn.Where (Of_Tree, Each).First
                                < Syn.Where (Of_Tree, Best).First)
                  then
                     Best := Each;
                  end if;
               end;
            end if;
         end loop;
         return Best;
      end First_Needing;

      function Removed_Member_Fixes
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Module  : Landin.Modules.Module_Id;
         Row     : Landin.Modules.Removed.Row)
         return Landin.Diagnostics.Fix_List
      is
         package Gone renames Landin.Modules.Removed;
         use type Gone.Rewrite;
         use type Landin.Source.Byte_Offset;
         Source_Id : constant Landin.Source.Source_Id :=
           Syn.Source_Of (Of_Tree);
         Text : Landin.Source.Snapshot renames
           Source (Context, Source_Id).Element.all;
         Prefix : constant Syn.Node_Id := Syn.Target_Of (Of_Tree, Node);
         Wanted : constant String := Gone.New_Module (Row);
         Edits : Edit_Vectors.Vector;
         Bound : Unbounded.Unbounded_String;
         Taken : Boolean := False;
         Last_Import : Syn.Node_Id := Syn.No_Node;
         Enclosing : constant Syn.Node_Id := Syn.Enclosing (Of_Tree, Node);
         Call : constant Syn.Node_Id :=
           (if Enclosing /= Syn.No_Node
              and then Syn.Kind (Of_Tree, Enclosing)
                in Syn.Call | Syn.Labeled_Application
              and then Syn.Callee_Of (Of_Tree, Enclosing) = Node
            then Enclosing else Syn.No_Node);
      begin
         if Gone.How (Row) = Gone.By_Hand then
            return Landin.Diagnostics.No_Fixes;
         elsif Gone.How (Row) = Gone.Compiler_Member then
            --  D4280: a call of the removed routine becomes a call of the
            --  member of `compiler`, which needs no import, and its text
            --  the bytes the routine gave, `[]u8(compiler.summary(x))`.  A
            --  routine passed by name has no such rewrite.
            if Call = Syn.No_Node
              or else Syn.Kind (Of_Tree, Call) /= Syn.Call
            then
               return Landin.Diagnostics.No_Fixes;
            elsif Syn.Enclosing (Of_Tree, Call) /= Syn.No_Node
              and then Syn.Kind (Of_Tree, Syn.Enclosing (Of_Tree, Call))
                = Syn.Len_Of
            then
               --  `lenof` measures what a name begins [0370], so the
               --  call stays bare there; the text's length is the bytes'.
               return [1 => Landin.Diagnostics.Fixes.Library_Name
                         ("compiler." & Gone.New_Name (Row),
                          [1 => Landin.Diagnostics.Make_Edit
                             (Source_Id, Syn.Where (Of_Tree, Node),
                              "compiler." & Gone.New_Name (Row))])];
            end if;
            return [1 => Landin.Diagnostics.Fixes.Library_Name
                      ("[]u8(compiler." & Gone.New_Name (Row) & "(...))",
                       [Landin.Diagnostics.Make_Edit
                          (Source_Id, Syn.Where (Of_Tree, Node),
                           "[]u8(compiler." & Gone.New_Name (Row)),
                        Landin.Diagnostics.Make_Edit
                          (Source_Id,
                           (First => Syn.Where (Of_Tree, Call).Last,
                            Last  => Syn.Where (Of_Tree, Call).Last),
                           ")")])];
         end if;
         --  An atom set that names the successor itself, or an earlier old
         --  name of it, loses this member rather than naming it twice.
         if Gone.How (Row) = Gone.Rename
           and then Enclosing /= Syn.No_Node
           and then Syn.Kind (Of_Tree, Enclosing) = Syn.Atom_Union_Type
         then
            declare
               Count : constant Natural :=
                 Syn.Atom_Member_Count (Of_Tree, Enclosing);
               Mine : Natural := 0;
            begin
               for Index in 1 .. Count loop
                  if Syn.Nth_Atom_Member (Of_Tree, Enclosing, Index) = Node
                  then
                     Mine := Index;
                  end if;
               end loop;
               for Index in 1 .. Count loop
                  declare
                     Other : constant Syn.Node_Id :=
                       Syn.Nth_Atom_Member (Of_Tree, Enclosing, Index);
                  begin
                     if Mine /= 0 and then Count > 1 and then Index /= Mine
                       and then Syn.Kind (Of_Tree, Other)
                                  = Syn.Member_Selection
                       and then Syn.Kind
                         (Of_Tree, Syn.Target_Of (Of_Tree, Other))
                           in Syn.Name_Reference | Syn.Type_Reference
                     then
                        declare
                           Its_Module : constant Landin.Modules.Module_Id :=
                             Res.Imported_Module_Of
                               (Meanings.all, Source_Id,
                                Syn.Name
                                  (Of_Tree, Syn.Target_Of (Of_Tree, Other)));
                           Its_Path : constant String :=
                             (if Its_Module = Landin.Modules.No_Module then ""
                              else Landin.Modules.Logical_Path
                                     (Graph.all, Its_Module));
                           Its_Name : constant String :=
                             Spelled (Syn.Name (Of_Tree, Other));
                           Its_Row : constant Gone.Row :=
                             Gone.Member (Its_Path, Its_Name);
                           Same : constant Boolean :=
                             Its_Path /= ""
                             and then
                               (if Gone.Found (Its_Row)
                                then Index < Mine
                                     and then Gone.How (Its_Row) = Gone.Rename
                                     and then Gone.New_Module (Its_Row)
                                              = Wanted
                                     and then Gone.New_Name (Its_Row)
                                              = Gone.New_Name (Row)
                                else Its_Path = Wanted
                                     and then Its_Name = Gone.New_Name (Row));
                           Gap : constant Landin.Source.Span :=
                             (if Mine > 1
                              then (First => Syn.Where
                                      (Of_Tree,
                                       Syn.Nth_Atom_Member
                                         (Of_Tree, Enclosing, Mine - 1)).Last,
                                    Last  => Syn.Where (Of_Tree, Node).Last)
                              else (First => Syn.Where (Of_Tree, Node).First,
                                    Last  => Syn.Where
                                      (Of_Tree,
                                       Syn.Nth_Atom_Member
                                         (Of_Tree, Enclosing, 2)).First));
                        begin
                           if Same then
                              return [1 => Landin.Diagnostics.Fixes
                                .Library_Name
                                  (Short_Name (Wanted) & "."
                                   & Gone.New_Name (Row),
                                   [1 => Landin.Diagnostics.Make_Edit
                                      (Source_Id, Gap, "")])];
                           end if;
                        end;
                     end if;
                  end;
               end loop;
            end;
         end if;
         --  The name the file binds the successor's module to, if any.
         if Wanted /= Landin.Modules.Logical_Path (Graph.all, Module) then
            for Index in 1 .. Syn.Import_Count (Of_Tree) loop
               declare
                  Import : constant Syn.Node_Id :=
                    Syn.Nth_Import (Of_Tree, Index);
                  Target : constant Landin.Modules.Module_Id :=
                    Landin.Modules.Imported_Module
                      (Graph.all, Source_Id, Import);
                  Alias : constant Syn.Node_Id :=
                    Syn.Import_Alias_Of (Of_Tree, Import);
                  Path : constant String :=
                    (if Target = Landin.Modules.No_Module then ""
                     else Landin.Modules.Logical_Path (Graph.all, Target));
               begin
                  Last_Import := Import;
                  if Syn.Import_Selection_Count (Of_Tree, Import) = 0
                    and then Path /= ""
                  then
                     declare
                        Binds : constant String :=
                          (if Alias /= Syn.No_Node
                           then Spelled (Syn.Name (Of_Tree, Alias))
                           else Short_Name (Path));
                     begin
                        if Path = Wanted then
                           Bound := Unbounded.To_Unbounded_String (Binds);
                        elsif Binds = Short_Name (Wanted) then
                           Taken := True;
                        end if;
                     end;
                  end if;
               end;
            end loop;
            if Unbounded.Length (Bound) = 0 then
               if Taken or else Last_Import = Syn.No_Node then
                  return Landin.Diagnostics.No_Fixes;
               end if;
               Bound := Unbounded.To_Unbounded_String (Short_Name (Wanted));
            end if;
            --  Only the file's first use of a removed name whose successor
            --  is in the module adds its import, so two fixes never add
            --  it twice.
            if Unbounded.Length (Bound) > 0
              and then not Imports (Of_Tree, Wanted)
              and then First_Needing (Of_Tree, Wanted) = Node
            then
               declare
                  At_End : constant Landin.Source.Byte_Offset :=
                    Syn.Where (Of_Tree, Last_Import).Last;
               begin
                  Edits.Append
                    (Landin.Diagnostics.Make_Edit
                       (Source_Id, (First => At_End, Last => At_End),
                        [ASCII.LF] & "import " & Wanted));
               end;
            end if;
            Edits.Append
              (Landin.Diagnostics.Make_Edit
                 (Source_Id, Syn.Where (Of_Tree, Prefix),
                  Unbounded.To_String (Bound)));
         else
            Bound := Unbounded.To_Unbounded_String
              (Spelled (Syn.Name (Of_Tree, Prefix)));
         end if;

         case Gone.How (Row) is
            when Gone.Rename | Gone.By_Hand | Gone.Compiler_Member =>
               Edits.Append
                 (Landin.Diagnostics.Make_Edit
                    (Source_Id, Syn.Anchor (Of_Tree, Node),
                     Gone.New_Name (Row)));
            when Gone.Swap_First =>
               Edits.Append
                 (Landin.Diagnostics.Make_Edit
                    (Source_Id, Syn.Anchor (Of_Tree, Node),
                     Gone.New_Name (Row)));
               if Call /= Syn.No_Node
                 and then Syn.Kind (Of_Tree, Call) = Syn.Call
               then
                  if Syn.Argument_Count (Of_Tree, Call) < 2 then
                     return Landin.Diagnostics.No_Fixes;
                  end if;
                  declare
                     First : constant Landin.Source.Span :=
                       Syn.Where
                         (Of_Tree, Syn.Nth_Argument (Of_Tree, Call, 1));
                     Second : constant Landin.Source.Span :=
                       Syn.Where
                         (Of_Tree, Syn.Nth_Argument (Of_Tree, Call, 2));
                  begin
                     Edits.Append
                       (Landin.Diagnostics.Make_Edit
                          (Source_Id, First,
                           Landin.Source.Slice (Text, Second)));
                     Edits.Append
                       (Landin.Diagnostics.Make_Edit
                          (Source_Id, Second,
                           Landin.Source.Slice (Text, First)));
                  end;
               elsif Call = Syn.No_Node then
                  --  Passed by name, not called: the order is the reader's.
                  return Landin.Diagnostics.No_Fixes;
               end if;
            when Gone.Leaves_Of =>
               --  Only `try tree.count_leaves(v, id)` has a mechanical
               --  rewrite, `tree.leaves(try tree.get(v, id))`: an `else`
               --  recovers a count, which `get`'s failure cannot give.
               declare
                  Tried : constant Syn.Node_Id :=
                    (if Call = Syn.No_Node then Syn.No_Node
                     else Syn.Enclosing (Of_Tree, Call));
               begin
                  if Call = Syn.No_Node
                    or else Syn.Kind (Of_Tree, Call) /= Syn.Call
                    or else Syn.Argument_Count (Of_Tree, Call) /= 2
                    or else Tried = Syn.No_Node
                    or else Syn.Kind (Of_Tree, Tried) /= Syn.Try_Expression
                    or else Syn.Operand_Of (Of_Tree, Tried) /= Call
                    or else Syn.Where (Of_Tree, Tried).Last
                              /= Syn.Where (Of_Tree, Call).Last
                  then
                     return Landin.Diagnostics.No_Fixes;
                  end if;
                  Edits.Clear;
                  Edits.Append
                    (Landin.Diagnostics.Make_Edit
                       (Source_Id, Syn.Where (Of_Tree, Tried),
                        Unbounded.To_String (Bound) & "."
                        & Gone.New_Name (Row) & "(try "
                        & Unbounded.To_String (Bound) & ".get("
                        & Landin.Source.Slice
                            (Text,
                             (First => Syn.Where
                                (Of_Tree,
                                 Syn.Nth_Argument (Of_Tree, Call, 1)).First,
                              Last  => Syn.Where
                                (Of_Tree,
                                 Syn.Nth_Argument (Of_Tree, Call, 2)).Last))
                        & "))"));
               end;
         end case;

         declare
            List : Landin.Diagnostics.Edit_List
              (1 .. Natural (Edits.Length));
         begin
            for Each in List'Range loop
               List (Each) := Edits (Each);
            end loop;
            return [1 => Landin.Diagnostics.Fixes.Library_Name
                           (Unbounded.To_String (Bound) & "."
                            & Gone.New_Name (Row), List)];
         end;
      end Removed_Member_Fixes;

      --  Whether `Member` is a public declaration of `Module` in some arm of
      --  a fixed conditional, which configuration did not select for this
      --  target: the member exists for another system, not misspelt.
      --  D972: under an arm that reads `compiler.feature.cache` the
      --  member exists for a cached profile, which the program's
      --  description is not, and the refusal says so rather than naming
      --  another target.
      Under_Cache_Arm : Boolean := False;

      function Declared_Under_Other_Arm
        (Module : Landin.Modules.Module_Id;
         Member : Landin.Source.Names.Name_Id) return Boolean;

      --  Whether CONDITION reads `compiler.feature.cache` anywhere in it.
      function Reads_Cache_Feature
        (Of_Tree : Syn.Tree; Condition : Syn.Node_Id) return Boolean;
      function Reads_Cache_Feature
        (Of_Tree : Syn.Tree; Condition : Syn.Node_Id) return Boolean is
      begin
         if Condition = Syn.No_Node then
            return False;
         end if;
         case Syn.Kind (Of_Tree, Condition) is
            when Syn.Binary_Kind =>
               return Reads_Cache_Feature
                   (Of_Tree, Syn.Left_Of (Of_Tree, Condition))
                 or else Reads_Cache_Feature
                   (Of_Tree, Syn.Right_Of (Of_Tree, Condition));
            when Syn.Unary_Kind =>
               return Reads_Cache_Feature
                 (Of_Tree, Syn.Operand_Of (Of_Tree, Condition));
            when Syn.Member_Selection =>
               declare
                  Feature : constant Syn.Node_Id :=
                    Syn.Target_Of (Of_Tree, Condition);
               begin
                  return Spelled (Syn.Name (Of_Tree, Condition)) = "cache"
                    and then Syn.Kind (Of_Tree, Feature) = Syn.Member_Selection
                    and then Spelled (Syn.Name (Of_Tree, Feature)) = "feature"
                    and then Syn.Kind
                      (Of_Tree, Syn.Target_Of (Of_Tree, Feature))
                        = Syn.Name_Reference
                    and then Spelled (Syn.Name
                      (Of_Tree, Syn.Target_Of (Of_Tree, Feature)))
                        = "compiler";
               end;
            when others =>
               return False;
         end case;
      end Reads_Cache_Feature;

      function Declared_Under_Other_Arm
        (Module : Landin.Modules.Module_Id;
         Member : Landin.Source.Names.Name_Id) return Boolean is
      begin
         Under_Cache_Arm := False;
         for Index in 1 .. Source_Count (Context) loop
            declare
               Source : constant Landin.Source.Source_Id :=
                 Nth_Source (Context, Index);
            begin
               if Landin.Modules.Module_Of (Graph.all, Source) = Module then
                  declare
                     Of_Tree : constant not null access constant Syn.Tree :=
                       Landin.Syntax.Forest.Tree_Of (Trees.all, Source);
                  begin
                     for Node in Syn.Node_Id'(1) .. Syn.Last_Node (Of_Tree.all)
                     loop
                        if Syn.Kind (Of_Tree.all, Node) = Syn.Fixed_Arm then
                           for Position in 1 .. Syn.Fixed_Declaration_Count
                             (Of_Tree.all, Node)
                           loop
                              declare
                                 Declared : constant Syn.Node_Id :=
                                   Syn.Nth_Fixed_Declaration
                                     (Of_Tree.all, Node, Position);
                              begin
                                 if Syn.Has_Name
                                      (Syn.Kind (Of_Tree.all, Declared))
                                   and then Syn.Name (Of_Tree.all, Declared)
                                     = Member
                                   and then Syn.Is_Public
                                     (Of_Tree.all, Declared)
                                 then
                                    Under_Cache_Arm := Reads_Cache_Feature
                                      (Of_Tree.all, Syn.Fixed_Condition
                                         (Of_Tree.all, Node));
                                    return True;
                                 end if;
                              end;
                           end loop;
                        end if;
                     end loop;
                  end;
               end if;
            end;
         end loop;
         return False;
      end Declared_Under_Other_Arm;

      procedure Report_Reserved (Of_Tree : Syn.Tree; Node : Syn.Node_Id);

      procedure Report_Reserved (Of_Tree : Syn.Tree; Node : Syn.Node_Id) is
      begin
         Names.Report
           (Item => Names.Reserved_Tool_Name,
            Source => Syn.Source_Of (Of_Tree),
            Where => Syn.Anchor (Of_Tree, Node),
            Message => "`" & Spelled (Syn.Name (Of_Tree, Node))
                       & "` is reserved for the toolchain namespace",
            Note => "[1480] [1560]: bare tool namespaces cannot be rebound",
            Into => Found);
      end Report_Reserved;

      --  [0100]: a later name of a shared declaration owns nothing it was
      --  written with but a binding's value.  Its type, `at` bounds and
      --  `from` sources are the first name's own nodes, resolved there once,
      --  because a node resolved twice is a resolver that walked it twice.
      function Owned_Type (Of_Tree : Syn.Tree; Node : Syn.Node_Id)
        return Syn.Node_Id
        is (if Syn.Shares_Declared_Type (Of_Tree, Node) then Syn.No_Node
            else Syn.Declared_Type (Of_Tree, Node));

      function File_Base (Of_Tree : Syn.Tree)
        return Landin.Resolution.Scope_Id
        is (Landin.Resolution.File_Scope_Of
              (Meanings.all, Syn.Source_Of (Of_Tree)));

      function Module_Base (Of_Tree : Syn.Tree)
        return Landin.Resolution.Scope_Id
        is (Landin.Resolution.Module_Scope_Of
              (Meanings.all,
               Landin.Modules.Module_Of
                 (Graph.all, Syn.Source_Of (Of_Tree))));

      procedure Declare_One
        (Of_Tree         : Syn.Tree;
         Node            : Syn.Node_Id;
         Inside          : Landin.Resolution.Scope_Id;
         Resolve_Declared : Boolean := True;
         Inherits_Public  : Boolean := False);

      procedure Resolve
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id;
         Assignment_Destination : Boolean := False);

      procedure Resolve_Type_View
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id);

      function Is_Builtin_Conversion
        (Of_Tree : Syn.Tree; Callee : Syn.Node_Id) return Boolean;

      procedure Resolve_Labeled_Application
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id);

      procedure Walk_Block
        (Of_Tree : Syn.Tree;
         Block   : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id);

      procedure Resolve_Runtime_Signature_Types
        (Of_Tree : Syn.Tree;
         Node : Syn.Node_Id;
         Inside : Landin.Resolution.Scope_Id);

      procedure Associate_Return_Sources
        (Of_Tree : Syn.Tree; Signature_Node : Syn.Node_Id);

      procedure Walk_Scoped_Block
        (Of_Tree : Syn.Tree;
         Block   : Syn.Node_Id;
         Parent  : Landin.Resolution.Scope_Id);

      --  [1850]: one scope gives one name to one thing.  The first
      --  declaration keeps the name, so every reference binds to one thing
      --  and one duplicate is one report rather than a second entry every
      --  later stage would have to choose between.
      procedure Declare_One
        (Of_Tree          : Syn.Tree;
         Node             : Syn.Node_Id;
         Inside           : Landin.Resolution.Scope_Id;
         Resolve_Declared : Boolean := True;
         Inherits_Public  : Boolean := False)
      is
         Named : constant Landin.Source.Names.Name_Id :=
           Syn.Name (Of_Tree, Node);
      begin
         --  A declaration whose name position the parser refused has no
         --  identity, and there is nothing to declare or to collide with.
         if Named = Landin.Source.Names.No_Name then
            return;
         elsif Reserved_Tool_Name (Named) then
            Report_Reserved (Of_Tree, Node);
         elsif Res.Sort_Of (Meanings.all, Inside) = Res.Module_Scope
           and then Option_Declared_In_Module (Of_Tree, Named)
         then
            Report_Option_Conflict (Of_Tree, Node, "module binding");
            Refused_Module_Options.Append
              (Option_Refusal'
                 (Module => Landin.Modules.Module_Of
                    (Graph.all, Syn.Source_Of (Of_Tree)),
                  Name => Named));
            return;
         end if;

         declare
            Earlier : constant Landin.Resolution.Declaration_Id :=
              Landin.Resolution.Declared_Here (Meanings.all, Inside, Named);
         begin
            if Earlier /= Landin.Resolution.No_Declaration then
               Names.Report
                 (Item    => Names.Duplicate_Declaration,
                  Source  => Syn.Source_Of (Of_Tree),
                  Where   => Syn.Anchor (Of_Tree, Node),
                  Message => "`" & Spelled (Named)
                             & "` is declared twice in one scope",
                  Note    => "[1850]: only an inner scope may shadow an"
                             & " outer name, and these are one scope",
                  Related => Landin.Provenance.Site
                               (Written.all, Earlier),
                  Because => "the declaration that keeps the name",
                  Into    => Found);
               return;
            end if;

            declare
               Made : constant Landin.Resolution.Declaration_Id :=
                 Landin.Resolution.Declare_Name
                   (Meanings.all, Written.all, Of_Tree, Node, Inside,
                    Inherits_Public);
            begin
               pragma Assert (Made /= Landin.Resolution.No_Declaration);
            end;

            --  [1795] made a type position a place a name can stand, so
            --  the type a declaration writes down is resolved like any
            --  other name.  Before it, every type was one of the scalars
            --  the parser knew and there was nothing here to look up.
            if Resolve_Declared
              and then Syn.Kind (Of_Tree, Node)
                       in Syn.Binding | Syn.Parameter | Syn.Named_Return
            then
               Resolve (Of_Tree, Owned_Type (Of_Tree, Node), Inside);
            elsif Resolve_Declared
              and then Syn.Kind (Of_Tree, Node) = Syn.Type_Declaration
            then
               Resolve (Of_Tree, Syn.Declared_Type (Of_Tree, Node),
                        Inside);
            end if;
         end;
      end Declare_One;

      --  [0790] names runtime parameter labels, not lexical names.  The same
      --  structural association therefore serves declarations, anonymous
      --  routines and function types; no declaration is invented for a label
      --  in a written type [1800].  Missing and duplicated labels remain
      --  retained for the reference checker to diagnose.
      procedure Associate_Return_Sources
        (Of_Tree : Syn.Tree; Signature_Node : Syn.Node_Id)
      is
         procedure Associate (Source : Syn.Node_Id);

         procedure Associate (Source : Syn.Node_Id) is
         begin
            for Position in
              1 .. Syn.Parameter_Count (Of_Tree, Signature_Node)
            loop
               if Syn.Name
                    (Of_Tree,
                     Syn.Nth_Parameter (Of_Tree, Signature_Node, Position))
                  = Syn.Name (Of_Tree, Source)
               then
                  Landin.Resolution.Associate_Return_Source
                    (Meanings.all, Of_Tree, Source, Position);
                  exit;
               end if;
            end loop;
         end Associate;
      begin
         for Which in 1 .. Syn.Return_Count (Of_Tree, Signature_Node) loop
            declare
               Returned : constant Syn.Node_Id :=
                 Syn.Nth_Return (Of_Tree, Signature_Node, Which);
               --  [0100]: a later shared name's sources are the first
               --  name's nodes, already associated.
               Owned : constant Natural :=
                 (if Syn.Shares_Declared_Type (Of_Tree, Returned) then 0
                  else Syn.Return_Source_Count (Of_Tree, Returned));
            begin
               for Source_Index in 1 .. Owned loop
                  Associate
                    (Syn.Nth_Return_Source (Of_Tree, Returned, Source_Index));
               end loop;
            end;
         end loop;
         --  D445: an `escaping into` target names a parameter label the
         --  same way, and a later shared name's target is the first's.
         for Which in 1 .. Syn.Parameter_Count (Of_Tree, Signature_Node) loop
            declare
               Parameter : constant Syn.Node_Id :=
                 Syn.Nth_Parameter (Of_Tree, Signature_Node, Which);
            begin
               if not Syn.Shares_Declared_Type (Of_Tree, Parameter)
                 and then Syn.Escaping_Target (Of_Tree, Parameter)
                   /= Syn.No_Node
               then
                  Associate (Syn.Escaping_Target (Of_Tree, Parameter));
               end if;
            end;
         end loop;
      end Associate_Return_Sources;

      --  [1840]: all signature binders are collected before any written
      --  type is resolved.  Runtime binders share this rule with statics,
      --  even when a later value name shadows an enclosing type alias.
      procedure Resolve_Runtime_Signature_Types
        (Of_Tree : Syn.Tree;
         Node : Syn.Node_Id;
         Inside : Landin.Resolution.Scope_Id)
      is
      begin
         for Which in 1 .. Syn.Parameter_Count (Of_Tree, Node) loop
            Resolve
              (Of_Tree, Owned_Type
                 (Of_Tree, Syn.Nth_Parameter (Of_Tree, Node, Which)), Inside);
         end loop;
         for Which in 1 .. Syn.Return_Count (Of_Tree, Node) loop
            Resolve
              (Of_Tree, Owned_Type
                 (Of_Tree, Syn.Nth_Return (Of_Tree, Node, Which)), Inside);
         end loop;
      end Resolve_Runtime_Signature_Types;

      --  Resolve an ambiguous compact projection as type syntax.  A bare
      --  Name_Reference is intentionally quiet when no declaration matches:
      --  it may be one of the predeclared scalar names, exactly as a parsed
      --  Type_Name would be.  A match is still bound once so declared type
      --  actuals and forwarded fixed formals retain their identity.
      procedure Resolve_Type_View
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id) is
      begin
         if Node = Syn.No_Node then
            return;
         end if;

         if Syn.Kind (Of_Tree, Node) = Syn.Name_Reference then
            declare
               Named : constant Landin.Source.Names.Name_Id :=
                 Syn.Name (Of_Tree, Node);
               Meant : constant Landin.Resolution.Declaration_Id :=
                 (if Named = Landin.Source.Names.No_Name
                  then Landin.Resolution.No_Declaration
                  else Landin.Resolution.Visible
                    (Meanings.all, Inside, Named));
            begin
               if Meant /= Landin.Resolution.No_Declaration then
                  Landin.Resolution.Bind
                    (Meanings.all, Of_Tree, Node, Meant);
               end if;
            end;
            return;
         elsif Syn.Kind (Of_Tree, Node) = Syn.Call then
            Resolve_Type_View
              (Of_Tree, Syn.Callee_Of (Of_Tree, Node), Inside);
            for Which in 1 .. Syn.Argument_Count (Of_Tree, Node) loop
               Resolve_Type_View
                 (Of_Tree, Syn.Nth_Argument (Of_Tree, Node, Which), Inside);
            end loop;
            return;
         end if;

         Resolve (Of_Tree, Node, Inside);
      end Resolve_Type_View;

      function Is_Builtin_Conversion
        (Of_Tree : Syn.Tree; Callee : Syn.Node_Id) return Boolean
      is
      begin
         if Syn.Kind (Of_Tree, Callee) /= Syn.Name_Reference then
            return False;
         end if;
         for Scalar in Landin.Types.Scalar_Name loop
            if Landin.Types.Spelling (Scalar)
              = Spelled (Syn.Name (Of_Tree, Callee))
            then
               return True;
            end if;
         end loop;
         for View in Landin.Types.Text_View loop
            if Landin.Types.Spelling (View)
              = Spelled (Syn.Name (Of_Tree, Callee))
            then
               return True;
            end if;
         end loop;
         --  D237: a refused type name written as a conversion is the
         --  checker's to refuse by name, as it is in type position.
         for Refused in Landin.Diagnostics.Checking.Refused_Type_Name loop
            if Landin.Diagnostics.Checking.Spelling (Refused)
              = Spelled (Syn.Name (Of_Tree, Callee))
            then
               return True;
            end if;
         end loop;
         return False;
      end Is_Builtin_Conversion;

      --  [0980]/D72: bind and classify the direct callee first.  Only the
      --  projection selected by a matched formal or construction role is
      --  then resolved; the other projection remains immutable syntax, not a
      --  second set of name uses.  Position is role-local: runtime positions
      --  are ABI positions, while static formal positions are source order.
      procedure Resolve_Labeled_Application
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id)
      is
         Callee : constant Syn.Node_Id := Syn.Callee_Of (Of_Tree, Node);
         Named  : constant Landin.Source.Names.Name_Id :=
           (if Syn.Kind (Of_Tree, Callee) = Syn.Name_Reference
            then Syn.Name (Of_Tree, Callee)
            else Landin.Source.Names.No_Name);
         Meant  : Landin.Resolution.Declaration_Id :=
           (if Named = Landin.Source.Names.No_Name
            then Landin.Resolution.No_Declaration
            else Landin.Resolution.Visible (Meanings.all, Inside, Named));
         Class : Landin.Resolution.Application_Class :=
           Landin.Resolution.Unclassified_Application;
         Direct_Function : Boolean := False;
      begin
         if Syn.Kind (Of_Tree, Callee) = Syn.Name_Reference then
            if Meant = Landin.Resolution.No_Declaration then
               --  Builtin conversion spellings keep checker ownership.
               --  Other absent names are ordinary unresolved value uses,
               --  even while their application cannot yet be classified.
               if not Is_Builtin_Conversion (Of_Tree, Callee) then
                  Resolve (Of_Tree, Callee, Inside);
               end if;
            else
               Landin.Resolution.Bind (Meanings.all, Of_Tree, Callee, Meant);
               case Landin.Resolution.Sort_Of (Meanings.all, Meant) is
                  when Landin.Resolution.Module_Function =>
                     Class := Landin.Resolution.Function_Call;
                     Direct_Function := True;
                  when Landin.Resolution.Module_Type =>
                     Class := Landin.Resolution.Type_Construction;
                  when Landin.Resolution.Case_Name =>
                     Class := Landin.Resolution.Case_Construction;
                  when others =>
                     --  A binding may hold a function value.  Its structural
                     --  signature is a checking fact, so runtime matching is
                     --  deliberately completed there.
                     Class := Landin.Resolution.Function_Call;
               end case;
            end if;
         else
            --  Selected and otherwise indirect callees are ordinary
            --  expressions.  Resolve the complete callee before any written
            --  argument, preserving [0410]'s semantic walk order.
            Resolve (Of_Tree, Callee, Inside);
            if Landin.Resolution.Verdict_Of
                 (Meanings.all, Of_Tree, Callee) = Landin.Resolution.Bound
            then
               --  A qualified module member is syntactically a selection,
               --  but resolution has made its declaration just as direct as
               --  an unqualified name.  Its declaration sort therefore
               --  decides between call and construction too [1420].
               Meant := Landin.Resolution.Bound_To
                 (Meanings.all, Of_Tree, Callee);
               case Landin.Resolution.Sort_Of (Meanings.all, Meant) is
                  when Landin.Resolution.Module_Function =>
                     Class := Landin.Resolution.Function_Call;
                     Direct_Function := True;
                  when Landin.Resolution.Module_Type =>
                     Class := Landin.Resolution.Type_Construction;
                  when Landin.Resolution.Case_Name =>
                     Class := Landin.Resolution.Case_Construction;
                  when others =>
                     Class := Landin.Resolution.Function_Call;
               end case;
            else
               Class := Landin.Resolution.Function_Call;
            end if;
         end if;

         Landin.Resolution.Classify
           (Meanings.all, Of_Tree, Node, Class);

         if Class = Landin.Resolution.Function_Call and Direct_Function then
            declare
               Callee_Tree : constant not null access constant Syn.Tree :=
                 Trees.Tree_Of
                   (Landin.Resolution.Source_Of (Meanings.all, Meant));
               Declaration : constant Syn.Node_Id :=
                 Landin.Resolution.Node_Of (Meanings.all, Meant);
               Parameter_Total : constant Natural :=
                 Syn.Parameter_Count (Callee_Tree.all, Declaration);
               Matches : Formal_Maps.Map;
               Has_Label : Boolean := False;
               Next_Runtime : Natural := 1;
            begin
               for Which in 1 .. Syn.Argument_Count (Of_Tree, Node) loop
                  if Syn.Argument_Label
                    (Of_Tree, Syn.Nth_Argument (Of_Tree, Node, Which))
                      /= Landin.Source.Names.No_Name
                  then
                     Has_Label := True;
                     exit;
                  end if;
               end loop;

               --  Resolve each declaration name once.  Generic formals win
               --  over runtime parameters of the same name, as in the
               --  source-ordered searches this replaces.
               if Has_Label then
                  for Static in 1 .. Syn.Generic_Formal_Count
                    (Callee_Tree.all, Declaration)
                  loop
                     declare
                        Candidate : constant Syn.Node_Id :=
                          Syn.Nth_Generic_Formal
                            (Callee_Tree.all, Declaration, Static);
                        Named : constant Landin.Source.Names.Name_Id :=
                          Syn.Name (Callee_Tree.all, Candidate);
                     begin
                        if not Matches.Contains (Named) then
                           Matches.Insert
                             (Named,
                              (Role =>
                                 (if Syn.Kind (Callee_Tree.all, Candidate)
                                       = Syn.Type_Formal
                                  then Landin.Resolution.Type_Argument
                                  else Landin.Resolution.Fixed_Argument),
                               Position => Static));
                        end if;
                     end;
                  end loop;
               end if;

               if Has_Label then
                  for Runtime in 1 .. Parameter_Total loop
                     declare
                        Candidate : constant Syn.Node_Id :=
                          Syn.Nth_Parameter
                            (Callee_Tree.all, Declaration, Runtime);
                        Named : constant Landin.Source.Names.Name_Id :=
                          Syn.Name (Callee_Tree.all, Candidate);
                     begin
                        if not Matches.Contains (Named) then
                           Matches.Insert
                             (Named,
                              (Role => Landin.Resolution.Runtime_Argument,
                               Position => Runtime));
                        end if;
                     end;
                  end loop;
               end if;

               for Which in 1 .. Syn.Argument_Count (Of_Tree, Node) loop
                  declare
                     Argument : constant Syn.Node_Id :=
                       Syn.Nth_Argument (Of_Tree, Node, Which);
                     Label : constant Landin.Source.Names.Name_Id :=
                       Syn.Argument_Label (Of_Tree, Argument);
                     Role : Landin.Resolution.Argument_Role :=
                       Landin.Resolution.Unmatched_Argument;
                     Position : Natural := 0;
                  begin
                     if Syn.Is_Fill_Argument (Of_Tree, Argument) then
                        Role := Landin.Resolution.Fill_Argument;
                     elsif Label = Landin.Source.Names.No_Name then
                        --  Positional arguments consume visible runtime
                        --  parameters in order.  A caller parameter never
                        --  consumes one of these arguments.
                        while Next_Runtime in 1 .. Parameter_Total loop
                           declare
                              Runtime : constant Positive :=
                                Positive (Next_Runtime);
                              Candidate : constant Syn.Node_Id :=
                                Syn.Nth_Parameter
                                  (Callee_Tree.all, Declaration, Runtime);
                           begin
                              Next_Runtime :=
                                (if Next_Runtime = Parameter_Total
                                 then 0 else Next_Runtime + 1);
                              if not Syn.Is_Caller
                                (Callee_Tree.all, Candidate)
                              then
                                 Role := Landin.Resolution.Runtime_Argument;
                                 Position := Runtime;
                                 exit;
                              end if;
                           end;
                        end loop;
                     else
                        if Matches.Contains (Label) then
                           declare
                              Found : constant Formal_Match :=
                                Matches.Element (Label);
                           begin
                              Role := Found.Role;
                              Position := Found.Position;
                           end;
                        end if;
                     end if;

                     if Role /= Landin.Resolution.Unmatched_Argument then
                        Landin.Resolution.Match_Argument
                          (Meanings.all, Of_Tree, Argument, Role, Position);
                        if Role = Landin.Resolution.Type_Argument then
                           Resolve_Type_View
                             (Of_Tree,
                              Syn.Type_Projection (Of_Tree, Argument), Inside);
                        else
                           Resolve
                             (Of_Tree,
                              Syn.Expression_Projection
                                (Of_Tree, Argument), Inside);
                        end if;
                     else
                        --  Unknown runtime labels are still expressions.  A
                        --  type-only RHS stays unvisited and the shared call
                        --  matcher owns the one source diagnostic.
                        Resolve
                          (Of_Tree,
                           Syn.Expression_Projection (Of_Tree, Argument),
                           Inside);
                     end if;
                  end;
               end loop;
            end;
         elsif Class in Landin.Resolution.Function_Call
                          | Landin.Resolution.Unclassified_Application
         then
            --  Only checking has a stored function's structural signature.
            --  Unknown callees still have written runtime projections to
            --  resolve; type-only arguments await a known formal role.
            for Which in 1 .. Syn.Argument_Count (Of_Tree, Node) loop
               Resolve
                 (Of_Tree,
                  Syn.Expression_Projection
                    (Of_Tree, Syn.Nth_Argument (Of_Tree, Node, Which)),
                  Inside);
            end loop;
         elsif Class in Landin.Resolution.Type_Construction
                          | Landin.Resolution.Case_Construction
         then
            for Which in 1 .. Syn.Argument_Count (Of_Tree, Node) loop
               declare
                  Argument : constant Syn.Node_Id :=
                    Syn.Nth_Argument (Of_Tree, Node, Which);
                  Role : constant Landin.Resolution.Argument_Role :=
                    (if Syn.Is_Fill_Argument (Of_Tree, Argument)
                     then Landin.Resolution.Fill_Argument
                     elsif Class = Landin.Resolution.Case_Construction
                     then Landin.Resolution.Payload_Argument
                     else Landin.Resolution.Field_Argument);
               begin
                  Landin.Resolution.Match_Argument
                    (Meanings.all, Of_Tree, Argument, Role, Which);
                  Resolve
                    (Of_Tree,
                     Syn.Expression_Projection (Of_Tree, Argument), Inside);
               end;
            end loop;
         end if;

         --  The neutral application carries the same recovery slot as Call.
         --  Its bound error and body must therefore open and walk the same
         --  scope after the callee and written arguments have been resolved.
         if Syn.Recovery_Of (Of_Tree, Node) /= Syn.No_Node then
            declare
               Recovery : constant Syn.Node_Id :=
                 Syn.Recovery_Of (Of_Tree, Node);
               Runs : constant Syn.Node_Id :=
                 Syn.Else_Body (Of_Tree, Recovery);
               Recovery_Scope : constant Landin.Resolution.Scope_Id :=
                 Landin.Resolution.Open_Scope
                   (Meanings.all, Landin.Resolution.Block, Inside);
            begin
               Landin.Resolution.Record_Scope
                 (Meanings.all, Of_Tree, Recovery, Recovery_Scope);
               Declare_One (Of_Tree, Recovery, Recovery_Scope);
               if Syn.Kind (Of_Tree, Runs) = Syn.Block then
                  Landin.Resolution.Record_Scope
                    (Meanings.all, Of_Tree, Runs, Recovery_Scope);
                  Walk_Block (Of_Tree, Runs, Recovery_Scope);
               else
                  Resolve (Of_Tree, Runs, Recovery_Scope);
               end if;
            end;
         end if;
      end Resolve_Labeled_Application;

      --  D1260: a scalar or text type reference is looked up as any name
      --  is, so the nearest declaration of its spelling is what it names,
      --  a function or a binding included, and the checker refuses one
      --  that is no type.  Only a spelling nothing declares is left for
      --  the checker to give its predeclared type; packed-width Type_Name
      --  nodes remain special.
      procedure Resolve
        (Of_Tree : Syn.Tree;
         Node    : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id;
         Assignment_Destination : Boolean := False) is
      begin
         if Node = Syn.No_Node then
            return;
         end if;

         --  D437: configuration already read this compiler fact in a
         --  module value; its atom operand is no name to look up.
         if Landin.Configuration.Fact_At
           (Activity.all, Syn.Source_Of (Of_Tree), Node)
           /= Landin.Configuration.No_Fact
         then
            return;
         end if;

         --  An atom fact compared outside configuration and module values
         --  is one mistake: the fact is refused below, and its atom
         --  operand, `linux` in `compiler.os == linux`, is the fact's
         --  domain rather than a second unknown name.
         if Syn.Kind (Of_Tree, Node) in Syn.Equal_To | Syn.Not_Equal_To then
            declare
               function Atom_Fact (Operand : Syn.Node_Id) return Boolean
                 is (Syn.Kind (Of_Tree, Operand) = Syn.Member_Selection
                     and then Syn.Kind
                       (Of_Tree, Syn.Target_Of (Of_Tree, Operand))
                         = Syn.Name_Reference
                     and then Spelled (Syn.Name
                       (Of_Tree, Syn.Target_Of (Of_Tree, Operand)))
                         = "compiler"
                     and then Landin.Configuration.Is_Atom_Fact_Name
                       (Spelled (Syn.Name (Of_Tree, Operand))));
               function Atom_Word (Operand : Syn.Node_Id) return Boolean
                 is (Syn.Kind (Of_Tree, Operand) = Syn.Name_Reference
                     and then Landin.Configuration.Is_Configuration_Atom
                       (Spelled (Syn.Name (Of_Tree, Operand))));
               Left : constant Syn.Node_Id := Syn.Left_Of (Of_Tree, Node);
               Right : constant Syn.Node_Id := Syn.Right_Of (Of_Tree, Node);
            begin
               if (Atom_Fact (Left) and then Atom_Word (Right))
                 or else (Atom_Fact (Right) and then Atom_Word (Left))
               then
                  Resolve
                    (Of_Tree, (if Atom_Fact (Left) then Left else Right),
                     Inside);
                  return;
               end if;
            end;
         end if;

         if Landin.Configuration.Assembly_Call
           (Spellings.all, Of_Tree, Node)
         then
            --  Fixed text belongs to the assembly boundary.  [1630]'s
            --  operand writes a type and an input in the surrounding
            --  scope; its own name declares nothing any scope can see, and
            --  its register is the target's to answer for.
            for I in 2 .. Syn.Argument_Count (Of_Tree, Node) loop
               declare
                  Argument : constant Syn.Node_Id :=
                    Syn.Nth_Argument (Of_Tree, Node, I);
               begin
                  if Syn.Kind (Of_Tree, Argument) = Syn.Assembly_Operand then
                     Resolve
                       (Of_Tree, Syn.Operand_Type (Of_Tree, Argument),
                        Inside);
                     Resolve
                       (Of_Tree, Syn.Operand_Input (Of_Tree, Argument),
                        Inside);
                  else
                     Resolve (Of_Tree, Argument, Inside);
                  end if;
               end;
            end loop;
            return;
         end if;

         --  [1560]'s explicit trap and D949's unscanned text name no
         --  declaration.  Written arguments still resolve, so the checker
         --  refuses them and not their names.
         if Landin.Configuration.Unreachable_Call
           (Spellings.all, Of_Tree, Node)
           or else Landin.Configuration.Unvalidated_Text_Call
             (Spellings.all, Of_Tree, Node)
           or else Landin.Configuration.Square_Root_Call
             (Spellings.all, Of_Tree, Node)
           or else Landin.Configuration.Fused_Multiply_Add_Call
             (Spellings.all, Of_Tree, Node)
         then
            for I in 1 .. Syn.Argument_Count (Of_Tree, Node) loop
               Resolve (Of_Tree, Syn.Nth_Argument (Of_Tree, Node, I), Inside);
            end loop;
            return;
         end if;

         --  D4218: the operand of `compiler.name` or `compiler.summary`
         --  may name a module or a scalar type, which no other expression
         --  may, so a lone name no value takes that an import binds or
         --  [1790] predeclares is left unresolved here and answered by the
         --  checker as that module or type.
         if Landin.Configuration.Declaration_Text_Call
           (Spellings.all, Of_Tree, Node)
         then
            for I in 1 .. Syn.Argument_Count (Of_Tree, Node) loop
               declare
                  Argument : constant Syn.Node_Id :=
                    Syn.Nth_Argument (Of_Tree, Node, I);
               begin
                  if Syn.Kind (Of_Tree, Argument) /= Syn.Name_Reference
                    or else Res.Visible
                      (Meanings.all, Inside, Syn.Name (Of_Tree, Argument))
                        /= Res.No_Declaration
                    or else
                      (Res.Imported_Module_Of
                         (Meanings.all, Syn.Source_Of (Of_Tree),
                          Syn.Name (Of_Tree, Argument))
                           = Landin.Modules.No_Module
                       and then
                         (for all Scalar in Landin.Types.Scalar_Name =>
                            Spelled (Syn.Name (Of_Tree, Argument))
                              /= Landin.Types.Spelling (Scalar)))
                  then
                     Resolve (Of_Tree, Argument, Inside);
                  end if;
               end;
            end loop;
            return;
         end if;

         declare
            use type Landin.Memory.Operation;
            Op : constant Landin.Memory.Operation :=
              Landin.Configuration.Memory_Call
                (Spellings.all, Of_Tree, Node);
         begin
            if Op /= Landin.Memory.No_Operation then
               for I in 1 .. Natural'Min
                 (Landin.Memory.Source_Arguments (Op),
                  Syn.Argument_Count (Of_Tree, Node))
               loop
                  Resolve
                    (Of_Tree, Syn.Nth_Argument (Of_Tree, Node, I), Inside);
               end loop;
               if Landin.Configuration.Compiler_Member
                 (Spellings.all, Of_Tree, Syn.Callee_Of (Of_Tree, Node))
                   = "register_write"
                 and then Syn.Argument_Count (Of_Tree, Node) >= 5
               then
                  Resolve
                    (Of_Tree, Syn.Nth_Argument (Of_Tree, Node, 5), Inside);
               end if;
               return;
            end if;
         end;

         if Syn.Kind (Of_Tree, Node)
           in Syn.Function_Type | Syn.Concept_Entry
         then
            Associate_Return_Sources (Of_Tree, Node);
         end if;

         --  D124: control forms can now occur anywhere an expression can.
         --  Their conditions and subjects use the surrounding scope, while
         --  every answer block owns the same sibling scope it did when the
         --  form could only be a statement.  Keep that rule here, in the
         --  general expression walk, rather than at one statement caller.
         case Syn.Kind (Of_Tree, Node) is
            when Syn.Labeled_Application =>
               Resolve_Labeled_Application (Of_Tree, Node, Inside);
               return;

            when Syn.Call =>
               declare
                  Callee : constant Syn.Node_Id :=
                    Syn.Callee_Of (Of_Tree, Node);
               begin
                  if Syn.Kind (Of_Tree, Callee) in Syn.Type_Reference_Kind
                    or else Is_Builtin_Conversion (Of_Tree, Callee)
                  then
                     Resolve_Type_View (Of_Tree, Callee, Inside);
                  else
                     Resolve (Of_Tree, Callee, Inside);
                  end if;
               end;
               for Argument in 1 .. Syn.Argument_Count (Of_Tree, Node) loop
                  declare
                     Written : constant Syn.Node_Id :=
                       Syn.Nth_Argument (Of_Tree, Node, Argument);
                  begin
                     --  [1630]'s operand on another callee is the checker's
                     --  to refuse; its type and input still resolve here.
                     if Syn.Kind (Of_Tree, Written) = Syn.Assembly_Operand
                     then
                        Resolve
                          (Of_Tree, Syn.Operand_Type (Of_Tree, Written),
                           Inside);
                        Resolve
                          (Of_Tree, Syn.Operand_Input (Of_Tree, Written),
                           Inside);
                     else
                        Resolve (Of_Tree, Written, Inside);
                     end if;
                  end;
               end loop;

               if Syn.Recovery_Of (Of_Tree, Node) /= Syn.No_Node then
                  declare
                     Recovery : constant Syn.Node_Id :=
                       Syn.Recovery_Of (Of_Tree, Node);
                     Runs : constant Syn.Node_Id :=
                       Syn.Else_Body (Of_Tree, Recovery);
                     Recovery_Scope : constant Landin.Resolution.Scope_Id :=
                       Landin.Resolution.Open_Scope
                         (Meanings.all, Landin.Resolution.Block, Inside);
                  begin
                     Landin.Resolution.Record_Scope
                       (Meanings.all, Of_Tree, Recovery, Recovery_Scope);
                     Declare_One (Of_Tree, Recovery, Recovery_Scope);
                     if Syn.Kind (Of_Tree, Runs) = Syn.Block then
                        Landin.Resolution.Record_Scope
                          (Meanings.all, Of_Tree, Runs, Recovery_Scope);
                        Walk_Block (Of_Tree, Runs, Recovery_Scope);
                     else
                        Resolve (Of_Tree, Runs, Recovery_Scope);
                     end if;
                  end;
               end if;
               return;

            when Syn.If_Statement =>
               for Arm in 1 .. Syn.Arm_Count (Of_Tree, Node) loop
                  declare
                     This : constant Syn.Node_Id :=
                       Syn.Nth_Arm (Of_Tree, Node, Arm);
                     Test : constant Syn.Node_Id :=
                       Syn.Condition_Of (Of_Tree, This);
                     Runs : constant Syn.Node_Id :=
                       Syn.Body_Of (Of_Tree, This);
                  begin
                     if Syn.Kind (Of_Tree, Test) = Syn.Binding then
                        --  D185: the initializer precedes its declaration,
                        --  then the binding and guarded body share one new
                        --  scope.  A later arm is a sibling and cannot see it.
                        declare
                           Arm_Scope : constant Landin.Resolution.Scope_Id :=
                             Landin.Resolution.Open_Scope
                               (Meanings.all, Landin.Resolution.Block,
                                Inside);
                        begin
                           Resolve
                             (Of_Tree, Syn.Value_Of (Of_Tree, Test), Inside);
                           Landin.Resolution.Record_Scope
                             (Meanings.all, Of_Tree, Runs, Arm_Scope);
                           Declare_One
                             (Of_Tree, Test, Arm_Scope,
                              Resolve_Declared => False);
                           Resolve
                             (Of_Tree, Syn.Declared_Type (Of_Tree, Test),
                              Inside);
                           Walk_Block (Of_Tree, Runs, Arm_Scope);
                        end;
                     else
                        Resolve (Of_Tree, Test, Inside);
                        Walk_Scoped_Block (Of_Tree, Runs, Inside);
                     end if;
                  end;
               end loop;

               if Syn.Else_Body (Of_Tree, Node) /= Syn.No_Node then
                  Walk_Scoped_Block
                    (Of_Tree, Syn.Else_Body (Of_Tree, Node), Inside);
               end if;
               return;

            when Syn.Match_Statement =>
               Resolve
                 (Of_Tree, Syn.Match_Subject (Of_Tree, Node), Inside);

               for Arm in 1 .. Syn.Match_Arm_Count (Of_Tree, Node) loop
                  declare
                     This : constant Syn.Node_Id :=
                       Syn.Nth_Match_Arm (Of_Tree, Node, Arm);
                     Runs : constant Syn.Node_Id :=
                       Syn.Body_Of (Of_Tree, This);
                     Arm_Scope : constant Landin.Resolution.Scope_Id :=
                       Landin.Resolution.Open_Scope
                         (Meanings.all, Landin.Resolution.Block, Inside);
                  begin
                     for Label in 1 .. Syn.Match_Label_Count (Of_Tree, This)
                     loop
                        Resolve
                          (Of_Tree, Syn.Nth_Match_Label (Of_Tree, This, Label),
                           Inside);
                     end loop;
                     Landin.Resolution.Record_Scope
                       (Meanings.all, Of_Tree, Runs, Arm_Scope);

                     for Binding in
                       1 .. Syn.Match_Binding_Count (Of_Tree, This)
                     loop
                        Declare_One
                          (Of_Tree,
                           Syn.Nth_Match_Binding
                             (Of_Tree, This, Binding),
                           Arm_Scope);
                     end loop;

                     Walk_Block (Of_Tree, Runs, Arm_Scope);
                  end;
               end loop;
               return;

            when Syn.Bare_Block =>
               Walk_Scoped_Block
                 (Of_Tree, Syn.Body_Of (Of_Tree, Node), Inside);
               return;

            when Syn.Loop_Statement | Syn.While_Statement =>
               if Syn.Kind (Of_Tree, Node) = Syn.While_Statement then
                  declare
                     Test : constant Syn.Node_Id :=
                       Syn.Condition_Of (Of_Tree, Node);
                     Runs : constant Syn.Node_Id :=
                       Syn.Loop_Body (Of_Tree, Node);
                  begin
                     if Syn.Kind (Of_Tree, Test) = Syn.Binding then
                        declare
                           Body_Scope : constant
                             Landin.Resolution.Scope_Id :=
                               Landin.Resolution.Open_Scope
                                 (Meanings.all, Landin.Resolution.Block,
                                  Inside);
                        begin
                           Resolve
                             (Of_Tree, Syn.Value_Of (Of_Tree, Test), Inside);
                           Landin.Resolution.Record_Scope
                             (Meanings.all, Of_Tree, Runs, Body_Scope);
                           Declare_One
                             (Of_Tree, Test, Body_Scope,
                              Resolve_Declared => False);
                           Resolve
                             (Of_Tree, Syn.Declared_Type (Of_Tree, Test),
                              Inside);
                           Walk_Block (Of_Tree, Runs, Body_Scope);
                        end;
                     else
                        Resolve (Of_Tree, Test, Inside);
                        Walk_Scoped_Block (Of_Tree, Runs, Inside);
                     end if;
                  end;
               else
                  Walk_Scoped_Block
                    (Of_Tree, Syn.Loop_Body (Of_Tree, Node), Inside);
               end if;
               return;

            when Syn.For_Statement =>
               Resolve
                 (Of_Tree, Syn.Traversal_Lower (Of_Tree, Node), Inside);
               if Syn.Traversal_Upper (Of_Tree, Node) /= Syn.No_Node then
                  Resolve
                    (Of_Tree, Syn.Traversal_Upper (Of_Tree, Node), Inside);
               end if;
               declare
                  Runs : constant Syn.Node_Id :=
                    Syn.Loop_Body (Of_Tree, Node);
                  Body_Scope : constant Landin.Resolution.Scope_Id :=
                    Landin.Resolution.Open_Scope
                      (Meanings.all, Landin.Resolution.Block, Inside);

                  procedure Declare_Traversal (Binding : Syn.Node_Id);

                  procedure Declare_Traversal (Binding : Syn.Node_Id) is
                  begin
                     if Binding = Syn.No_Node then
                        return;
                     end if;
                     Declare_One
                       (Of_Tree, Binding, Body_Scope,
                        Resolve_Declared => False);
                     declare
                        Id : constant Res.Declaration_Id :=
                          Res.Declaration_At
                            (Meanings.all, Syn.Source_Of (Of_Tree), Binding);
                     begin
                        if Id /= Res.No_Declaration then
                           Res.Record_Traversal_Owner
                             (Meanings.all, Of_Tree, Id, Node);
                        end if;
                     end;
                  end Declare_Traversal;
               begin
                  Landin.Resolution.Record_Scope
                    (Meanings.all, Of_Tree, Runs, Body_Scope);
                  Declare_Traversal
                    (Syn.Traversal_Element (Of_Tree, Node));
                  Declare_Traversal
                    (Syn.Traversal_Index (Of_Tree, Node));
                  Walk_Block (Of_Tree, Runs, Body_Scope);
               end;
               return;

            when others =>
               null;
         end case;

         if Syn.Kind (Of_Tree, Node) = Syn.Member_Selection
           and then Syn.Kind (Of_Tree, Syn.Target_Of (Of_Tree, Node))
             in Syn.Name_Reference | Syn.Type_Reference
                  | Syn.Concept_Reference
           and then Reserved_Tool_Name
             (Syn.Name (Of_Tree, Syn.Target_Of (Of_Tree, Node)))
         then
            declare
               Base : constant String := Spelled
                 (Syn.Name (Of_Tree, Syn.Target_Of (Of_Tree, Node)));
               Member : constant String := Spelled (Syn.Name (Of_Tree, Node));
            begin
               Names.Report
                 (Item => Names.Reserved_Tool_Name,
                  Source => Syn.Source_Of (Of_Tree),
                  Where => Syn.Anchor (Of_Tree, Node),
                  Message => "unavailable tool reference: " & Base
                             & "." & Member,
                  Note => Landin.Configuration.Tool_Advice (Base, Member),
                  Into => Found);
            end;
            return;
         end if;

         --  A leading name bound by this file's import prelude is a module
         --  namespace only in a qualified selection.  Locals and signature
         --  names shadow it; the import in turn shadows a declaration in the
         --  file's enclosing module scope [0140] [1450].
         if Syn.Kind (Of_Tree, Node) = Syn.Member_Selection
           and then Syn.Kind
             (Of_Tree, Syn.Target_Of (Of_Tree, Node))
               in Syn.Name_Reference | Syn.Type_Reference
                    | Syn.Concept_Reference
         then
            declare
               Prefix : constant Syn.Node_Id := Syn.Target_Of (Of_Tree, Node);
               Prefix_Name : constant Landin.Source.Names.Name_Id :=
                 Syn.Name (Of_Tree, Prefix);
               Member_Name : constant Landin.Source.Names.Name_Id :=
                 Syn.Name (Of_Tree, Node);
               Lexical : constant Res.Declaration_Id :=
                 Res.Visible (Meanings.all, Inside, Prefix_Name);
               Local_Shadow : constant Boolean :=
                 Lexical /= Res.No_Declaration
                 and then Res.Sort_Of
                   (Meanings.all, Res.Scope_Of (Meanings.all, Lexical))
                     /= Res.Module_Scope;
               Imported : constant Landin.Modules.Module_Id :=
                 Res.Imported_Module_Of
                   (Meanings.all, Syn.Source_Of (Of_Tree), Prefix_Name);
            begin
               if not Local_Shadow
                 and then Imported /= Landin.Modules.No_Module
               then
                  declare
                     Public_Member : constant Res.Declaration_Id :=
                       Res.Visible_Public_In_Module
                         (Meanings.all, Imported, Member_Name);
                     Any_Member : constant Res.Declaration_Id :=
                       Res.Declared_Here
                         (Meanings.all,
                          Res.Module_Scope_Of (Meanings.all, Imported),
                          Member_Name);
                  begin
                     if Public_Member /= Res.No_Declaration then
                        Res.Bind
                          (Meanings.all, Of_Tree, Node, Public_Member);
                     elsif Module_Option_Refused (Imported, Member_Name) then
                        null;
                     elsif Any_Member /= Res.No_Declaration then
                        Names.Report
                          (Item    => Names.Inaccessible_Name,
                           Source  => Syn.Source_Of (Of_Tree),
                           Where   => Syn.Anchor (Of_Tree, Node),
                           Message => "`" & Spelled (Member_Name)
                                      & "` is module-internal",
                           Note    => "[1410]: only a public declaration is"
                                      & " visible across a module boundary",
                           Related => Landin.Provenance.Site
                             (Written.all, Any_Member),
                           Because => "declared without `public` here",
                           Into    => Found);
                     elsif Member_Name /= Landin.Source.Names.No_Name
                       and then Declared_Under_Other_Arm
                         (Imported, Member_Name)
                       and then Under_Cache_Arm
                       and then Landin.Configuration.Profile
                         (Activity.all).Present
                     then
                        Names.Report
                          (Item    => Names.Unresolved_Name,
                           Source  => Syn.Source_Of (Of_Tree),
                           Where   => Syn.Anchor (Of_Tree, Node),
                           Message => "module `" & Spelled (Prefix_Name)
                                      & "` declares `"
                                      & Spelled (Member_Name)
                                      & "` only for a cached profile",
                           Note    => "D972: it is declared where"
                                      & " compiler.feature.cache holds,"
                                      & " which only a description with"
                                      & " compiler.cache makes true; import"
                                      & " a cached description, or"
                                      & " maintain through core/cache's"
                                      & " cacheless provider, which every"
                                      & " target has",
                           Into    => Found);
                     elsif Member_Name /= Landin.Source.Names.No_Name
                       and then Declared_Under_Other_Arm
                         (Imported, Member_Name)
                     then
                        Names.Report
                          (Item    => Names.Unresolved_Name,
                           Source  => Syn.Source_Of (Of_Tree),
                           Where   => Syn.Anchor (Of_Tree, Node),
                           Message => "module `" & Spelled (Prefix_Name)
                                      & "` declares `"
                                      & Spelled (Member_Name)
                                      & "` only for another target",
                           Note    => "[1480]: the module's `fixed if` does"
                                      & " not select that declaration on"
                                      & " this target; it is a call this"
                                      & " system does not have, not a"
                                      & " misspelling",
                           Into    => Found);
                     elsif Member_Name /= Landin.Source.Names.No_Name
                       and then Landin.Modules.Removed.Found
                         (Landin.Modules.Removed.Member
                            (Landin.Modules.Logical_Path
                               (Graph.all, Imported),
                             Spelled (Member_Name)))
                     then
                        declare
                           Row : constant Landin.Modules.Removed.Row :=
                             Landin.Modules.Removed.Member
                               (Landin.Modules.Logical_Path
                                  (Graph.all, Imported),
                                Spelled (Member_Name));
                        begin
                           Names.Report
                             (Item    => Names.Removed_Form,
                              Source  => Syn.Source_Of (Of_Tree),
                              Where   => Syn.Anchor (Of_Tree, Node),
                              Message => "module `" & Spelled (Prefix_Name)
                                         & "` no longer has `"
                                         & Spelled (Member_Name) & "`",
                              Note    => Landin.Modules.Removed.Note (Row),
                              Fixes   => Removed_Member_Fixes
                                (Of_Tree, Node, Imported, Row),
                              Into    => Found);
                        end;
                     elsif Member_Name /= Landin.Source.Names.No_Name then
                        Names.Report
                          (Item    => Names.Unresolved_Name,
                           Source  => Syn.Source_Of (Of_Tree),
                           Where   => Syn.Anchor (Of_Tree, Node),
                           Message => "module `" & Spelled (Prefix_Name)
                                      & "` has no member `"
                                      & Spelled (Member_Name) & "`",
                           Note    => Missing_Member_Note
                             (Imported, Spelled (Member_Name),
                              Spelled (Prefix_Name) & ".",
                              "[1420]: a plain import exposes only"
                              & " qualified public members"),
                           Fixes   => Near_In_Module
                             (Syn.Source_Of (Of_Tree),
                              Syn.Anchor (Of_Tree, Node),
                              Spelled (Member_Name), Imported),
                           Into    => Found);
                     end if;
                  end;
                  return;
               end if;
            end;
         end if;

         --  Packed-width type spellings are recognized directly by syntax.
         if Syn.Kind (Of_Tree, Node) = Syn.Type_Name then
            return;
         end if;

         if Syn.Kind (Of_Tree, Node)
            in Syn.Name_Reference | Syn.Type_Reference | Syn.Concept_Reference
         then
            declare
               Named : constant Landin.Source.Names.Name_Id :=
                 Syn.Name (Of_Tree, Node);
               Meant : constant Landin.Resolution.Declaration_Id :=
                 (if Named = Landin.Source.Names.No_Name
                  then Landin.Resolution.No_Declaration
                  else Landin.Resolution.Visible
                         (Meanings.all, Inside, Named));
            begin
               if Meant = Landin.Resolution.No_Declaration then
                  --  A refused binding already owns its diagnostic. Check
                  --  it before the configuration-only fallback, which would
                  --  otherwise reinterpret every use as the global option.
                  if Res.Import_Refused
                    (Meanings.all, Syn.Source_Of (Of_Tree), Named)
                    or else Module_Option_Refused
                      (Landin.Modules.Module_Of
                         (Graph.all, Syn.Source_Of (Of_Tree)), Named)
                  then
                     return;
                  end if;
                  if Landin.Provenance.Is_Known
                    (Landin.Configuration.Option_Origin (Activity.all, Named))
                  then
                     Names.Report
                       (Item => Names.Unresolved_Name,
                        Source => Syn.Source_Of (Of_Tree),
                        Where => Syn.Anchor (Of_Tree, Node),
                        Message => "option `" & Spelled (Named)
                                   & "` is configuration-only",
                        Note => "D202 [1530]: an option is available only in"
                                & " fixed conditions, option defaults and"
                                & " compiler assertions; to choose a value"
                                & " by `" & Spelled (Named) & "`, declare it"
                                & " in each arm of a module-level `fixed if`"
                                & " whose condition reads `"
                                & Spelled (Named) & "`",
                        Into => Found);
                     return;
                  end if;
                  --  Bare namespaces do not replace ordinary values.
                  --  Only after lexical lookup finds no value can an
                  --  import explain this otherwise unresolved use.
                  if Syn.Kind (Of_Tree, Node) = Syn.Name_Reference
                    and then Res.Imported_Module_Of
                      (Meanings.all, Syn.Source_Of (Of_Tree), Named)
                        /= Landin.Modules.No_Module
                  then
                     Names.Report
                       (Item => Names.Unresolved_Name,
                        Source => Syn.Source_Of (Of_Tree),
                        Where => Syn.Anchor (Of_Tree, Node),
                        Message => "namespace `" & Spelled (Named)
                                   & "` needs a member selection",
                        Note => "[1860]: an imported namespace has no"
                                & " runtime value of its own",
                        Into => Found);
                     return;
                  end if;
                  --  A type name that resolved to nothing is left to the
                  --  checker, which is the stage that can tell a type the
                  --  tour writes and [1790] omits from a name nobody
                  --  declared.  Reporting here would put the weaker of
                  --  the two answers first.
                  if Syn.Kind (Of_Tree, Node) = Syn.Type_Reference
                    or else
                      (Syn.Kind (Of_Tree, Node) = Syn.Concept_Reference
                       and then Spelled (Named) = "zeroable")
                  then
                     --  Scalar type names and the closed compiler concept have
                     --  no source declaration to bind.  Where it was looked
                     --  for is kept, for the checker's report if it turns
                     --  out to be a misspelling.
                     Res.Leave_Unresolved
                       (Meanings.all, Of_Tree, Node, Inside);
                  --  D242: an import of this name was refused in this file, so
                  --  the name is not a misspelling and its visibility was
                  --  already decided and reported once.  The refusal stands;
                  --  only the repetition goes.
                  elsif Res.Import_Refused
                    (Meanings.all, Syn.Source_Of (Of_Tree), Named)
                  then
                     null;
                  --  [1790]: a scalar type is predeclared, so its name is
                  --  in every scope; written where a value belongs it is
                  --  not a misspelling.  Converting a value to it is a
                  --  call, `i32(x)` [0700].
                  elsif Named /= Landin.Source.Names.No_Name
                    and then
                      (for some Scalar in Landin.Types.Scalar_Name =>
                         Spelled (Named) = Landin.Types.Spelling (Scalar))
                  then
                     Names.Report
                       (Item    => Names.Unresolved_Name,
                        Source  => Syn.Source_Of (Of_Tree),
                        Where   => Syn.Anchor (Of_Tree, Node),
                        Message => "`" & Spelled (Named)
                                   & "` is a type, and a type is not a"
                                   & " value",
                        Note    =>
                          (if Named_Call_Form (Of_Tree, Node) /= ""
                           then "[1300]: a generic routine is given a type"
                                & " by its formal's name, and then every"
                                & " argument by name, as in `"
                                & Named_Call_Form (Of_Tree, Node) & "`"
                           else "[0700]: a value is converted to `"
                                & Spelled (Named) & "` by calling it, as"
                                & " in `" & Spelled (Named) & "(value)`"),
                        Into    => Found);
                  --  [1750]: the name is an argument of a call that the
                  --  line above ran on into, through a `(` that begins
                  --  this line.  That line end is the mistake to name.
                  elsif Named /= Landin.Source.Names.No_Name
                    and then Syn.Continued_Around (Of_Tree, Node)
                               /= Syn.No_Node
                  then
                     Names.Report
                       (Item    => Names.Unresolved_Name,
                        Source  => Syn.Source_Of (Of_Tree),
                        Where   => Syn.Anchor (Of_Tree, Node),
                        Message => "`" & Spelled (Named)
                                   & "` is not declared here, because the"
                                   & " `(` that begins this line continues"
                                   & " the line above as a call",
                        Note    => "[1750]: a line end ends no statement;"
                                   & " assign a value that begins with a"
                                   & " parenthesis to its place, or begin"
                                   & " a struct value with its type's name",
                        Into    => Found);
                  elsif Named /= Landin.Source.Names.No_Name
                    and then Imported_Case (Named, Inside) /= ""
                  then
                     --  [1440]: an imported module's case is reached
                     --  through its module's name, as everything else
                     --  public in it is, unless the import selects it.
                     Names.Report
                       (Item    => Names.Unresolved_Name,
                        Source  => Syn.Source_Of (Of_Tree),
                        Where   => Syn.Anchor (Of_Tree, Node),
                        Message => "`" & Spelled (Named)
                                   & "` is not declared in any scope this"
                                   & " reaches",
                        Note    => "[1440]: `" & Spelled (Named) & "` is a"
                                   & " case of a type in an imported module,"
                                   & " and is written with the module's"
                                   & " name, `"
                                   & Imported_Case (Named, Inside) & "`",
                        Fixes   =>
                          [Landin.Diagnostics.Fixes.Respell
                             (Syn.Source_Of (Of_Tree),
                              Syn.Anchor (Of_Tree, Node),
                              Imported_Case (Named, Inside))],
                        Into    => Found);
                  elsif Named /= Landin.Source.Names.No_Name
                    and then Wanted_Imports.Found
                      (Wanted_Imports.Wanted (Context, Of_Tree, Node))
                  then
                     --  D2174: the prefix names a module the file
                     --  could import, and the note says which.
                     declare
                        Missing : constant Wanted_Imports.Answer :=
                          Wanted_Imports.Wanted (Context, Of_Tree, Node);
                     begin
                        Names.Report
                          (Item    => Names.Unresolved_Name,
                           Source  => Syn.Source_Of (Of_Tree),
                           Where   => Syn.Anchor (Of_Tree, Node),
                           Message => "`" & Spelled (Named)
                                      & "` is not declared in any scope"
                                      & " this reaches",
                           Note    => Wanted_Imports.Note
                             (Context, Spelled (Named), Missing),
                           Fixes   => Wanted_Imports.Import_Fixes
                             (Of_Tree, Node, Named,
                              [Syn.Name_Reference | Syn.Concept_Reference =>
                                 True,
                               others => False],
                              Missing),
                           Into    => Found);
                     end;
                  elsif Named /= Landin.Source.Names.No_Name
                    and then Is_Wrapped_Number (Of_Tree, Named)
                  then
                     --  D2999: a wrapper's call number is one the
                     --  generator writes into `wrapped.ldn` from the names
                     --  the module uses, and nothing else declares it.
                     Names.Report
                       (Item    => Names.Unresolved_Name,
                        Source  => Syn.Source_Of (Of_Tree),
                        Where   => Syn.Anchor (Of_Tree, Node),
                        Message => "`" & Spelled (Named)
                                   & "` is not declared in any scope this"
                                   & " reaches",
                        Note    => "[1860]: platform/linux declares its call"
                                   & " numbers in `wrapped.ldn`, a generated"
                                   & " file; after adding a wrapper, run"
                                   & " `python3 scripts/linux_syscalls.py`,"
                                   & " which rewrites it from the names the"
                                   & " module's other files use",
                        Into    => Found);
                  elsif Named /= Landin.Source.Names.No_Name then
                     Names.Report
                       (Item    => Names.Unresolved_Name,
                        Source  => Syn.Source_Of (Of_Tree),
                        Where   => Syn.Anchor (Of_Tree, Node),
                        Message => "`" & Spelled (Named)
                                   & "` is not declared in any scope this"
                                   & " reaches",
                        Note    =>
                          (if Assignment_Destination
                           then "[0110]: if this is a new binding, declare"
                                & " it with `" & Spelled (Named) & " :="
                                & " value`; `=` assigns an existing place"
                           else "[1860]: a name used here needs a declaration"
                                & " in scope; check its spelling"),
                        Fixes   => Near_In_Scope (Of_Tree, Node, Inside),
                        Into    => Found);
                  end if;
               else
                  Landin.Resolution.Bind
                    (Meanings.all, Of_Tree, Node, Meant);
               end if;
            end;

            return;
         end if;

         --  [0100]: a later shared field, parameter or named return reached
         --  through a struct body or a written signature has nothing of its
         --  own to resolve, and a shared binding only its value.
         if Syn.Kind (Of_Tree, Node)
              in Syn.Field | Syn.Parameter | Syn.Named_Return | Syn.Binding
           and then Syn.Shares_Declared_Type (Of_Tree, Node)
         then
            if Syn.Kind (Of_Tree, Node) = Syn.Binding then
               Resolve (Of_Tree, Syn.Value_Of (Of_Tree, Node), Inside);
            end if;
            return;
         end if;

         for Position in 1 .. Syn.Slot_Count (Of_Tree, Node) loop
            Resolve
              (Of_Tree, Syn.Slot (Of_Tree, Node, Position), Inside,
               Assignment_Destination =>
                 Syn.Kind (Of_Tree, Node) = Syn.Assignment
                 and then Syn.Slot (Of_Tree, Node, Position)
                   = Syn.Target_Of (Of_Tree, Node));
         end loop;
      end Resolve;

      --  [1840]: a statement run is ordered, so a local is visible to the
      --  statements after it and not before, and its own value is read
      --  before its name exists [0110].
      procedure Walk_Block
        (Of_Tree : Syn.Tree;
         Block   : Syn.Node_Id;
         Inside  : Landin.Resolution.Scope_Id) is
      begin
         for Index in 1 .. Syn.Statement_Count (Of_Tree, Block) loop
            declare
               Item : constant Syn.Node_Id :=
                 Syn.Nth_Statement (Of_Tree, Block, Index);
            begin
               case Syn.Kind (Of_Tree, Item) is
                  when Syn.Binding =>
                     --  D218: the written type and value both see the
                     --  incoming scope, before this local shadows it.
                     Resolve (Of_Tree, Syn.Value_Of (Of_Tree, Item),
                              Inside);
                     Resolve (Of_Tree, Owned_Type (Of_Tree, Item), Inside);
                     Declare_One
                       (Of_Tree, Item, Inside, Resolve_Declared => False);

                  when Syn.Destructuring_Binding =>
                     --  [0990] evaluates the source before introducing any
                     --  selected local, exactly as an inferred binding does.
                     Resolve
                       (Of_Tree, Syn.Destructured_Value (Of_Tree, Item),
                        Inside);
                     for Position in
                       1 .. Syn.Destructured_Field_Count (Of_Tree, Item)
                     loop
                        declare
                           Field : constant Syn.Node_Id :=
                             Syn.Nth_Destructured_Field
                               (Of_Tree, Item, Position);
                        begin
                           if Syn.Kind (Of_Tree, Field)
                                = Syn.Destructured_Field
                             and then Syn.Destructured_Local
                               (Of_Tree, Field) /= Syn.No_Node
                           then
                              Declare_One
                                (Of_Tree,
                                 Syn.Destructured_Local (Of_Tree, Field),
                                 Inside,
                                 Resolve_Declared => False);
                           end if;
                        end;
                     end loop;

                  when others =>
                     Resolve (Of_Tree, Item, Inside);
               end case;
            end;
         end loop;

         --  A value is evaluated after every preceding statement, so all
         --  declarations in the block are visible to it and none escape
         --  with it into a sibling arm.
         Resolve (Of_Tree, Syn.Block_Value (Of_Tree, Block), Inside);
      end Walk_Block;

      procedure Walk_Scoped_Block
        (Of_Tree : Syn.Tree;
         Block   : Syn.Node_Id;
         Parent  : Landin.Resolution.Scope_Id)
      is
         Scope : constant Landin.Resolution.Scope_Id :=
           Landin.Resolution.Open_Scope
             (Meanings.all, Landin.Resolution.Block, Parent);
      begin
         Landin.Resolution.Record_Scope
           (Meanings.all, Of_Tree, Block, Scope);
         Walk_Block (Of_Tree, Block, Scope);
      end Walk_Scoped_Block;

      --  The active declaration traversal supplies ordinary and selected
      --  declarations alike.  The action therefore keeps all declaration
      --  body rules in one place.
      procedure Resolve_Declaration
        (Of_Tree : Syn.Tree; Node : Syn.Node_Id);

      procedure Resolve_Declaration
        (Of_Tree : Syn.Tree; Node : Syn.Node_Id) is
      begin
         case Syn.Kind (Of_Tree, Node) is
            when Syn.Concept_Declaration =>
               declare
                  Formal_Scope : constant Landin.Resolution.Scope_Id :=
                    Landin.Resolution.Open_Scope
                      (Meanings.all, Landin.Resolution.Concept_Declaration,
                       File_Base (Of_Tree));
               begin
                  Landin.Resolution.Record_Scope
                    (Meanings.all, Of_Tree, Node, Formal_Scope);

                  for Which in 1 .. Syn.Concept_Formal_Count
                    (Of_Tree, Node)
                  loop
                     Declare_One
                       (Of_Tree,
                        Syn.Nth_Concept_Formal (Of_Tree, Node, Which),
                        Formal_Scope, Resolve_Declared => False);
                  end loop;

                  for Which in 1 .. Syn.Concept_Formal_Count
                    (Of_Tree, Node)
                  loop
                     declare
                        Formal : constant Syn.Node_Id :=
                          Syn.Nth_Concept_Formal (Of_Tree, Node, Which);
                     begin
                        if Syn.Kind (Of_Tree, Formal) = Syn.Fixed_Formal then
                           Resolve
                             (Of_Tree, Syn.Declared_Type (Of_Tree, Formal),
                              Formal_Scope);
                        else
                           Resolve
                             (Of_Tree, Syn.Constraint_Of (Of_Tree, Formal),
                              Formal_Scope);
                        end if;
                     end;
                  end loop;

                  for Which in 1 .. Syn.Concept_Parent_Count
                    (Of_Tree, Node)
                  loop
                     Resolve
                       (Of_Tree,
                        Syn.Nth_Concept_Parent (Of_Tree, Node, Which),
                        Formal_Scope);
                  end loop;
                  for Which in 1 .. Syn.Concept_Entry_Count
                    (Of_Tree, Node)
                  loop
                     Resolve
                       (Of_Tree,
                        Syn.Nth_Concept_Entry (Of_Tree, Node, Which),
                        Formal_Scope);
                  end loop;
               end;

            when Syn.Conformance_Declaration =>
               declare
                  Formal_Scope : constant Landin.Resolution.Scope_Id :=
                    Landin.Resolution.Open_Scope
                      (Meanings.all, Landin.Resolution.Conformance_Declaration,
                       File_Base (Of_Tree));
                  Concept_Node : constant Syn.Node_Id :=
                    Syn.Conforming_Concept (Of_Tree, Node);
               begin
                  Landin.Resolution.Record_Scope
                    (Meanings.all, Of_Tree, Node, Formal_Scope);

                  for Which in 1 .. Syn.Conformance_Binder_Count
                    (Of_Tree, Node)
                  loop
                     Declare_One
                       (Of_Tree,
                        Syn.Nth_Conformance_Binder (Of_Tree, Node, Which),
                        Formal_Scope, Resolve_Declared => False);
                  end loop;
                  for Which in 1 .. Syn.Conformance_Binder_Count
                    (Of_Tree, Node)
                  loop
                     declare
                        Formal : constant Syn.Node_Id :=
                          Syn.Nth_Conformance_Binder
                            (Of_Tree, Node, Which);
                     begin
                        if Syn.Kind (Of_Tree, Formal) = Syn.Fixed_Formal then
                           Resolve
                             (Of_Tree, Syn.Declared_Type (Of_Tree, Formal),
                              Formal_Scope);
                        else
                           Resolve
                             (Of_Tree, Syn.Constraint_Of (Of_Tree, Formal),
                              Formal_Scope);
                        end if;
                     end;
                  end loop;

                  Resolve
                    (Of_Tree, Syn.Conforming_Type (Of_Tree, Node),
                     Formal_Scope);
                  Resolve (Of_Tree, Concept_Node, Formal_Scope);

                  --  The concept decides whether a labelled RHS is a type
                  --  input or a supplying function.  Resolve only that view,
                  --  as labelled applications do, so a scalar type input is
                  --  not misreported as an unresolved runtime value.
                  declare
                     Concept_Decl : constant
                       Landin.Resolution.Declaration_Id :=
                       (if Res.Verdict_Of
                          (Meanings.all, Of_Tree, Concept_Node) = Res.Bound
                        then Res.Bound_To
                          (Meanings.all, Of_Tree, Concept_Node)
                        else Res.No_Declaration);
                  begin
                     for Which in 1 .. Syn.Conformance_Entry_Count
                       (Of_Tree, Node)
                     loop
                        declare
                           Item : constant Syn.Node_Id :=
                             Syn.Nth_Conformance_Entry
                               (Of_Tree, Node, Which);
                           RHS : constant Syn.Node_Id :=
                             Syn.Conformance_RHS (Of_Tree, Item);
                           Is_Type_Input : Boolean := False;
                        begin
                           if Concept_Decl /= Res.No_Declaration
                             and then Res.Sort_Of
                               (Meanings.all, Concept_Decl)
                                 = Res.Module_Concept
                           then
                              declare
                                 Concept_Tree : constant
                                   not null access constant Syn.Tree :=
                                     Trees.Tree_Of
                                       (Res.Source_Of
                                          (Meanings.all, Concept_Decl));
                                 Concept : constant Syn.Node_Id :=
                                   Res.Node_Of (Meanings.all, Concept_Decl);
                              begin
                                 for Input in 2 .. Syn.Concept_Formal_Count
                                   (Concept_Tree.all, Concept)
                                 loop
                                    if Syn.Name (Of_Tree, Item)
                                      = Syn.Name
                                        (Concept_Tree.all,
                                         Syn.Nth_Concept_Formal
                                           (Concept_Tree.all, Concept, Input))
                                    then
                                       Is_Type_Input := True;
                                       exit;
                                    end if;
                                 end loop;
                              end;
                           end if;

                           if Is_Type_Input then
                              Resolve_Type_View (Of_Tree, RHS, Formal_Scope);
                           else
                              Resolve (Of_Tree, RHS, Formal_Scope);
                           end if;
                        end;
                     end loop;
                  end;
               end;

            when Syn.Type_Declaration =>
               --  D135: formals belong to this declaration, not to
               --  the module.  Collect every one before resolving
               --  any declared fixed-formal type or the alias RHS,
               --  so their order has no visibility meaning.
               if Syn.Type_Formal_Count (Of_Tree, Node) = 0 then
                  Resolve
                    (Of_Tree,
                     Syn.Declared_Type (Of_Tree, Node),
                     File_Base (Of_Tree));
               else
                  declare
                     Formal_Scope : constant
                       Landin.Resolution.Scope_Id :=
                         Landin.Resolution.Open_Scope
                           (Meanings.all,
                            Landin.Resolution.Type_Declaration,
                            File_Base (Of_Tree));
                  begin
                     Landin.Resolution.Record_Scope
                       (Meanings.all, Of_Tree, Node,
                        Formal_Scope);

                     for Which in 1 .. Syn.Type_Formal_Count
                       (Of_Tree, Node)
                     loop
                        Declare_One
                          (Of_Tree,
                           Syn.Nth_Type_Formal
                             (Of_Tree, Node, Which),
                           Formal_Scope,
                           Resolve_Declared => False);
                     end loop;

                     for Which in 1 .. Syn.Type_Formal_Count
                       (Of_Tree, Node)
                     loop
                        declare
                           Formal : constant Syn.Node_Id :=
                             Syn.Nth_Type_Formal
                               (Of_Tree, Node, Which);
                        begin
                           if Syn.Kind (Of_Tree, Formal)
                                = Syn.Fixed_Formal
                           then
                              Resolve
                                (Of_Tree,
                                 Syn.Declared_Type
                                   (Of_Tree, Formal),
                                 Formal_Scope);
                           else
                              Resolve
                                (Of_Tree, Syn.Constraint_Of (Of_Tree, Formal),
                                 Formal_Scope);
                           end if;
                        end;
                     end loop;

                     Resolve
                       (Of_Tree,
                        Syn.Declared_Type (Of_Tree, Node),
                        Formal_Scope);
                  end;
               end if;

            when Syn.Binding =>
               --  Both halves are read only after every module name
               --  exists.  The value and its written type therefore
               --  obey the same set rule.
               Resolve
                 (Of_Tree,
                  Owned_Type (Of_Tree, Node),
                  File_Base (Of_Tree));
               Resolve
                 (Of_Tree,
                  Syn.Value_Of (Of_Tree, Node),
                  File_Base (Of_Tree));

            when Syn.Function_Declaration =>
               declare
                  Signature : constant
                    Landin.Resolution.Scope_Id :=
                      Landin.Resolution.Open_Scope
                        (Meanings.all,
                         Landin.Resolution.Signature,
                         File_Base (Of_Tree));
                  Runs : constant Syn.Node_Id :=
                    Syn.Body_Of (Of_Tree, Node);
               begin
                  Landin.Resolution.Record_Scope
                    (Meanings.all, Of_Tree, Node, Signature);

                  --  D138: static formals share the routine signature
                  --  scope and are collected before any written type.
                  for Which in
                    1 .. Syn.Generic_Formal_Count (Of_Tree, Node)
                  loop
                     Declare_One
                       (Of_Tree,
                        Syn.Nth_Generic_Formal (Of_Tree, Node, Which),
                        Signature, Resolve_Declared => False);
                  end loop;

                  for Which in
                    1 .. Syn.Parameter_Count (Of_Tree, Node)
                  loop
                     Declare_One
                       (Of_Tree,
                        Syn.Nth_Parameter
                          (Of_Tree, Node, Which),
                        Signature, Resolve_Declared => False);
                  end loop;

                  --  Named returns are declared here and not in
                  --  the body [1840]: the body assigns each like
                  --  any other place [0930], and no parameter or
                  --  sibling return may share its name.
                  for Which in
                    1 .. Syn.Return_Count (Of_Tree, Node)
                  loop
                     Declare_One
                       (Of_Tree,
                        Syn.Nth_Return
                          (Of_Tree, Node, Which),
                        Signature, Resolve_Declared => False);
                  end loop;
                  Resolve_Runtime_Signature_Types
                    (Of_Tree, Node, Signature);
                  Associate_Return_Sources (Of_Tree, Node);

                  for Which in
                    1 .. Syn.Generic_Formal_Count (Of_Tree, Node)
                  loop
                     declare
                        Formal : constant Syn.Node_Id :=
                          Syn.Nth_Generic_Formal (Of_Tree, Node, Which);
                     begin
                        if Syn.Kind (Of_Tree, Formal) = Syn.Fixed_Formal then
                           Resolve
                             (Of_Tree, Syn.Declared_Type (Of_Tree, Formal),
                              Signature);
                        else
                           Resolve
                             (Of_Tree, Syn.Constraint_Of (Of_Tree, Formal),
                              Signature);
                        end if;
                     end;
                  end loop;

                  --  An error set names atoms, so it resolves outside the
                  --  signature, where no parameter shadows an atom; a set
                  --  that is one type formal of the routine alone is that
                  --  formal (D4278), which the instance substitutes.
                  declare
                     Written : constant Syn.Node_Id :=
                       Syn.Error_Set_Of (Of_Tree, Node);
                     Member : Syn.Node_Id := Syn.No_Node;
                     Formal : Landin.Resolution.Declaration_Id :=
                       Landin.Resolution.No_Declaration;
                  begin
                     if Written /= Syn.No_Node
                       and then Syn.Kind (Of_Tree, Written)
                         = Syn.Atom_Union_Type
                       and then Syn.Atom_Member_Count (Of_Tree, Written) = 1
                     then
                        Member := Syn.Nth_Atom_Member (Of_Tree, Written, 1);
                     end if;
                     if Member /= Syn.No_Node
                       and then Syn.Kind (Of_Tree, Member)
                         = Syn.Type_Reference
                     then
                        Formal := Landin.Resolution.Visible
                          (Meanings.all, Signature,
                           Syn.Name (Of_Tree, Member));
                        if Formal /= Landin.Resolution.No_Declaration
                          and then Res.Sort_Of (Meanings.all, Formal)
                            /= Res.Type_Parameter
                        then
                           Formal := Landin.Resolution.No_Declaration;
                        end if;
                     end if;
                     if Formal /= Landin.Resolution.No_Declaration then
                        Landin.Resolution.Bind
                          (Meanings.all, Of_Tree, Member, Formal);
                     else
                        Resolve (Of_Tree, Written, File_Base (Of_Tree));
                     end if;
                  end;

                  --  [1800]'s expression body opens no scope,
                  --  because an expression declares nothing.
                  if Syn.Kind (Of_Tree, Runs) = Syn.Block then
                     declare
                        Body_Scope : constant
                          Landin.Resolution.Scope_Id :=
                            Landin.Resolution.Open_Scope
                              (Meanings.all,
                               Landin.Resolution.Block,
                               Signature);
                     begin
                        Landin.Resolution.Record_Scope
                          (Meanings.all, Of_Tree, Runs,
                           Body_Scope);
                        Walk_Block
                          (Of_Tree, Runs, Body_Scope);
                     end;
                  else
                     Resolve (Of_Tree, Runs, Signature);
                  end if;
               end;

            when others =>
               null;
         end case;
      end Resolve_Declaration;

   begin
      Landin.Resolution.Prepare (Meanings.all, Trees.all, Graph.all);

      --  Pass one: every module declaration of every file, before any body
      --  is walked.  [1840]'s module is a set, so this is what lets a name
      --  be used above the line that introduces it -- and across a file
      --  boundary, because there is one module until [1410] arrives.
      declare
         procedure Collect (Of_Tree : Syn.Tree; Node : Syn.Node_Id);

         procedure Collect (Of_Tree : Syn.Tree; Node : Syn.Node_Id) is
         begin
            if Landin.Resolution.Declares (Syn.Kind (Of_Tree, Node)) then
               Declare_One
                 (Of_Tree, Node, Module_Base (Of_Tree),
                  Resolve_Declared => False);
               if Syn.Kind (Of_Tree, Node) = Syn.Atom_Declaration then
                  for Member in 1 .. Syn.Slot_Count (Of_Tree, Node) loop
                     Declare_One
                       (Of_Tree, Syn.Slot (Of_Tree, Node, Member),
                        Module_Base (Of_Tree),
                        Resolve_Declared => False);
                  end loop;
               end if;
            end if;
         end Collect;
      begin
         for Index in 1 .. Source_Count (Context) loop
            declare
               Of_Tree : constant not null access constant Syn.Tree :=
                 Landin.Syntax.Forest.Tree_Of
                   (Trees.all, Nth_Source (Context, Index));
            begin
               declare
                  procedure Walk is new
                    Landin.Configuration.For_Each_Active_Declaration
                      (Collect);
               begin
                  Walk (Activity.all, Of_Tree.all);
               end;
            end;
         end loop;
      end;

      --  [0690]'s case names are module-visible atoms.  Declare them only
      --  after every ordinary module declaration, so a collision has one
      --  deterministic winner independent of file order and a later case
      --  may be used before the type that contains it is written.
      declare
         procedure Collect_Cases (Of_Tree : Syn.Tree; Node : Syn.Node_Id);

         procedure Collect_Cases
           (Of_Tree : Syn.Tree; Node : Syn.Node_Id) is
         begin
            if Syn.Kind (Of_Tree, Node) = Syn.Type_Declaration
              and then Syn.Kind (Of_Tree, Syn.Declared_Type (Of_Tree, Node))
                = Syn.Struct_Body
            then
               declare
                  Struct_Node : constant Syn.Node_Id :=
                    Syn.Declared_Type (Of_Tree, Node);
               begin
                  for Member in 1 .. Syn.Field_Count (Of_Tree, Struct_Node)
                  loop
                     declare
                        Part : constant Syn.Node_Id :=
                          Syn.Nth_Field (Of_Tree, Struct_Node, Member);
                     begin
                        if Syn.Kind (Of_Tree, Part) = Syn.Variant_Part then
                           for Which in 1 .. Syn.Case_Count (Of_Tree, Part)
                           loop
                              Declare_One
                                (Of_Tree, Syn.Nth_Case (Of_Tree, Part, Which),
                                 Module_Base (Of_Tree),
                                 Resolve_Declared => False,
                                 Inherits_Public =>
                                   Syn.Is_Public (Of_Tree, Node));
                           end loop;
                        end if;
                     end;
                  end loop;
               end;
            end if;
         end Collect_Cases;
      begin
         for Index in 1 .. Source_Count (Context) loop
            declare
               Of_Tree : constant not null access constant Syn.Tree :=
                 Landin.Syntax.Forest.Tree_Of
                   (Trees.all, Nth_Source (Context, Index));
            begin
               declare
                  procedure Walk is new
                    Landin.Configuration.For_Each_Active_Declaration
                      (Collect_Cases);
               begin
                  Walk (Activity.all, Of_Tree.all);
               end;
            end;
         end loop;
      end;

      --  D201: bind imports after all active module declarations and
      --  variant cases exist, including names reached through cycles.
      for Index in 1 .. Source_Count (Context) loop
         declare
            Source_Id : constant Landin.Source.Source_Id :=
              Nth_Source (Context, Index);
            Of_Tree : constant not null access constant Syn.Tree :=
              Landin.Syntax.Forest.Tree_Of (Trees.all, Source_Id);

            procedure Bind_Import
              (Node : Syn.Node_Id; Target : Landin.Modules.Module_Id;
               Selected : Boolean);

            procedure Report_Rootless_Import
              (Tree : Syn.Tree; Source : Landin.Source.Source_Id;
               Node : Syn.Node_Id);

            procedure Report_Rootless_Import
              (Tree : Syn.Tree; Source : Landin.Source.Source_Id;
               Node : Syn.Node_Id)
            is
               Path : Unbounded.Unbounded_String;
               Alias_Node : constant Syn.Node_Id :=
                 Syn.Import_Alias_Of (Tree, Node);
            begin
               for Segment in 1 .. Syn.Import_Segment_Count (Tree, Node) loop
                  if Segment > 1 then
                     Unbounded.Append (Path, "/");
                  end if;
                  Unbounded.Append
                    (Path, Spelled (Syn.Name
                       (Tree, Syn.Nth_Import_Segment (Tree, Node, Segment))));
               end loop;
               Modules_Report.Report
                 (Item    => Modules_Report.Module_Not_Found,
                  Source  => Source,
                  Where   => Syn.Where (Tree, Node),
                  Message => Modules_Report.Rootless_Message
                    (Unbounded.To_String (Path)),
                  Note    => Modules_Report.Rootless_Note,
                  Into    => Found);
               --  Every name the import would have bound is refused.
               if Syn.Import_Selection_Count (Tree, Node) > 0 then
                  for Selected in 1 .. Syn.Import_Selection_Count (Tree, Node)
                  loop
                     declare
                        One : constant Syn.Node_Id :=
                          Syn.Nth_Import_Selection (Tree, Node, Selected);
                     begin
                        if Syn.Name (Tree, One)
                          /= Landin.Source.Names.No_Name
                        then
                           Res.Refuse_Import
                             (Meanings.all, Source, Syn.Name (Tree, One),
                              Syn.Origin (Tree, One));
                        end if;
                     end;
                  end loop;
               else
                  declare
                     Bound : constant Syn.Node_Id :=
                       (if Alias_Node /= Syn.No_Node then Alias_Node
                        else Syn.Nth_Import_Segment
                          (Tree, Node, Syn.Import_Segment_Count (Tree, Node)));
                  begin
                     if Syn.Name (Tree, Bound)
                       /= Landin.Source.Names.No_Name
                     then
                        Res.Refuse_Import
                          (Meanings.all, Source, Syn.Name (Tree, Bound),
                           Syn.Origin (Tree, Bound));
                     end if;
                  end;
               end if;
            end Report_Rootless_Import;

            procedure Bind_Import
              (Node : Syn.Node_Id; Target : Landin.Modules.Module_Id;
               Selected : Boolean)
            is
               Named : constant Landin.Source.Names.Name_Id :=
                 Syn.Name (Of_Tree.all, Node);
            begin
               if Target = Landin.Modules.No_Module
                 or else Named = Landin.Source.Names.No_Name
               then
                  return;
               elsif Reserved_Tool_Name (Named) then
                  Report_Reserved (Of_Tree.all, Node);
               elsif Option_Declared_In_Module (Of_Tree.all, Named) then
                  Report_Option_Conflict (Of_Tree.all, Node, "import binding");
                  Res.Refuse_Import
                    (Meanings.all, Source_Id, Named,
                     Syn.Origin (Of_Tree.all, Node));
               elsif Res.Has_Import (Meanings.all, Source_Id, Named) then
                  Names.Report
                    (Item => Names.Duplicate_Declaration,
                     Source => Source_Id,
                     Where => Syn.Anchor (Of_Tree.all, Node),
                     Message => "`" & Spelled (Named)
                                & "` is imported twice in one file",
                     Note => "[1450] [1850]: a file import scope gives"
                             & " one name to one thing",
                     Related => Res.Import_Origin
                       (Meanings.all, Source_Id, Named),
                     Because => "the import that keeps the name",
                     Into => Found);
               elsif not Selected then
                  Res.Bind_Imported_Module
                    (Meanings.all, Source_Id, Named, Target,
                     Syn.Origin (Of_Tree.all, Node));
               else
                  declare
                     Member : constant Res.Declaration_Id :=
                       Res.Declared_Here
                         (Meanings.all,
                          Res.Module_Scope_Of (Meanings.all, Target), Named);
                  begin
                     if Member = Res.No_Declaration then
                        if Module_Option_Refused (Target, Named) then
                           Res.Refuse_Import
                             (Meanings.all, Source_Id, Named,
                              Syn.Origin (Of_Tree.all, Node));
                           return;
                        end if;
                        Names.Report
                          (Item => Names.Unresolved_Name,
                           Source => Source_Id,
                           Where => Syn.Anchor (Of_Tree.all, Node),
                           Message => "the imported module has no member `"
                                      & Spelled (Named) & "`",
                           Note => Missing_Member_Note
                             (Target, Spelled (Named), "",
                              "[1440]: selected imports name public"
                              & " declarations in the selected module"),
                           Fixes => Near_In_Module
                             (Source_Id, Syn.Anchor (Of_Tree.all, Node),
                              Spelled (Named), Target),
                           Into => Found);
                        --  D242: a refused import answers for its name.  The
                        --  program is refused either way, and every later
                        --  use of it would otherwise be reported again as
                        --  a misspelling it is not.
                        Res.Refuse_Import
                          (Meanings.all, Source_Id, Named,
                           Syn.Origin (Of_Tree.all, Node));
                     elsif not Res.Is_Public (Meanings.all, Member) then
                        Names.Report
                          (Item => Names.Inaccessible_Name,
                           Source => Source_Id,
                           Where => Syn.Anchor (Of_Tree.all, Node),
                           Message => "`" & Spelled (Named)
                                      & "` is module-internal",
                           Note => "[1410]: only a public declaration is"
                                   & " visible across a module boundary",
                           Related => Landin.Provenance.Site
                             (Written.all, Member),
                           Because => "declared without `public` here",
                           Into => Found);
                        Res.Refuse_Import
                          (Meanings.all, Source_Id, Named,
                           Syn.Origin (Of_Tree.all, Node));
                     else
                        Res.Bind_Imported_Declaration
                          (Meanings.all, Source_Id, Named, Member,
                           Syn.Origin (Of_Tree.all, Node));
                     end if;
                  end;
               end if;
            end Bind_Import;
         begin
            for Which in 1 .. Syn.Import_Count (Of_Tree.all) loop
               declare
                  Node : constant Syn.Node_Id :=
                    Syn.Nth_Import (Of_Tree.all, Which);
                  Target : constant Landin.Modules.Module_Id :=
                    Landin.Modules.Imported_Module
                      (Graph.all, Source_Id, Node);
                  Alias_Node : constant Syn.Node_Id :=
                    Syn.Import_Alias_Of (Of_Tree.all, Node);
               begin
                  --  [1420]: an import names a module found under a root.
                  --  Named files with no --root have no root, and the import
                  --  resolves to nothing: say so at the import, once, and
                  --  refuse its names (D242) so no use of them is reported
                  --  again as a misspelling it is not.
                  --  D202's `import compiler` and its siblings name the
                  --  toolchain, not a module, and need no root.
                  if Target = Landin.Modules.No_Module
                    and then Landin.Modules.Directory_Path
                      (Graph.all, Landin.Modules.Entry_Module) = ""
                    and then not
                      (Syn.Import_Segment_Count (Of_Tree.all, Node) = 1
                       and then Reserved_Tool_Name
                         (Syn.Name (Of_Tree.all,
                            Syn.Nth_Import_Segment (Of_Tree.all, Node, 1))))
                  then
                     Report_Rootless_Import (Of_Tree.all, Source_Id, Node);
                  elsif Syn.Import_Selection_Count (Of_Tree.all, Node) > 0
                  then
                     for Selected in
                       1 .. Syn.Import_Selection_Count (Of_Tree.all, Node)
                     loop
                        Bind_Import
                          (Syn.Nth_Import_Selection
                             (Of_Tree.all, Node, Selected), Target, True);
                     end loop;
                  else
                     Bind_Import
                       ((if Alias_Node /= Syn.No_Node then Alias_Node
                         else Syn.Nth_Import_Segment
                           (Of_Tree.all, Node,
                            Syn.Import_Segment_Count (Of_Tree.all, Node))),
                        Target, False);
                  end if;
               end;
            end loop;
         end;
      end loop;

      --  Pass two: bodies in source order through D139's single active
      --  declaration traversal.
      for Index in 1 .. Source_Count (Context) loop
         declare
            Of_Tree : constant not null access constant Syn.Tree :=
              Landin.Syntax.Forest.Tree_Of
                (Trees.all, Nth_Source (Context, Index));
            procedure Walk is new
              Landin.Configuration.For_Each_Active_Declaration
                (Resolve_Declaration);
         begin
            Walk (Activity.all, Of_Tree.all);
         end;
      end loop;

      --  D1658: a selected import, refused once its uses are bound.  The
      --  fix imports the module whole and writes each use of a selected
      --  name as `m.name`, `m` the module's last segment or its `as`
      --  name.  It is offered only where that `m` names nothing else the
      --  file declares or imports, so every qualified use means the
      --  member the selected one meant.
      for Index in 1 .. Source_Count (Context) loop
         declare
            Source_Id : constant Landin.Source.Source_Id :=
              Nth_Source (Context, Index);
            Of_Tree : constant not null access constant Syn.Tree :=
              Landin.Syntax.Forest.Tree_Of (Trees.all, Source_Id);

            --  The node an import's module is named by in a use.
            function Qualifier_Node (Import : Syn.Node_Id)
              return Syn.Node_Id
              is (if Syn.Import_Alias_Of (Of_Tree.all, Import) /= Syn.No_Node
                  then Syn.Import_Alias_Of (Of_Tree.all, Import)
                  else Syn.Nth_Import_Segment
                    (Of_Tree.all, Import,
                     Syn.Import_Segment_Count (Of_Tree.all, Import)));

            --  Whether Name is free to qualify with: no other import of
            --  the file is named by it and nothing the file declares is.
            --  Already_Whole: the file also imports the same module whole
            --  under that name, so the selected import only goes.
            type Freedom is (Taken, Free_Name, Already_Whole);

            function Free (Name : Landin.Source.Names.Name_Id;
                           Import : Syn.Node_Id) return Freedom;

            function Free (Name : Landin.Source.Names.Name_Id;
                           Import : Syn.Node_Id) return Freedom is
               Answer : Freedom := Free_Name;
            begin
               if Name = Landin.Source.Names.No_Name then
                  return Taken;
               end if;
               for Which in 1 .. Syn.Import_Count (Of_Tree.all) loop
                  declare
                     Other : constant Syn.Node_Id :=
                       Syn.Nth_Import (Of_Tree.all, Which);
                  begin
                     if Other /= Import then
                        if Syn.Name (Of_Tree.all, Qualifier_Node (Other))
                          = Name
                        then
                           if Syn.Import_Selection_Count (Of_Tree.all, Other)
                               = 0
                             and then Landin.Modules.Imported_Module
                               (Graph.all, Source_Id, Other)
                               = Landin.Modules.Imported_Module
                                   (Graph.all, Source_Id, Import)
                             and then Landin.Modules.Imported_Module
                               (Graph.all, Source_Id, Import)
                               /= Landin.Modules.No_Module
                           then
                              Answer := Already_Whole;
                           else
                              return Taken;
                           end if;
                        end if;
                        for Selected in
                          1 .. Syn.Import_Selection_Count (Of_Tree.all, Other)
                        loop
                           if Syn.Name
                             (Of_Tree.all,
                              Syn.Nth_Import_Selection
                                (Of_Tree.all, Other, Selected)) = Name
                           then
                              return Taken;
                           end if;
                        end loop;
                     end if;
                  end;
               end loop;
               for Selected in
                 1 .. Syn.Import_Selection_Count (Of_Tree.all, Import)
               loop
                  if Syn.Name
                    (Of_Tree.all,
                     Syn.Nth_Import_Selection
                       (Of_Tree.all, Import, Selected)) = Name
                  then
                     return Taken;
                  end if;
               end loop;
               for Node in 1 .. Syn.Node_Id (Syn.Node_Count (Of_Tree.all))
               loop
                  if Res.Declares (Syn.Kind (Of_Tree.all, Node))
                    and then Syn.Name (Of_Tree.all, Node) = Name
                  then
                     return Taken;
                  end if;
               end loop;
               return Answer;
            end Free;
         begin
            for Which in 1 .. Syn.Import_Count (Of_Tree.all) loop
               declare
                  Import : constant Syn.Node_Id :=
                    Syn.Nth_Import (Of_Tree.all, Which);
                  Count : constant Natural :=
                    Syn.Import_Selection_Count (Of_Tree.all, Import);
               begin
                  if Count > 0 then
                     declare
                        Qualifier : constant Syn.Node_Id :=
                          Qualifier_Node (Import);
                        Module_Name : constant Landin.Source.Names.Name_Id :=
                          Syn.Name (Of_Tree.all, Qualifier);
                        Target : constant Landin.Modules.Module_Id :=
                          Landin.Modules.Imported_Module
                            (Graph.all, Source_Id, Import);
                        Edits : Edit_Vectors.Vector;
                        Freed : constant Freedom :=
                          Free (Module_Name, Import);
                        Mechanical : constant Boolean := Freed /= Taken;
                        Text : Landin.Source.Snapshot renames
                          Source (Context, Source_Id).Element.all;
                     begin
                        if Freed = Already_Whole then
                           --  The whole import stays; this line goes.
                           declare
                              Whole : constant Landin.Source.Span :=
                                Syn.Where (Of_Tree.all, Import);
                              First_Line : constant Landin.Source.Span :=
                                Landin.Source.Line_Span
                                  (Text, Landin.Source.Position_Of
                                     (Text, Whole.First).Line);
                              Last_Line : constant Landin.Source.Span :=
                                Landin.Source.Line_Span
                                  (Text, Landin.Source.Position_Of
                                     (Text,
                                      Landin.Source."-" (Whole.Last, 1))
                                     .Line);
                           begin
                              Edits.Append
                                (Landin.Diagnostics.Make_Edit
                                   (Source_Id,
                                    (First => First_Line.First,
                                     Last  => Last_Line.Last),
                                    ""));
                           end;
                        elsif Freed = Free_Name then
                           Edits.Append
                             (Landin.Diagnostics.Make_Edit
                                (Source_Id,
                                 (First => Syn.Where
                                    (Of_Tree.all, Qualifier).Last,
                                  Last  => Syn.Where
                                    (Of_Tree.all, Import).Last),
                                 ""));
                        end if;
                        for Node in
                          1 .. Syn.Node_Id (Syn.Node_Count (Of_Tree.all))
                        loop
                           exit when not Mechanical;
                           if Syn.Kind (Of_Tree.all, Node)
                               in Syn.Name_Reference | Syn.Type_Reference
                                | Syn.Concept_Reference
                             and then Res.Verdict_Of
                               (Meanings.all, Of_Tree.all, Node) = Res.Bound
                           then
                              declare
                                 Meant : constant Res.Declaration_Id :=
                                   Res.Bound_To
                                     (Meanings.all, Of_Tree.all, Node);
                              begin
                                 for Selected in 1 .. Count loop
                                    declare
                                       One : constant Syn.Node_Id :=
                                         Syn.Nth_Import_Selection
                                           (Of_Tree.all, Import, Selected);
                                       Named : constant
                                         Landin.Source.Names.Name_Id :=
                                           Syn.Name (Of_Tree.all, One);
                                    begin
                                       if Named = Syn.Name (Of_Tree.all, Node)
                                         and then Target
                                           /= Landin.Modules.No_Module
                                         and then Res.Visible_Public_In_Module
                                           (Meanings.all, Target, Named)
                                           = Meant
                                       then
                                          Edits.Append
                                            (Landin.Diagnostics.Make_Edit
                                               (Source_Id,
                                                Syn.Anchor
                                                  (Of_Tree.all, Node),
                                                Spelled (Module_Name) & "."
                                                & Spelled (Named)));
                                       end if;
                                    end;
                                 end loop;
                              end;
                           end if;
                        end loop;
                        declare
                           List : Landin.Diagnostics.Edit_List
                             (1 .. Natural (Edits.Length));
                        begin
                           for Each in List'Range loop
                              List (Each) := Edits (Each);
                           end loop;
                           Names.Report
                             (Item    => Names.Removed_Form,
                              Source  => Source_Id,
                              Where   => Syn.Where
                                (Of_Tree.all,
                                 Syn.Nth_Import_Selection
                                   (Of_Tree.all, Import, 1)),
                              Message => "a module is imported whole",
                              Note    => "D1658: there are no selected"
                                         & " names; import the module and"
                                         & " name each member `"
                                         & Spelled (Module_Name)
                                         & ".name`",
                              Fixes   =>
                                (if Mechanical
                                 then [1 => Landin.Diagnostics.Fixes
                                              .Import_Whole
                                                (Spelled (Module_Name),
                                                 List)]
                                 else Landin.Diagnostics.No_Fixes),
                              Into    => Found);
                        end;
                     end;
                  end if;
               end;
            end loop;
         end;
      end loop;

      --  D412: a compiler assertion that measures a declared type names it
      --  in the file's scope; nothing else in a directive is a name here.
      for Index in 1 .. Landin.Configuration.Deferred_Count (Activity.all)
      loop
         declare
            Of_Tree : constant not null access constant Syn.Tree :=
              Landin.Syntax.Forest.Tree_Of
                (Trees.all,
                 Landin.Configuration.Deferred_Source (Activity.all, Index));

            procedure Measured (Node : Syn.Node_Id);

            procedure Measured (Node : Syn.Node_Id) is
            begin
               if Node = Syn.No_Node then
                  return;
               elsif Syn.Kind (Of_Tree.all, Node)
                 in Syn.Size_Of | Syn.Align_Of
               then
                  Resolve
                    (Of_Tree.all, Syn.Measured_Type (Of_Tree.all, Node),
                     File_Base (Of_Tree.all));
               elsif Syn.Kind (Of_Tree.all, Node) = Syn.Offset_Of then
                  Resolve
                    (Of_Tree.all, Syn.Offset_Path (Of_Tree.all, Node),
                     File_Base (Of_Tree.all));
               else
                  for Position in 1 .. Syn.Slot_Count (Of_Tree.all, Node)
                  loop
                     Measured (Syn.Slot (Of_Tree.all, Node, Position));
                  end loop;
               end if;
            end Measured;
         begin
            Measured
              (Landin.Configuration.Deferred_Node (Activity.all, Index));
         end;
      end loop;

      declare
         Ordered : constant Landin.Diagnostics.Diagnostic_List :=
           Landin.Diagnostics.Sorted (Found);
      begin
         for Position in 1 .. Landin.Diagnostics.Count (Ordered) loop
            Report (Context, Landin.Diagnostics.Get (Ordered, Position));
         end loop;
      end;

      Outcome := (if Failed (Context) then Stop else Continue);
   end Run;

end Landin.Stages.Resolution;
