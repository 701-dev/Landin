// The numerics part's reference: the operations of
// runtime/measure-library-numerics (under compiler/tests/measure/library/)
// written as a C programmer writes them, with GCC's or Clang's
// `unsigned __int128` and `__int128`, `_Float16` and `__bf16`, and plain
// loops over raw pointers with explicit strides.  numerics.json says
// which operation is compared with which.
//
//     numerics             every operation once at its small size
//     numerics OP REPS     OP REPS times at its stated size
//     numerics all REPS    every operation so, in order
//
// OP may carry a suffix, `OP@o3` or `OP@clang`: the same operation, which
// library_costs.py asks of the image built with that variant's compiler
// or flags.  Each prints one line, `OP RESULT`, the 64-bit FNV-1a of every
// rep's folded output, computed exactly as the Landin program computes it.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint64_t u64;
typedef unsigned __int128 u128;
typedef __int128 i128;

static const u64 fnv_offset = 0xcbf29ce484222325ULL;

static u64 mix(u64 *state) {
    *state += 0x9e3779b97f4a7c15ULL;
    u64 z = *state;
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static void fold(u64 *hash, u64 word) {
    for (int k = 0; k < 8; k++)
        *hash = (*hash ^ ((word >> (8 * k)) & 0xff)) * 0x100000001b3ULL;
}

static void fold_wide(u64 *hash, u128 word) {
    fold(hash, (u64)word);
    fold(hash, (u64)(word >> 64));
}

static uint32_t f32_bits(float x) { uint32_t w; memcpy(&w, &x, 4); return w; }
static __attribute__((unused)) float f32_of(uint32_t w) { float x; memcpy(&x, &w, 4); return x; }
static u64 f64_bits(double x) { u64 w; memcpy(&w, &x, 8); return w; }

static void *take(size_t bytes) {
    void *p = malloc(bytes ? bytes : 1);
    if (!p) { fputs("out of memory\n", stderr); exit(2); }
    return p;
}

static u64 *drawn(u64 seed, size_t count, u64 bound) {
    u64 *v = take(count * sizeof *v), state = seed;
    for (size_t i = 0; i < count; i++) {
        u64 w = mix(&state);
        v[i] = bound == 0 ? w : w % bound;
    }
    return v;
}

static u128 *drawn_wide(u64 seed, size_t count) {
    u128 *v = take(count * sizeof *v);
    u64 state = seed;
    for (size_t i = 0; i < count; i++) {
        u64 high = mix(&state), low = mix(&state);
        v[i] = ((u128)high << 64) | low;
    }
    return v;
}

// --- 128-bit integers -------------------------------------------------------

static u64 u128_multiply(size_t n, size_t reps) {
    u128 *w = drawn_wide(1, n + 1);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u128 mixed = rep, total = 0;
        for (size_t i = 0; i < n; i++) total += (w[i] ^ mixed) * w[i + 1];
        fold_wide(&result, total);
    }
    free(w);
    return result;
}

static u64 u128_multiply_wide_u64(size_t n, size_t reps) {
    u64 *w = drawn(14, n + 1, 0);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 mixed = rep, total = 0;
        for (size_t i = 0; i < n; i++) {
            u128 full = (u128)(w[i] ^ mixed) * w[i + 1];
            total += (u64)(full >> 64) ^ (u64)full;
        }
        fold(&result, total);
    }
    free(w);
    return result;
}

static u128 *divisors(u64 seed, size_t n, int wide) {
    u128 *v = take(n * sizeof *v);
    u64 state = seed;
    for (size_t i = 0; i < n; i++) {
        u64 high = mix(&state), low = mix(&state);
        v[i] = wide ? ((u128)((high >> (low % 63)) | 1) << 64) | low : (u128)(low | 1);
    }
    return v;
}

static u64 u128_quotients(u64 seed, size_t n, size_t reps, int wide, int remainder) {
    u128 *x = drawn_wide(seed, n), *y = divisors(seed + 100, n, wide);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u128 mixed = rep, total = 0;
        if (remainder)
            for (size_t i = 0; i < n; i++) total += (x[i] ^ mixed) % y[i];
        else
            for (size_t i = 0; i < n; i++) total += (x[i] ^ mixed) / y[i];
        fold_wide(&result, total);
    }
    free(x); free(y);
    return result;
}

