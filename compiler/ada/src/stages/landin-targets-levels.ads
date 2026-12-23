--  CPU feature levels.
--
--  A level is what a build assumes the processor executes, beside the
--  description of the machine it lays data out for.  It is a separate value
--  rather than a field of Target_Facts, so that comparing descriptions keeps
--  meaning "which backend, which ABI": every level of a family shares one
--  layout, one calling convention and one C ABI, and code built at two
--  levels of one family links together.  Layout and type checking do not
--  depend on a level, but for the admission of the atomic
--  read-modify-writes (D690); configuration, assembly text
--  validation, emission and the toolchain can use it.
--
--  A level's features are a set rather than a rank.  The x86-64 levels of
--  the psABI happen to nest, but ARMv8-M's baseline lacks what ARMv7-M has,
--  and RISC-V's extensions combine freely.  A feature of another family is
--  never held, so a program may ask for one without asking for the
--  architecture first.
--
--  Each level is named as the platform's own documents name it: the psABI's
--  `x86-64-v2`, Arm's and GCC's `armv8.1-a`, `armv7-m` and
--  `armv8-m.main`, and RISC-V's ISA strings `rv64gc` and `rv32imac`.

package Landin.Targets.Levels is

   type Feature is
     (
      --  x86-64-v2
      Cmpxchg16b, Lahf, Popcnt, Sse3, Ssse3, Sse4_1, Sse4_2,
      --  x86-64-v3
      Avx, Avx2, Bmi1, Bmi2, F16c, Fma, Lzcnt, Movbe, Xsave,
      --  x86-64-v4
      Avx512f, Avx512bw, Avx512cd, Avx512dq, Avx512vl,
      --  x86-64-v3-crypto
      Aesni, Pclmulqdq, Sha,
      --  Armv8.1-A
      Lse, Crc32, Rdm,
      --  Armv8-A cryptography extensions
      Aes, Pmull, Sha2, Sha512, Sha3,
      --  Armv7-M, Armv7E-M and Armv8-M Mainline
      Thumb2, Idiv, Dsp,
      --  RV64GC, RV32's microcontroller levels and independent
      --  address-generation and cryptography extensions
      I, M, A, F, D, C, Zicsr, Zifencei, Zba, Xtheadba,
      Zkn, Zbkb, V, Zvkn, Zbb,
      --  ESP32-S3 integer comparisons, absent from ESP32.
      Salt);

   --  The word a program writes after `compiler.feature.`.
   function Spelling (Of_Feature : Feature) return String;

   function Is_Feature_Name (Name : String) return Boolean;

   function Feature_Named (Name : String) return Feature
     with Pre => Is_Feature_Name (Name);

   type Feature_Level is private;

   --  The level a build assumes when none is selected.  It is the family's
   --  baseline, the one every backend emitted for before levels existed
   --  (D255), but on x86-64, whose hosted builds get `x86-64-v3` and its
   --  fused multiply-add unless they name another level (D5154).
   function Default_Level (Facts : Target_Facts) return Feature_Level;

   --  The family's oldest level, which assumes nothing a processor of the
   --  architecture may lack: `x86-64-v1`, `armv8-a`, `rv64gc` and each
   --  microcontroller family's own.  A level above it is held to by the
   --  loader's note or the entry's check.
   function Baseline_Level (Facts : Target_Facts) return Feature_Level;

   --  Whether NAME is a level of the family FACTS describes.  A described
   --  target with only one level, which synthetic-32 is, has none to select.
   function Is_Level_Of (Facts : Target_Facts; Name : String) return Boolean;

   function Level_Named
     (Facts : Target_Facts; Name : String) return Feature_Level
     with Pre => Is_Level_Of (Facts, Name);

   --  Every level FACTS can select, in declaration order, comma separated.
   function Levels_Of (Facts : Target_Facts) return String;

   type Level_List is array (Positive range <>) of Feature_Level;

   --  The same levels as values, for a caller that asks something of each.
   function Family_Levels (Facts : Target_Facts) return Level_List;

   function Name (Level : Feature_Level) return String;

   function Has (Level : Feature_Level; Wanted : Feature) return Boolean;

   --  Whether LEVEL is an Armv8-M one.  Every Armv8-M level has the
   --  load-acquire and store-release instructions, LDA and STL and their
   --  byte and halfword forms, so no feature names them (D606).
   function Is_Armv8_M (Level : Feature_Level) return Boolean;

   function Belongs_To
     (Level : Feature_Level; Facts : Target_Facts) return Boolean;

   --  D4560: the sizes in bytes of the vector registers whose arrays the
   --  backend for Level holds as one value, the widest first; zero when it
   --  holds none.  x86-64 holds 16-byte arrays in XMM registers at every
   --  level and 32-byte ones in YMM registers from x86-64-v3, which has
   --  AVX2; arm64 holds 16-byte ones in NEON's V registers, which every
   --  Armv8-A level has (D4720).  Every other family keeps D209's element
   --  loop.
   function Vector_Bytes (Level : Feature_Level) return Natural;

   --  D4560: whether Level's vector registers multiply lanes of Bytes
   --  bytes, keeping each product's low half, as one instruction: x86-64
   --  16-bit lanes everywhere and 32-bit ones from SSE4.1, arm64 8-, 16-
   --  and 32-bit ones (D4720).  No family multiplies 64-bit lanes so.
   function Multiplies_Lanes
     (Level : Feature_Level; Bytes : Positive) return Boolean;

   --  Whether Level's backend holds an array of Bytes bytes in a vector
   --  register: a size Vector_Bytes or one half of it.
   function Holds_Vector (Level : Feature_Level; Bytes : Natural)
     return Boolean
     is (Bytes > 0 and then Vector_Bytes (Level) > 0
         and then (Bytes = Vector_Bytes (Level)
                   or else (Bytes = 16 and then Vector_Bytes (Level) = 32)));

private

   type Level_Id is
     (No_Level,
      X86_64_V1, X86_64_V2, X86_64_V3, X86_64_V4, X86_64_V3_Crypto,
      Armv8_A, Armv8_1_A, Armv8_A_Crypto, Armv8_A_Crypto_SHA3,
      Armv6_M, Armv7_M, Armv7E_M, Armv8_M_Main,
      RV64GC, RV64GC_Zba, RV64GC_Xtheadba, RV64GC_Zba_Xtheadba,
      RV64GC_Zkn, RV64GCV_Zvkn,
      RV32IMC, RV32IMAC, RV32IMAC_Zbb_Zbkb,
      Xtensa_ESP32, Xtensa_ESP32S3, Wasm_Core);

   type Feature_Level is record
      Id : Level_Id;
   end record;

   function Is_Armv8_M (Level : Feature_Level) return Boolean
     is (Level.Id = Armv8_M_Main);

end Landin.Targets.Levels;
