with Ada.Containers.Vectors;

--  Where the storage a by-value aggregate argument lies can be reached
--  from, across the whole program.  D94 copies such an argument because a
--  write during the call must not reach the parameter; Landin.IR.In_Place
--  reads one in place when the routine writes nothing outside its frame
--  before its last read.  This answers the finer question for a routine
--  that does write: whether any write it or its callees make could reach
--  the argument's storage at all.
--
--  A frame slot is private when its address goes nowhere a later write
--  could come through: only to a call that reads it by value, writes its
--  result there, or takes it as an inout place it does not retain, and to
--  address slots and arithmetic of the same routine that go no further.  A
--  routine retains an inout place when the place's address reaches a
--  store into memory, a return, a pointer argument, an indirect call, an
--  assembly block or an inout place of a routine that retains it: the
--  least answer closed under direct calls.  No pointer the program loads
--  from memory can then reach a private slot.
--
--  Each address parameter of a routine whose callers are all direct calls
--  is given the private slots its arguments may lie in, from its callers'
--  own frames and, through their parameters, from theirs.  A by-value
--  aggregate parameter is fenced when every argument lies in private
--  slots, none of a routine's own by-value parameters, and no inout
--  argument of the same call may lie in any of them: whatever that call
--  writes, through its places or what they lead to, through module data
--  or loaded pointers, cannot reach the argument.  A recursive routine's
--  slot is one identity in every activation, so one of its own arguments
--  that may lie in it is a conflict.
--
--  The work is a few walks of every routine: one per round of the
--  retention fixed point, and one per change of a routine's parameters'
--  origins, which only grow.  A set past a small bound stands for any
--  slot, which fences nothing.
private package Landin.IR.Origins is
   package Flag_Vectors is new Ada.Containers.Vectors (Positive, Boolean);

   --  A comparison reader can observe the fixed point, including
   --  roots before the final test for overlap at individual calls.
   type Root_List is array (Positive range <>) of Natural;

   --  Indexed by a slot's position in Into's slot arena: True for a
   --  parameter slot that is fenced.
   function Fenced
     (Into : Unit;
      Observe : access procedure
        (Position : Positive; Retained, Private_Frame, Conflict,
         Overflow : Boolean; Sources : Root_List) := null)
      return Flag_Vectors.Vector;
end Landin.IR.Origins;
