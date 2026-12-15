with Landin.Checking;
with Landin.Modules;
with Landin.Resolution;
with Landin.Source;
with Landin.Syntax;
with Landin.Tokens.Spacing;
with Landin.Types;

--  D4218: what `compiler.name(x)` and `compiler.summary(x)` answer, and
--  [2000]'s doc comment they and an editor's hover read.  The checker asks
--  it what an operand names and refuses one that names nothing; lowering
--  asks it for the texts it pools; a server asks it for a declaration's doc
--  comment and a selected field.  One reader, so a summary is the first
--  paragraph of exactly what a hover shows.
package Landin.Stages.Naming is

   --  The lexical doc comment [2000] above the line Offset is on in Text,
   --  its `---` and one blank after it gone, lines joined with LF.
   function Doc_Comment
     (Text   : String;
      Offset : Landin.Source.Byte_Offset;
      Spaces : Landin.Tokens.Spacing.Table;
      Source : Landin.Source.Source_Id) return String;

   --  D6403: where each line of Doc_Comment's answer is written: the
   --  offset in Text of its first byte, after the `---` and the blank
   --  Doc_Comment leaves out, top to bottom, so a reader of the text can
   --  point at a part of it.  Empty when there is no doc comment.
   type Offset_List is array (Positive range <>)
     of Landin.Source.Byte_Offset;

   function Doc_Line_Starts
     (Text   : String;
      Offset : Landin.Source.Byte_Offset;
      Spaces : Landin.Tokens.Spacing.Table;
      Source : Landin.Source.Source_Id) return Offset_List;

   --  D4218: a doc comment's first paragraph, the lines before its first
   --  empty one, each run of blanks and line breaks made one space and
   --  none at either end, so rewrapping the comment changes nothing.
   function First_Paragraph (Doc : String) return String;

   --  [2000]: whether the declaration written at Offset begins its line,
   --  which a declaration needs to have a doc comment.
   function Begins_Line
     (Text : String; Offset : Landin.Source.Byte_Offset) return Boolean;

   --  The field a member selection selects, in the body of the struct its
   --  target has, or No_Node.  A field is no declaration of the
   --  resolution table, so it is found through the checking table's field
   --  index and nominal type.
   type Field_Site is record
      Source : Landin.Source.Source_Id := Landin.Source.No_Source;
      Field  : Landin.Syntax.Node_Id := Landin.Syntax.No_Node;
   end record;

   function Selected_Field
     (Context : aliased in out Compilation;
      Of_Tree : Landin.Syntax.Tree;
      Node    : Landin.Syntax.Node_Id) return Field_Site;

   --  What an operand of `compiler.name` or `compiler.summary` answers for.
   type Named_Kind is
     (Nothing_Named, Declaration_Named, Field_Named, Module_Named,
      Predeclared_Named, Atom_Held);

   type Named is record
      Kind        : Named_Kind := Nothing_Named;
      Declaration : Landin.Resolution.Declaration_Id :=
        Landin.Resolution.No_Declaration;
      Field       : Field_Site;
      Module      : Landin.Modules.Module_Id := Landin.Modules.No_Module;
      Atoms       : Landin.Checking.Atom_Set_Id :=
        Landin.Checking.No_Atom_Set;
      --  A predeclared scalar type [1790], which no declaration names.
      Scalar      : Landin.Types.Scalar_Name := Landin.Types.U8;
   end record;

   --  The operand Operand of such a call.  Before the checker has typed
   --  it, Typed is False and the answer is a module, a predeclared scalar
   --  type, or a declaration that is no value, a type, a concept, a routine
   --  or an atom written by name, which the checker must not type as a
   --  value; otherwise Nothing_Named.  Once it is typed, an operand of an
   --  atom type is Atom_Held, and a name or a field selection is the
   --  declaration or field it names.
   function Operand_Of
     (Context : aliased in out Compilation;
      Of_Tree : Landin.Syntax.Tree;
      Operand : Landin.Syntax.Node_Id;
      Typed   : Boolean) return Named;

   --  The text a call in Asking answers with for What, which is not
   --  Atom_Held: its spelled name, or its summary when Summary is True.
   function Text_Of
     (Context : aliased in out Compilation;
      Asking  : Landin.Source.Source_Id;
      What    : Named;
      Summary : Boolean) return String
     with Pre => What.Kind in Declaration_Named | Field_Named
                                | Module_Named | Predeclared_Named;

   --  The same for one atom of an Atom_Held operand's set.
   function Atom_Text
     (Context : aliased in out Compilation;
      Asking  : Landin.Source.Source_Id;
      Atom    : Landin.Resolution.Declaration_Id;
      Summary : Boolean) return String;

end Landin.Stages.Naming;
