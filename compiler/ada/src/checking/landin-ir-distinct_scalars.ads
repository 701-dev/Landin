with Landin.Optimization;
with Landin.Targets;

--  A `distinct` scalar passed, returned and held as its base (D4840).
--  D213 gives a distinct type the native aggregate calling convention,
--  so a `q15`, a `distinct i16`, crossed every call by address and came
--  back through a hidden result address and the callee's copy.  This
--  pass, the first of the pipeline at every objective, gives such a
--  parameter or result its base's own transport instead: the signature's
--  part becomes the base scalar, the caller reads the value where its
--  address pointed and the callee stores it into its parameter's
--  aggregate slot on entry, and a result travels back in the base's
--  result register, stored where the hidden address pointed.  The slots
--  keep their nominal, so the debugger describes them as before, and
--  scalar replacement then splits them like any other small record.
--
--  The transport is a property of the type: a type is moved only when
--  every signature that names it can move, so two signatures that agree
--  keep agreeing.  A C signature keeps the C transport D213 already gives
--  the base.  A type an erased table represents keeps the address its
--  receiver travels as, and a type named by a routine something outside
--  the program can call (an import, a link name, a machine convention or
--  a variadic signature) keeps the aggregate transport.  A result keeps
--  it where the signature can fail, since the hidden destination is then
--  written only on success.
package Landin.IR.Distinct_Scalars is

   --  Input is verified; when anything moved, the output is verified as
   --  Verifier.Verify_Pass verifies a pass's (D4480).
   procedure Run_On_Verified
     (Into : in out Unit;
      Facts : Landin.Targets.Target_Facts;
      Objective : Landin.Optimization.Objective);

end Landin.IR.Distinct_Scalars;
