/*  Inflate: 771 bytes of zlib stream (c/data/deflated.h) back to 2400
 *  bytes with uzlib, into the whole output buffer, so no separate
 *  history is kept. */
#include "bench.h"
#include "uzlib.h"
#include "data/deflated.h"

static uint8_t output[2400];

int bench(void)
{
    struct uzlib_uncomp state;
    uzlib_init();
    uzlib_uncompress_init(&state, 0, 0);
    state.source = OPAQUE(deflated);
    state.source_limit = state.source + sizeof deflated;
    state.source_read_cb = 0;
    if (uzlib_zlib_parse_header(&state) < 0)
        return 1;
    state.dest_start = state.dest = output;
    state.dest_limit = output + sizeof output;
    /*  uzlib stops once the buffer is full, before the final block's end
     *  and the checksum: the call after it reads both. */
    int result;
    do
        result = uzlib_uncompress_chksum(&state);
    while (result == TINF_OK && state.dest < state.dest_limit);
    if (result == TINF_OK)
        result = uzlib_uncompress_chksum(&state);
    if (result != TINF_DONE || state.dest != output + sizeof output)
        return 1;
    bench_digest = fnv(2166136261u, output, sizeof output);
    return 42;
}
