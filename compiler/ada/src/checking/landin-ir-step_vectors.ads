with Landin.Optimization;
with Landin.Targets;
with Landin.Targets.Levels;

--  D6160: one operation of several steps of a loop in one vector
--  instruction, where the loop as a whole cannot run on lanes.
--
--  Landin.IR.Loop_Vectors keeps scalar a loop that carries a sum from one
--  iteration to the next, converts, calls or checks integer arithmetic.
--  Such a loop can still hold an operation whose steps do not depend on
--  each other: spectral-norm's `1.0 / f64(...)`, one float division an
--  element, which a divider runs one at a time.  This pass takes a loop
--  that is counted as Loop_Vectors' are, `counter < bound` with the
--  counter stepped by one and the bound unchanged, whose body is a chain
--  of blocks each jumping to the next, and that holds a float division
--  whose operands differ from step to step.  It runs W steps of it, W a
--  vector register's lanes of that float, as one block in front of the
--  loop, entered while at least W iterations remain; the original loop
--  runs the rest and every iteration when fewer remain.
--
--  The block is the W steps one after another, with each step's reads of
--  a slot taken from the write before it, so the steps' values are
--  independent instructions.  The divisions of the W steps are then one
--  Lanewise division over a vector made of their operands, and a float
--  `+ - * /` that reads such a vector's lanes and otherwise only values
--  the same in every step or W adjacent elements of one slice becomes one
--  too.  Each step reads its lane back for whatever else uses it.  The
--  instructions are laid out in their steps' order, a vector operation
--  where its last step's instruction stood, as far as what they read
--  allows.  Nothing changes its answer or its order where order is seen:
--
--  * every lane rounds as the scalar operation does ([0590]), and the
--    operations that are not packed, a sum carried from step to step
--    among them, run in their steps' order on the same values;
--  * an instruction that can trap keeps its order among those that can,
--    and a read of memory never moves before one: the body may not write
--    memory, call or branch, so moving a read later changes nothing it
--    reads;
--  * each slot the loop leaves for code after it holds what the last of
--    the W steps wrote.
--
--  Only `--optimize speed` on a hosted x86-64 target does this, for a
--  body of a bounded size: an arm64 core measured divides fast enough
--  that the packing cost more instructions and saved no time.  The work
--  is linear in each routine plus, for a loop it takes, the W steps'
--  instructions times the operations it tries to pack.
package Landin.IR.Step_Vectors is
   --  For the pipeline, after the passes before it verified Into against
   --  these same Facts.  A pass that changes anything verifies its output.
   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Level : Landin.Targets.Levels.Feature_Level;
      Objective : Landin.Optimization.Objective);
end Landin.IR.Step_Vectors;
