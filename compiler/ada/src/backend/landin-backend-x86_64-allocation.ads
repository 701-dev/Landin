--  Deterministic physical locations for the verified block-local value model
--  and for slots over their live intervals.  Five otherwise-unused SysV
--  callee-save GP registers, six caller-saved ones and fifteen XMM
--  registers are allocated, XMM1..XMM7 only over intervals no call lies
--  in.  SysV saves no XMM register across a call,
--  so no XMM interval spans one, and no caller-saved location's interval
--  holds an operation that writes its register.  A small routine takes no
--  callee-saved register, whose save would cost more than it saves.
--  The accumulator, %rcx and %rdx remain selection's scratch everywhere.
with Ada.Containers.Vectors;
with Landin.Optimization;

package Landin.Backend.X86_64.Allocation is

   subtype Width is Landin.Targets.Scalar_Size
     range Landin.Targets.Byte_1 .. Landin.Targets.Byte_8;
   type Register_Id is (No_Register, RBX, R12, R13, R14, R15, RSI, RDI,
                        R8, R9, R10, R11);
   subtype General_Register is Register_Id range RBX .. R11;
   subtype Saved_Register is Register_Id range RBX .. R15;
   --  The caller-saved registers selection writes only in the operations
   --  Touches names: a value or slot may hold one only where none of those
   --  lies in its interval.  %rax, %rcx and %rdx are its accumulator and
   --  scratch everywhere, so none of those is offered.  D2088: %r10, which
   --  carries a failure's code out of a call and a leave, and %r11, which
   --  probes the stack, holds C transport and masks a packed part, are
   --  offered as %rsi to %r9 are.
   subtype Caller_Saved is Register_Id range RSI .. R11;
   --  D2159, D3737: XMM1..XMM7 follow, offered only to a slot's or a
   --  value's interval in which no call lies at any position, since C
   --  marshalling writes them.
   type SSE_Register is (XMM8, XMM9, XMM10, XMM11, XMM12, XMM13, XMM14,
                         XMM15, XMM1, XMM2, XMM3, XMM4, XMM5, XMM6, XMM7);
   subtype High_SSE is SSE_Register range XMM8 .. XMM15;
   subtype Low_SSE is SSE_Register range XMM1 .. XMM7;
   type Location_Kind is (Absent, Stack, GP, SSE);
   type Location is record
      Kind : Location_Kind := Absent;
      --  A general or float location's width; D4560's vector, held in an
      --  XMM or YMM register or spilled, is Byte_16 or Byte_32.
      Size : Landin.Targets.Scalar_Size := Landin.Targets.Byte_8;
      Register : Register_Id := No_Register;
      Float_Register : SSE_Register := XMM8;
      Home : Natural := 0;
      Address_Required : Boolean := False;
      --  A slot may hold a register only over its live interval, in the
      --  order the routine's blocks are laid out: from the value From
      --  through the value Through, or from the entry when From is
      --  No_Value.  Outside it the register is another location's and the
      --  slot has no home.  Both stay No_Value for a slot whose location
      --  holds everywhere.
      From, Through : Landin.IR.Value_Id := Landin.IR.No_Value;
      --  D2156: an Absent value no register was free for, whose one use
      --  is the next operation, one that reads it before writing the
      --  accumulator or any register its address names.  A load is read
      --  there as its memory operand, and anything else is left in the
      --  accumulator, where it was computed, rather than in a home.
      Forwarded : Boolean := False;
      --  D2654: a byte or halfword slot held in a general register at size
      --  and speed, no parameter, whose every store leaves that register
      --  zero-extended from the slot's width: what a byte or halfword
      --  load or a number made in it, or what is moved in from another
      --  register, which selection's move extends.  A widening of it
      --  reads the register as it is.
      Zero_Extended : Boolean := False;
   end record;
   package Location_Vectors is new Ada.Containers.Vectors
     (Index_Type => Positive, Element_Type => Location);
   subtype Locations is Location_Vectors.Vector;
   type Register_Set is array (Saved_Register) of Boolean;
   type SSE_Register_Set is array (SSE_Register) of Boolean;
   --  Plans own heap-backed locations, including the reference plan.  Their
   --  retained size must not become an automatic host-stack allocation.
   type Plan (Slots, Values : Natural) is record
      Slot : Location_Vectors.Vector;
      Value : Location_Vectors.Vector;
      Used : Register_Set := [others => False];
      Used_SSE : SSE_Register_Set := [others => False];
      Spill_Homes : Natural := 0;
   end record;

   --  D4560: how much room the vector Value defines, or the vector slot
   --  Slot holds, takes: Byte_16 or Byte_32.
   function Vector_Size
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id;
      Facts : Landin.Targets.Target_Facts) return Landin.Targets.Scalar_Size;
   function Slot_Vector_Size
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Slot : Landin.IR.Slot_Id;
      Facts : Landin.Targets.Target_Facts) return Landin.Targets.Scalar_Size;

   function Make
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Facts : Landin.Targets.Target_Facts;
      Options : Landin.Optimization.Options) return Plan;

   --  The plan emission consumes; preflight asks for it only when the
   --  reference frame alone cannot show a frame addressable.
   function Frame_For
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Facts : Landin.Targets.Target_Facts;
      Of_Plan : Plan;
      Options : Landin.Optimization.Options;
      Maximum : Landin.Targets.Byte_Count :=
        Landin.Targets.Byte_Count'Last) return Frame;

   --  An integer constant as the immediate operand selection writes for
   --  it: its two's complement pattern at its own width, read as signed,
   --  when that fits the sign-extended imm32 an instruction carries, and
   --  otherwise "".  A float constant has none.  Size and speed leave a
   --  constant with no location when every use of it is a right operand
   --  of add, subtract, a comparison, a bitwise operator or a multiply
   --  selection does with `imul`, a constant shift amount, either value
   --  D338's choice chooses between, or the value a store to a slot,
   --  field, element, datum or address writes: selection writes the
   --  immediate at each of those.
   function Immediate
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id;
      Facts : Landin.Targets.Target_Facts) return String;

   --  D2092: whether Value is a float constant.  Size and speed read one
   --  from the read-only pool selection emits, and leave it with no
   --  location when every use of it is either operand of a float add,
   --  subtract, multiply, divide or comparison, each of which takes the
   --  pool's memory operand where it takes a register.
   function Pooled
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean;

   --  D450: whether Value is compiler.stack_switch.  Selection emits it
   --  as a call of the program's switch routine, which resumes another
   --  stack and returns with only the callee-saved registers kept, so it
   --  is a call to every location question, XMM registers included.
   function Is_Switch
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean;

   --  D2088: whether Value loads or stores a packed field or element,
   --  which selection reaches through %r10 and masks through %r11.  Its
   --  shape is the one selection reaches, which selection checks.
   function Packed_Part
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean;

   --  Whether selection writes Register in emitting Value other than as
   --  Value's own location.  Calls, copies, clears and fills, selecting a
   --  variant, assembly and a leave copying an aggregate result or
   --  marshalling a C one use the argument registers; a conversion's
   --  float decoding and an atom table search in a packed field or
   --  element, which may be any field or element access carrying a u32,
   --  also use %r8 and %r9.  D2088: a packed field or element and
   --  preparing a stack use %r10 and %r11 as well, and a leave from a
   --  routine that may fail, and a fail, write %r10.  An interval
   --  includes its last use, so a call's own operands are never in them
   --  either: the call fills its argument registers in order.
   function Touches
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id;
      Register : Caller_Saved) return Boolean;

   --  D338: whether Value is a comparison that the choice right after it
   --  takes as its condition and as nothing else.  When that is its only
   --  use, the choice reads its verdict from the flags and the comparison
   --  needs no location.  A float equality or inequality is not one: an
   --  unordered NaN needs the parity flag as well.
   function Flags_Choice
     (Of_Unit : Landin.IR.Unit;
      Item : Landin.IR.Item_Id;
      Value : Landin.IR.Value_Id) return Boolean;

   function Name (Register : General_Register; Size : Width) return String;
   function Name (Register : SSE_Register) return String;
   --  The register's number, N of %xmmN.
   function Number (Register : SSE_Register) return Natural;
   function Save_Count (Of_Plan : Plan) return Natural;
   function SSE_Count (Of_Plan : Plan) return Natural;
   --  The distinct registers any slot or value location holds, saved or
   --  not, GP and XMM alike: the build report's register count.
   function Held_Count (Of_Plan : Plan) return Natural;
   function Save_Index
     (Of_Plan : Plan; Register : Saved_Register) return Positive;

end Landin.Backend.X86_64.Allocation;