static i128 *signed_words(u64 seed, size_t n, unsigned shift, int nonzero) {
    i128 *v = take(n * sizeof *v);
    u64 state = seed;
    for (size_t i = 0; i < n; i++) {
        u64 high = mix(&state), low = mix(&state);
        u128 word = ((u128)high << 64) | low;
        u128 kept = nonzero ? (word >> (shift + low % 63)) | 1 : word >> shift;
        i128 magnitude = (i128)kept;
        v[i] = (low & 1) ? -magnitude : magnitude;
    }
    return v;
}

static u64 i128_multiply(size_t n, size_t reps) {
    i128 *x = signed_words(8, n, 66, 0), *y = signed_words(108, n, 66, 0);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        i128 moved = (i128)rep;
        u128 total = 0;
        for (size_t i = 0; i < n; i++) total += (u128)((x[i] + moved) * y[i]);
        fold_wide(&result, total);
    }
    free(x); free(y);
    return result;
}

static u64 i128_quotients(u64 seed, size_t n, size_t reps, int remainder) {
    i128 *x = signed_words(seed, n, 2, 0), *y = signed_words(seed + 100, n, 1, 1);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        i128 moved = (i128)rep;
        u128 total = 0;
        if (remainder)
            for (size_t i = 0; i < n; i++) total += (u128)((x[i] + moved) % y[i]);
        else
            for (size_t i = 0; i < n; i++) total += (u128)((x[i] + moved) / y[i]);
        fold_wide(&result, total);
    }
    free(x); free(y);
    return result;
}

static u64 u128_add_carry(size_t n, size_t reps) {
    u128 *x = drawn_wide(11, n), *y = drawn_wide(111, n), *out = take(n * sizeof *out);
    memset(out, 0, n * sizeof *out);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        int carry = (rep & 1) == 1;
        for (size_t i = 0; i < n; i++) {
            u128 partial = x[i] + y[i];
            u128 word = carry ? partial + 1 : partial;
            carry = partial < x[i] || (carry && word == 0);
            out[i] = word;
        }
        u128 total = carry ? 1 : 0;
        for (size_t i = 0; i < n; i++) total += out[i] ^ (u128)i;
        fold_wide(&result, total);
    }
    free(x); free(y); free(out);
    return result;
}

// --- reduced precision ------------------------------------------------------

// The Clang variant, built with NUMERICS_NO_REDUCED, is asked only for
// the 128-bit operations: Clang 19 on arm64 with SVE stops with "Cannot
// select ... nxv4bf16 = fp_round" when it vectorises the bfloat16 loop.
#ifndef NUMERICS_NO_REDUCED

static u64 widened_bits(float x) {
    uint32_t raw = f32_bits(x);
    return (raw & 0x7fffffff) > 0x7f800000 ? 0x7fc00000 : raw;
}

static u64 narrowed_bits(uint16_t raw, uint16_t infinity, uint16_t quiet) {
    return (raw & 0x7fff) > infinity ? quiet : raw;
}

static uint16_t *reduced_words(u64 seed, size_t n, int bfloat, int mixed, int flipped) {
    uint16_t *v = take(n * sizeof *v);
    u64 state = seed;
    for (size_t i = 0; i < n; i++) {
        u64 word = mix(&state), value;
        if (mixed) value = ((u64)i * 40503) & 0xffff;
        else if (bfloat) value = (word & 0x807f) | ((1 + (word >> 16) % 254) << 7);
        else value = (word & 0x83ff) | ((1 + (word >> 16) % 30) << 10);
        v[i] = (uint16_t)(flipped ? value ^ 0x8000 : value);
    }
    return v;
}

