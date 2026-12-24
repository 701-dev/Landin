/* Reference program for the images part of the library.
 *
 * The same operations as compiler/tests/measure/library/runtime/
 * measure-library-images/main.ldn, on the same files, with qoi.h, libspng
 * (the primary PNG reference), libpng, stb_image and stb_image_write, and
 * libjpeg-turbo, whose primary line runs its C code alone
 * (JSIMD_FORCENONE=1, the run-time form of building it with
 * -DWITH_SIMD=0) and whose `@simd` line dispatches to the CPU's kernels.
 *
 *     images                           every operation once on a made image
 *     images OP REPS FILE...           OP REPS times on the files
 *     images prepare KODAK.png DIR STEM
 *                                      the operations' inputs for one image
 *
 * An operation's files come in one group an image, in the order
 * scripts/library_costs.py passes them: a decoding operation takes the
 * encoded file and the pixel file it must give, an encoding operation the
 * pixel file (and for QOI the file qoi.h made of it, which the output must
 * equal), and a JPEG decoding operation the JPEG and libjpeg-turbo's
 * accurate integer decodings of it with chroma replicated and with its
 * smooth upsampling.  A pixel file is a 12-byte header, width, height and
 * channels as big-endian 32-bit numbers, then the rows without padding.
 *
 * Each operation runs once before its reps, so that `OP 0` reads, checks
 * and frees as `OP R` does and their difference is R reps of the work.
 * Every rep converts every image; the output of the last rep is checked
 * whole after the reps: a decoder's pixels equal the pixel file (QOI, PNG)
 * or lie within PSNR 40 dB of the matching libjpeg-turbo decoding (JPEG),
 * an encoder's output decodes to its input exactly (QOI, PNG; QOI's also
 * equals qoi.h's) or within PSNR 40 dB (JPEG); a failed check exits 1.
 * The line printed is a 64-bit FNV-1a checksum over every rep's output,
 * its length and every 4096th byte, for QOI and PNG decoding and QOI
 * encoding; the last rep's total encoded bytes for PNG and JPEG encoding,
 * which differ between encoders by design; and the largest mean squared
 * error of the last rep against the check, in thousandths, for JPEG
 * decoding.  Those three also print `OP-checksum` and the checksum over
 * every rep's output, so no rep's work goes unobserved.  Before the last
 * rep every output buffer is overwritten, so the check reads only what
 * that rep wrote.
 */

#include <setjmp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <jpeglib.h>
#include <png.h>
#include <spng.h>
#include <zlib.h>

#define QOI_IMPLEMENTATION
#include <qoi.h>

#if defined(__aarch64__)
#define STBI_NEON
#endif
#define STB_IMAGE_IMPLEMENTATION
#define STB_IMAGE_STATIC
#define STBI_ONLY_PNG
#define STBI_ONLY_JPEG
#include <stb/stb_image.h>
#define STB_IMAGE_WRITE_IMPLEMENTATION
#define STB_IMAGE_WRITE_STATIC
#include <stb/stb_image_write.h>

#define FNV_OFFSET UINT64_C(0xcbf29ce484222325)
#define FNV_PRIME UINT64_C(0x100000001b3)
/* PSNR 40 dB over 8-bit samples: 255 * 255 / 10^4 = 6.5025. */
#define MSE_BOUND 6502

static void die(const char *why) {
    fprintf(stderr, "images: %s\n", why);
    exit(1);
}

static void fold_u64(uint64_t *hash, uint64_t word) {
    for (int k = 0; k < 8; k++) *hash = (*hash ^ ((word >> (8 * k)) & 0xff)) * FNV_PRIME;
}

