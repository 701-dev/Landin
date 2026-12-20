with Landin.Optimization;
with Landin.Targets;

--  D4560: vector slots made whole.  Lowering marks the array slots that a
--  vector operation reads or writes (Landin.IR.Is_Vector_Slot) where the
--  backend holds such an array in one vector register.  A backend can keep
--  a slot in a register only while nothing but whole loads and stores
--  names it, so this pass says the slot's other whole-array uses that
--  way:
--
--  * a whole copy between two array slots of one vector shape, one of
--    them marked, is a load of the one and a store to the other, and the
--    other is marked too. A marked fill from a lane of another array
--    of that shape marks the source too, until no mark spreads;
--  * a whole clear of a marked slot is a store of zero in every lane, and
--    a whole fill a store of its value in every lane;
--  * a read of one element at a constant index inside the array is a
--    whole load and that lane extracted, and a write of one a whole load,
--    that lane replaced and a whole store;
--  * an array literal written whole, one store of each element before
--    anything else names the slot, is the first element in every lane
--    with each other element put in its lane, stored once; for a slot
--    whose address is taken, also before any call or access through an
--    address, which could see the slot between the stores (D5579).
--
--  Each answers what the operation it replaces answered: a copy moves the
--  same bits, a clear writes [0540]'s zero image, which for every lane
--  type is the bits of a zero lane, and a constant index inside the array
--  could not have failed its check.  Any other use, an element read at a
--  run-time index or an address taken, keeps the slot in its frame cell,
--  where the whole loads and stores still read and write it.
--
--  Nothing changes at --optimize none, nor in a unit with no marked slot,
--  so every target whose backend holds no vector sees its IR unchanged.
--  One scan of the routine per round of marking, each round marking at
--  least one slot, and one rebuild.
package Landin.IR.Vector_Slots is

   --  Lanes_Only revisits just the indexed reads after constant folding.
   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective;
      Lanes_Only : Boolean := False);

end Landin.IR.Vector_Slots;
