/*  A bump allocator over a static pool, for the references that allocate:
 *  freeing returns nothing until pool_reset, and the C library's heap is
 *  not linked. */
#ifndef POOL_H
#define POOL_H

#include <stddef.h>
#include <stdint.h>

static uint8_t pool[6144] __attribute__((aligned(8)));
static size_t pool_used;

static void *pool_take(size_t size)
{
    size = (size + 7) & ~(size_t)7;
    if (size > sizeof pool - pool_used)
        return 0;
    void *taken = pool + pool_used;
    pool_used += size;
    return taken;
}

static void pool_give(void *pointer)
{
    (void)pointer;
}

static inline void pool_reset(void)
{
    pool_used = 0;
}

#endif