static void fold_sparse(uint64_t *hash, const uint8_t *bytes, size_t n, size_t step) {
    fold_u64(hash, n);
    for (size_t i = 0; i < n; i += step) *hash = (*hash ^ bytes[i]) * FNV_PRIME;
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

static void write_file(const char *path, const void *data, size_t n) {
    FILE *f = fopen(path, "wb");
    if (!f || fwrite(data, 1, n, f) != n || fclose(f) != 0) die("cannot write an output file");
}

typedef struct {
    uint32_t width, height, channels;
    uint8_t *pixels;
} picture;

static size_t picture_size(const picture *p) {
    return (size_t)p->width * p->height * p->channels;
}

static uint32_t be32(const uint8_t *b) {
    return (uint32_t)b[0] << 24 | (uint32_t)b[1] << 16 | (uint32_t)b[2] << 8 | b[3];
}

static picture read_pixels(const char *path) {
    size_t n;
    uint8_t *data = read_file(path, &n);
    if (n < 12) die("short pixel file");
    picture p = {be32(data), be32(data + 4), be32(data + 8), NULL};
    if (!p.width || !p.height || p.channels < 1 || p.channels > 4 || picture_size(&p) != n - 12)
        die("bad pixel file");
    p.pixels = malloc(n - 12);
    memcpy(p.pixels, data + 12, n - 12);
    free(data);
    return p;
}

static void write_pixels(const char *path, const picture *p) {
    size_t n = picture_size(p);
    uint8_t *data = malloc(n + 12);
    uint32_t h[3] = {p->width, p->height, p->channels};
    for (int i = 0; i < 3; i++)
        for (int k = 0; k < 4; k++) data[i * 4 + k] = (uint8_t)(h[i] >> (24 - 8 * k));
    memcpy(data + 12, p->pixels, n);
    write_file(path, data, n + 12);
    free(data);
}

/* Mean squared error in thousandths. */
static uint64_t mse(const uint8_t *a, const uint8_t *b, size_t n) {
    uint64_t sum = 0;
    for (size_t i = 0; i < n; i++) {
        int64_t d = (int64_t)a[i] - b[i];
        sum += (uint64_t)(d * d);
    }
    return sum * 1000 / n;
}

/* --- output buffers ---------------------------------------------------- */

typedef struct {
    uint8_t *data;
    size_t used, room;
} buffer;

static void put(buffer *b, const void *bytes, size_t n) {
    if (b->used + n > b->room) {
        b->room = (b->used + n) * 2;
        b->data = realloc(b->data, b->room);
        if (!b->data) die("out of memory");
    }
    memcpy(b->data + b->used, bytes, n);
    b->used += n;
}

static void stb_put(void *context, void *data, int size) {
    put(context, data, size);
}

/* --- libpng -------------------------------------------------------------- */

typedef struct {
    const uint8_t *data;
    size_t n, at;
} source;

static void png_take(png_structp png, png_bytep out, png_size_t n) {
    source *s = png_get_io_ptr(png);
    if (n > s->n - s->at) png_error(png, "short");
    memcpy(out, s->data + s->at, n);
    s->at += n;
}

static void png_give(png_structp png, png_bytep data, png_size_t n) {
    put(png_get_io_ptr(png), data, n);
}

static void png_none(png_structp png) { (void)png; }

static const int png_colors[5] = {0, PNG_COLOR_TYPE_GRAY, PNG_COLOR_TYPE_GRAY_ALPHA,
                                  PNG_COLOR_TYPE_RGB, PNG_COLOR_TYPE_RGB_ALPHA};

/* Decode an 8-bit non-interlaced PNG into OUT, whose shape the caller
 * knows; PREPARE accepts any 8-bit RGB Kodak file and sets the shape. */
static int libpng_decode(const uint8_t *data, size_t n, picture *out, int prepare) {
    png_structp png = png_create_read_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    png_infop info = png_create_info_struct(png);
    /* Assigned after setjmp and freed after a longjmp: volatile (C11 7.13.2.1). */
    png_bytep *volatile rows = NULL;
    if (setjmp(png_jmpbuf(png))) {
        png_destroy_read_struct(&png, &info, NULL);
        free(rows);
        return 0;
    }
    source s = {data, n, 0};
    png_set_read_fn(png, &s, png_take);
    png_read_info(png, info);
    png_uint_32 w = png_get_image_width(png, info), h = png_get_image_height(png, info);
    int depth = png_get_bit_depth(png, info), color = png_get_color_type(png, info);
    int channels = png_get_channels(png, info);
    if (depth != 8 || png_get_interlace_type(png, info) != PNG_INTERLACE_NONE
        || color == PNG_COLOR_TYPE_PALETTE)
        png_error(png, "outside the measured scope");
    if (prepare) {
        out->width = w;
        out->height = h;
        out->channels = channels;
        out->pixels = malloc(picture_size(out));
    } else if (w != out->width || h != out->height || (uint32_t)channels != out->channels) {
        png_error(png, "unexpected shape");
    }
    rows = malloc(h * sizeof *rows);
    for (png_uint_32 y = 0; y < h; y++) rows[y] = out->pixels + (size_t)y * w * channels;
    png_read_image(png, rows);
    png_read_end(png, NULL);
    png_destroy_read_struct(&png, &info, NULL);
    free(rows);
    return 1;
}

/* Encode with libpng: FAST is filter none, level 1 and Z_FIXED, the work
 * core/png's encoder does; otherwise libpng's defaults, which make the
 * decoding operations' inputs. */
static void libpng_encode(const picture *p, buffer *out, int fast) {
    png_structp png = png_create_write_struct(PNG_LIBPNG_VER_STRING, NULL, NULL, NULL);
    png_infop info = png_create_info_struct(png);
    png_bytep *rows = malloc(p->height * sizeof *rows);
    if (setjmp(png_jmpbuf(png))) die("libpng could not encode");
    png_set_write_fn(png, out, png_give, png_none);
    png_set_IHDR(png, info, p->width, p->height, 8, png_colors[p->channels],
                 PNG_INTERLACE_NONE, PNG_COMPRESSION_TYPE_DEFAULT, PNG_FILTER_TYPE_DEFAULT);
    if (fast) {
        png_set_filter(png, PNG_FILTER_TYPE_BASE, PNG_FILTER_NONE);
        png_set_compression_level(png, 1);
        png_set_compression_strategy(png, Z_FIXED);
    }
    for (uint32_t y = 0; y < p->height; y++)
        rows[y] = p->pixels + (size_t)y * p->width * p->channels;
    png_write_info(png, info);
    png_write_image(png, rows);
    png_write_end(png, NULL);
    png_destroy_write_struct(&png, &info);
    free(rows);
}

/* --- libspng ------------------------------------------------------------- */

static int spng_decode(const uint8_t *data, size_t n, picture *out) {
    spng_ctx *ctx = spng_ctx_new(0);
    struct spng_ihdr ihdr;
    size_t size;
    int ok = spng_set_png_buffer(ctx, data, n) == 0 && spng_get_ihdr(ctx, &ihdr) == 0
             && ihdr.width == out->width && ihdr.height == out->height
             && ihdr.bit_depth == 8 && ihdr.interlace_method == 0
             && spng_decoded_image_size(ctx, SPNG_FMT_PNG, &size) == 0
             && size == picture_size(out)
             && spng_decode_image(ctx, out->pixels, size, SPNG_FMT_PNG, 0) == 0;
    spng_ctx_free(ctx);
    return ok;
}

static void spng_encode(const picture *p, buffer *out) {
    spng_ctx *ctx = spng_ctx_new(SPNG_CTX_ENCODER);
    struct spng_ihdr ihdr = {p->width, p->height, 8, (uint8_t)png_colors[p->channels], 0, 0, 0};
    int failed = spng_set_option(ctx, SPNG_ENCODE_TO_BUFFER, 1)
                 || spng_set_option(ctx, SPNG_FILTER_CHOICE, SPNG_DISABLE_FILTERING)
                 || spng_set_option(ctx, SPNG_IMG_COMPRESSION_LEVEL, 1)
                 || spng_set_option(ctx, SPNG_IMG_COMPRESSION_STRATEGY, Z_FIXED)
                 || spng_set_ihdr(ctx, &ihdr)
                 || spng_encode_image(ctx, p->pixels, picture_size(p), SPNG_FMT_PNG,
                                      SPNG_ENCODE_FINALIZE);
    if (failed) die("libspng could not encode");
    size_t n;
    int error;
    uint8_t *data = spng_get_png_buffer(ctx, &n, &error);
    if (!data || error) die("libspng gave no buffer");
    out->used = 0;
    put(out, data, n);
    free(data);
    spng_ctx_free(ctx);
}

/* --- libjpeg-turbo ------------------------------------------------------- */

typedef struct {
    struct jpeg_error_mgr base;
    jmp_buf back;
} jpeg_trap;

static void jpeg_fail(j_common_ptr info) {
    longjmp(((jpeg_trap *)info->err)->back, 1);
}

/* One decompressor an operation, as a program decoding many files keeps. */
static struct jpeg_decompress_struct decoder;
static jpeg_trap decoder_trap;
static int decoder_made;

/* Decode with the accurate integer transform; FANCY chooses libjpeg's
 * smooth chroma upsampling over replication, which core/jpeg does. */
static int turbo_decode(const uint8_t *data, size_t n, picture *out, int fancy) {
    if (!decoder_made) {
        decoder.err = jpeg_std_error(&decoder_trap.base);
        decoder_trap.base.error_exit = jpeg_fail;
        /* The handler jumps, so its target exists before the first call. */
        if (setjmp(decoder_trap.back)) die("libjpeg-turbo could not make a decompressor");
        jpeg_create_decompress(&decoder);
        decoder_made = 1;
    }
    if (setjmp(decoder_trap.back)) {
        jpeg_abort_decompress(&decoder);
        return 0;
    }
    jpeg_mem_src(&decoder, data, n);
    jpeg_read_header(&decoder, TRUE);
    decoder.dct_method = JDCT_ISLOW;
    decoder.do_fancy_upsampling = fancy ? TRUE : FALSE;
    decoder.out_color_space = JCS_RGB;
    jpeg_start_decompress(&decoder);
    if (decoder.output_width != out->width || decoder.output_height != out->height
        || out->channels != 3) {
        jpeg_abort_decompress(&decoder);
        return 0;
    }
    while (decoder.output_scanline < decoder.output_height) {
        JSAMPROW row = out->pixels + (size_t)decoder.output_scanline * out->width * 3;
        jpeg_read_scanlines(&decoder, &row, 1);
    }
    jpeg_finish_decompress(&decoder);
    return 1;
}

static struct jpeg_compress_struct encoder;
static jpeg_trap encoder_trap;
static int encoder_made;

/* QUALITY 0 is core/jpeg's uniform quantization step of 2 in both tables
 * at 4:4:4; otherwise libjpeg's tables at QUALITY with SAMPLE 2 for 4:2:0. */
static void turbo_encode(const picture *p, buffer *out, int quality, int sample) {
    if (!encoder_made) {
        encoder.err = jpeg_std_error(&encoder_trap.base);
        encoder_trap.base.error_exit = jpeg_fail;
        if (setjmp(encoder_trap.back)) die("libjpeg-turbo could not make a compressor");
        jpeg_create_compress(&encoder);
        encoder_made = 1;
    }
    if (setjmp(encoder_trap.back)) die("libjpeg-turbo could not encode");
    unsigned char *data = NULL;
    unsigned long n = 0;
    jpeg_mem_dest(&encoder, &data, &n);
    encoder.image_width = p->width;
    encoder.image_height = p->height;
    encoder.input_components = 3;
    encoder.in_color_space = JCS_RGB;
    jpeg_set_defaults(&encoder);
    encoder.dct_method = JDCT_ISLOW;
    encoder.optimize_coding = FALSE;
    if (quality == 0) {
        static const unsigned int twos[64] = {
            2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2,
            2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2,
            2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2, 2};
        jpeg_add_quant_table(&encoder, 0, twos, 100, TRUE);
        jpeg_add_quant_table(&encoder, 1, twos, 100, TRUE);
    } else {
        jpeg_set_quality(&encoder, quality, TRUE);
    }
    encoder.comp_info[0].h_samp_factor = sample;
    encoder.comp_info[0].v_samp_factor = sample;
    jpeg_start_compress(&encoder, TRUE);
    while (encoder.next_scanline < encoder.image_height) {
        JSAMPROW row = p->pixels + (size_t)encoder.next_scanline * p->width * 3;
        jpeg_write_scanlines(&encoder, &row, 1);
    }
    jpeg_finish_compress(&encoder);
    out->used = 0;
    put(out, data, n);
    free(data);
}

/* --- operations ---------------------------------------------------------- */

enum kind { QOI_DECODE, QOI_ENCODE, PNG_DECODE, PNG_ENCODE, JPEG_DECODE, JPEG_ENCODE };
enum coder { QOIH, SPNG, LIBPNG, STB, TURBO, TURBO_SIMD };

static const struct {
    const char *name;
    enum kind kind;
    int channels, sample;
} operations[] = {
    {"qoi-decode-rgb", QOI_DECODE, 3, 0},   {"qoi-decode-rgba", QOI_DECODE, 4, 0},
    {"qoi-encode-rgb", QOI_ENCODE, 3, 0},   {"qoi-encode-rgba", QOI_ENCODE, 4, 0},
    {"png-decode-gray", PNG_DECODE, 1, 0},  {"png-decode-rgb", PNG_DECODE, 3, 0},
    {"png-decode-rgba", PNG_DECODE, 4, 0},  {"png-encode-gray", PNG_ENCODE, 1, 0},
    {"png-encode-rgb", PNG_ENCODE, 3, 0},   {"png-encode-rgba", PNG_ENCODE, 4, 0},
    {"jpeg-decode-444", JPEG_DECODE, 3, 1}, {"jpeg-decode-420", JPEG_DECODE, 3, 2},
    {"jpeg-encode-444", JPEG_ENCODE, 3, 1},
};
#define OPERATIONS (sizeof operations / sizeof operations[0])

static size_t group_size(enum kind kind) {
    switch (kind) {
    case QOI_ENCODE: case QOI_DECODE: case PNG_DECODE: return 2;
    case JPEG_DECODE: return 3;
    default: return 1;
    }
}

typedef struct {
    uint8_t *encoded;   /* the input to decode, or qoi.h's file to equal */
    size_t encoded_n;
    picture plain;      /* the pixels to encode, or that decoding must give */
    picture fancy;      /* libjpeg-turbo's smooth decoding, for stb_image */
    picture got;        /* the decoder's output */
    buffer out;         /* the encoder's output */
    uint8_t *made;      /* output a library allocated */
    size_t made_n;
} work;

/* One conversion of one image, folded into HASH. */
static void step(int which, enum coder coder, work *w, uint64_t *hash) {
    enum kind kind = operations[which].kind;
    int ok = 1;
    if (kind == QOI_DECODE) {
        qoi_desc desc;
        free(w->made);
        w->made = qoi_decode(w->encoded, (int)w->encoded_n, &desc, w->plain.channels);
        ok = w->made && desc.width == w->plain.width && desc.height == w->plain.height;
        if (ok) fold_sparse(hash, w->made, picture_size(&w->plain), 4096);
    } else if (kind == QOI_ENCODE) {
        qoi_desc desc = {w->plain.width, w->plain.height, (unsigned char)w->plain.channels,
                         QOI_SRGB};
        int n = 0;
        free(w->made);
        w->made = qoi_encode(w->plain.pixels, &desc, &n);
        w->made_n = n;
        ok = w->made != NULL;
        if (ok) fold_sparse(hash, w->made, w->made_n, 4096);
    } else if (kind == PNG_DECODE || kind == JPEG_DECODE) {
        if (coder == STB) {
            int x, y, c;
            free(w->made);
            w->made = stbi_load_from_memory(w->encoded, (int)w->encoded_n, &x, &y, &c,
                                            w->plain.channels);
            ok = w->made && (uint32_t)x == w->plain.width && (uint32_t)y == w->plain.height;
        } else if (coder == SPNG) {
            ok = spng_decode(w->encoded, w->encoded_n, &w->got);
        } else if (coder == LIBPNG) {
            ok = libpng_decode(w->encoded, w->encoded_n, &w->got, 0);
        } else {
            ok = turbo_decode(w->encoded, w->encoded_n, &w->got, 0);
        }
        if (ok)
            fold_sparse(hash, coder == STB ? w->made : w->got.pixels, picture_size(&w->got), 4096);
    } else {
        w->out.used = 0;
        if (kind == PNG_ENCODE) {
            if (coder == STB) {
                stbi_write_png_to_func(stb_put, &w->out, w->plain.width, w->plain.height,
                                       w->plain.channels, w->plain.pixels,
                                       w->plain.width * w->plain.channels);
            } else if (coder == SPNG) {
                spng_encode(&w->plain, &w->out);
            } else {
                libpng_encode(&w->plain, &w->out, 1);
            }
        } else if (coder == STB) {
            stbi_write_jpg_to_func(stb_put, &w->out, w->plain.width, w->plain.height, 3,
                                   w->plain.pixels, 100);
        } else {
            turbo_encode(&w->plain, &w->out, 0, 1);
        }
        ok = w->out.used > 0;
        if (ok) fold_sparse(hash, w->out.data, w->out.used, 4096);
    }
    if (!ok) die("a library refused an input");
}

/* The whole check of the last rep's output of one image, and the figure
 * it adds to the printed line where that is not the checksum. */
static uint64_t check(int which, enum coder coder, work *w) {
    enum kind kind = operations[which].kind;
    size_t n = picture_size(&w->plain);
    /* stb_image returns pixels it allocated. */
    const uint8_t *got = coder == STB && (kind == PNG_DECODE || kind == JPEG_DECODE)
                         ? w->made : w->got.pixels;
    if (kind == QOI_DECODE) {
        if (memcmp(w->made, w->plain.pixels, n) != 0) die("QOI decoding differs from the pixels");
    } else if (kind == QOI_ENCODE) {
        if (w->made_n != w->encoded_n || memcmp(w->made, w->encoded, w->made_n) != 0)
            die("QOI encoding differs from qoi.h's file");
        qoi_desc desc;
        uint8_t *back = qoi_decode(w->made, (int)w->made_n, &desc, w->plain.channels);
        if (!back || memcmp(back, w->plain.pixels, n) != 0) die("QOI encoding does not round trip");
        free(back);
    } else if (kind == PNG_DECODE) {
        if (memcmp(got, w->plain.pixels, n) != 0) die("PNG decoding differs from the pixels");
    } else if (kind == JPEG_DECODE) {
        const picture *against = coder == STB ? &w->fancy : &w->plain;
        uint64_t error = mse(got, against->pixels, n);
        if (error > MSE_BOUND) die("JPEG decoding is below PSNR 40 dB");
        return error;
    } else if (kind == PNG_ENCODE) {
        memset(w->got.pixels, 0xa5, n);
        if (!libpng_decode(w->out.data, w->out.used, &w->got, 0)
            || memcmp(w->got.pixels, w->plain.pixels, n) != 0)
            die("PNG encoding does not round trip");
        return w->out.used;
    } else {
        memset(w->got.pixels, 0xa5, n);
        if (!turbo_decode(w->out.data, w->out.used, &w->got, 0)
            || mse(w->got.pixels, w->plain.pixels, n) > MSE_BOUND)
            die("JPEG encoding is below PSNR 40 dB");
        return w->out.used;
    }
    return 0;
}

static picture blank(const picture *like) {
    picture p = *like;
    p.pixels = malloc(picture_size(like));
    memset(p.pixels, 0xa5, picture_size(like));
    return p;
}

static uint64_t run(int which, enum coder coder, long reps, char **files, int count,
                    uint64_t *checksum) {
    enum kind kind = operations[which].kind;
    size_t group = group_size(kind);
    if (count == 0 || count % group != 0) die("wrong number of files");
    size_t images = count / group;
    work *ws = calloc(images, sizeof *ws);
    for (size_t i = 0; i < images; i++) {
        work *w = &ws[i];
        char **mine = files + i * group;
        if (kind == QOI_DECODE || kind == PNG_DECODE || kind == JPEG_DECODE) {
            w->encoded = read_file(mine[0], &w->encoded_n);
            w->plain = read_pixels(mine[1]);
            if (kind == JPEG_DECODE) w->fancy = read_pixels(mine[2]);
        } else {
            w->plain = read_pixels(mine[0]);
            if (kind == QOI_ENCODE) w->encoded = read_file(mine[1], &w->encoded_n);
        }
        if ((int)w->plain.channels != operations[which].channels) die("wrong channels");
        w->got = blank(&w->plain);
    }
    uint64_t hash = FNV_OFFSET, ignored = FNV_OFFSET;
    *checksum = 0;
    for (size_t i = 0; i < images; i++) step(which, coder, &ws[i], &ignored);
    for (long rep = 0; rep < reps; rep++) {
        /* The output the check reads is the last rep's own. */
        if (rep == reps - 1)
            for (size_t i = 0; i < images; i++) {
                memset(ws[i].got.pixels, 0xa5, picture_size(&ws[i].got));
                if (ws[i].out.data) memset(ws[i].out.data, 0xa5, ws[i].out.room);
            }
        for (size_t i = 0; i < images; i++) step(which, coder, &ws[i], &hash);
    }
    uint64_t figure = 0;
    for (size_t i = 0; i < images; i++) {
        uint64_t f = check(which, coder, &ws[i]);
        if (kind == JPEG_DECODE) figure = f > figure ? f : figure;
        else figure += f;
    }
    for (size_t i = 0; i < images; i++) {
        free(ws[i].encoded);
        free(ws[i].plain.pixels);
        free(ws[i].fancy.pixels);
        free(ws[i].got.pixels);
        free(ws[i].out.data);
        free(ws[i].made);
    }
    free(ws);
    *checksum = hash;
    if (kind == PNG_ENCODE || kind == JPEG_ENCODE || kind == JPEG_DECODE) return figure;
    return hash;
}

/* --- the operations' inputs ---------------------------------------------- */

static void name(char *into, size_t room, const char *dir, const char *stem, const char *rest) {
    if ((size_t)snprintf(into, room, "%s/%s-%s", dir, stem, rest) >= room) die("path too long");
}

/* Alpha falls from 255 at the centre to 0 towards the corners, in steps,
 * so an RGBA image has both opaque runs and changing alpha. */
static uint8_t alpha_at(uint32_t x, uint32_t y, uint32_t w, uint32_t h) {
    int64_t dx = 2 * (int64_t)x - w, dy = 2 * (int64_t)y - h;
    int64_t d = (dx * dx + dy * dy) * 16 / ((int64_t)w * w + (int64_t)h * h);
    return d >= 16 ? 0 : d < 6 ? 255 : (uint8_t)(255 - (d - 5) * 23);
}

static int prepare(const char *kodak, const char *dir, const char *stem) {
    size_t n;
    char path[4096];
    uint8_t *data = read_file(kodak, &n);
    picture rgb;
    if (!libpng_decode(data, n, &rgb, 1) || rgb.channels != 3) die("not an 8-bit RGB PNG");
    free(data);
    picture gray = rgb, rgba = rgb;
    gray.channels = 1;
    rgba.channels = 4;
    gray.pixels = malloc(picture_size(&gray));
    rgba.pixels = malloc(picture_size(&rgba));
    for (uint32_t y = 0; y < rgb.height; y++)
        for (uint32_t x = 0; x < rgb.width; x++) {
            size_t i = (size_t)y * rgb.width + x;
            const uint8_t *s = rgb.pixels + 3 * i;
            gray.pixels[i] = (uint8_t)((19595u * s[0] + 38470u * s[1] + 7471u * s[2] + 32768u) >> 16);
            memcpy(rgba.pixels + 4 * i, s, 3);
            rgba.pixels[4 * i + 3] = alpha_at(x, y, rgb.width, rgb.height);
        }
    const picture *each[3] = {&gray, &rgb, &rgba};
    const char *label[3] = {"gray", "rgb", "rgba"};
    for (int k = 0; k < 3; k++) {
        char rest[32];
        snprintf(rest, sizeof rest, "%s.raw", label[k]);
        name(path, sizeof path, dir, stem, rest);
        write_pixels(path, each[k]);
        buffer png = {0};
        libpng_encode(each[k], &png, 0);
        snprintf(rest, sizeof rest, "%s.png", label[k]);
        name(path, sizeof path, dir, stem, rest);
        write_file(path, png.data, png.used);
        free(png.data);
        if (k == 0) continue;
        qoi_desc desc = {rgb.width, rgb.height, (unsigned char)each[k]->channels, QOI_SRGB};
        int q = 0;
        void *qoi = qoi_encode(each[k]->pixels, &desc, &q);
        if (!qoi) die("qoi.h could not encode");
        snprintf(rest, sizeof rest, "%s.qoi", label[k]);
        name(path, sizeof path, dir, stem, rest);
        write_file(path, qoi, q);
        free(qoi);
    }
    for (int sample = 1; sample <= 2; sample++) {
        const char *tag = sample == 1 ? "444" : "420";
        char rest[32];
        buffer jpg = {0};
        turbo_encode(&rgb, &jpg, 90, sample);
        snprintf(rest, sizeof rest, "%s.jpg", tag);
        name(path, sizeof path, dir, stem, rest);
        write_file(path, jpg.data, jpg.used);
        for (int fancy = 0; fancy <= 1; fancy++) {
            picture out = blank(&rgb);
            if (!turbo_decode(jpg.data, jpg.used, &out, fancy)) die("libjpeg-turbo could not decode");
            snprintf(rest, sizeof rest, "%s-%s.raw", tag, fancy ? "fancy" : "nearest");
            name(path, sizeof path, dir, stem, rest);
            write_pixels(path, &out);
            free(out.pixels);
        }
        free(jpg.data);
    }
    free(rgb.pixels);
    free(gray.pixels);
    free(rgba.pixels);
    return 0;
}

/* --- the oracle ---------------------------------------------------------- */

/* A 37 by 23 image of ramps with a noisy band, in CHANNELS. */
static picture made(int channels) {
    picture p = {37, 23, (uint32_t)channels, malloc(37 * 23 * 4)};
    uint64_t state = 0xc0;
    for (uint32_t y = 0; y < p.height; y++)
        for (uint32_t x = 0; x < p.width; x++)
            for (int c = 0; c < channels; c++) {
                state = state * UINT64_C(6364136223846793005) + 1442695040888963407u;
                uint32_t v = (x * 7 + y * 13 + (uint32_t)c * 50) & 0xff;
                if (y >= 8 && y < 16) v = (v + (uint32_t)(state >> 60)) & 0xff;
                if (c == 3) v = x < 10 ? 255 : (uint32_t)(x * 6);
                p.pixels[((size_t)y * p.width + x) * channels + c] = (uint8_t)v;
            }
    return p;
}

/* Each operation once on the made image, encoding what it decodes. */
static void oracle(void) {
    for (size_t which = 0; which < OPERATIONS; which++) {
        enum kind kind = operations[which].kind;
        picture p = made(operations[which].channels);
        work w = {0};
        w.plain = p;
        w.got = blank(&p);
        w.fancy = blank(&p);
        if (kind == QOI_DECODE || kind == QOI_ENCODE) {
            qoi_desc desc = {p.width, p.height, (unsigned char)p.channels, QOI_SRGB};
            int q;
            w.encoded = qoi_encode(p.pixels, &desc, &q);
            w.encoded_n = q;
        } else if (kind == PNG_DECODE) {
            libpng_encode(&p, &w.out, 0);
            w.encoded = w.out.data;
            w.encoded_n = w.out.used;
            w.out = (buffer){0};
        } else if (kind == JPEG_DECODE) {
            turbo_encode(&p, &w.out, 90, operations[which].sample);
            w.encoded = w.out.data;
            w.encoded_n = w.out.used;
            w.out = (buffer){0};
            picture decoded = blank(&p);
            if (!turbo_decode(w.encoded, w.encoded_n, &decoded, 0)) die("oracle decode");
            memcpy(w.plain.pixels, decoded.pixels, picture_size(&p));
            free(decoded.pixels);
        }
        uint64_t hash = FNV_OFFSET;
        step((int)which, which < 4 ? QOIH : kind == PNG_DECODE || kind == PNG_ENCODE ? SPNG : TURBO,
             &w, &hash);
        uint64_t figure = check((int)which, kind == JPEG_DECODE ? TURBO : SPNG, &w);
        int figured = kind == PNG_ENCODE || kind == JPEG_ENCODE || kind == JPEG_DECODE;
        printf("%s %llu\n", operations[which].name,
               (unsigned long long)(figured ? figure : hash));
        if (figured)
            printf("%s-checksum %llu\n", operations[which].name, (unsigned long long)hash);
        free(w.encoded);
        free(w.plain.pixels);
        free(w.fancy.pixels);
        free(w.got.pixels);
        free(w.out.data);
        free(w.made);
    }
}

static void clear_simd_settings(void) {
    static const char *names[] = {"JSIMD_FORCENONE", "JSIMD_FORCENEON", "JSIMD_FORCESSE2",
                                  "JSIMD_FORCEAVX2", "JSIMD_NOHUFFENC", "JSIMD_FASTLD3",
                                  "JSIMD_FASTST3"};
    for (size_t i = 0; i < sizeof names / sizeof names[0]; i++) unsetenv(names[i]);
}

int main(int argc, char **argv) {
    if (argc == 1) {
        oracle();
        return 0;
    }
    if (strcmp(argv[1], "prepare") == 0) {
        if (argc != 5) die("usage: images prepare KODAK.png DIR STEM");
        clear_simd_settings();
        setenv("JSIMD_FORCENONE", "1", 1);
        return prepare(argv[2], argv[3], argv[4]);
    }
    if (argc < 3) die("usage: images OP REPS FILE...");
    char op[128];
    snprintf(op, sizeof op, "%s", argv[1]);
    char *at = strchr(op, '@');
    enum coder coder;
    if (at) *at++ = 0;
    int which = -1;
    for (size_t i = 0; i < OPERATIONS; i++)
        if (strcmp(op, operations[i].name) == 0) which = (int)i;
    if (which < 0) die("no such operation");
    enum kind kind = operations[which].kind;
    if (!at) {
        coder = kind <= QOI_ENCODE ? QOIH : kind <= PNG_ENCODE ? SPNG : TURBO;
    } else if (strcmp(at, "libpng") == 0 && (kind == PNG_DECODE || kind == PNG_ENCODE)) {
        coder = LIBPNG;
    } else if (strcmp(at, "stb") == 0 && kind >= PNG_DECODE) {
        coder = STB;
    } else if (strcmp(at, "simd") == 0 && kind >= JPEG_DECODE) {
        coder = TURBO_SIMD;
    } else {
        die("no such reference");
    }
    /* libjpeg-turbo reads these once, at its first call: no inherited
     * setting may choose its kernels, and the primary line runs its C. */
    clear_simd_settings();
    if (coder == TURBO) setenv("JSIMD_FORCENONE", "1", 1);
    if (kind >= PNG_ENCODE) {
        stbi_write_png_compression_level = 1;
        stbi_write_force_png_filter = 0;
    }
    long reps = strtol(argv[2], NULL, 10);
    if (reps < 0) die("bad REPS");
    uint64_t checksum;
    uint64_t result = run(which, coder, reps, argv + 3, argc - 3, &checksum);
    printf("%s %llu\n", argv[1], (unsigned long long)result);
    if (kind == PNG_ENCODE || kind >= JPEG_DECODE)
        printf("%s-checksum %llu\n", argv[1], (unsigned long long)checksum);
    return 0;
}
