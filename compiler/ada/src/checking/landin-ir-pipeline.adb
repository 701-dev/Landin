with Landin.IR.Distinct_Scalars;
with Landin.IR.Hoisting;
with Landin.IR.If_Conversion;
with Landin.IR.In_Place;
with Landin.IR.Inlining;
with Landin.IR.Layout;
with Landin.IR.Loop_Vectors;
with Landin.IR.Simplification;
with Landin.IR.Step_Vectors;
with Landin.IR.Specialization;
with Landin.IR.Vector_Slots;
with Landin.IR.Verifier;

package body Landin.IR.Pipeline is

   procedure Run_On_Verified
     (Into    : in out Unit;
      Facts   : Landin.Targets.Target_Facts;
      Options : Landin.Optimization.Options;
      Report  : in out Landin.Build_Reports.Report) is
   begin
      Run_On_Verified
        (Into, Facts, Landin.Targets.Levels.Default_Level (Facts), Options,
         Report);
   end Run_On_Verified;

   procedure Run_On_Verified
     (Into    : in out Unit;
      Facts   : Landin.Targets.Target_Facts;
      Level   : Landin.Targets.Levels.Feature_Level;
      Options : Landin.Optimization.Options;
      Report  : in out Landin.Build_Reports.Report) is
   begin
      Run_Passes (Into, Facts, Level, Options, Report);
      Verify_Passes (Into, Facts);
   end Run_On_Verified;

   procedure Run_Passes
     (Into    : in out Unit;
      Facts   : Landin.Targets.Target_Facts;
      Level   : Landin.Targets.Levels.Feature_Level;
      Options : Landin.Optimization.Options;
      Report  : in out Landin.Build_Reports.Report;
      Keep_Locals : Boolean := False) is
   begin
      Landin.IR.Distinct_Scalars.Run_On_Verified
        (Into, Facts, Options.Optimize);
      Landin.IR.Specialization.Run_On_Verified
        (Into, Facts, Options, Report);
      Landin.IR.Inlining.Run_On_Verified
        (Into, Facts, Options.Optimize, Report);
      Landin.IR.Vector_Slots.Run_On_Verified (Into, Facts, Options.Optimize);
      Landin.IR.Simplification.Run_On_Verified
        (Into, Facts, Level, Options.Optimize, Keep_Locals);
      Landin.IR.If_Conversion.Run_On_Verified
        (Into, Facts, Options.Optimize);
      Landin.IR.Hoisting.Run_On_Verified (Into, Facts, Options.Optimize);
      Landin.IR.Loop_Vectors.Run_On_Verified
        (Into, Facts, Level, Options.Optimize);
      Landin.IR.Step_Vectors.Run_On_Verified
        (Into, Facts, Level, Options.Optimize);
      Landin.IR.In_Place.Run_On_Verified (Into, Facts, Options.Optimize);
      Landin.IR.Layout.Run_On_Verified (Into, Facts, Options.Optimize);
      Into.Drop_Unused_Homes := not Keep_Locals;
   end Run_Passes;

   procedure Verify_Passes
     (Into  : in out Unit;
      Facts : Landin.Targets.Target_Facts) is
   begin
      Landin.IR.Verifier.Verify_Pipeline (Into, Facts);
   end Verify_Passes;

end Landin.IR.Pipeline;
