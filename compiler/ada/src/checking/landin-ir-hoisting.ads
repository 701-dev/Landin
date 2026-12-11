with Landin.Optimization;
with Landin.Targets;

--  D2149's loop-invariant values, for a hosted target at speed.  Values
--  are block-local and only slots cross a block boundary, so a loop
--  remakes in every iteration what does not change in it: a float
--  constant comes from the constant pool at each use, and arithmetic over
--  slots the loop never stores is done again each time round.
--
--  A loop is a back edge's natural loop, and a value belongs to the
--  innermost loop holding its block.  A loop qualifies when exactly one
--  block outside it reaches its head, by a jump: that block is its
--  preheader.  Within a qualifying loop an operand is invariant when it is
--  an integer, bool or atom constant, or a load of a private slot (one
--  that nothing names but its own loads and stores) that no block of the
--  loop stores.  A value is invariant when it is a float constant, or an
--  operation that cannot trap, call, read or write memory over invariant
--  operands: bitwise, wrapping and compared integers, a choice, unchecked
--  integer arithmetic, and float arithmetic, which never traps.  An
--  invariant value of a number type that something other than an
--  invariant value uses is made once at the end of the preheader, before
--  its jump, and stored in a new private slot; the loop reads that slot
--  where it made the value, and what made it in the loop and nothing else
--  needs is dropped.  Since nothing in the loop can trap or write memory
--  on account of what moved, and the preheader runs exactly when the loop
--  is entered, the program computes what it did; a loop entered and left
--  at its test computes the moved values once without using them.
--
--  A field read of a slot that nothing names but its whole and field
--  loads and stores, through any path of fields, and that no block of the
--  loop writes, is an invariant value too, as a slice parameter's pointer
--  and length are; a place address of the slot that is only stored, once,
--  to a slot whose loads only address indirect loads leaves it one
--  (D6081); equal field reads share a slot.  And in a loop without a
--  call, a slot the loop stores once, with a load of a slot it leaves
--  alone or such a field read, in a block of its own whose store comes
--  before every load of the slot, when only the loop reads it, holds that
--  value from the store on: the store is made at the end of the
--  preheader instead, ahead of the moved values, which may read the slot,
--  and the loop reads a slot it no longer writes, as an inlined copy's
--  parameter homes are (D6080).  The slot takes a register of the budget
--  unless the loop already read it across blocks, and on arm64 and RV64
--  a store moves only while the loop's integer slots fit the budget.
--
--  An element access indexing a whole array of plain scalars, a frame
--  array that is no parameter or a module datum, may instead reach it
--  through an address slot the preheader fills with the array's
--  Storage_Address.  arm64 does so for both, since it forms either
--  address with instructions of its own in every access; x86-64 only for
--  a datum, since it indexes a frame array from rbp in the access itself.
--
--  D6100: an unchecked element address with no path below its element
--  is invariant when its index is and its base is a frame or module
--  array or an address slot only its own stores change, which the loop
--  does not store, in a loop that makes no call; it moves when it fills
--  an address temporary, whose
--  shape its slot takes, and equal ones share a slot.  An element
--  address a straight run of blocks made before, each block the only
--  way into the next, is read from a slot the earlier one is stored in,
--  while its index slot and base stay unstored and no call lies
--  between; and an undeclared
--  address temporary one store fills with an address a slot now
--  carries, reached only by accesses later in its block, is read as
--  that slot, its store dropped.
--
--  An integer constant an instruction takes as its immediate is not worth
--  a register over the loop, except on RV64, whose branches compare two
--  registers; and a comparison stays beside the branch that reads it.
--  Each loop moves values only while its live slots and moved values fit
--  the target's registers.  The work is linear in the routine plus, for
--  each loop, the blocks it spans, and one rebuild of the unit adds a
--  load in place of each moved value and its copy in the preheader.
--  Firmware targets and `--optimize none` and `size` are left alone.
package Landin.IR.Hoisting is
   procedure Run
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective);

   --  For the driver after the passes before it verified Into against
   --  these same Facts.  A pass that changes anything verifies its output.
   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective);
end Landin.IR.Hoisting;
