with Landin.Optimization;
with Landin.Targets;
with Landin.Targets.Levels;

--  D4780: counted loops over slices run on a vector register's lanes.
--
--  A loop qualifies when it is counted: its head compares one `usize`
--  slot, the counter, with a bound the loop never changes, and its one
--  latch steps the counter by one, up while it is below the bound or down
--  while it is above it.  Its body is a few blocks with no loop of their
--  own.  Each value the body computes is one of three kinds.  Uniform
--  values are the same for every iteration a vector covers, or differ
--  only by the position of an element: constants, slots the loop never
--  writes, the counter, other `usize` slots stepped by one with it, and
--  slice addresses at those plus or minus a constant.  Lane values are
--  read from a slice at such an address or computed from lane values and
--  uniform ones by an operation each lane computes as the scalar one does
--  ([0590]): float `+ - * /` and negation, wrapping integer arithmetic,
--  bitwise operations, complement and unsigned shifts by one amount.  A
--  mask compares lane values for equality, and the one place it may go is
--  a branch out of the loop, a search's early exit.  A slot the body
--  writes lane values to is written before it is read in every iteration,
--  and holds a vector instead.  Nothing else qualifies: no call, no other
--  memory access, no conversion, no checked integer operation on lanes,
--  no reduction: a slot carried from one iteration to the next, such as a
--  sum, keeps the loop scalar, so nothing is reordered and no product and
--  sum are fused.
--
--  Such a loop gets a vector copy in front of it.  Guards decide at run
--  time whether the copy may run: at least one vector's worth of
--  iterations; every other stepped slot stepped by exactly one; each
--  checked element access in bounds over every iteration the copy runs;
--  and the one slice the loop stores to not overlapping a slice it loads
--  from so that an iteration would read what an earlier one in the same
--  vector wrote.  Then the copy runs whole vectors of iterations, each
--  block of the body as one block of lanes, and leaves the counter and
--  every stepped slot where the scalar loop continues: the original loop
--  runs the iterations that remain, the tail, and every iteration when a
--  guard fails.  A search's copy leaves for the scalar loop when any lane
--  matches, without stepping, so the scalar loop finds the first lane
--  that does and leaves where the original would have.  No trap is moved:
--  the copy's accesses were proved in bounds, its operations cannot trap,
--  and the checks the scalar loop makes are its own.
--
--  Only `--optimize speed` on a hosted x86-64 or arm64 target vectorizes,
--  at the level's widest vector registers (D4560, D4720).  The work is
--  linear in each routine plus, for each loop, the blocks it spans.
package Landin.IR.Loop_Vectors is
   --  For the pipeline, after the passes before it verified Into against
   --  these same Facts.  A pass that changes anything verifies its output.
   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Level : Landin.Targets.Levels.Feature_Level;
      Objective : Landin.Optimization.Objective);
end Landin.IR.Loop_Vectors;