static u64 narrow_input(u64 word, u64 kind, int bfloat) {
    u64 sign = (word >> 63) << 31, fraction = word & 0x7fffff, high = word >> 32, b;
    if (bfloat) {
        switch (kind) {
        case 0: b = ((1 + high % 253) << 23) | (fraction & 0x7f0000) | 0x8000; break;
        case 1:
            b = ((1 + high % 253) << 23) | (fraction & 0x7f0000) | 0x8000;
            b = (word & 2) == 0 ? b + 1 : b - 1;
            break;
        case 2: b = ((high % 2) << 23) | fraction; break;
        case 3: b = (fraction & 0x7f0000) | 0x8000; break;
        case 4: b = fraction & 0x7fff; break;
        case 5: b = 0x7f800000 | fraction | 1; break;
        case 6: b = (word & 2) == 0 ? 0x7f800000 : 0; break;
        default: b = (254ULL << 23) | (fraction % 0x7f8000); break;
        }
    } else {
        switch (kind) {
        case 0: b = ((113 + high % 29) << 23) | (fraction & 0x7fe000) | 0x1000; break;
        case 1:
            b = ((113 + high % 29) << 23) | (fraction & 0x7fe000) | 0x1000;
            b = (word & 2) == 0 ? b + 1 : b - 1;
            break;
        case 2: b = ((103 + high % 10) << 23) | fraction; break;
        case 3: b = f32_bits((float)(2 * (high % 1024) + 1) * 0x1p-25f); break;
        case 4: b = ((high % 103) << 23) | fraction; break;
        case 5: b = 0x7f800000 | fraction | 1; break;
        case 6: b = (word & 2) == 0 ? 0x7f800000 : 0; break;
        default: b = (142ULL << 23) | (fraction % 0x7ff000); break;
        }
    }
    return b | sign;
}

static float *narrow_inputs(u64 seed, size_t n, int bfloat, int mixed, int flipped) {
    float *v = take(n * sizeof *v);
    u64 state = seed;
    for (size_t i = 0; i < n; i++) {
        u64 word = mix(&state), value;
        if (mixed) value = narrow_input(word, i % 8, bfloat);
        else if (bfloat)
            value = ((word >> 63) << 31) | ((1 + (word >> 32) % 253) << 23) | (word & 0x7fffff);
        else
            value = ((word >> 63) << 31) | ((113 + (word >> 32) % 29) << 23) | (word & 0x7fffff);
        v[i] = f32_of((uint32_t)(flipped ? value ^ 0x80000000ULL : value));
    }
    return v;
}

static u64 reduced_widen(u64 seed, size_t n, size_t reps, int bfloat, int mixed) {
    uint16_t *plain = reduced_words(seed, n, bfloat, mixed, 0);
    uint16_t *flipped = reduced_words(seed, n, bfloat, mixed, 1);
    float *out = take(n * sizeof *out);
    memset(out, 0, n * sizeof *out);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        const uint16_t *words = rep % 2 == 0 ? plain : flipped;
        if (bfloat) {
            for (size_t i = 0; i < n; i++) {
                __bf16 h;
                memcpy(&h, &words[i], 2);
                out[i] = (float)h;
            }
        } else {
            for (size_t i = 0; i < n; i++) {
                _Float16 h;
                memcpy(&h, &words[i], 2);
                out[i] = (float)h;
            }
        }
        u64 total = 0;
        for (size_t i = 0; i < n; i++) total += widened_bits(out[i]) * (u64)(i + 1);
        fold(&result, total);
    }
    free(plain); free(flipped); free(out);
    return result;
}

static u64 reduced_narrow(u64 seed, size_t n, size_t reps, int bfloat, int mixed) {
    float *plain = narrow_inputs(seed, n, bfloat, mixed, 0);
    float *flipped = narrow_inputs(seed, n, bfloat, mixed, 1);
    uint16_t *out = take(n * sizeof *out);
    memset(out, 0, n * sizeof *out);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        const float *values = rep % 2 == 0 ? plain : flipped;
        if (bfloat) {
            for (size_t i = 0; i < n; i++) {
                __bf16 h = (__bf16)values[i];
                uint16_t word;
                memcpy(&word, &h, 2);
                out[i] = word;
            }
        } else {
            for (size_t i = 0; i < n; i++) {
                _Float16 h = (_Float16)values[i];
                uint16_t word;
                memcpy(&word, &h, 2);
                out[i] = word;
            }
        }
        u64 total = 0;
        if (bfloat)
            for (size_t i = 0; i < n; i++)
                total += narrowed_bits(out[i], 0x7f80, 0x7fc0) * (u64)(i + 1);
        else
            for (size_t i = 0; i < n; i++)
                total += narrowed_bits(out[i], 0x7c00, 0x7e00) * (u64)(i + 1);
        fold(&result, total);
    }
    free(plain); free(flipped); free(out);
    return result;
}

