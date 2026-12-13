with Landin.Library_Roots;
with Landin.Targets.Capabilities;

package body Landin.Modules.Availability is

   use type Landin.Targets.Architecture;
   use type Landin.Targets.Capabilities.Hosted_System;

   function Under (Logical, Root : String) return Boolean is
     (Logical = Root or else
      (Logical'Length > Root'Length
       and then Logical (Logical'First .. Logical'First + Root'Length) =
         Root & "/"));

   --  platform/linux, platform/libc, platform/kqueue and platform/posix,
   --  with their submodules.
   function POSIX_Module (Logical : String) return Boolean is
     (Under (Logical, "platform/posix")
      or else Under (Logical, "platform/linux")
      or else Under (Logical, "platform/libc")
      or else Under (Logical, "platform/kqueue"));

   function Has_Hosted_System
     (Facts : Landin.Targets.Target_Facts) return Boolean
   is (Landin.Targets.Capabilities.Hosted_System_Of (Facts) /=
         Landin.Targets.Capabilities.No_Hosted_System);

   --  A module of a Scoped root: each scope is a branch here (D1022).
   function Scoped_Permitted
     (Logical : String; Facts : Landin.Targets.Target_Facts) return Boolean;

   function Permitted
     (Logical : String; Facts : Landin.Targets.Target_Facts) return Boolean
   is
      Root : constant Natural := Landin.Library_Roots.Root_Of (Logical);
   begin
      if Root = 0 then
         return True;
      end if;
      case Landin.Library_Roots.Available (Root) is
         when Landin.Library_Roots.Everywhere =>
            return True;
         when Landin.Library_Roots.Hosted =>
            return Has_Hosted_System (Facts);
         when Landin.Library_Roots.Scoped =>
            return Scoped_Permitted (Logical, Facts);
      end case;
   end Permitted;

   function Scoped_Permitted
     (Logical : String; Facts : Landin.Targets.Target_Facts) return Boolean
   is
   begin
      if POSIX_Module (Logical) then
         --  The system's own interfaces and the POSIX layer over them serve
         --  the hosted POSIX systems.  On Windows each is imported, so that
         --  a provider written for every hosted system imports it beside
         --  platform/windows, and declares nothing there (D439, D2267).
         return Landin.Targets.Capabilities.Hosted_System_Of (Facts) /=
           Landin.Targets.Capabilities.No_Hosted_System;
      elsif Under (Logical, "platform/windows") then
         --  Windows' own interface, kernel32: declared on Windows alone and
         --  imported on every hosted system, as the POSIX layer is (D2267).
         return Landin.Targets.Capabilities.Hosted_System_Of (Facts) /=
           Landin.Targets.Capabilities.No_Hosted_System;
      elsif Logical = "platform/cortex_m" then
         --  D575: the module itself declares its operations only on an
         --  M-profile target, so a shared program imports it everywhere and
         --  calls it from a firmware arm.
         return True;
      elsif Under (Logical, "platform/cortex_m") then
         --  Its submodules, the reference description among them, keep
         --  D267's scope.
         return Landin.Targets.Architecture_Of (Facts) =
           Landin.Targets.Cortex_M0;
      elsif Logical = "platform/riscv" then
         --  D687: as platform/cortex_m, its operations are declared on
         --  rv32 alone, so a shared program imports it everywhere.
         return True;
      elsif Under (Logical, "platform/riscv") then
         --  D661: RV32's reference description and Hazard3's controller,
         --  on RV32 alone.
         return Landin.Targets.Architecture_Of (Facts) =
           Landin.Targets.RV32;
      elsif Logical = "platform/xtensa" then
         --  D1021: as platform/riscv, its operations are declared on
         --  xtensa alone, so a shared program imports it everywhere.
         return True;
      elsif Under (Logical, "platform/xtensa") then
         --  Its two reference descriptions, on xtensa alone.
         return Landin.Targets.Architecture_Of (Facts) =
           Landin.Targets.Xtensa;
      elsif Logical = "platform/x86_64" then
         --  D2476: the processor's reading and its feature levels, declared
         --  on x86_64 alone, so the system interfaces import it on every
         --  target, as a shared program imports platform/riscv.
         return True;
      elsif Under (Logical, "platform/c") then
         case Landin.Targets.C_ABI_Of (Facts) is
            when Landin.Targets.SysV_AMD64_LP64
               | Landin.Targets.Darwin_AAPCS64_LP64
               | Landin.Targets.AAPCS64_LP64
               | Landin.Targets.RiscV_LP64D
               | Landin.Targets.Arm_AAPCS32_Soft
               | Landin.Targets.RiscV_ILP32
               | Landin.Targets.Win64_LLP64
               | Landin.Targets.Windows_AAPCS64_LLP64 =>
               return Landin.Targets.Capabilities.C_Signatures (Facts);
            when Landin.Targets.No_C_ABI
               | Landin.Targets.Xtensa_Windowed_ILP32 => return False;
         end case;
      end if;
      --  D1022: a module of a scoped root is available only where a
      --  branch above scopes it, so one the library ships without a scope
      --  is available nowhere rather than everywhere.
      return False;
   end Scoped_Permitted;

   function Requirement (Logical : String) return String is
      Root : constant Natural := Landin.Library_Roots.Root_Of (Logical);
      use type Landin.Library_Roots.Availability;
   begin
      if Root /= 0
        and then Landin.Library_Roots.Available (Root) =
          Landin.Library_Roots.Hosted
      then
         return "D267: " & Landin.Library_Roots.Name (Root)
           & " modules require a hosted target";
      elsif Root /= 0
        and then Landin.Library_Roots.Available (Root) =
          Landin.Library_Roots.Everywhere
      then
         return "D4238: " & Logical & " is available on every target";
      elsif POSIX_Module (Logical) then
         return "D267: " & Logical & " requires a hosted system:"
           & " Linux, Darwin, FreeBSD or Windows";
      elsif Under (Logical, "platform/windows") then
         return "D267: " & Logical & " requires a hosted system:"
           & " Linux, Darwin, FreeBSD or Windows";
      elsif Under (Logical, "platform/cortex_m") then
         return "D267: " & Logical & " requires an M-profile target";
      elsif Under (Logical, "platform/riscv") then
         return "D267: " & Logical & " requires the rv32 target";
      elsif Under (Logical, "platform/xtensa") then
         return "D267: " & Logical & " requires the xtensa target";
      elsif Under (Logical, "platform/c") then
         return "D267: platform/c requires an enabled C ABI: SysV AMD64"
           & " LP64, Darwin or standard AAPCS64 LP64, RISC-V LP64D,"
           & " Cortex-M's AAPCS32 (D920), RV32's ilp32 (D6320) or Windows"
           & " LLP64";
      else
         return "D1022: " & Logical & " declares no targets, so it is"
           & " available on none; this is a fault of the library, whose"
           & " maintainer gives each platform module its scope in"
           & " Landin.Modules.Availability";
      end if;
   end Requirement;

end Landin.Modules.Availability;
