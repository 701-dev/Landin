/* What the program and its C peer exchange under RV32 ilp32, as C declares it.
   The program declares the same in Landin (program.ldn); every C routine here
   checks each value it receives against the one the program sends and returns
   0, or the code of the first check that failed, a code of its own for each. */
#ifndef RV32_C_PEER_H
#define RV32_C_PEER_H

#include <stdbool.h>
#include <stdint.h>

/* RV32 ilp32 under the pinned GCC: plain char unsigned, long 32 bits, an
   enum int-sized with -fno-short-enums, as platform/c says (D6320). */
_Static_assert((char)-1 > 0, "plain char is unsigned");
_Static_assert(sizeof(long) == 4 && sizeof(long long) == 8, "ILP32");
_Static_assert(_Alignof(long long) == 8 && _Alignof(double) == 8, "eight-byte doublewords");
_Static_assert(sizeof(void *) == 4, "ILP32 pointers");

enum peer_level { PEER_LOW = -1, PEER_HIGH = 0x7fffffff };
_Static_assert(sizeof(enum peer_level) == 4, "an int-sized enum");

/* Three bytes, no padding: passed and returned in a0. */
struct peer_tiny {
    uint8_t a, b, c;
};
_Static_assert(sizeof(struct peer_tiny) == 3 && _Alignof(struct peer_tiny) == 1,
               "tiny is three bytes");

/* Four bytes: passed and returned in a0. */
struct peer_small {
    uint8_t tag;
    int16_t value;
};
_Static_assert(sizeof(struct peer_small) == 4, "small is one word");

/* Eight bytes: two XLEN words, passed in two registers or split across a7
   and the stack, and returned in a0:a1. */
struct peer_pair8 {
    uint32_t hi;
    int32_t lo;
};
_Static_assert(sizeof(struct peer_pair8) == 8 && _Alignof(struct peer_pair8) == 4,
               "pair8 is two words");

/* Twelve bytes: past 2*XLEN, so passed by address and returned via hidden a0. */
struct peer_twelve {
    uint8_t tag;
    uint32_t mid;
    uint8_t end;
};
_Static_assert(sizeof(struct peer_twelve) == 12 && _Alignof(struct peer_twelve) == 4,
               "twelve is three words");

/* Sixteen bytes aligned to eight: passed by address and returned via hidden a0. */
struct peer_medium {
    uint32_t first;
    uint64_t second;
};
_Static_assert(sizeof(struct peer_medium) == 16 && _Alignof(struct peer_medium) == 8,
               "medium is four words");

/* Thirty-two bytes: passed by address and returned via hidden a0. */
struct peer_large {
    uint32_t words[5];
    int8_t mark;
    int64_t tail;
};
_Static_assert(sizeof(struct peer_large) == 32 && __builtin_offsetof(struct peer_large, tail) == 24,
               "large is eight words, its tail at 24");

/* The C global the program reads and writes through its address. */
struct peer_log {
    uint32_t calls;
    int32_t last;
    uint64_t total;
};

typedef int64_t (*peer_step)(int32_t value, int64_t wide);

int peer_scalars(uint8_t a, int8_t b, uint16_t c, int16_t d, uint32_t e,
                 int32_t f, bool g, char h, long i, enum peer_level j);
int peer_pairs(uint32_t a, uint64_t b, uint32_t c, int64_t d, uint32_t e,
               uint64_t f, uint32_t g, int64_t h, uint32_t k);
int peer_floats(float a, double b, float c, double d, float e, double f);
uint64_t peer_wide(void);
int8_t peer_narrow(void);
char peer_char(void);
long peer_long(void);
double peer_double(float half);
struct peer_tiny peer_tiny_make(uint8_t base);
int peer_tiny_check(struct peer_tiny value, uint8_t base);
struct peer_small peer_small_round(struct peer_small value);
struct peer_pair8 peer_pair8_round(struct peer_pair8 value);
int peer_pair8_split(uint32_t r0, uint32_t r1, uint32_t r2, uint32_t r3,
                     uint32_t r4, uint32_t r5, uint32_t r6,
                     struct peer_pair8 value, uint32_t after);
struct peer_twelve peer_twelve_round(uint32_t before, struct peer_twelve value,
                                     uint32_t after);
int peer_medium_check(uint32_t before, struct peer_medium value);
int peer_medium_stack_check(uint32_t r0, uint32_t r1, uint32_t r2, uint32_t r3,
                            uint32_t r4, uint32_t r5, uint32_t r6, uint32_t r7,
                            uint32_t r8, struct peer_medium value,
                            uint32_t after);
int peer_large_check(uint32_t first, struct peer_large value, uint32_t after);
struct peer_large peer_large_make(int32_t seed);
int peer_large_read(const struct peer_large *value);
void peer_large_fill(struct peer_large *into, int32_t seed);
int peer_apply(peer_step step);
int peer_exports(void);
struct peer_log *peer_log_address(void);
int peer_log_check(void);

/* The program's own, which the peer calls. */
int64_t landin_step(int32_t value, int64_t wide);
int landin_check_large(struct peer_large value);
struct peer_small landin_small(uint8_t tag, int16_t value);
struct peer_pair8 landin_pair8(uint32_t hi, int32_t lo);
struct peer_twelve landin_twelve(uint8_t tag, uint32_t mid, uint8_t end);
uint64_t landin_wide(uint32_t low, uint64_t high);
int landin_split(uint32_t r0, uint32_t r1, uint32_t r2, uint32_t r3,
                 uint32_t r4, uint32_t r5, uint32_t r6, uint64_t wide,
                 uint32_t after);
int landin_medium_stack_check(uint32_t r0, uint32_t r1, uint32_t r2,
                              uint32_t r3, uint32_t r4, uint32_t r5,
                              uint32_t r6, uint32_t r7, uint32_t r8,
                              struct peer_medium value, uint32_t after);
extern uint32_t landin_seen;

#endif
