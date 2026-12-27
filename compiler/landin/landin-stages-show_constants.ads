--  Test-only access to the private folder for checked integer and
--  Boolean module initializers in the declaration comparison.
procedure Landin.Stages.Show_Constants
  (Work : aliased in out Compilation;
   Put  : not null access procedure (Ch : Character));