#endif

// --- masked lanes: the same kernels as plain loops --------------------------

static u64 masked_invert(u64 seed, size_t n, size_t reps) {
    u64 *words = drawn(seed, n, 256);
    uint8_t *pixels = take(n), *image = take(n);
    for (size_t i = 0; i < n; i++) pixels[i] = (uint8_t)words[i];
    memset(image, 0, n);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        uint8_t level = (uint8_t)(255 - rep % 256);
        for (size_t i = 0; i < n; i++) image[i] = (uint8_t)(level - pixels[i]);
        u64 total = 0;
        for (size_t i = 0; i < n; i++) total += (u64)image[i] * (u64)(i + 1);
        fold(&result, total);
    }
    free(words); free(pixels); free(image);
    return result;
}

static u64 masked_gain(u64 seed, size_t n, size_t reps) {
    u64 *words = drawn(seed, n, 0);
    float *samples = take(n * sizeof *samples), *audio = take(n * sizeof *audio);
    for (size_t i = 0; i < n; i++)
        samples[i] = (float)((int64_t)(words[i] >> 40) - 8388608) * 0x1p-23f;
    memset(audio, 0, n * sizeof *audio);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        float gain = rep % 2 == 0 ? 0.5f : 0.25f;
        for (size_t i = 0; i < n; i++) audio[i] = samples[i] * gain;
        float sum = 0.0f;
        for (size_t i = 0; i < n; i++) sum += audio[i];
        fold(&result, f32_bits(sum));
    }
    free(words); free(samples); free(audio);
    return result;
}

// --- strided reads and writes over raw pointers -----------------------------

// The geometry comes from volatile storage, so that the compiler sees
// strides it does not know, as a strided view's are.
static volatile long geometry[4];

static void matrices(u64 seed, size_t d, double **first, double **second) {
    *first = take(d * d * sizeof **first);
    *second = take(d * d * sizeof **second);
    u64 state = seed;
    for (size_t i = 0; i < d * d; i++) {
        double x = (double)(mix(&state) >> 11) * 0x1p-53 - 0.5;
        (*first)[i] = x;
        (*second)[i] = -x;
    }
}

static u64 transpose_copy(size_t d, size_t reps) {
    double *a, *b, *out = take(d * d * sizeof *out);
    matrices(26, d, &a, &b);
    memset(out, 0, d * d * sizeof *out);
    geometry[0] = 1; geometry[1] = (long)d;
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        const double *values = rep % 2 == 0 ? a : b;
        long s0 = geometry[0], s1 = geometry[1];
        for (size_t i = 0; i < d; i++)
            for (size_t j = 0; j < d; j++)
                out[i * d + j] = values[(long)i * s0 + (long)j * s1];
        u64 total = 0;
        for (size_t k = 0; k < d * d; k++) total += f64_bits(out[k]) * (u64)(k + 1);
        fold(&result, total);
    }
    free(a); free(b); free(out);
    return result;
}

static u64 crop_read(size_t d, size_t m, size_t reps) {
    double *a, *b;
    matrices(27, d, &a, &b);
    size_t e = d - 2 * m;
    geometry[0] = (long)(m * d + m); geometry[1] = (long)d; geometry[2] = 1;
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        const double *values = rep % 2 == 0 ? a : b;
        long base = geometry[0], s0 = geometry[1], s1 = geometry[2];
        u64 total = 0;
        for (size_t i = 0; i < e; i++)
            for (size_t j = 0; j < e; j++)
                total += f64_bits(values[base + (long)i * s0 + (long)j * s1]);
        fold(&result, total);
    }
    free(a); free(b);
    return result;
}

static u64 reversed_read(size_t d, size_t reps) {
    double *a, *b;
    matrices(28, d, &a, &b);
    geometry[0] = (long)(d * d - 1); geometry[1] = -(long)d; geometry[2] = -1;
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        const double *values = rep % 2 == 0 ? a : b;
        long base = geometry[0], s0 = geometry[1], s1 = geometry[2];
        u64 total = 0;
        for (size_t i = 0; i < d; i++)
            for (size_t j = 0; j < d; j++)
                total += f64_bits(values[base + (long)i * s0 + (long)j * s1])
                         * (u64)(i * d + j + 1);
        fold(&result, total);
    }
    free(a); free(b);
    return result;
}

