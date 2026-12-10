--  D4660, D5417: a RISC-V routine's selected text made denser before it is
--  counted and written.  Selection writes every frame home as a negative
--  offset from x8, which no compressed load or store takes; forms an
--  address in a scratch register for one access; and passes a 64-bit
--  value through the fixed registers of its pair templates and their
--  scratch homes.  Compact rewrites what those leave, line by line, with
--  the meaning of every executed instruction kept:
--
--  1. an address formed in a scratch register by `mv T, B` or
--     `addi T, B, K`, and `addi T, T, K` after it, is folded into the one
--     access that reads it, when T is written again before it is read;
--  2. within a straight run, a `mv A, B` where A already equals B is
--     dropped, and a word reloaded from an x8 home the run last stored
--     from a register still holding it becomes a move from that register;
--     at XLEN 64 a doubleword reloaded so does too, and a word whose
--     register may be wider, `sext.w` of it;
--  3. unless Keep_Stores, a store to an x8 home no load of the routine
--     reads is dropped, where neither x8 nor sp leaves the routine as a
--     value, so no other code can read the home;
--  4. an x8 home's access becomes one from sp where sp's distance below
--     x8 is the same on every way to it, which the compressed forms take
--     for offsets up to 252 (words) and 504 (doublewords, `ld` and `sd`
--     at XLEN 64 as well as the float forms);
--  5. a register write of an instruction that does nothing else is
--     dropped when the register is written again before it is read.
--
--  It knows nothing of the IR: what it reads is the text.  A line it
--  does not recognise ends a straight run, and a routine whose labels it
--  cannot follow (an address taken of one, an indirect jump) keeps its
--  homes where they are.
with Ada.Strings.Unbounded;

package Landin.Backend.RiscV_Compaction is

   --  Text from position After on is one framed routine's lines, each
   --  ending in LF, every one written by the emitter: no assembly block's
   --  text.  They are replaced by the routine's compacted lines in the
   --  same form, a line at a time, so a routine of megabytes is never one
   --  string.  Keep_Stores keeps every store, as debug output, which
   --  describes the homes, needs.  XLEN is the machine's width, 32 or 64.
   procedure Compact
     (Text : in out Ada.Strings.Unbounded.Unbounded_String;
      After : Natural; Keep_Stores : Boolean; XLEN : Positive);

   --  The same, of a routine's lines as one string.
   function Compact
     (Text : String; Keep_Stores : Boolean; XLEN : Positive) return String;

end Landin.Backend.RiscV_Compaction;
