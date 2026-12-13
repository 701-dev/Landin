/* The C peer of the program, freestanding: no C library, and only the
   freestanding headers.  See peer.h for what each routine checks. */
#include "peer.h"

static struct peer_large large_value(int32_t seed)
{
    struct peer_large made;
    for (int i = 0; i < 5; i++)
        made.words[i] = (uint32_t)(seed + i * 0x01010101);
    made.mark = -7;
    made.tail = -(int64_t)seed * 0x100000001LL;
    return made;
}

static int large_differs(const struct peer_large *value, int32_t seed)
{
    struct peer_large wanted = large_value(seed);
    for (int i = 0; i < 5; i++)
        if (value->words[i] != wanted.words[i])
            return 1 + i;
    if (value->mark != wanted.mark)
        return 6;
    if (value->tail != wanted.tail)
        return 7;
    return 0;
}

/* Ten arguments: a0-a7 plus two stack words; every narrow width extended. */
int peer_scalars(uint8_t a, int8_t b, uint16_t c, int16_t d, uint32_t e,
                 int32_t f, bool g, char h, long i, enum peer_level j)
{
    if (a != 0xfe) return 1;
    if (b != -5) return 2;
    if (c != 0xfedc) return 3;
    if (d != -1234) return 4;
    if (e != 0xdeadbeefu) return 5;
    if (f != -123456789) return 6;
    if (g != true) return 7;
    /* 200 as a plain char: unsigned, so neither negative nor -56. */
    if (h != (char)200 || (int)h != 200) return 8;
    if (i != -2L) return 9;
    if (j != PEER_LOW) return 10;
    return 0;
}

/* ilp32 fixed arguments: a in a0, b in a1:a2 (no even-register skip),
   c in a3, d in a4:a5, e in a6, f split across a7 and 0(sp), g at 4(sp),
   h 8-byte aligned at 8(sp)..15(sp), k at 16(sp). */
int peer_pairs(uint32_t a, uint64_t b, uint32_t c, int64_t d, uint32_t e,
               uint64_t f, uint32_t g, int64_t h, uint32_t k)
{
    if (a != 1) return 11;
    if (b != 0x0123456789abcdefULL) return 12;
    if (c != 3) return 13;
    if (d != -0x0102030405060708LL) return 14;
    if (e != 5) return 15;
    if (f != 0xfedcba9876543210ULL) return 16;
    if (g != 7) return 17;
    if (h != -0x1122334455667788LL) return 18;
    if (k != 9) return 19;
    return 0;
}

/* ilp32 soft-float passes floats in integer registers: a in a0, b in a1:a2,
   c in a3, d in a4:a5, e in a6, f split across a7 and 0(sp). */
int peer_floats(float a, double b, float c, double d, float e, double f)
{
    if (a != 0.5f) return 21;
    if (b != -1.0e300) return 22;
    if (c != 3.25f) return 23;
    if (d != 1.0 / 3.0) return 24;
    if (e != -7.5f) return 25;
    if (f != 42.125) return 26;
    return 0;
}

uint64_t peer_wide(void) { return 0x8000000100000002ULL; }
int8_t peer_narrow(void) { return -128; }
char peer_char(void) { return (char)0xf0; }
long peer_long(void) { return -0x7fffffffL - 1; }
double peer_double(float half) { return (double)half * 2.0; }

struct peer_tiny peer_tiny_make(uint8_t base)
{
    struct peer_tiny made = { base, (uint8_t)(base + 1), (uint8_t)(base + 2) };
    return made;
}

int peer_tiny_check(struct peer_tiny value, uint8_t base)
{
    if (value.a != base || value.b != base + 1 || value.c != base + 2) return 27;
    return 0;
}

struct peer_small peer_small_round(struct peer_small value)
{
    struct peer_small back = { (uint8_t)(value.tag + 1), (int16_t)(value.value * 2) };
    return back;
}

struct peer_pair8 peer_pair8_round(struct peer_pair8 value)
{
    struct peer_pair8 back = { value.hi ^ 0x55555555u, value.lo - 10 };
    return back;
}

/* Seven words in a0-a6, then an 8-byte record split across a7 and 0(sp),
   then after at 4(sp). */
int peer_pair8_split(uint32_t r0, uint32_t r1, uint32_t r2, uint32_t r3,
                     uint32_t r4, uint32_t r5, uint32_t r6,
                     struct peer_pair8 value, uint32_t after)
{
    if (r0 != 1 || r1 != 2 || r2 != 3 || r3 != 4 || r4 != 5 || r5 != 6 || r6 != 7)
        return 28;
    if (value.hi != 0x12345678u || value.lo != -987654) return 29;
    if (after != 0x99u) return 30;
    return 0;
}

