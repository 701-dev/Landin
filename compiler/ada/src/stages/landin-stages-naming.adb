with Ada.Containers.Vectors;

with Landin.Provenance;
with Landin.Source.Names;
with Landin.Syntax.Forest;
with Landin.Tokens;

package body Landin.Stages.Naming is

   package Res renames Landin.Resolution;
   package Syn renames Landin.Syntax;
   package Tok renames Landin.Tokens;
   package Ty renames Landin.Types;

   use type Landin.Checking.Field_Kind;
   use type Landin.Checking.Nominal_Type_Id;
   use type Landin.Modules.Module_Id;
   use type Landin.Provenance.Declaration_Id;
   use type Landin.Source.Byte_Offset;
   use type Res.Declaration_Sort;
   use type Res.Verdict;
   use type Syn.Node_Id;
   use type Syn.Node_Kind;
   use type Tok.Space_Kind;
   use type Ty.Type_Kind;

   --  One kept line of a doc comment: its text's first and last byte in
   --  the one-based copy of the source, From past Stop for an empty one.
   type Line_Range is record
      From : Positive;
      Stop : Natural;
   end record;
   package Line_Ranges is new Ada.Containers.Vectors
     (Index_Type => Positive, Element_Type => Line_Range);

   --  [2000]'s run of doc comment lines above Offset's line, nearest the
   --  declaration first, and the length of their text joined with LF.
   procedure Doc_Lines
     (Text   : String;
      Offset : Landin.Source.Byte_Offset;
      Spaces : Landin.Tokens.Spacing.Table;
      Source : Landin.Source.Source_Id;
      Lines  : out Line_Ranges.Vector;
      Length : out Natural);

   procedure Doc_Lines
     (Text   : String;
      Offset : Landin.Source.Byte_Offset;
      Spaces : Landin.Tokens.Spacing.Table;
      Source : Landin.Source.Source_Id;
      Lines  : out Line_Ranges.Vector;
      Length : out Natural)
   is
      --  Text is read as one-based for these indices.
      Bytes : constant String := Landin.Source.One_Based (Text);
      --  The first byte of the line being looked above.
      Start : Natural := Natural'Min (Natural (Offset), Bytes'Length) + 1;
   begin
      Lines.Clear;
      Length := 0;
      --  The start of the declaration's own line.
      while Start > 1 and then Bytes (Start - 1) not in ASCII.LF | ASCII.CR
      loop
         Start := Start - 1;
      end loop;

      while Start > 1 loop
         declare
            --  The line above ends before its terminator, LF, CR or CR LF.
            Stop  : Natural := Start - 1;
            First : Positive;
            Lead  : Positive;
         begin
            if Bytes (Stop) = ASCII.LF and then Stop > 1
              and then Bytes (Stop - 1) = ASCII.CR
            then
               Stop := Stop - 1;
            end if;
            Stop := Stop - 1;
            First := Stop + 1;
            while First > 1 and then Bytes (First - 1) not in ASCII.LF
                                                            | ASCII.CR
            loop
               First := First - 1;
            end loop;
            Lead := First;
            while Lead <= Stop and then Bytes (Lead) in ' ' | ASCII.HT loop
               Lead := Lead + 1;
            end loop;
            exit when Lead + 2 > Stop
              or else Bytes (Lead .. Lead + 2) /= "---";
            --  A block comment or literal may contain a line that looks
            --  like a doc comment.  Only a lexical Doc_Comment attaches.
            declare
               On_Line : constant Tok.Space_Range :=
                 Landin.Tokens.Spacing.Within
                   (Spaces, Source,
                    (Landin.Source.Byte_Offset (Lead - 1),
                     Landin.Source.Byte_Offset (Stop)));
               Is_Doc : Boolean := False;
            begin
               for Index in On_Line.First .. On_Line.Last loop
                  declare
                     Piece : constant Tok.Space :=
                       Landin.Tokens.Spacing.Nth_Space
                         (Spaces, Source, Index);
                  begin
                     if Tok.Where (Piece).First
                       = Landin.Source.Byte_Offset (Lead - 1)
                       and then Tok.Kind (Piece) = Tok.Doc_Comment
                     then
                        Is_Doc := True;
                        exit;
                     end if;
                  end;
               end loop;
               exit when not Is_Doc;
            end;
            declare
               From : constant Positive :=
                 (if Lead + 3 <= Stop and then Bytes (Lead + 3) = ' '
                  then Lead + 4 else Lead + 3);
               Line_Length : constant Natural :=
                 (if From <= Stop then Stop - From + 1 else 0);
            begin
               --  Preserve the old treatment of empty lines nearest the
               --  declaration: they add no separator until text is found.
               if Line_Length > 0 or else Length > 0 then
                  Lines.Append (Line_Range'(From => From, Stop => Stop));
                  Length := Length + Line_Length
                    + (if Natural (Lines.Length) > 1 then 1 else 0);
               end if;
            end;
            Start := First;
         end;
      end loop;
   end Doc_Lines;

   function Doc_Comment
     (Text   : String;
      Offset : Landin.Source.Byte_Offset;
      Spaces : Landin.Tokens.Spacing.Table;
      Source : Landin.Source.Source_Id) return String
   is
      Bytes : constant String := Landin.Source.One_Based (Text);
      Lines : Line_Ranges.Vector;
      Length : Natural;
   begin
      Doc_Lines (Text, Offset, Spaces, Source, Lines, Length);
      declare
         Next : Positive := 1;
      begin
         return Result : String (1 .. Length) do
            for Index in reverse 1 .. Natural (Lines.Length) loop
               if Index < Natural (Lines.Length) then
                  Result (Next) := ASCII.LF;
                  Next := Next + 1;
               end if;
               declare
                  Line : constant Line_Range := Lines.Element (Index);
               begin
                  if Line.From <= Line.Stop then
                     Result (Next .. Next + Line.Stop - Line.From) :=
                       Bytes (Line.From .. Line.Stop);
                     Next := Next + Line.Stop - Line.From + 1;
                  end if;
               end;
            end loop;
         end return;
      end;
   end Doc_Comment;

   function Doc_Line_Starts
     (Text   : String;
      Offset : Landin.Source.Byte_Offset;
      Spaces : Landin.Tokens.Spacing.Table;
      Source : Landin.Source.Source_Id) return Offset_List
   is
      Lines : Line_Ranges.Vector;
      Length : Natural;
   begin
      Doc_Lines (Text, Offset, Spaces, Source, Lines, Length);
      return Result : Offset_List (1 .. Natural (Lines.Length)) do
         for Index in Result'Range loop
            Result (Index) := Landin.Source.Byte_Offset
              (Lines.Element (Natural (Lines.Length) - Index + 1).From - 1);
         end loop;
      end return;
   end Doc_Line_Starts;

   function First_Paragraph (Doc : String) return String is
      Result : String (1 .. Doc'Length);
      Length : Natural := 0;
      --  A blank or a line break is pending between two words.
      Gap : Boolean := False;
      --  The current line has had something other than blanks.
      Line_Has_Text : Boolean := False;
   begin
      for Byte of Doc loop
         if Byte = ASCII.LF then
            --  An empty line ends the paragraph, once it has begun.
            exit when not Line_Has_Text and then Length > 0;
            Gap := Length > 0;
            Line_Has_Text := False;
         elsif Byte in ' ' | ASCII.HT | ASCII.CR then
            Gap := Length > 0;
         else
            if Gap then
               Length := Length + 1;
               Result (Length) := ' ';
               Gap := False;
            end if;
            Length := Length + 1;
            Result (Length) := Byte;
            Line_Has_Text := True;
         end if;
      end loop;
      return Result (1 .. Length);
   end First_Paragraph;

   function Begins_Line
     (Text : String; Offset : Landin.Source.Byte_Offset) return Boolean is
   begin
      for Index in reverse
        Text'First .. Text'First + Natural (Offset) - 1
      loop
         exit when Text (Index) in ASCII.LF | ASCII.CR;
         if Text (Index) not in ' ' | ASCII.HT then
            return False;
         end if;
      end loop;
      return True;
   end Begins_Line;

   function Selected_Field
     (Context : aliased in out Compilation;
      Of_Tree : Landin.Syntax.Tree;
      Node    : Landin.Syntax.Node_Id) return Field_Site
   is
      Types    : constant not null access Landin.Checking.Table :=
        Landin.Stages.Types (Context);
      Meanings : constant not null access Res.Table :=
        Landin.Stages.Meanings (Context);
      None     : constant Field_Site :=
        (Source => Syn.Source_Of (Of_Tree), Field => Syn.No_Node);

      --  The struct a selection's target is: its recorded nominal type,
      --  or, for a field selection of no recorded type, as in a nested
      --  `offsetof`, the nested struct its own field holds.
      function Struct_Of (Target : Syn.Node_Id)
        return Landin.Checking.Nominal_Type_Id;

      function Struct_Of (Target : Syn.Node_Id)
        return Landin.Checking.Nominal_Type_Id
      is
         Recorded : constant Landin.Checking.Nominal_Type_Id :=
           Landin.Checking.Nominal_Of (Types.all, Of_Tree, Target);
      begin
         if Recorded /= Landin.Checking.No_Nominal_Type
           or else Syn.Kind (Of_Tree, Target) /= Syn.Member_Selection
         then
            return Recorded;
         end if;
         declare
            Which : constant Natural :=
              Landin.Checking.Field_Index (Types.all, Of_Tree, Target);
            Outer : constant Landin.Checking.Nominal_Type_Id :=
              (if Which = 0 then Landin.Checking.No_Nominal_Type
               else Struct_Of (Syn.Target_Of (Of_Tree, Target)));
         begin
            if Outer = Landin.Checking.No_Nominal_Type
              or else not Landin.Checking.Has_Layout (Types.all, Outer)
              or else Which
                > Landin.Checking.Layout_Field_Count (Types.all, Outer)
              or else Landin.Checking.Field_Kind_Of (Types.all, Outer, Which)
                /= Landin.Checking.Aggregate_Field
            then
               return Landin.Checking.No_Nominal_Type;
            end if;
            return Landin.Checking.Field_Shape_Of
              (Types.all, Outer, Which).Nominal;
         end;
      end Struct_Of;
   begin
      if Syn.Kind (Of_Tree, Node) /= Syn.Member_Selection
        or else not Landin.Checking.Is_Prepared (Types.all)
        or else not Landin.Checking.Covers (Types.all, Of_Tree)
        or else Landin.Checking.Field_Index (Types.all, Of_Tree, Node) = 0
      then
         return None;
      end if;
      declare
         Which : constant Positive :=
           Landin.Checking.Field_Index (Types.all, Of_Tree, Node);
         Wrote : constant Landin.Checking.Nominal_Type_Id :=
           Struct_Of (Syn.Target_Of (Of_Tree, Node));
         Template : constant Res.Declaration_Id :=
           (if Wrote = Landin.Checking.No_Nominal_Type
              or else not Landin.Checking.Holds (Types.all, Wrote)
            then Res.No_Declaration
            else Landin.Checking.Template_Of (Types.all, Wrote));
      begin
         if Template = Res.No_Declaration then
            return None;
         end if;
         declare
            Home : constant Landin.Source.Source_Id :=
              Res.Source_Of (Meanings.all, Template);
            Home_Tree : constant not null access constant Syn.Tree :=
              Landin.Syntax.Forest.Tree_Of
                (Landin.Stages.Trees (Context).all, Home);
            Written : constant Syn.Node_Id := Syn.Declared_Type
              (Home_Tree.all, Res.Node_Of (Meanings.all, Template));
         begin
            if Written = Syn.No_Node
              or else Syn.Kind (Home_Tree.all, Written) /= Syn.Struct_Body
              or else Which > Syn.Field_Count (Home_Tree.all, Written)
            then
               return None;
            end if;
            return (Source => Home,
                    Field  => Syn.Nth_Field (Home_Tree.all, Written, Which));
         end;
      end;
   end Selected_Field;

   function Operand_Of
     (Context : aliased in out Compilation;
      Of_Tree : Landin.Syntax.Tree;
      Operand : Landin.Syntax.Node_Id;
      Typed   : Boolean) return Named
   is
      Meanings : constant not null access Res.Table :=
        Landin.Stages.Meanings (Context);
      Types : constant not null access Landin.Checking.Table :=
        Landin.Stages.Types (Context);
      Nothing : constant Named := (others => <>);
      Kind : constant Syn.Node_Kind := Syn.Kind (Of_Tree, Operand);
      Bound : constant Res.Declaration_Id :=
        (if Kind in Syn.Name_Reference | Syn.Type_Reference
                  | Syn.Concept_Reference | Syn.Member_Selection
           and then Res.Covers (Meanings.all, Of_Tree)
           and then Res.Verdict_Of (Meanings.all, Of_Tree, Operand)
             = Res.Bound
         then Res.Bound_To (Meanings.all, Of_Tree, Operand)
         else Res.No_Declaration);
   begin
      --  A module is no value and no declaration: a lone name no value
      --  takes, which an import of this source binds.
      if Kind = Syn.Name_Reference and then Bound = Res.No_Declaration then
         declare
            Module : constant Landin.Modules.Module_Id :=
              Res.Imported_Module_Of
                (Meanings.all, Syn.Source_Of (Of_Tree),
                 Syn.Name (Of_Tree, Operand));
         begin
            if Module /= Landin.Modules.No_Module then
               return (Kind => Module_Named, Module => Module, others => <>);
            end if;
         end;
         --  [1790]: a scalar type's name is in every scope and names no
         --  declaration, so it answers with its own spelling.
         declare
            Spelled : constant String := Landin.Source.Names.Spelling
              (Landin.Stages.Identities (Context).all,
               Syn.Name (Of_Tree, Operand));
         begin
            for Scalar in Ty.Scalar_Name loop
               if Spelled = Ty.Spelling (Scalar) then
                  return (Kind => Predeclared_Named, Scalar => Scalar,
                          others => <>);
               end if;
            end loop;
         end;
      end if;
      --  A declaration that is no value, a routine, which a generic one
      --  is not either, and an atom written by name, whose answer folds
      --  where it is written.
      if Bound /= Res.No_Declaration
        and then Res.Sort_Of (Meanings.all, Bound)
          in Res.Module_Type | Res.Module_Concept | Res.Type_Parameter
           | Res.Module_Atom | Res.Module_Function
      then
         return (Kind => Declaration_Named, Declaration => Bound,
                 others => <>);
      end if;
      if not Typed
        or else not Landin.Checking.Is_Prepared (Types.all)
        or else not Landin.Checking.Covers (Types.all, Of_Tree)
      then
         return Nothing;
      end if;
      --  The operand's type decides: an atom it holds answers at run
      --  time, whatever the expression.
      if Landin.Checking.Type_Of (Types.all, Of_Tree, Operand)
        = Ty.Atom_Value
      then
         declare
            Atoms : constant Landin.Checking.Atom_Set_Id :=
              Landin.Checking.Atom_Set_Of (Types.all, Of_Tree, Operand);
         begin
            if Landin.Checking.Holds (Types.all, Atoms) then
               return (Kind => Atom_Held, Atoms => Atoms, others => <>);
            end if;
            return Nothing;
         end;
      end if;
      if Bound /= Res.No_Declaration then
         return (Kind => Declaration_Named, Declaration => Bound,
                 others => <>);
      end if;
      if Kind = Syn.Member_Selection then
         declare
            Site : constant Field_Site :=
              Selected_Field (Context, Of_Tree, Operand);
         begin
            if Site.Field /= Syn.No_Node then
               return (Kind => Field_Named, Field => Site, others => <>);
            end if;
         end;
      end if;
      return Nothing;
   end Operand_Of;

   --  The summary of what Node in Home declares, or Name when it has no
   --  doc comment.
   function Summary_Of
     (Context : aliased in out Compilation;
      Home    : Landin.Source.Source_Id;
      Node    : Landin.Syntax.Node_Id;
      Name    : String) return String;

   function Summary_Of
     (Context : aliased in out Compilation;
      Home    : Landin.Source.Source_Id;
      Node    : Landin.Syntax.Node_Id;
      Name    : String) return String
   is
      Text : constant String := Landin.Source.Text
        (Landin.Stages.Source (Context, Home).Element.all);
      Home_Tree : constant not null access constant Syn.Tree :=
        Landin.Syntax.Forest.Tree_Of
          (Landin.Stages.Trees (Context).all, Home);
      First : constant Landin.Source.Byte_Offset :=
        Syn.Where (Home_Tree.all, Node).First;
   begin
      if not Begins_Line (Text, First) then
         return Name;
      end if;
      declare
         Said : constant String := First_Paragraph
           (Doc_Comment
              (Text, First, Landin.Stages.Spacing (Context).all, Home));
      begin
         return (if Said = "" then Name else Said);
      end;
   end Summary_Of;

   function Declaration_Text
     (Context : aliased in out Compilation;
      Asking  : Landin.Source.Source_Id;
      Id      : Res.Declaration_Id;
      Summary : Boolean) return String;

   function Declaration_Text
     (Context : aliased in out Compilation;
      Asking  : Landin.Source.Source_Id;
      Id      : Res.Declaration_Id;
      Summary : Boolean) return String
   is
      Meanings : constant not null access Res.Table :=
        Landin.Stages.Meanings (Context);
      Spellings : constant not null access Landin.Source.Names.Table :=
        Landin.Stages.Identities (Context);
      Own : constant String := Landin.Source.Names.Spelling
        (Spellings.all, Res.Name_Of (Meanings.all, Id));
      --  D4220: a module's declaration is spelled as Asking writes it,
      --  with the name its import binds; a local is its name.
      Qualifier : constant String :=
        (if Res.Sort_Of (Meanings.all, Id)
              in Res.Module_Function | Res.Module_Atom | Res.Module_Type
               | Res.Module_Concept | Res.Module_Binding
         then Res.Qualifier_From (Meanings.all, Spellings.all, Id, Asking)
         else "");
      Name : constant String :=
        (if Qualifier = "" then Own else Qualifier & "." & Own);
   begin
      if not Summary then
         return Name;
      end if;
      return Summary_Of
        (Context, Res.Source_Of (Meanings.all, Id),
         Res.Node_Of (Meanings.all, Id), Name);
   end Declaration_Text;

   function Text_Of
     (Context : aliased in out Compilation;
      Asking  : Landin.Source.Source_Id;
      What    : Named;
      Summary : Boolean) return String is
   begin
      case What.Kind is
         when Declaration_Named =>
            return Declaration_Text
              (Context, Asking, What.Declaration, Summary);
         when Field_Named =>
            declare
               Home_Tree : constant not null access constant Syn.Tree :=
                 Landin.Syntax.Forest.Tree_Of
                   (Landin.Stages.Trees (Context).all, What.Field.Source);
               Name : constant String := Landin.Source.Names.Spelling
                 (Landin.Stages.Identities (Context).all,
                  Syn.Name (Home_Tree.all, What.Field.Field));
            begin
               return (if Summary
                       then Summary_Of
                         (Context, What.Field.Source, What.Field.Field, Name)
                       else Name);
            end;
         when Module_Named =>
            --  D4220: a module has no doc comment [2000]; its name is
            --  the path its import writes.
            return Landin.Modules.Logical_Path
              (Landin.Stages.Modules (Context).all, What.Module);
         when Predeclared_Named =>
            return Ty.Spelling (What.Scalar);
         when Nothing_Named | Atom_Held =>
            raise Program_Error;
      end case;
   end Text_Of;

   function Atom_Text
     (Context : aliased in out Compilation;
      Asking  : Landin.Source.Source_Id;
      Atom    : Landin.Resolution.Declaration_Id;
      Summary : Boolean) return String
     is (Declaration_Text (Context, Asking, Atom, Summary));

end Landin.Stages.Naming;
