/*  What every C image of the firmware-against-C comparison shares
 *  (scripts/firmware_c.py).  The program's `bench` does the work and
 *  returns 42 when every call it made reported success, leaving
 *  `bench_digest`, the FNV-1a hash of what it computed; start-*.S stores
 *  the status in `bench_status` and stops at `bench_done`, where the
 *  harness reads both.  The Landin image of the same workload leaves the
 *  same two words through firmware-c/entry.ldn.
 */
#ifndef BENCH_H
#define BENCH_H

#include <stddef.h>
#include <stdint.h>

extern volatile uint32_t bench_digest;
int bench(void);

/*  FNV-1a over BYTES, continuing from HASH: 2166136261u starts it. */
static inline uint32_t fnv(uint32_t hash, const void *bytes, size_t size)
{
    const uint8_t *p = bytes;
    for (size_t i = 0; i < size; i++)
        hash = (hash ^ p[i]) * 16777619u;
    return hash;
}

/*  POINTER, which the compiler can no longer see through: an input read
 *  through it is not folded into constants at compile time, as the
 *  Landin compiler does not fold its own. */
static inline const void *opaque(const void *pointer)
{
    __asm__("" : "+r"(pointer));
    return pointer;
}
#define OPAQUE(array) ((__typeof__(&(array)[0]))opaque(array))

#endif
