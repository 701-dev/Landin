--  D5141: a float's bits read through its own address, `view: ptr u64 =
--  ptr(usize(addr x))` and then `view.val`, as core/math's `bits_f64` and
--  the like are written, become one Bit_Cast of x: the address, its null
--  check and the load through it go, so x need not live in memory and a
--  backend moves the bits between its float and integer registers.  The
--  same holds for an unsigned integer read as the float of its width.
--  Only on a target whose backend selects Bit_Cast (x86-64, arm64 and
--  RV64), and never at `none`.  Values never cross a block, so the
--  address and the load it feeds must share one, with nothing between
--  them that writes memory or calls.
with Landin.Optimization;
with Landin.Targets;
private package Landin.IR.Bit_Casts is
   --  On verified input; the caller verifies what it did.
   procedure Apply
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective);
end Landin.IR.Bit_Casts;