// --- the driver -------------------------------------------------------------

static const char *names[] = {
    "u128-multiply", "u128-multiply-wide-u64", "bits-multiply-wide",
    "u128-divide-by-u64", "u128-modulo-by-u64", "u128-divide", "u128-modulo",
    "i128-multiply", "i128-divide", "i128-modulo", "u128-add-carry",
    "reduced-widen-f16", "reduced-widen-bf16", "reduced-narrow-f16",
    "reduced-narrow-bf16", "reduced-widen-f16-mixed", "reduced-widen-bf16-mixed",
    "reduced-narrow-f16-mixed", "reduced-narrow-bf16-mixed",
    "masked-invert-u8-4k", "masked-invert-u8-64k", "masked-invert-u8-1m",
    "masked-gain-f32-4k", "masked-gain-f32-64k", "masked-gain-f32-1m",
    "view-transpose-copy", "view-crop-read", "view-reversed-read",
    "slice-transpose-copy", "slice-crop-read", "slice-reversed-read",
};
enum { OPERATIONS = sizeof names / sizeof names[0] };

static u64 run(size_t which, int small, size_t reps) {
    size_t scalar = small ? 1000 : 1000000, reals = small ? 1000 : 1048576;
    size_t side = small ? 24 : 1024, margin = small ? 2 : 12;
    u64 seed = which + 1;
    if (which == 0) return u128_multiply(scalar, reps);
    // bits-multiply-wide is core/bits' routine in Landin; in C both are
    // the one product of unsigned __int128.
    if (which <= 2) return u128_multiply_wide_u64(scalar, reps);
    if (which <= 6) return u128_quotients(seed, scalar, reps, which >= 5, which % 2 == 0);
    if (which == 7) return i128_multiply(scalar, reps);
    if (which <= 9) return i128_quotients(seed, scalar, reps, which == 9);
    if (which == 10) return u128_add_carry(scalar, reps);
    if (which <= 18) {
#ifdef NUMERICS_NO_REDUCED
        (void)reals;
        fputs("built without the reduced conversions\n", stderr);
        exit(1);
#else
        size_t kind = which - 11;
        int bfloat = kind % 2 == 1, mixed = kind >= 4;
        return kind % 4 < 2 ? reduced_widen(seed, reals, reps, bfloat, mixed)
                            : reduced_narrow(seed, reals, reps, bfloat, mixed);
#endif
    }
    if (which <= 24) {
        static const size_t sizes[3] = {4117, 65557, 1048597};
        size_t count = small ? 53 : sizes[(which - 19) % 3];
        return which <= 21 ? masked_invert(seed, count, reps) : masked_gain(seed, count, reps);
    }
    // The view and slice operations both time the one stride loop.
    switch ((which - 25) % 3) {
    case 0: return transpose_copy(side, reps);
    case 1: return crop_read(side, margin, reps);
    default: return reversed_read(side, reps);
    }
}

int main(int argc, char **argv) {
    if (argc < 2) {
        for (size_t which = 0; which < OPERATIONS; which++)
            printf("%s %llu\n", names[which], (unsigned long long)run(which, 1, 1));
        return 0;
    }
    if (argc < 3) { fputs("usage: numerics [OP REPS | all REPS]\n", stderr); return 1; }
    size_t reps = strtoull(argv[2], NULL, 10);
    if (strcmp(argv[1], "all") == 0) {
        for (size_t which = 0; which < OPERATIONS; which++)
            printf("%s %llu\n", names[which], (unsigned long long)run(which, 0, reps));
        return 0;
    }
    size_t length = strcspn(argv[1], "@");
    for (size_t which = 0; which < OPERATIONS; which++)
        if (strlen(names[which]) == length && strncmp(names[which], argv[1], length) == 0) {
            printf("%s %llu\n", argv[1], (unsigned long long)run(which, 0, reps));
            return 0;
        }
    fputs("usage: numerics [OP REPS | all REPS]\n", stderr);
    return 1;
}
