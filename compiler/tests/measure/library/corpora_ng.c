/* zlib-ng's native interface for corpora.c, apart from zlib's header. */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include <zlib-ng.h>

static void die(const char *why) {
    fprintf(stderr, "corpora: %s\n", why);
    exit(1);
}

size_t ng_unpack(const uint8_t *in, size_t n, uint8_t *out, size_t room) {
    zng_stream z = {0};
    if (zng_inflateInit2(&z, -15) != Z_OK) die("zng_inflateInit2");
    z.next_in = in;
    z.avail_in = n;
    z.next_out = out;
    z.avail_out = room;
    if (zng_inflate(&z, Z_FINISH) != Z_STREAM_END || z.avail_in != 0) die("zng_inflate");
    size_t written = z.total_out;
    zng_inflateEnd(&z);
    return written;
}

size_t ng_pack(const uint8_t *in, size_t n, uint8_t *out, size_t room, int level) {
    zng_stream z = {0};
    if (zng_deflateInit2(&z, level, Z_DEFLATED, -15, 8, Z_DEFAULT_STRATEGY) != Z_OK)
        die("zng_deflateInit2");
    z.next_in = in;
    z.avail_in = n;
    z.next_out = out;
    z.avail_out = room;
    if (zng_deflate(&z, Z_FINISH) != Z_STREAM_END) die("zng_deflate");
    size_t written = z.total_out;
    zng_deflateEnd(&z);
    return written;
}
