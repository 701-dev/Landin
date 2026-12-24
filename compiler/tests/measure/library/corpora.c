/* Reference program for the corpora part of the library.
 *
 * The same operations as compiler/tests/measure/library/runtime/
 * measure-library-corpora/main.ldn, on the same files, with nixpkgs' zlib
 * (the primary reference), zlib-ng and libdeflate (both dispatching to the
 * CPU's kernels at run time) and miniz.  zlib-ng's and miniz's calls are in
 * corpora_ng.c and corpora_miniz.c, whose headers would otherwise clash
 * with zlib's names.
 *
 *     corpora                          every operation once over 8 KiB of words
 *     corpora OP REPS PLAIN [STREAM]   OP REPS times on the files
 *     corpora deflate-size PLAIN       encoded lengths by encoder and level
 *
 * OP@zlibng, OP@libdeflate and OP@miniz name the second references.
 */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <libdeflate.h>
#include <zlib.h>

size_t ng_unpack(const uint8_t *in, size_t n, uint8_t *out, size_t room);
size_t ng_pack(const uint8_t *in, size_t n, uint8_t *out, size_t room, int level);
size_t miniz_unpack(const uint8_t *in, size_t n, uint8_t *out, size_t room);
size_t miniz_pack(const uint8_t *in, size_t n, uint8_t *out, size_t room);

#define FNV_OFFSET UINT64_C(0xcbf29ce484222325)
#define FNV_PRIME UINT64_C(0x100000001b3)

static uint64_t mix(uint64_t *state) {
    *state += UINT64_C(0x9e3779b97f4a7c15);
    uint64_t z = *state;
    z = (z ^ (z >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)) * UINT64_C(0x94d049bb133111eb);
    return z ^ (z >> 31);
}

static void fold_u64(uint64_t *hash, uint64_t word) {
    for (int k = 0; k < 8; k++) *hash = (*hash ^ ((word >> (8 * k)) & 0xff)) * FNV_PRIME;
}

static void fold_sparse(uint64_t *hash, const uint8_t *bytes, size_t n) {
    fold_u64(hash, n);
    for (size_t i = 0; i < n; i += 4096) *hash = (*hash ^ bytes[i]) * FNV_PRIME;
}

static void die(const char *why) {
    fprintf(stderr, "corpora: %s\n", why);
    exit(1);
}

static const char *words[16] = {"the", "of", "and", "to", "a", "in", "that", "was",
                                "he", "his", "it", "with", "had", "for", "as", "said"};

static uint8_t *make_text(size_t size, size_t *length) {
    uint8_t *s = malloc(size + 16);
    size_t n = 0;
    uint64_t state = 0xc0;
    while (n < size) {
        uint64_t r = mix(&state);
        const char *w = words[r & 15];
        memcpy(s + n, w, strlen(w));
        n += strlen(w);
        s[n++] = ((r >> 4) & 7) == 0 ? '\n' : ' ';
    }
    *length = n;
    return s;
}

static uint8_t *read_file(const char *path, size_t *length) {
    FILE *f = fopen(path, "rb");
    if (!f) die("cannot open an input file");
    if (fseek(f, 0, SEEK_END) != 0) die("cannot seek");
    long size = ftell(f);
    rewind(f);
    uint8_t *data = malloc(size ? size : 1);
    if (fread(data, 1, size, f) != (size_t)size) die("short read");
    fclose(f);
    *length = size;
    return data;
}

static size_t zlib_pack(const uint8_t *in, size_t n, uint8_t *out, size_t room,
                        int level, int strategy) {
    z_stream z = {0};
    if (deflateInit2(&z, level, Z_DEFLATED, -15, 8, strategy) != Z_OK) die("deflateInit2");
    z.next_in = (Bytef *)in;
    z.avail_in = n;
    z.next_out = out;
    z.avail_out = room;
    if (deflate(&z, Z_FINISH) != Z_STREAM_END) die("deflate");
    size_t written = z.total_out;
    deflateEnd(&z);
    return written;
}

static size_t zlib_unpack(const uint8_t *in, size_t n, uint8_t *out, size_t room) {
    z_stream z = {0};
    if (inflateInit2(&z, -15) != Z_OK) die("inflateInit2");
    z.next_in = (Bytef *)in;
    z.avail_in = n;
    z.next_out = out;
    z.avail_out = room;
    if (inflate(&z, Z_FINISH) != Z_STREAM_END || z.avail_in != 0) die("inflate");
    size_t written = z.total_out;
    inflateEnd(&z);
    return written;
}

static struct libdeflate_decompressor *decompressor;

static size_t libdeflate_unpack(const uint8_t *in, size_t n, uint8_t *out, size_t room) {
    size_t written = 0;
    if (libdeflate_deflate_decompress(decompressor, in, n, out, room, &written)
        != LIBDEFLATE_SUCCESS) die("libdeflate_deflate_decompress");
    return written;
}

static size_t libdeflate_pack(const uint8_t *in, size_t n, uint8_t *out, size_t room,
                              int level) {
    struct libdeflate_compressor *c = libdeflate_alloc_compressor(level);
    size_t written = libdeflate_deflate_compress(c, in, n, out, room);
    libdeflate_free_compressor(c);
    if (written == 0) die("libdeflate_deflate_compress");
    return written;
}

