/* The pinned Xtensa compiler supplies the types and the windowed calls. */
#include <stdint.h>
#include <stddef.h>

struct tiny { uint8_t a, b, c; };
struct pair { uint32_t lo; int32_t hi; };
struct quad { uint32_t a, b, c, d; };
struct large { struct quad value; uint32_t last; };

_Static_assert(__XTENSA_WINDOWED_ABI__ == 1, "windowed calls");
_Static_assert((char)-1 > 0 && sizeof(long) == 4, "unsigned char and ILP32 long");
_Static_assert(sizeof(struct tiny) == 3 && sizeof(struct pair) == 8, "one and two carriers");
_Static_assert(sizeof(struct quad) == 16 && sizeof(struct large) == 20,
               "last register return and first hidden result");
_Static_assert(offsetof(struct large, last) == 16, "nested record layout");

typedef struct large (*transform)(struct large, uint32_t);
extern int8_t landin_scalars(char, uint64_t, float, double, int16_t, int8_t, long);
extern struct quad landin_stack(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t,
                                struct pair, uint32_t);

int8_t peer_scalars(char tag, uint64_t wide, float single, double real,
                    int16_t narrow, int8_t byte, long last)
{
    if (tag != 241 || wide != UINT64_C(0x1122334455667788) || single != -1.5f)
        return 1;
    if (real != 3.25 || narrow != -12345 || byte != -9 || last != -1000001)
        return 2;
    return -121;
}

struct tiny peer_tiny(struct tiny value)
{
    return (struct tiny){value.c, value.b, value.a};
}

struct quad peer_stack(uint32_t a, uint32_t b, uint32_t c, uint32_t d, uint32_t e,
                       struct pair value, uint32_t last)
{
    return (struct quad){a + b, c + d + e, value.lo + last, (uint32_t)-value.hi};
}

struct large peer_transform(struct large value, uint32_t key)
{
    return (struct large){{value.value.d + key, value.value.c + key,
                           value.value.b + key, value.value.a + key}, value.last + key};
}

transform peer_address(void)
{
    return peer_transform;
}

int peer_call(transform callback)
{
    if (landin_scalars(241, UINT64_C(0x1122334455667788), -1.5f, 3.25,
                       -12345, -9, -1000001) != -121)
        return 1;
    struct quad q = landin_stack(16, 8, 4, 2, 1, (struct pair){0x10203040, -8899}, 11);
    if (q.a != 24 || q.b != 7 || q.c != 0x1020304b || q.d != 8899)
        return 2;
    struct large back = callback((struct large){{100, 200, 300, 400}, 500}, 10);
    if (back.value.a != 410 || back.value.b != 310 || back.value.c != 210
        || back.value.d != 110 || back.last != 510)
        return 3;
    return 0;
}