/* Twelve-byte record: returned via hidden a0, so before is in a1, &value in a2,
   after in a3. */
struct peer_twelve peer_twelve_round(uint32_t before, struct peer_twelve value,
                                     uint32_t after)
{
    struct peer_twelve back = {
        (uint8_t)(value.tag + before),
        value.mid + after,
        (uint8_t)(value.end ^ 0xffu)
    };
    return back;
}

int peer_medium_check(uint32_t before, struct peer_medium value)
{
    if (before != 0x11) return 31;
    if (value.first != 0x22222222u) return 32;
    if (value.second != 0x3333333344444444ULL) return 33;
    return 0;
}

/* Nine words (a0-a7 and 0(sp)), then an 8-aligned 16-byte struct by pointer
   at 4(sp) (XLEN-aligned, not 8-aligned), then sentinel after at 8(sp). */
int peer_medium_stack_check(uint32_t r0, uint32_t r1, uint32_t r2, uint32_t r3,
                            uint32_t r4, uint32_t r5, uint32_t r6, uint32_t r7,
                            uint32_t r8, struct peer_medium value,
                            uint32_t after)
{
    if (r0 != 1 || r1 != 2 || r2 != 3 || r3 != 4 || r4 != 5
        || r5 != 6 || r6 != 7 || r7 != 8 || r8 != 9)
        return 34;
    if (value.first != 0x22222222u) return 35;
    if (value.second != 0x3333333344444444ULL) return 36;
    if (after != 0x77777777u) return 37;
    return 0;
}

int peer_large_check(uint32_t first, struct peer_large value, uint32_t after)
{
    if (first != 0x55) return 41;
    int differs = large_differs(&value, 1000);
    if (differs) return 41 + differs;
    if (after != 0x66) return 49;
    return 0;
}

struct peer_large peer_large_make(int32_t seed) { return large_value(seed); }

int peer_large_read(const struct peer_large *value)
{
    int differs = large_differs(value, 3000);
    return differs ? 50 + differs : 0;
}

void peer_large_fill(struct peer_large *into, int32_t seed) { *into = large_value(seed); }

/* A C function pointer to a Landin routine, called with a value in a0 and
   a doubleword in a1:a2, and the program's exports called by name. */
int peer_apply(peer_step step)
{
    if (step != landin_step) return 61;
    if (step(-3, 0x100000000LL) != 0x100000000LL * 2 - 3) return 62;
    if (step(7, -1) != 5) return 63;
    return 0;
}

int peer_exports(void)
{
    if (landin_check_large(large_value(2000)) != 0) return 71;
    struct peer_small small = landin_small(0x81, -300);
    if (small.tag != 0x82 || small.value != -301) return 72;
    struct peer_pair8 pair = landin_pair8(0x11223344u, -55);
    if (pair.hi != 0x11223345u || pair.lo != -56) return 73;
    struct peer_twelve twelve = landin_twelve(0x10, 0xabcdef01u, 0x20);
    if (twelve.tag != 0x11 || twelve.mid != 0xabcdef02u || twelve.end != 0x21)
        return 74;
    if (landin_wide(0xffffffffu, 0x100000000ULL) != 0x1ffffffffULL) return 75;
    if (landin_split(1, 2, 3, 4, 5, 6, 7, 0x1122334455667788ULL, 0xaa) != 0)
        return 76;
    struct peer_medium stacked = { 0x44556677u, 0x8899aabbccddeeffULL };
    if (landin_medium_stack_check(1, 2, 3, 4, 5, 6, 7, 8, 9, stacked, 0x5a5a5a5au) != 0)
        return 78;
    if (landin_seen != 4) return 77;
    landin_seen = 0x77;
    return 0;
}

/* In .bss, and beside it one in .data, so the image's start-up is seen to
   clear the one and copy the other. */
struct peer_log peer_log_object;
uint32_t peer_started = 0x5eed;

struct peer_log *peer_log_address(void) { return &peer_log_object; }

int peer_log_check(void)
{
    if (peer_log_object.calls != 3) return 81;
    if (peer_log_object.last != -9) return 82;
    if (peer_log_object.total != 0x100000003ULL) return 83;
    if (peer_started != 0x5eed) return 84;
    return 0;
}
