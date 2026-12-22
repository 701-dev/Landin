/* Only the separate memory probe installs these hooks. Count requested
 * bytes still live, excluding allocator bookkeeping and alignment. */
#include <stddef.h>

static size_t live_bytes;
typedef union { max_align_t alignment; size_t size; } allocation;

static void *resize_block(void *ptr, size_t size)
{
    allocation *old = ptr ? (allocation *)ptr - 1 : NULL;
    size_t before = old ? old->size : 0;
    if (size > SIZE_MAX - sizeof(allocation)) return NULL;
    allocation *block = realloc(old, sizeof(allocation) + size);
    if (!block) return NULL;
    block->size = size;
    live_bytes = live_bytes - before + size;
    return block + 1;
}

static void *new_block(size_t size) { return resize_block(NULL, size); }

static void free_block(void *ptr)
{
    if (!ptr) return;
    allocation *block = (allocation *)ptr - 1;
    live_bytes -= block->size;
    free(block);
}
