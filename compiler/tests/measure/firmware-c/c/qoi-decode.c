/*  QOI decoding: a 32x16 RGBA image (c/data/qoi_image.h) to its pixels
 *  with the reference qoi.h, whose decoder allocates the pixels: here
 *  from a static buffer, as the Landin image decodes into one. */
#include <string.h>
#include "bench.h"
#include "data/qoi_image.h"

static uint8_t pixels[2048];
static int taken;

static void *take(size_t size)
{
    if (taken || size > sizeof pixels)
        return 0;
    taken = 1;
    return pixels;
}

#define QOI_NO_STDIO
#define QOI_IMPLEMENTATION
#define QOI_MALLOC(size) take(size)
#define QOI_FREE(pointer) ((void)(pointer))
#include "qoi.h"

int bench(void)
{
    qoi_desc description;
    uint8_t *decoded = qoi_decode(OPAQUE(qoi_image), sizeof qoi_image, &description, 4);
    if (!decoded || description.width != 32 || description.height != 16
        || description.channels != 4)
        return 1;
    bench_digest = fnv(2166136261u, decoded, sizeof pixels);
    return 42;
}
