/*  Inflate: 771 bytes of zlib stream (c/data/deflated.h) back to 2400
 *  bytes with miniz's tinfl, into the whole output buffer, so no
 *  separate history is kept. */
#include "bench.h"
#include "miniz.h"
#include "data/deflated.h"

static tinfl_decompressor decompressor;
static uint8_t output[2400];

int bench(void)
{
    tinfl_init(&decompressor);
    size_t in = sizeof deflated, out = sizeof output;
    tinfl_status status = tinfl_decompress(
        &decompressor, OPAQUE(deflated), &in, output, output, &out,
        TINFL_FLAG_PARSE_ZLIB_HEADER | TINFL_FLAG_USING_NON_WRAPPING_OUTPUT_BUF);
    if (status != TINFL_STATUS_DONE || out != sizeof output)
        return 1;
    bench_digest = fnv(2166136261u, output, sizeof output);
    return 42;
}
