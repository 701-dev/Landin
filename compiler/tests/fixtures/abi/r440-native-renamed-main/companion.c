#if defined(__APPLE__)
#define OBJECT_NAME(name) "_" name
#else
#define OBJECT_NAME(name) name
#endif

#include <stddef.h>

#if defined(_WIN32)
#include <stdlib.h>
/* Windows' initializer reads the command line itself, as the entry does. */
extern void _landin_host_initialize_command_line(void);
#define ENVIRONMENT _environ
#define INITIALIZE(argc, argv) _landin_host_initialize_command_line()
#else
extern char **environ;
extern void _landin_host_initialize_arguments(int argc, char **argv,
                                              char **envp);
#define ENVIRONMENT environ
#define INITIALIZE(argc, argv) \
    _landin_host_initialize_arguments(argc, argv, environ)
#endif
extern void r440_explicit_start(int argc, char **argv, char **envp);
extern size_t r440_retained_count(void);
extern int r440_call_renamed(void);

/* An explicit foreign identity spelled like a compiler-local label stays
   the foreign symbol; the compiler picks a disjoint prefix for its own. */
int r440_foreign_state(void) __asm__(OBJECT_NAME(".Llandin_host_argv"));
int r440_foreign_state(void) { return 42; }

/* This ordinary wrapper gives the no-argument callback deliberately
   invalid argc/argv carriers. It is not an inline-asm call hidden from the
   compiler's stack alignment or register allocation.  Its instructions are
   the architecture's and the convention's, and its symbol spelling the
   object format's: COFF has no `.type` or `.size`. */
#if defined(__aarch64__)
__asm__(".text\n"
#if !defined(__APPLE__) && !defined(_WIN32)
        ".type r440_call_renamed, %function\n"
#endif
        OBJECT_NAME("r440_call_renamed") ":\n"
        "stp x29, x30, [sp, #-16]!\n"
        "mov x29, sp\n"
        "mov w0, #-1\n"
        "mov x1, #0\n"
        "bl " OBJECT_NAME("r440_renamed_main") "\n"
        "ldp x29, x30, [sp], #16\n"
        "ret\n"
#if !defined(__APPLE__) && !defined(_WIN32)
        ".size r440_call_renamed, .-r440_call_renamed\n"
#endif
        );
#elif defined(__riscv) && __riscv_xlen == 64
__asm__(".text\n"
        ".type r440_call_renamed, @function\n"
        "r440_call_renamed:\n"
        "addi sp, sp, -16\n"
        "sd ra, 8(sp)\n"
        "li a0, -1\n"
        "li a1, 0\n"
        "call r440_renamed_main\n"
        "ld ra, 8(sp)\n"
        "addi sp, sp, 16\n"
        "ret\n"
        ".size r440_call_renamed, .-r440_call_renamed\n");
#elif defined(_WIN32)
/* Win64: the carriers in rcx and rdx, and the callee's 32-byte shadow area
   below the return address, which keeps the stack aligned at the call. */
__asm__(".text\n"
        "r440_call_renamed:\n"
        "subq $40, %rsp\n"
        "movl $-1, %ecx\n"
        "xorl %edx, %edx\n"
        "call r440_renamed_main\n"
        "addq $40, %rsp\n"
        "ret\n");
#else
__asm__(".text\n"
        ".type r440_call_renamed, @function\n"
        "r440_call_renamed:\n"
        "subq $8, %rsp\n"
        "movl $-1, %edi\n"
        "xorl %esi, %esi\n"
        "call r440_renamed_main\n"
        "addq $8, %rsp\n"
        "ret\n"
        ".size r440_call_renamed, .-r440_call_renamed\n");

#endif

/* main has no conditional branch: the fixture's `-Wa,-L` keeps the
   compiler's own local labels, and Apple's assembler refuses an arm64
   conditional branch to a label that is not assembler-local.  Each check
   sets a bit, 1 to 8, which the status is when any failed. */
int main(int argc, char **argv)
{
    size_t expected = (size_t)(argc - (argc > 0));
    int failed = r440_call_renamed() != 42;
    r440_explicit_start(argc, argv, ENVIRONMENT);
    failed |= (r440_retained_count() != expected) << 1;
    failed |= (r440_call_renamed() != 42) << 2;
    failed |= (r440_retained_count() != expected) << 3;
    INITIALIZE(argc, argv);
    int last = r440_call_renamed();
    return last * (failed == 0) + failed;
}
