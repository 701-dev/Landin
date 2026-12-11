--  D5900: the firmware runtime's own soft-float routines, for the levels
--  whose libgcc builds them slowest.
--
--  Cortex-M0's armv6-m and both RV32 levels have no float unit, so every
--  f32 and f64 operation is a call of libgcc's soft float.  Its armv6-m
--  and RV32 builds are GCC's soft-fp in C: subtraction is a whole routine
--  of its own beside addition, a multiply takes one path for every
--  operand, and a 64-bit integer becomes an f32 by way of f64.  Three
--  routines here take those places, written in assembly and emitted into
--  the program's own text, one section each, only when a routine of the
--  program calls it:
--
--  * subtraction flips the right operand's sign and goes to libgcc's
--    addition, as libgcc's own ARM-mode and Xtensa assembly do;
--  * a multiply whose operands are both normal and whose product is
--    normal rounds it here, to nearest with ties to even, from 16-bit
--    partial products on armv6-m and `mul` with `mulhu` on RV32; every
--    other pair, a zero, a subnormal, an infinity, a NaN or a product
--    outside the normal range, goes to libgcc's routine with the operands
--    it came with;
--  * a u64 or i64 becomes an f32 rounded once, with no f64 between.
--
--  Each gives IEEE 754's bits for every operand pair, as libgcc does, but
--  for which NaN: a subtraction's NaN is the addition's of the negated
--  operand.  The symbols are local, spelled from the backend's unused
--  local prefix as the stack switcher's are (D469), so no program symbol
--  meets them and a debugger's backtrace names them.  Thumb-2 levels,
--  whose libgcc is ARM's assembly, and a level with a float unit keep
--  libgcc's routines; so does Xtensa.

package Landin.Backend.Soft_Float is

   type Routine is
     (Subtract_F32, Subtract_F64, Multiply_F32, Multiply_F64, F32_From_64);
   type Routine_Set is array (Routine) of Boolean;
   No_Routines : constant Routine_Set := [others => False];

   --  The symbol a call of ROUTINE names, PREFIX the backend's local
   --  routine prefix.  F32_From_64 has two entries, the signed and the
   --  unsigned conversion.
   function Name
     (Prefix : String; Of_Routine : Routine; Signed : Boolean := True)
      return String;

   --  The text of each routine USED holds, in unified Thumb assembly for
   --  armv6-m, or in RISC-V assembly for RV32's ilp32; with DEBUG, each
   --  carries its call frame information.
   function Armv6_M_Text
     (Prefix : String; Used : Routine_Set; Debug : Boolean) return String;
   function RV32_Text
     (Prefix : String; Used : Routine_Set; Debug : Boolean) return String;

end Landin.Backend.Soft_Float;
