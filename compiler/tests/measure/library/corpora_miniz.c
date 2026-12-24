/* miniz's tinfl and tdefl for corpora.c, apart from zlib's header. */

#define MINIZ_NO_ZLIB_COMPATIBLE_NAMES
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include <miniz/miniz.h>

static void die(const char *why) {
    fprintf(stderr, "corpora: %s\n", why);
    exit(1);
}

size_t miniz_unpack(const uint8_t *in, size_t n, uint8_t *out, size_t room) {
    size_t written = tinfl_decompress_mem_to_mem(out, room, in, n, 0);
    if (written == TINFL_DECOMPRESS_MEM_TO_MEM_FAILED) die("tinfl_decompress_mem_to_mem");
    return written;
}

/* Level 1 with fixed Huffman codes, as zlib's level 1 with Z_FIXED. */
size_t miniz_pack(const uint8_t *in, size_t n, uint8_t *out, size_t room) {
    mz_uint flags = tdefl_create_comp_flags_from_zip_params(1, -15, MZ_FIXED);
    size_t written = tdefl_compress_mem_to_mem(out, room, in, n, (int)flags);
    if (written == 0) die("tdefl_compress_mem_to_mem");
    return written;
}
