--  Test-only access to the private final passes of simplification.
with Landin.Optimization;
procedure Landin.IR.Compare_Bits
  (Into : in out Unit;
   Facts : Landin.Targets.Target_Facts;
   Objective : Landin.Optimization.Objective;
   Prepared : Boolean);
