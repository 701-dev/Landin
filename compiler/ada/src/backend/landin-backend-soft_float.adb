with Ada.Strings.Unbounded;

package body Landin.Backend.Soft_Float is

   package US renames Ada.Strings.Unbounded;

   LF : constant Character := Character'Val (10);
   HT : constant Character := Character'Val (9);

   function I (Instruction : String) return String
     is (HT & Instruction & LF);
   function L (Label : String) return String is (Label & ":" & LF);

   function Name
     (Prefix : String; Of_Routine : Routine; Signed : Boolean := True)
      return String
   is (Prefix & (case Of_Routine is
                   when Subtract_F32 => "fsub",
                   when Subtract_F64 => "dsub",
                   when Multiply_F32 => "fmul",
                   when Multiply_F64 => "dmul",
                   when F32_From_64 => (if Signed then "l2f" else "ul2f")));

   --  A routine's section, type and label; ENTRY says what precedes the
   --  label inside the section, which only armv6-m's f64 multiply uses.
   function Opening
     (Symbol : String; Thumb : Boolean; Debug : Boolean;
      Entry_Text : String := "") return String
   is (HT & ".section .text." & Symbol & ",""ax"","
       & (if Thumb then "%progbits" else "@progbits") & LF
       & I (".balign 2")
       & I (".type " & Symbol & ", "
            & (if Thumb then "%function" else "@function"))
       & (if Debug then I (".cfi_startproc") else "")
       & Entry_Text
       & (if Thumb then I (".thumb_func") else "")
       & L (Symbol));

   function Closing (Symbol : String; Debug : Boolean) return String
   is ((if Debug then I (".cfi_endproc") else "")
       & I (".size " & Symbol & ", . - " & Symbol));

   --  Call frame information, only with DEBUG.
   function C (Debug : Boolean; Directive : String) return String
     is (if Debug then I (Directive) else "");

   --  armv6-m's 32 x 32 -> 64 product from four 16 x 16 ones, MULS's
   --  only width: X times Y, the low word into T2 and the high into Y.
   --  X, T0 and T1 are left changed; the flags too.
   function Thumb_Product (X, Y, T0, T1, T2 : String) return String
   is (I ("uxth " & T0 & ", " & X)
       & I ("lsrs " & X & ", " & X & ", #16")
       & I ("uxth " & T1 & ", " & Y)
       & I ("lsrs " & Y & ", " & Y & ", #16")
       & I ("movs " & T2 & ", " & T0)
       & I ("muls " & T2 & ", " & T1 & ", " & T2)
       & I ("muls " & T0 & ", " & Y & ", " & T0)
       & I ("muls " & Y & ", " & X & ", " & Y)
       & I ("muls " & X & ", " & T1 & ", " & X)
       & I ("lsls " & T1 & ", " & T0 & ", #16")
       & I ("lsrs " & T0 & ", " & T0 & ", #16")
       & I ("adds " & T2 & ", " & T2 & ", " & T1)
       & I ("adcs " & Y & ", " & T0)
       & I ("lsls " & T1 & ", " & X & ", #16")
       & I ("lsrs " & X & ", " & X & ", #16")
       & I ("adds " & T2 & ", " & T2 & ", " & T1)
       & I ("adcs " & Y & ", " & X));

   function Armv6_M_Text
     (Prefix : String; Used : Routine_Set; Debug : Boolean) return String
   is
      Text : US.Unbounded_String;

      --  CFI for the registers a push of r4 to r7 saved, the last at the
      --  CFA less four, or their restoring.
      function Saved (Last : Character; Restore : Boolean := False)
        return String;
      function Saved (Last : Character; Restore : Boolean := False)
        return String
      is
         Result : US.Unbounded_String;
      begin
         for Register in Character range '4' .. Last loop
            declare
               Offset : constant String := Natural'Image
                 (4 * (Character'Pos (Last) - Character'Pos (Register) + 1));
            begin
               US.Append (Result, C (Debug,
                 (if Restore then ".cfi_restore r" & Register
                  else ".cfi_offset r" & Register & ", -"
                    & Offset (Offset'First + 1 .. Offset'Last))));
            end;
         end loop;
         return US.To_String (Result);
      end Saved;
   begin
      --  x - y as x + (-y).  The f32 one is a tail call: r2 is free and
      --  BX reaches anywhere, where Thumb's B reaches 2 KiB.  The f64 one
      --  has no free register, so it calls.
      if Used (Subtract_F32) then
         declare
            Symbol : constant String := Name (Prefix, Subtract_F32);
         begin
            US.Append (Text, Opening (Symbol, True, Debug)
              & I ("movs r2, #1")
              & I ("lsls r2, r2, #31")
              & I ("eors r1, r2")
              & I ("ldr r2, 1f")
              & I ("bx r2")
              & I (".balign 4")
              & L ("1") & I (".word __aeabi_fadd")
              & Closing (Symbol, Debug));
         end;
      end if;
      if Used (Subtract_F64) then
         declare
            Symbol : constant String := Name (Prefix, Subtract_F64);
         begin
            US.Append (Text, Opening (Symbol, True, Debug)
              & I ("push {r4, lr}")
              & C (Debug, ".cfi_def_cfa_offset 8")
              & C (Debug, ".cfi_offset r4, -8")
              & C (Debug, ".cfi_offset lr, -4")
              & I ("movs r4, #1")
              & I ("lsls r4, r4, #31")
              & I ("eors r3, r4")
              & I ("bl __aeabi_dadd")
              & I ("pop {r4, pc}")
              & Closing (Symbol, Debug));
         end;
      end if;

      --  The f32 product: a and b stay on the stack for libgcc's routine;
      --  the significands' 48-bit product is r1:r6.  Its top is brought to
      --  bit 47, the biased exponent less one is checked against 0 .. 253,
      --  and (e - 1) << 23 plus the 24 bits with the hidden one is the
      --  result before rounding, whose carry out of the significand
      --  steps the exponent, to infinity past the largest finite value.
      if Used (Multiply_F32) then
         declare
            Symbol : constant String := Name (Prefix, Multiply_F32);
         begin
            US.Append (Text, Opening (Symbol, True, Debug)
              & I ("push {r0, r1, r4, r5, r6}")
              & C (Debug, ".cfi_def_cfa_offset 20")
              & Saved ('6')
              & I ("lsls r2, r0, #1")
              & I ("lsrs r2, r2, #24")
              & I ("beq 9f")
              & I ("lsls r3, r1, #1")
              & I ("lsrs r3, r3, #24")
              & I ("beq 9f")
              & I ("adds r4, r2, #1")
              & I ("lsrs r4, r4, #8")
              & I ("bne 9f")
              & I ("adds r4, r3, #1")
              & I ("lsrs r4, r4, #8")
              & I ("bne 9f")
              & I ("adds r2, r2, r3")
              & I ("movs r3, r0")
              & I ("eors r3, r1")
              & I ("lsrs r3, r3, #31")
              & I ("lsls r3, r3, #31")
              & I ("movs r4, #1")
              & I ("lsls r4, r4, #23")
              & I ("lsls r0, r0, #9")
              & I ("lsrs r0, r0, #9")
              & I ("orrs r0, r4")
              & I ("lsls r1, r1, #9")
              & I ("lsrs r1, r1, #9")
              & I ("orrs r1, r4")
              & Thumb_Product ("r0", "r1", "r4", "r5", "r6")
              & I ("subs r2, #127")
              & I ("lsls r4, r1, #16")
              & I ("bmi 1f")
              & I ("subs r2, #1")
              & I ("adds r6, r6, r6")
              & I ("adcs r1, r1")
              & L ("1") & I ("cmp r2, #253")
              & I ("bhi 9f")
              & I ("lsls r2, r2, #23")
              & I ("adds r3, r3, r2")
              & I ("lsls r1, r1, #8")
              & I ("lsrs r0, r6, #24")
              & I ("orrs r0, r1")
              & I ("adds r0, r0, r3")
              & I ("lsls r6, r6, #8")
              & I ("lsls r6, r6, #1")
              & I ("bcc 2f")
              & I ("bne 3f")
              & I ("lsls r4, r0, #31")
              & I ("beq 2f")
              & L ("3") & I ("adds r0, #1")
              & L ("2") & C (Debug, ".cfi_remember_state")
              & I ("add sp, #8")
              & C (Debug, ".cfi_def_cfa_offset 12")
              & I ("pop {r4, r5, r6}")
              & C (Debug, ".cfi_def_cfa_offset 0")
              & Saved ('6', Restore => True)
              & I ("bx lr")
              & C (Debug, ".cfi_restore_state")
              & L ("9") & I ("ldr r2, 8f")
              & I ("pop {r0, r1, r4, r5, r6}")
              & C (Debug, ".cfi_def_cfa_offset 0")
              & Saved ('6', Restore => True)
              & I ("bx r2")
              & I (".balign 4")
              & L ("8") & I (".word __aeabi_fmul")
              & Closing (Symbol, Debug));
         end;
      end if;

      --  The f64 product, as the f32 one on four 32 x 32 products of
      --  ma:al and mb:bl, accumulated in r4:r7:r2 above the low word,
      --  which ip keeps for the sticky bit.  a and b stay on the stack.
      --  The early checks reach the slow path through the branch before
      --  the entry, since a conditional branch reaches 256 bytes.
      if Used (Multiply_F64) then
         declare
            Symbol : constant String := Name (Prefix, Multiply_F64);
         begin
            US.Append (Text, Opening (Symbol, True, Debug,
              Entry_Text =>
                C (Debug, ".cfi_def_cfa_offset 32")
                & Saved ('7')
                & L ("7") & I ("b 9f")
                & C (Debug, ".cfi_def_cfa_offset 0")
                & Saved ('7', Restore => True))
              & I ("push {r0, r1, r2, r3, r4, r5, r6, r7}")
              & C (Debug, ".cfi_def_cfa_offset 32")
              & Saved ('7')
              & I ("lsls r4, r1, #1")
              & I ("lsrs r4, r4, #21")
              & I ("beq 7b")
              & I ("lsls r5, r3, #1")
              & I ("lsrs r5, r5, #21")
              & I ("beq 7b")
              & I ("adds r6, r4, #1")
              & I ("lsrs r6, r6, #11")
              & I ("bne 7b")
              & I ("adds r6, r5, #1")
              & I ("lsrs r6, r6, #11")
              & I ("bne 7b")
              & I ("movs r7, #1")
              & I ("lsls r7, r7, #20")
              & I ("lsls r1, r1, #12")
              & I ("lsrs r1, r1, #12")
              & I ("orrs r1, r7")
              & I ("lsls r3, r3, #12")
              & I ("lsrs r3, r3, #12")
              & I ("orrs r3, r7")
              --  al * bl: the low word for the sticky bit, the high r2.
              & Thumb_Product ("r0", "r2", "r4", "r5", "r6")
              & I ("mov ip, r6")
              --  ma * mb: r4:r7.
              & I ("movs r0, r1")
              & I ("movs r4, r3")
              & Thumb_Product ("r0", "r4", "r5", "r6", "r7")
              --  al * mb into r4:r7:r2.
              & I ("ldr r0, [sp, #0]")
              & I ("push {r4}")
              & C (Debug, ".cfi_def_cfa_offset 36")
              & Thumb_Product ("r0", "r3", "r5", "r6", "r4")
              & I ("adds r2, r2, r4")
              & I ("adcs r7, r3")
              & I ("pop {r4}")
              & C (Debug, ".cfi_def_cfa_offset 32")
              & I ("movs r5, #0")
              & I ("adcs r4, r5")
              --  ma * bl into r4:r7:r2.
              & I ("ldr r3, [sp, #8]")
              & Thumb_Product ("r1", "r3", "r0", "r5", "r6")
              & I ("movs r5, #0")
              & I ("adds r2, r2, r6")
              & I ("adcs r7, r3")
              & I ("adcs r4, r5")
              & I ("ldr r0, [sp, #4]")
              & I ("ldr r1, [sp, #12]")
              & I ("lsls r5, r0, #1")
              & I ("lsrs r5, r5, #21")
              & I ("lsls r6, r1, #1")
              & I ("lsrs r6, r6, #21")
              & I ("adds r5, r5, r6")
              & I ("eors r1, r0")
              & I ("lsrs r1, r1, #31")
              & I ("lsls r1, r1, #31")
              & I ("movs r6, #1")
              & I ("lsls r6, r6, #10")
              & I ("subs r5, r5, r6")
              & I ("adds r5, #1")
              & I ("lsls r6, r4, #22")
              & I ("bmi 1f")
              & I ("subs r5, #1")
              & I ("adds r2, r2, r2")
              & I ("adcs r7, r7")
              & I ("adcs r4, r4")
              & L ("1") & I ("cmp r5, #0")
              & I ("blt 9f")
              & I ("adds r6, r5, #2")
              & I ("lsrs r6, r6, #11")
              & I ("bne 9f")
              & I ("lsls r5, r5, #20")
              & I ("adds r1, r1, r5")
              & I ("lsls r4, r4, #11")
              & I ("lsrs r3, r7, #21")
              & I ("orrs r4, r3")
              & I ("lsls r7, r7, #11")
              & I ("lsrs r3, r2, #21")
              & I ("orrs r3, r7")
              & I ("adds r1, r1, r4")
              & I ("lsls r2, r2, #11")
              & I ("lsls r2, r2, #1")
              & I ("bcc 2f")
              & I ("bne 3f")
              & I ("mov r6, ip")
              & I ("cmp r6, #0")
              & I ("bne 3f")
              & I ("lsls r6, r3, #31")
              & I ("beq 2f")
              & L ("3") & I ("movs r6, #0")
              & I ("adds r3, #1")
              & I ("adcs r1, r6")
              & L ("2") & I ("movs r0, r3")
              & C (Debug, ".cfi_remember_state")
              & I ("add sp, #16")
              & C (Debug, ".cfi_def_cfa_offset 16")
              & I ("pop {r4, r5, r6, r7}")
              & C (Debug, ".cfi_def_cfa_offset 0")
              & Saved ('7', Restore => True)
              & I ("bx lr")
              & C (Debug, ".cfi_restore_state")
              & L ("9") & I ("ldr r4, 8f")
              & I ("mov ip, r4")
              & I ("pop {r0, r1, r2, r3, r4, r5, r6, r7}")
              & C (Debug, ".cfi_def_cfa_offset 0")
              & Saved ('7', Restore => True)
              & I ("bx ip")
              & I (".balign 4")
              & L ("8") & I (".word __aeabi_dmul")
              & Closing (Symbol, Debug));
         end;
      end if;

      --  i64 and u64 to f32.  The magnitude's top word is normalised
      --  without CLZ, which armv6-m lacks, r2 counting 32 less the
      --  shift; ip holds the sign and the exponent less one that a top
      --  word of 2^(32 - n) would have.
      if Used (F32_From_64) then
         declare
            Symbol : constant String := Name (Prefix, F32_From_64);
            Unsigned : constant String :=
              Name (Prefix, F32_From_64, Signed => False);
         begin
            US.Append (Text, Opening (Symbol, True, Debug)
              & I ("asrs r3, r1, #31")
              & I ("bpl 1f")
              & I ("negs r0, r0")
              & I ("movs r2, #0")
              & I ("sbcs r2, r1")
              & I ("movs r1, r2")
              & I ("lsls r3, r3, #31")
              & I ("b 1f")
              & I (".type " & Unsigned & ", %function")
              & I (".thumb_func")
              & L (Unsigned)
              & I ("movs r3, #0")
              & L ("1") & I ("movs r2, #157")
              & I ("cmp r1, #0")
              & I ("bne 2f")
              & I ("movs r2, #125")
              & I ("movs r1, r0")
              & I ("beq 7f")
              & I ("movs r0, #0")
              & L ("2") & I ("lsls r2, r2, #23")
              & I ("adds r3, r3, r2")
              & I ("mov ip, r3")
              & I ("movs r2, #32"));
            for Step in 1 .. 5 loop
               declare
                  Shift : constant Natural := 2 ** (5 - Step);
                  Image : constant String := Natural'Image (Shift);
                  Kept : constant String := Natural'Image (32 - Shift);
               begin
                  US.Append (Text,
                    I ("lsrs r3, r1, #" & Kept (Kept'First + 1 .. Kept'Last))
                    & I ("bne 3f")
                    & I ("lsls r1, r1, #" & Image (Image'First + 1
                                                   .. Image'Last))
                    & I ("subs r2, #" & Image (Image'First + 1 .. Image'Last))
                    & L ("3"));
               end;
            end loop;
            US.Append (Text, I ("movs r3, r0")
              & I ("lsrs r3, r2")
              & I ("orrs r1, r3")
              & I ("movs r3, #32")
              & I ("subs r3, r3, r2")
              & I ("lsls r0, r3")
              & I ("lsls r2, r2, #23")
              & I ("add r2, ip")
              & I ("lsls r3, r1, #24")
              & I ("lsrs r1, r1, #8")
              & I ("adds r1, r1, r2")
              & I ("lsls r3, r3, #1")
              & I ("bcc 6f")
              & I ("orrs r3, r0")
              & I ("bne 5f")
              & I ("lsls r3, r1, #31")
              & I ("beq 6f")
              & L ("5") & I ("adds r1, #1")
              & L ("6") & I ("movs r0, r1")
              & L ("7") & I ("bx lr")
              & I (".size " & Unsigned & ", . - " & Unsigned)
              & Closing (Symbol, Debug));
         end;
      end if;
      return US.To_String (Text);
   end Armv6_M_Text;

   function RV32_Text
     (Prefix : String; Used : Routine_Set; Debug : Boolean) return String
   is
      Text : US.Unbounded_String;
   begin
      --  x - y as x + (-y), a tail call.
      for Width in Subtract_F32 .. Subtract_F64 loop
         if Used (Width) then
            declare
               Symbol : constant String := Name (Prefix, Width);
            begin
               US.Append (Text, Opening (Symbol, False, Debug)
                 & I ("lui t0, 0x80000")
                 & I ((if Width = Subtract_F32 then "xor a1, a1, t0"
                       else "xor a3, a3, t0"))
                 & I ((if Width = Subtract_F32 then "tail __addsf3"
                       else "tail __adddf3"))
                 & Closing (Symbol, Debug));
            end;
         end if;
      end loop;

      --  The f32 product of the significands shifted to the top of their
      --  words, whose high word holds bits 16 .. 47.  Rounding adds one
      --  when the bits below the result, the guard at bit 31 and the
      --  sticky and the result's own last bit at bit 0, exceed one half.
      if Used (Multiply_F32) then
         declare
            Symbol : constant String := Name (Prefix, Multiply_F32);
         begin
            US.Append (Text, Opening (Symbol, False, Debug)
              & I ("slli t0, a0, 1")
              & I ("srli t0, t0, 24")
              & I ("slli t1, a1, 1")
              & I ("srli t1, t1, 24")
              & I ("addi t2, t0, -1")
              & I ("addi t3, t1, -1")
              & I ("li t4, 253")
              & I ("bgtu t2, t4, 9f")
              & I ("bgtu t3, t4, 9f")
              & I ("add t0, t0, t1")
              & I ("lui t4, 0x80000")
              & I ("slli t1, a0, 8")
              & I ("or t1, t1, t4")
              & I ("slli t2, a1, 8")
              & I ("or t2, t2, t4")
              & I ("mulhu t3, t1, t2")
              & I ("mul t1, t1, t2")
              & I ("addi t0, t0, -127")
              & I ("bltz t3, 1f")
              & I ("addi t0, t0, -1")
              & I ("slli t3, t3, 1")
              & I ("srli t2, t1, 31")
              & I ("or t3, t3, t2")
              & I ("slli t1, t1, 1")
              & L ("1") & I ("li t2, 253")
              & I ("bgtu t0, t2, 9f")
              & I ("xor t2, a0, a1")
              & I ("and t2, t2, t4")
              & I ("slli t0, t0, 23")
              & I ("or t2, t2, t0")
              & I ("srli a0, t3, 8")
              & I ("add a0, a0, t2")
              & I ("slli t3, t3, 24")
              & I ("snez t1, t1")
              & I ("or t3, t3, t1")
              & I ("andi t1, a0, 1")
              & I ("or t3, t3, t1")
              & I ("sltu t1, t4, t3")
              & I ("add a0, a0, t1")
              & I ("ret")
              & L ("9") & I ("tail __mulsf3")
              & Closing (Symbol, Debug));
         end;
      end if;

      --  The f64 product of ma:al and mb:bl, each shifted left 11 bits
      --  so its hidden one is bit 63: four MUL and MULHU pairs, summed
      --  into t1:t2:a6 above a4, the lowest word, which with a6 is
      --  sticky.
      if Used (Multiply_F64) then
         declare
            Symbol : constant String := Name (Prefix, Multiply_F64);
         begin
            US.Append (Text, Opening (Symbol, False, Debug)
              & I ("slli t0, a1, 1")
              & I ("srli t0, t0, 21")
              & I ("slli t1, a3, 1")
              & I ("srli t1, t1, 21")
              & I ("addi t2, t0, -1")
              & I ("addi t3, t1, -1")
              & I ("li t4, 2045")
              & I ("bgtu t2, t4, 9f")
              & I ("bgtu t3, t4, 9f")
              & I ("add t0, t0, t1")
              & I ("lui t6, 0x80000")
              & I ("xor a5, a1, a3")
              & I ("and a5, a5, t6")
              & I ("slli t1, a1, 11")
              & I ("srli t2, a0, 21")
              & I ("or t1, t1, t2")
              & I ("or t1, t1, t6")
              & I ("slli t2, a0, 11")
              & I ("slli t3, a3, 11")
              & I ("srli t4, a2, 21")
              & I ("or t3, t3, t4")
              & I ("or t3, t3, t6")
              & I ("slli t4, a2, 11")
              & I ("mul a4, t2, t4")
              & I ("mulhu a6, t2, t4")
              & I ("mul a7, t2, t3")
              & I ("mulhu t2, t2, t3")
              & I ("mul t5, t1, t4")
              & I ("mulhu t4, t1, t4")
              & I ("mul t6, t1, t3")
              & I ("mulhu t1, t1, t3")
              & I ("add a6, a6, a7")
              & I ("sltu a7, a6, a7")
              & I ("add a6, a6, t5")
              & I ("sltu t5, a6, t5")
              & I ("add a7, a7, t5")
              & I ("add t2, t2, t4")
              & I ("sltu t4, t2, t4")
              & I ("add t2, t2, t6")
              & I ("sltu t6, t2, t6")
              & I ("add t4, t4, t6")
              & I ("add t2, t2, a7")
              & I ("sltu a7, t2, a7")
              & I ("add t4, t4, a7")
              & I ("add t1, t1, t4")
              & I ("or a4, a4, a6")
              & I ("addi t0, t0, -1023")
              & I ("bltz t1, 1f")
              & I ("addi t0, t0, -1")
              & I ("slli t1, t1, 1")
              & I ("srli t3, t2, 31")
              & I ("or t1, t1, t3")
              & I ("slli t2, t2, 1")
              & L ("1") & I ("li t3, 2045")
              & I ("bgtu t0, t3, 9f")
              & I ("slli t0, t0, 20")
              & I ("or a5, a5, t0")
              & I ("srli a1, t1, 11")
              & I ("add a1, a1, a5")
              & I ("slli t1, t1, 21")
              & I ("srli a0, t2, 11")
              & I ("or a0, a0, t1")
              & I ("slli t2, t2, 21")
              & I ("snez a4, a4")
              & I ("or t2, t2, a4")
              & I ("andi a4, a0, 1")
              & I ("or t2, t2, a4")
              & I ("lui t3, 0x80000")
              & I ("sltu t3, t3, t2")
              & I ("add a0, a0, t3")
              & I ("sltu t3, a0, t3")
              & I ("add a1, a1, t3")
              & I ("ret")
              & L ("9") & I ("tail __muldf3")
              & Closing (Symbol, Debug));
         end;
      end if;

      --  i64 and u64 to f32, normalised without CLZ, which neither RV32
      --  level has: t2 counts the shift, and the low word's bits that
      --  join the top are shifted right in two steps, since a shift by
      --  32 is a shift by 0 here.
      if Used (F32_From_64) then
         declare
            Symbol : constant String := Name (Prefix, F32_From_64);
            Unsigned : constant String :=
              Name (Prefix, F32_From_64, Signed => False);
         begin
            US.Append (Text, Opening (Symbol, False, Debug)
              & I ("li t0, 0")
              & I ("bgez a1, 1f")
              & I ("snez t1, a0")
              & I ("neg a0, a0")
              & I ("neg a1, a1")
              & I ("sub a1, a1, t1")
              & I ("lui t0, 0x80000")
              & I ("j 1f")
              & I (".type " & Unsigned & ", @function")
              & L (Unsigned)
              & I ("li t0, 0")
              & L ("1") & I ("li t1, 189")
              & I ("bnez a1, 2f")
              & I ("beqz a0, 7f")
              & I ("mv a1, a0")
              & I ("li a0, 0")
              & I ("li t1, 157")
              & L ("2") & I ("li t2, 0"));
            for Step in 1 .. 5 loop
               declare
                  Shift : constant Natural := 2 ** (5 - Step);
                  Image : constant String := Natural'Image (Shift);
                  Kept : constant String := Natural'Image (32 - Shift);
               begin
                  US.Append (Text,
                    I ("srli t3, a1, " & Kept (Kept'First + 1 .. Kept'Last))
                    & I ("bnez t3, 3f")
                    & I ("slli a1, a1, " & Image (Image'First + 1
                                                  .. Image'Last))
                    & I ("addi t2, t2, " & Image (Image'First + 1
                                                  .. Image'Last))
                    & L ("3"));
               end;
            end loop;
            US.Append (Text, I ("srli t3, a0, 1")
              & I ("xori t4, t2, 31")
              & I ("srl t3, t3, t4")
              & I ("or a1, a1, t3")
              & I ("sll a0, a0, t2")
              & I ("sub t1, t1, t2")
              & I ("slli t1, t1, 23")
              & I ("or t0, t0, t1")
              & I ("srli t3, a1, 8")
              & I ("add t3, t3, t0")
              & I ("slli a1, a1, 24")
              & I ("snez a0, a0")
              & I ("or a1, a1, a0")
              & I ("andi a0, t3, 1")
              & I ("or a1, a1, a0")
              & I ("lui t4, 0x80000")
              & I ("sltu t4, t4, a1")
              & I ("add a0, t3, t4")
              & L ("7") & I ("ret")
              & I (".size " & Unsigned & ", . - " & Unsigned)
              & Closing (Symbol, Debug));
         end;
      end if;
      return US.To_String (Text);
   end RV32_Text;

end Landin.Backend.Soft_Float;
