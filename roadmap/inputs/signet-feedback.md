# What Signet needed from Landin

*Input to R42 and the recurring R32 documentation pass, drawn from
`LANDIN_FEEDBACK.md` in Landin-OS. The numbers below are Signet's.
The [roadmap](../../ROADMAP.md) owns the work.*

Signet builds a root task and user programs on seL4. Its arm64 build
needs control of the image before any operating system services exist.
Once those services run, applications need a way to use them through
Landin's ordinary hosted interfaces.

## 1 and 2. Build the image and place its manifest

Signet emits assembly with `refine compile --target=linux-arm64 --emit=asm`
and links it separately with GCC, omitting startup files and standard
libraries. The root task uses `src/root/linker.ld` and enters at
`_sel4_start`. Signet wants to express that build through `landin.package`
and `refine build` on a freestanding arm64 target.

An application declares the capabilities it needs in a manifest.
On `linux-arm64`, `link(section: ".signet.caps", align: 8, keep)` draws
L0347. Signet isolates the bytes in `hello_caps.ldn` so `user.ld` can
collect that file's `.rodata` into `.signet.caps` in a `PT_SIGNET_CAPS`
segment. With placement on the freestanding target the declaration could
sit beside the application code.

## 3. Read the resulting ELF

The loader's `load_elf_manifest` reads ELF64 fields and offsets by hand
with `read_u16`, `read_u32` and `read_u64`. It needs both loadable segments
(`PT_LOAD`) and the OS-specific manifest segment. Signet asks for ELF32
and ELF64 inspection, including file headers, program headers and sections,
usable by a freestanding loader and a hosted tool alike.

## 4. Find wrapping arithmetic

The FNV-1a hash in `vfsd.elf` trapped on ordinary multiplication. Signet
used an assembly helper, `mul_wrap`. The [tour's overflow rule](../../tour.md#0300-overflow-traps-wrapping-is-a-separate-operator)
already gives `+%`, `-%` and `*%`. For a `u64` hash the multiply is
`hash = hash *% 0x100000001B3`, including on freestanding targets.

## 5. Run hosted programs on Signet

Each program supplies a naked `_start` and calls `lib/sel4` and `lib/ipc`
directly. Signet wants `shell.elf`, `edit.elf` and `vfsd.elf` to use
hosted console, file, process and allocation services. The proposed
`platform/signet` backend would use manifest grants and Signet IPC
(`OP_READ`, `OP_WRITE`, `OP_LIST`, `OP_STAT`, `OP_SPAWN` and `OP_WAIT`).
Running `refine.elf` there is a longer-term aim.

## 6. Express the x86-64 seL4 syscall boundary

Signet reports that its x86-64 seL4 convention requires saving and
restoring `%rsp` across `syscall`. Ordinary `assembler.block` rejects
naming the stack pointer or issuing a call (L0330). A naked entry
requires `() -> none` (L0345). Signet defines `_sel4_x64_syscall_raw`
as a naked trampoline and calls it through a typed `extern(c)` declaration
of the same symbol. That keeps the assembly in Landin at the cost of a
call and return. Signet asks for a constrained inline form like its
arm64 `svc #0` path or a typed `extern(naked)` entry.
