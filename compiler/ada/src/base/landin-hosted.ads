--  The two hosted names the compiler still owns.
--
--  The hosted operating-system boundary is library source: `platform/libc`
--  declares the C library and `hosted/system` keeps the argument root.  The
--  compiler's hosted entry is C's `main`, and before its source body runs
--  it calls the program's C-callable definition of this routine with the
--  incoming `argc`, `argv` and `envp`, when the program defines one: they
--  are still in C's first three argument registers there, so the call
--  moves nothing.  Checking holds that definition to `extern(c) (i32, ptr
--  ptr u8, ptr ptr u8) -> none` whenever a hosted entry is selected.
--
--  Before even that call, the entry calls the program's C-callable
--  definition of the level check, when the program defines one, keeping
--  argc, argv and envp for the initializer: `platform/libc/entry` defines
--  it on FreeBSD x86-64 above the baseline, whose C runtime calls `main`
--  with no entry of Landin's own to hold the processor to the level first
--  (D5155).
--  Checking holds it to `extern(c) () -> none`; nothing else here is a
--  contract.  No target prefix, libc name or machine signature belongs
--  here.
package Landin.Hosted is

   Argument_Initializer : constant String :=
     "_landin_host_initialize_arguments";

   Level_Check : constant String := "_landin_host_check_level";

end Landin.Hosted;
