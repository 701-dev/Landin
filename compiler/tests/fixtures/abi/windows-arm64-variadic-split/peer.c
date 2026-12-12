#include <stdint.h>
#include <stdio.h>

/* Where each argument arrives, which C cannot show here: the pinned Clang
   reads a composite that reaches x7 wholly from the stack, where cl.exe
   reads its first eightbyte from x7 and the rest from the stack. Each
   callee keeps x0 to x7 and the first two stack slots and goes on in C. */
int64_t seen[10];
__asm__(".text\n"
        ".p2align 2\n"
        ".globl observe_pair\n"
        "observe_pair:\n"
        "mov x10, #1\n"
        "b observe\n"
        ".globl observe_twelve\n"
        "observe_twelve:\n"
        "mov x10, #2\n"
        "observe:\n"
        "adrp x9, seen\n"
        "add x9, x9, :lo12:seen\n"
        "stp x0, x1, [x9, #0]\n"
        "stp x2, x3, [x9, #16]\n"
        "stp x4, x5, [x9, #32]\n"
        "stp x6, x7, [x9, #48]\n"
        "ldp x11, x12, [sp, #0]\n"
        "stp x11, x12, [x9, #64]\n"
        "mov x0, x10\n"
        "b observed\n");

int32_t observed(int32_t which);
int32_t observed(int32_t which) {
    for (int i = 0; i < 7; ++i) {
        if (seen[i] != i + 1) return 3;
    }
    if (which == 1) {
        if (seen[7] != 1001 || seen[8] != 1002 || (int32_t)seen[9] != 9) {
            fprintf(stderr, "pair: x7 %lld, stack %lld %lld\n",
                    (long long)seen[7], (long long)seen[8],
                    (long long)seen[9]);
            return 4;
        }
        return 1;
    }
    if (seen[7] != 2001 || (int32_t)seen[8] != 2002
        || (int32_t)seen[9] != 19) {
        fprintf(stderr, "twelve: x7 %lld, stack %lld %lld\n",
                (long long)seen[7], (long long)seen[8], (long long)seen[9]);
        return 5;
    }
    return 2;
}

int32_t landin_check(void);
int main(void) {
    int32_t result = landin_check();
    if (result == 42) puts("variadic split ok");
    return result;
}
