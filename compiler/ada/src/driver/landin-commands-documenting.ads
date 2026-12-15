--  `refine doc`: a project's documentation, static HTML written from its
--  packages' public declarations and their doc comments (D6401-D6403).
--
--  The operand, or the working directory when there is none, holds the
--  project's own `landin.package`.  The project is read as `refine build`
--  reads it, from its lock and offline (Landin.Package_Locks), and every
--  module of every package it reaches, its own and each it needs, is
--  checked through the driver as `refine build` checks a library's
--  modules.  The checked tables say which declarations are public, what
--  each is, and what a doc reference in a doc comment names; nothing here
--  reads a declaration or a doc comment out of the text a second way.
--
--  The pages are written into `.landin/doc/` under the project's
--  directory: `index.html`, a page for each package at its name and one
--  for each of its modules at its import path, and one stylesheet.  They
--  hold no script and fetch nothing, and the same project gives the same
--  bytes on every host.  A failed check or a broken doc reference (L0709)
--  writes nothing.
--
--  Every host effect goes through Host and Tools, so the whole command
--  runs against a fake filesystem and a fake tool runner.

with Ada.Strings.Unbounded;

with Landin.Diagnostics.Warning_Policy;
with Landin.Driver;
with Landin.Platform;

package Landin.Commands.Documenting is

   --  Where the pages go, below the project's directory.
   Doc_Directory : constant String := ".landin/doc";

   --  Operands are the project's directory, at most one; Forwarded the
   --  compilation options as the driver reads them; Profile the name
   --  `--profile` gave, or "".  As `refine build`'s.
   function Execute
     (Operands  : Landin.Platform.Path_List;
      Forwarded : Landin.Platform.Path_List;
      Profile   : String;
      Host      : Landin.Platform.Filesystem'Class;
      Tools     : Landin.Platform.Tool_Runner'Class;
      Meter     : Landin.Platform.Resource_Meter'Class;
      Built_For : String;
      Policy    : Landin.Diagnostics.Warning_Policy.Policy;
      Protected_Inputs : Landin.Platform.Path_List :=
        Landin.Platform.No_Arguments;
      Protected_Identities : Landin.Platform.Identity_List :=
        Landin.Platform.Identity_Vectors.Empty_Vector)
      return Landin.Driver.Outcome;

   --  D6402: what a doc reference resolves to.  Linked, with Target the
   --  page and anchor it names, relative to the page that shows it; Shown,
   --  a declaration no page documents, which is shown as code without a
   --  link; or Broken, with Problem saying why, which is L0709.
   type Reference_State is (Linked, Shown, Broken);

   type Reference is record
      State   : Reference_State := Broken;
      Target  : Ada.Strings.Unbounded.Unbounded_String;
      Problem : Ada.Strings.Unbounded.Unbounded_String;
      --  For a link to a declaration's section: the module page and the
      --  declaration's name, which the pages must hold (D6403).
      Page    : Ada.Strings.Unbounded.Unbounded_String;
      Section : Ada.Strings.Unbounded.Unbounded_String;
   end record;

   --  D6402: Doc, a doc comment's text with its lines joined by LF, as
   --  HTML: paragraphs, `- ` lists and ``` fences, with `code` spans, and
   --  each doc reference [`NAME`] given to Resolve.  A broken one is shown
   --  as code and given to On_Broken with its line of Doc and the first and
   --  last column of its brackets, counted from 1, and a linked one is
   --  given to On_Linked, when there is one, the same way.  With References
   --  false a reference is shown as code and nothing is resolved, as for
   --  a summary.
   function Rendered
     (Doc        : String;
      Resolve    : not null access function (Name : String) return Reference;
      On_Broken  : not null access procedure
        (Line : Positive; First, Last : Positive; Problem : String);
      References : Boolean := True;
      On_Linked  : access procedure
        (Line : Positive; First, Last : Positive; Found : Reference) :=
        null)
      return String;

end Landin.Commands.Documenting;
