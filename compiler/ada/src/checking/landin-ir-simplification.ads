with Landin.Optimization;
with Landin.Targets.Levels;

package Landin.IR.Simplification is
   --  Input is verified even when the objective disables edits.  An
   --  enabled run first gives the parts of small slots scalar slots of
   --  their own (Landin.IR.Scalar_Replacement), then simplifies, then
   --  applies Landin.IR.Identities, then verifies what all three did.
   --  No floating reassociation, cross-block values, or unchecked assumptions.
   procedure Run
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective);

   --  For the driver after lowering or specialization verified Into against
   --  these same Facts. No IR edit may intervene. An enabled pass verifies
   --  its changed output; Run checks independently supplied input.
   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective;
      Keep_Locals : Boolean := False);

   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Level : Landin.Targets.Levels.Feature_Level;
      Objective : Landin.Optimization.Objective;
      Keep_Locals : Boolean := False);
end Landin.IR.Simplification;
