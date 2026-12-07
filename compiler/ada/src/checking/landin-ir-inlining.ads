with Landin.Build_Reports;
with Landin.Optimization;
with Landin.Targets;

--  D339: at `--optimize speed`, a direct call to a small routine is
--  replaced by a copy of that routine's body, so that simplification can
--  fold the arguments the caller already knows and the call's own work --
--  saving registers, moving arguments, the frame -- is not done at all.
--
--  First, a direct call of a routine that only hands its parameters to
--  one other routine and returns what that returns is made a call of that
--  other routine (D3197).  At `--optimize size` that is all this pass
--  does: the forwarder then has no caller left and is not emitted, which
--  is smaller than any call of it (D3218).  A call is copied when the
--  routine it names:
--
--  * has a body here.  Its address may be taken, by a function value, an
--    image, an evidence table or an export: the body stays for those,
--    whatever is copied (D3196);
--  * is not the routine making the call, uses the ordinary convention and
--    Landin's own transport, returns, is not variadic, carries one scalar
--    result or none, has no placement and no assembly block;
--  * weighs at most Body_Bound, as Weight counts it.
--
--  and the call itself can be replaced exactly.  Every argument is already
--  evaluated where the call stands, so the copy stores each one into the
--  copy of its parameter -- by-value aggregates are copied, or cleared for
--  D97's zero carrier, as the routine's own entry would have done, unless
--  the routine only reads one and nothing can write the caller's storage
--  while the copy runs, and then the copy reads it there, in the slot
--  itself when the caller kept only that whole slot's address for the
--  call, so that the slot's address is no longer taken (D3215) -- and
--  jumps to the
--  copy of the routine's first block.  A parameter given a constant is read
--  as that constant, which is what simplification then folds.  Each
--  `return` jumps back to the rest of the caller's block, whose values that
--  crossed the call travel through slots, or are made again when they are
--  constants.
--  A routine that can fail is copied only where its call is lowering's
--  failure test and nothing else reads the call's status: each `fail`
--  stores its atom and jumps to the test's failing block, and each return
--  to its other block, which is what the test would have chosen.  Every
--  trap is the copied operation's own, with its own site, in the order the
--  routine ran them; cleanup is the routine's own code and runs where it
--  did.
--
--  D4540: copies are made in rounds, up to Copy_Rounds.  After the first,
--  which considers every direct call, each round considers only the calls
--  inside the copies the round before it made -- a copied body's own
--  calls, such as `mem.length` inside a copied `mem.get` -- by the same
--  rules, the caller's growth bound spent across all rounds.  A routine
--  that has copies of its own is copied with them, weighed as it now is,
--  its copies nested under the new one.  A call of a routine inside that
--  routine's own copy, or one it is nested in, stays a call, so no
--  recursion is unrolled.  A copy made inside a copy records that copy's
--  site as its parent, which a debugger is shown as a frame inside a
--  frame.
--
--  A caller grows by at most the larger of Growth_Floor and its own weight,
--  calls inside loops first, so no routine more than doubles and the work
--  stays linear in the program.  Firmware targets are left alone: the
--  Cortex-M backend does not read the objective, and no firmware debugger
--  contract has inlined frames.
--  Each copied block, slot and alias records where it came from
--  (Landin.IR.Inline_Site), which is what source debugging describes.
--  Every direct call it considered goes into the build report with the
--  rule that copied or kept it (Landin.Build_Reports.Copy_Reason).
package Landin.IR.Inlining is

   Body_Bound : constant := 64;

   Growth_Floor : constant := 512;

   --  D4540: how deep copies nest: a copy, one inside it, and one inside
   --  that.
   Copy_Rounds : constant := 3;

   --  D2100: Item's weight as the bound and the growth budget count it:
   --  D211's weight of each operation (Landin.IR.Effects), except that a
   --  load or store of a scalar slot nothing names as storage weighs
   --  nothing, since allocation holds such a slot in a register.  A
   --  routine with a loop is weighed the same way (D3216): once its copy
   --  reads its arguments as the routine itself would (D3215), a copied
   --  loop ran fasta and fannkuch-redux faster, not slower.
   function Weight (Of_Unit : Unit; Item : Item_Id) return Natural
     with Pre => Holds (Of_Unit, Item);

   procedure Run
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective);

   procedure Run
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective;
      Report : in out Landin.Build_Reports.Report);

   --  For the driver after specialization verified Into against these same
   --  Facts.  An enabled pass verifies its changed output.
   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective;
      Report : in out Landin.Build_Reports.Report);
end Landin.IR.Inlining;