/* Decode with the decoder LIBRARY names, "" for zlib. */
static size_t unpack(const char *library, const uint8_t *in, size_t n, uint8_t *out,
                     size_t room) {
    if (!*library) return zlib_unpack(in, n, out, room);
    if (!strcmp(library, "zlibng")) return ng_unpack(in, n, out, room);
    if (!strcmp(library, "libdeflate")) return libdeflate_unpack(in, n, out, room);
    return miniz_unpack(in, n, out, room);
}

static const char *NAMES[] = {"inflate-dickens", "inflate-xml", "inflate-x-ray",
                              "deflate-dickens", "deflate-xml", "deflate-x-ray"};
enum { COUNT = sizeof NAMES / sizeof NAMES[0] };

/* Operation WHICH by LIBRARY ("" for zlib), on the files or, with no
 * PLAIN, on 8 KiB of words. */
static uint64_t run(int which, const char *library, size_t reps,
                    const char *plain_path, const char *stream_path) {
    size_t length;
    uint8_t *plain = plain_path ? read_file(plain_path, &length) : make_text(8192, &length);
    size_t room = length * 2 + 64;
    uint8_t *encoded = malloc(room), *output = malloc(length ? length : 1);
    size_t n = 0;
    int miniz = strcmp(library, "miniz") == 0;
    if (which < 3) {
        if (stream_path) {
            size_t got;
            uint8_t *stream = read_file(stream_path, &got);
            if (got > room) die("stream larger than its buffer");
            memcpy(encoded, stream, got);
            free(stream);
            n = got;
        } else {
            n = zlib_pack(plain, length, encoded, room, 6, Z_DEFAULT_STRATEGY);
        }
    }
    /* An encoding operation encodes once before its reps, so that `OP 0`
     * checks a stream as `OP R` does and their difference is R encodings. */
    if (which >= 3)
        n = miniz ? miniz_pack(plain, length, encoded, room)
                  : zlib_pack(plain, length, encoded, room, 1, Z_FIXED);
    uint64_t hash = FNV_OFFSET;
    for (size_t rep = 0; rep < reps; rep++) {
        if (which < 3) {
            size_t written = unpack(library, encoded, n, output, length);
            fold_sparse(&hash, output, written);
        } else {
            n = miniz ? miniz_pack(plain, length, encoded, room)
                      : zlib_pack(plain, length, encoded, room, 1, Z_FIXED);
            fold_u64(&hash, n);
        }
    }
    /* The whole check, when REPS is 0 too: the decoder the operation
     * names decodes the stream to PLAIN, and zlib decodes the last
     * encoding, the one the last rep made, to PLAIN. */
    size_t written = which < 3 ? unpack(library, encoded, n, output, length)
                               : zlib_unpack(encoded, n, output, length);
    if (written != length || memcmp(output, plain, length)) die("the round trip differs");
    free(plain);
    free(encoded);
    free(output);
    return hash;
}

int main(int argc, char **argv) {
    decompressor = libdeflate_alloc_decompressor();
    if (argc == 1) {
        for (int i = 0; i < COUNT; i++)
            printf("%s %llu\n", NAMES[i], (unsigned long long)run(i, "", 1, NULL, NULL));
        return 0;
    }
    if (argc == 3 && !strcmp(argv[1], "deflate-size")) {
        size_t length;
        uint8_t *plain = read_file(argv[2], &length);
        size_t room = length * 2 + 64;
        uint8_t *out = malloc(room);
        printf("zlib-1-fixed %zu\n", zlib_pack(plain, length, out, room, 1, Z_FIXED));
        printf("miniz-1-fixed %zu\n", miniz_pack(plain, length, out, room));
        printf("zlib-1 %zu\n", zlib_pack(plain, length, out, room, 1, Z_DEFAULT_STRATEGY));
        printf("zlib-6 %zu\n", zlib_pack(plain, length, out, room, 6, Z_DEFAULT_STRATEGY));
        printf("zlib-9 %zu\n", zlib_pack(plain, length, out, room, 9, Z_DEFAULT_STRATEGY));
        printf("zlibng-1 %zu\n", ng_pack(plain, length, out, room, 1));
        printf("zlibng-6 %zu\n", ng_pack(plain, length, out, room, 6));
        printf("libdeflate-1 %zu\n", libdeflate_pack(plain, length, out, room, 1));
        printf("libdeflate-6 %zu\n", libdeflate_pack(plain, length, out, room, 6));
        printf("libdeflate-12 %zu\n", libdeflate_pack(plain, length, out, room, 12));
        return 0;
    }
    if (argc < 4 || argc > 5) {
        fprintf(stderr, "usage: corpora [OP REPS PLAIN [STREAM] | deflate-size PLAIN]\n");
        return 1;
    }
    char op[64];
    snprintf(op, sizeof op, "%s", argv[1]);
    char *at = strchr(op, '@');
    const char *library = "";
    if (at) {
        *at = 0;
        library = at + 1;
    }
    size_t reps = strtoull(argv[2], NULL, 10);
    for (int i = 0; i < COUNT; i++) {
        if (strcmp(op, NAMES[i])) continue;
        int known = !*library || !strcmp(library, "miniz")
                    || (i < 3 && (!strcmp(library, "zlibng") || !strcmp(library, "libdeflate")));
        if (!known) break;
        if (i < 3 && argc != 5) die("a decoding operation takes PLAIN and STREAM");
        uint64_t h = run(i, library, reps, argv[3], argc == 5 ? argv[4] : NULL);
        printf("%s %llu\n", argv[1], (unsigned long long)h);
        return 0;
    }
    fprintf(stderr, "unknown operation: %s\n", argv[1]);
    return 1;
}
