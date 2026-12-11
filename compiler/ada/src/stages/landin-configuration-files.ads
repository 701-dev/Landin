--  Whether a whole source file is one fixed arm the target makes false.
--
--  D6140: an imported module's file whose top level, after its imports, is
--  one `fixed if` arm with no `elsif` or `else`, on a condition this target
--  makes false, is scanned only to that arm's end and contributes nothing:
--  the syntax stage gives it an empty tree, so it has no declarations, no
--  imports and no reported fault.  It is the library's way of writing a
--  file for another system, and a compile for this one no longer parses,
--  configures and resolves it; that system's own compile still does, and
--  reports what is wrong in it.
--
--  The reading is narrower than the configuration stage's, on purpose: it
--  decides only conditions written over `compiler.os` and `compiler.arch`
--  with `==`, `<>`, `and`, `or` and a parenthesised `not`, and only a
--  shape it is sure of.  Any other file, and any condition it cannot
--  decide, is compiled as before, so the stage that owns D139's rule still
--  decides everything this one does not.

with Landin.Source.Names;
with Landin.Targets;
with Landin.Tokens;

package Landin.Configuration.Files is

   --  Stream is the scan of the whole file, and Names the table its
   --  identifiers were interned into.
   function Wholly_Inactive
     (Stream : Landin.Tokens.Token_Stream;
      Names  : Landin.Source.Names.Table;
      Facts  : Landin.Targets.Target_Facts) return Boolean;

end Landin.Configuration.Files;
