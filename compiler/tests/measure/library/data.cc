// The reference for the library's measured data part: the operations of
// compiler/tests/fixtures/runtime/measure-library-data in the C and C++
// a programmer reaches for, described operation by operation in
// data.json.  Its interface is the Landin program's: no argument runs
// every operation once at its small size; `OP REPS` runs one REPS times at
// its stated size; `all REPS` runs every one.  Each line is the
// operation's name and the 64-bit FNV-1a of every rep's result.
//
// The maps are klib's khash, pinned by compiler/tests/measure/
// benchmarks.json and included by path; the sorts are std::sort and
// qsort; the lists std::vector; SipHash-1-3 is the reference
// implementation below; the heap is the C library's malloc; random draws
// are xoshiro256**'s reference implementation; the rest are the plain
// loops a C programmer writes, said where each is.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <vector>

#include "khash.h"

typedef uint64_t u64;
typedef uint32_t u32;
typedef uint8_t u8;

static const u64 fnv_offset = 0xcbf29ce484222325ULL;

// splitmix64's step, the inputs' one source.
static u64 mix(u64 &state) {
    state += 0x9e3779b97f4a7c15ULL;
    u64 z = state;
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

static void fold(u64 &hash, u64 word) {
    for (int k = 0; k < 8; k++)
        hash = (hash ^ ((word >> (8 * k)) & 0xff)) * 0x100000001b3ULL;
}

static std::vector<u64> drawn(u64 seed, size_t count, u64 bound) {
    std::vector<u64> values;
    values.reserve(count);
    u64 state = seed;
    for (size_t i = 0; i < count; i++) {
        u64 word = mix(state);
        values.push_back(bound == 0 ? word : word % bound);
    }
    return values;
}

static std::vector<u8> random_bytes(u64 seed, size_t count) {
    std::vector<u8> bytes(count);
    u64 state = seed, word = 0;
    for (size_t i = 0; i < count; i++) {
        if (i % 8 == 0) word = mix(state);
        bytes[i] = (u8)word;
        word >>= 8;
    }
    return bytes;
}

/*
   SipHash reference C implementation

   Copyright (c) 2012-2022 Jean-Philippe Aumasson
   <jeanphilippe.aumasson@gmail.com>
   Copyright (c) 2012-2014 Daniel J. Bernstein <djb@cr.yp.to>

   To the extent possible under law, the author(s) have dedicated all copyright
   and related and neighboring rights to this software to the public domain
   worldwide. This software is distributed without any warranty.

   You should have received a copy of the CC0 Public Domain Dedication along
   with
   this software. If not, see
   <http://creativecommons.org/publicdomain/zero/1.0/>.
 */

// From https://github.com/veorq/SipHash siphash.c, its tracing left out
// and its rounds set to core/cmp's SipHash-1-3.
#define cROUNDS 1
#define dROUNDS 3

#define ROTL(x, b) (uint64_t)(((x) << (b)) | ((x) >> (64 - (b))))

#define U32TO8_LE(p, v)                                                        \
    (p)[0] = (uint8_t)((v));                                                   \
    (p)[1] = (uint8_t)((v) >> 8);                                              \
    (p)[2] = (uint8_t)((v) >> 16);                                             \
    (p)[3] = (uint8_t)((v) >> 24);

#define U64TO8_LE(p, v)                                                        \
    U32TO8_LE((p), (uint32_t)((v)));                                           \
    U32TO8_LE((p) + 4, (uint32_t)((v) >> 32));

#define U8TO64_LE(p)                                                           \
    (((uint64_t)((p)[0])) | ((uint64_t)((p)[1]) << 8) |                        \
     ((uint64_t)((p)[2]) << 16) | ((uint64_t)((p)[3]) << 24) |                 \
     ((uint64_t)((p)[4]) << 32) | ((uint64_t)((p)[5]) << 40) |                 \
     ((uint64_t)((p)[6]) << 48) | ((uint64_t)((p)[7]) << 56))

#define SIPROUND                                                               \
    do {                                                                       \
        v0 += v1;                                                              \
        v1 = ROTL(v1, 13);                                                     \
        v1 ^= v0;                                                              \
        v0 = ROTL(v0, 32);                                                     \
        v2 += v3;                                                              \
        v3 = ROTL(v3, 16);                                                     \
        v3 ^= v2;                                                              \
        v0 += v3;                                                              \
        v3 = ROTL(v3, 21);                                                     \
        v3 ^= v0;                                                              \
        v2 += v1;                                                              \
        v1 = ROTL(v1, 17);                                                     \
        v1 ^= v2;                                                              \
        v2 = ROTL(v2, 32);                                                     \
    } while (0)

int siphash(const void *in, const size_t inlen, const void *k, uint8_t *out,
            const size_t outlen) {

    const unsigned char *ni = (const unsigned char *)in;
    const unsigned char *kk = (const unsigned char *)k;

    uint64_t v0 = UINT64_C(0x736f6d6570736575);
    uint64_t v1 = UINT64_C(0x646f72616e646f6d);
    uint64_t v2 = UINT64_C(0x6c7967656e657261);
    uint64_t v3 = UINT64_C(0x7465646279746573);
    uint64_t k0 = U8TO64_LE(kk);
    uint64_t k1 = U8TO64_LE(kk + 8);
    uint64_t m;
    int i;
    const unsigned char *end = ni + inlen - (inlen % sizeof(uint64_t));
    const int left = inlen & 7;
    uint64_t b = ((uint64_t)inlen) << 56;
    v3 ^= k1;
    v2 ^= k0;
    v1 ^= k1;
    v0 ^= k0;

    if (outlen == 16)
        v1 ^= 0xee;

    for (; ni != end; ni += 8) {
        m = U8TO64_LE(ni);
        v3 ^= m;

        for (i = 0; i < cROUNDS; ++i)
            SIPROUND;

        v0 ^= m;
    }

    switch (left) {
    case 7:
        b |= ((uint64_t)ni[6]) << 48;
        /* FALLTHRU */
    case 6:
        b |= ((uint64_t)ni[5]) << 40;
        /* FALLTHRU */
    case 5:
        b |= ((uint64_t)ni[4]) << 32;
        /* FALLTHRU */
    case 4:
        b |= ((uint64_t)ni[3]) << 24;
        /* FALLTHRU */
    case 3:
        b |= ((uint64_t)ni[2]) << 16;
        /* FALLTHRU */
    case 2:
        b |= ((uint64_t)ni[1]) << 8;
        /* FALLTHRU */
    case 1:
        b |= ((uint64_t)ni[0]);
        break;
    case 0:
        break;
    }

    v3 ^= b;

    for (i = 0; i < cROUNDS; ++i)
        SIPROUND;

    v0 ^= b;

    if (outlen == 16)
        v2 ^= 0xee;
    else
        v2 ^= 0xff;

    for (i = 0; i < dROUNDS; ++i)
        SIPROUND;

    b = v0 ^ v1 ^ v2 ^ v3;
    U64TO8_LE(out, b);

    if (outlen == 8)
        return 0;

    v1 ^= 0xdd;

    for (i = 0; i < dROUNDS; ++i)
        SIPROUND;

    b = v0 ^ v1 ^ v2 ^ v3;
    U64TO8_LE(out + 8, b);

    return 0;
}

// The key core/cmp's seed_from(0x0706050403020100, 0x0f0e0d0c0b0a0908)
// makes: SipHash's test-vector key, bytes 0 to 15.
static const u8 sip_key[16] = {0, 1, 2, 3, 4, 5, 6, 7,
                               8, 9, 10, 11, 12, 13, 14, 15};

static u64 sip(const void *in, size_t length) {
    u8 out[8];
    siphash(in, length, sip_key, out, 8);
    return U8TO64_LE(out);
}

// xoshiro256** 1.0, Blackman and Vigna's public-domain reference
// (https://prng.di.unimi.it/xoshiro256starstar.c), seeded through
// splitmix64 as core/random's `new` is.
struct xoshiro {
    u64 s[4];
};

static xoshiro xoshiro_new(u64 seed) {
    xoshiro x;
    for (int i = 0; i < 4; i++) x.s[i] = mix(seed);
    return x;
}

static inline u64 rotl(const u64 x, int k) { return (x << k) | (x >> (64 - k)); }

static inline u64 xoshiro_next(xoshiro &x) {
    u64 *s = x.s;
    const u64 result = rotl(s[1] * 5, 7) * 9;
    const u64 t = s[1] << 17;
    s[2] ^= s[0];
    s[3] ^= s[1];
    s[1] ^= s[2];
    s[0] ^= s[3];
    s[2] ^= t;
    s[3] = rotl(s[3], 45);
    return result;
}

// A draw below `bound` by masking and rejection, core/random's `below`.
static inline u64 xoshiro_below(xoshiro &x, u64 bound) {
    u64 mask = bound - 1;
    mask |= mask >> 1; mask |= mask >> 2; mask |= mask >> 4;
    mask |= mask >> 8; mask |= mask >> 16; mask |= mask >> 32;
    for (;;) {
        u64 value = xoshiro_next(x) & mask;
        if (value < bound) return value;
    }
}

static inline double xoshiro_unit(xoshiro &x) {
    return (double)(xoshiro_next(x) >> 11) * 0x1.0p-53;
}

// Marsaglia's polar method keeping one of its pair, core/random's
// `normal`, over the C library's sqrt and log.
static inline double xoshiro_normal(xoshiro &x) {
    for (;;) {
        double u = 2.0 * xoshiro_unit(x) - 1.0;
        double v = 2.0 * xoshiro_unit(x) - 1.0;
        double s = u * u + v * v;
        if (s < 1.0 && s > 0.0) return u * std::sqrt(-2.0 * std::log(s) / s);
    }
}

KHASH_MAP_INIT_INT64(word, u32)
KHASH_MAP_INIT_STR(text, u32)

static u64 summary_word(khash_t(word) *table) {
    u64 total = 0;
    for (khiter_t k = kh_begin(table); k != kh_end(table); ++k)
        if (kh_exist(table, k)) {
            u64 count = kh_value(table, k);
            total += (u64)kh_key(table, k) * count * count;
        }
    return (u64)kh_size(table) * 0x9e3779b97f4a7c15ULL + total;
}

static u64 map_count_u64(size_t n, size_t reps) {
    std::vector<u64> keys = drawn(1, n, n / 2);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        khash_t(word) *table = kh_init(word);
        for (size_t i = 0; i < n; i++) {
            int absent;
            khiter_t k = kh_put(word, table, keys[i], &absent);
            if (absent) kh_value(table, k) = 1;
            else kh_value(table, k)++;
        }
        fold(result, summary_word(table));
        kh_destroy(word, table);
    }
    return result;
}

static u64 map_lookup_u64(size_t n, size_t reps) {
    std::vector<u64> words = drawn(2, 2 * n, 0);
    khash_t(word) *table = kh_init(word);
    for (size_t i = 0; i < n; i++) {
        int absent;
        khiter_t k = kh_put(word, table, words[i], &absent);
        kh_value(table, k) = (u32)i;
    }
    for (size_t i = 0; i < n; i += 2) words[n + i] = words[words[n + i] % n];
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 found = 0, total = 0;
        for (size_t i = n; i < 2 * n; i++) {
            khiter_t k = kh_get(word, table, words[i]);
            if (k == kh_end(table)) continue;
            found++;
            total += kh_value(table, k);
        }
        fold(result, found * 0x9e3779b97f4a7c15ULL + total);
    }
    kh_destroy(word, table);
    return result;
}

static u64 map_remove_u64(size_t n, size_t reps) {
    std::vector<u64> keys = drawn(3, n, 0);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        khash_t(word) *table = kh_init(word);
        for (size_t i = 0; i < n; i++) {
            int absent;
            khiter_t k = kh_put(word, table, keys[i], &absent);
            kh_value(table, k) = (u32)i;
        }
        for (size_t i = 0; i < n; i += 2) {
            khiter_t k = kh_get(word, table, keys[i]);
            if (k != kh_end(table)) kh_del(word, table, k);
        }
        fold(result, summary_word(table));
        kh_destroy(word, table);
    }
    return result;
}

// Keys of 16 lowercase hexadecimal digits, each followed by a zero byte.
static std::vector<char> hex_keys(u64 seed, size_t count, u64 bound) {
    std::vector<char> bytes(17 * count);
    u64 state = seed;
    for (size_t i = 0; i < count; i++) {
        u64 word = mix(state) % bound;
        for (int d = 0; d < 16; d++)
            bytes[17 * i + d] = "0123456789abcdef"[(word >> (60 - 4 * d)) & 15];
        bytes[17 * i + 16] = 0;
    }
    return bytes;
}

static u64 summary_text(khash_t(text) *table) {
    u64 total = 0;
    for (khiter_t k = kh_begin(table); k != kh_end(table); ++k)
        if (kh_exist(table, k)) {
            const char *key = kh_key(table, k);
            u64 first = 0, count = kh_value(table, k);
            for (int d = 0; d < 8; d++) first = (first << 8) | (u8)key[d];
            total += first * count * count;
        }
    return (u64)kh_size(table) * 0x9e3779b97f4a7c15ULL + total;
}

static u64 map_count_bytes(size_t n, size_t reps) {
    std::vector<char> keys = hex_keys(4, n, n / 2);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        khash_t(text) *table = kh_init(text);
        for (size_t i = 0; i < n; i++) {
            int absent;
            khiter_t k = kh_put(text, table, &keys[17 * i], &absent);
            if (absent) kh_value(table, k) = 1;
            else kh_value(table, k)++;
        }
        fold(result, summary_text(table));
        kh_destroy(text, table);
    }
    return result;
}

static u64 map_lookup_bytes(size_t n, size_t reps) {
    std::vector<char> keys = hex_keys(26, 2 * n, ~(u64)0);
    khash_t(text) *table = kh_init(text);
    for (size_t i = 0; i < n; i++) {
        int absent;
        khiter_t k = kh_put(text, table, &keys[17 * i], &absent);
        kh_value(table, k) = (u32)i;
    }
    for (size_t i = 0; i < n; i += 2) {
        u64 picked = 0;
        for (int d = 0; d < 8; d++) picked = (picked << 8) | (u8)keys[17 * (n + i) + d];
        memcpy(&keys[17 * (n + i)], &keys[17 * (picked % n)], 16);
    }
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 found = 0, total = 0;
        for (size_t i = n; i < 2 * n; i++) {
            khiter_t k = kh_get(text, table, &keys[17 * i]);
            if (k == kh_end(table)) continue;
            found++;
            total += kh_value(table, k);
        }
        fold(result, found * 0x9e3779b97f4a7c15ULL + total);
    }
    kh_destroy(text, table);
    return result;
}

static u64 cmp_hash_bytes(size_t n, size_t reps) {
    std::vector<u8> bytes = random_bytes(5, 64 * n);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 total = 0;
        for (size_t m = 0; m < n; m++) total += sip(&bytes[64 * m], 64);
        fold(result, total);
    }
    return result;
}

static u64 cmp_hash_word(size_t n, size_t reps) {
    std::vector<u64> words = drawn(6, n, 0);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            u8 bytes[8];
            U64TO8_LE(bytes, words[i]);
            total += sip(bytes, 8);
        }
        fold(result, total);
    }
    return result;
}

static u64 sort_u64(size_t n, size_t reps) {
    std::vector<u64> input = drawn(7, n, 0), work(n);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        std::copy(input.begin(), input.end(), work.begin());
        std::sort(work.begin(), work.end());
        u64 total = 0;
        for (size_t i = 0; i < n; i++) total += work[i] * (u64)(i + 1);
        fold(result, total);
    }
    return result;
}

static u64 sort_f64(size_t n, size_t reps) {
    std::vector<double> input(n), work(n);
    u64 state = 8;
    for (size_t i = 0; i < n; i++)
        input[i] = ((double)(mix(state) >> 11) * 0x1.0p-53 * 2.0 - 1.0) * 1.0e6;
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        std::copy(input.begin(), input.end(), work.begin());
        std::sort(work.begin(), work.end());
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            u64 word;
            memcpy(&word, &work[i], 8);
            total += word * (u64)(i + 1);
        }
        fold(result, total);
    }
    return result;
}

struct record {
    u32 key;
    u32 index;
};

static int record_compare(const void *a, const void *b) {
    const record *left = (const record *)a, *right = (const record *)b;
    if (left->key != right->key) return left->key < right->key ? -1 : 1;
    return left->index < right->index ? -1 : left->index > right->index;
}

// qsort with a comparison function, as C passes one.
static u64 sort_by_record(size_t n, size_t reps) {
    std::vector<record> input(n), work(n);
    u64 state = 9;
    for (size_t i = 0; i < n; i++) input[i] = {(u32)(mix(state) % n), (u32)i};
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        std::copy(input.begin(), input.end(), work.begin());
        qsort(work.data(), n, sizeof(record), record_compare);
        u64 total = 0;
        for (size_t i = 0; i < n; i++) total += (u64)work[i].index * (u64)(i + 1);
        fold(result, total);
    }
    return result;
}

static u64 vec_push_u64(size_t n, size_t reps) {
    u64 state = 10;
    u64 first = mix(state);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        std::vector<u64> values;
        u64 word = first;
        for (size_t i = 0; i < n; i++) {
            values.push_back(word);
            word = word * 6364136223846793005ULL + 1442695040888963407ULL;
        }
        fold(result, (u64)values.size() ^ values.back());
    }
    return result;
}

static u64 vec_append_bytes(size_t n, size_t reps) {
    std::vector<u8> chunk = random_bytes(11, 128);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        std::vector<u8> bytes;
        for (size_t i = 0; i < n; i++) {
            size_t at = i % 64;
            bytes.insert(bytes.end(), chunk.begin() + at,
                         chunk.begin() + at + 1 + (i * 7) % 64);
        }
        u64 hash = bytes.size();
        for (size_t k = bytes.size() - 64; k < bytes.size(); k++)
            hash = (hash ^ bytes[k]) * 0x100000001b3ULL;
        fold(result, hash);
    }
    return result;
}

// A plain tree of nodes in a std::vector: a name, a leaf total and a
// range of children, each branch's total summed from its children's.
struct node {
    const char *name;
    size_t leaves;
    size_t first, count;
};

static u64 tree_build(size_t n, size_t reps) {
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        std::vector<node> nodes;
        for (size_t i = 0; i < n; i++) nodes.push_back({"leaf", 1, 0, 0});
        size_t level_first = 0, level_count = n;
        while (level_count > 1) {
            size_t next_first = nodes.size();
            for (size_t at = 0; at < level_count; at += 16) {
                size_t count = std::min<size_t>(16, level_count - at);
                size_t leaves = 0;
                for (size_t c = 0; c < count; c++)
                    leaves += nodes[level_first + at + c].leaves;
                nodes.push_back({"branch", leaves, level_first + at, count});
            }
            level_first = next_first;
            level_count = nodes.size() - next_first;
        }
        u64 total = 0;
        for (size_t i = 0; i < nodes.size(); i++)
            total += (u64)nodes[i].leaves * (u64)(i + 1);
        fold(result, (u64)nodes.size() * 0x9e3779b97f4a7c15ULL + total);
    }
    return result;
}

static u64 bits_ones_u64(size_t n, size_t reps) {
    std::vector<u64> words = drawn(13, n, 0);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 total = 0;
        for (size_t i = 0; i < n; i++)
            total += __builtin_popcountll(words[i] >> (i % 64));
        fold(result, total);
    }
    return result;
}

static u64 bits_multiply_wide_u64(size_t n, size_t reps) {
    std::vector<u64> words = drawn(14, n + 1, 0);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            unsigned __int128 product = (unsigned __int128)words[i] * words[i + 1];
            total += (u64)(product >> 64) ^ (u64)product;
        }
        fold(result, total);
    }
    return result;
}

// LEB128 as the obvious loops write it.
static u64 bits_uleb128(size_t n, size_t reps) {
    std::vector<u64> words = drawn(15, n, 0);
    for (size_t i = 0; i < n; i++) words[i] >>= i % 64;
    std::vector<u8> buffer(10 * n);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        size_t at = 0;
        for (size_t i = 0; i < n; i++) {
            u64 value = words[i];
            do {
                u8 byte = value & 0x7f;
                value >>= 7;
                buffer[at++] = byte | (value ? 0x80 : 0);
            } while (value);
        }
        size_t written = at;
        at = 0;
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            u64 value = 0;
            int shift = 0;
            u8 byte;
            do {
                byte = buffer[at++];
                value |= (u64)(byte & 0x7f) << shift;
                shift += 7;
            } while (byte & 0x80);
            total += value;
        }
        fold(result, total + written);
    }
    return result;
}

static u64 bits_read_u32_big(size_t n, size_t reps) {
    std::vector<u8> bytes = random_bytes(16, 4 * n);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            u32 word;
            memcpy(&word, &bytes[4 * i], 4);
            total += __builtin_bswap32(word);
        }
        fold(result, total);
    }
    return result;
}

static u64 random_next(size_t n, size_t reps) {
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        xoshiro source = xoshiro_new(17);
        u64 total = 0;
        for (size_t i = 0; i < n; i++) total ^= xoshiro_next(source);
        fold(result, total);
    }
    return result;
}

// Fisher and Yates's shuffle over the same draws.
static u64 random_shuffle(size_t n, size_t reps) {
    std::vector<u32> values(n);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        xoshiro draws = xoshiro_new(18);
        for (size_t i = 0; i < n; i++) values[i] = (u32)i;
        for (size_t at = n; at > 1;) {
            size_t chosen = (size_t)xoshiro_below(draws, at);
            at--;
            std::swap(values[at], values[chosen]);
        }
        u64 total = 0;
        for (size_t i = 0; i < n; i++) total += (u64)values[i] * (u64)(i + 1);
        fold(result, total);
    }
    return result;
}

static double random_normal(size_t n, size_t reps) {
    double result = 0.0;
    for (size_t rep = 0; rep < reps; rep++) {
        xoshiro source = xoshiro_new(19);
        for (size_t i = 0; i < n; i++) result += xoshiro_normal(source);
    }
    return result;
}

static size_t extent_of(const std::vector<u64> &sizes, size_t i) {
    return 8 * (1 + (size_t)(sizes[i] % 8));
}

// A plain bump allocator over one malloc'd block.
static u64 arena_allocate(size_t n, size_t reps) {
    std::vector<u64> sizes = drawn(20, n, 0);
    size_t extent = 64 * n;
    u8 *backing = (u8 *)aligned_alloc(16, extent);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        size_t used = 0;
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            size_t size = extent_of(sizes, i);
            used = (used + 7) & ~(size_t)7;
            if (used + size > extent) abort();
            u8 *block = backing + used;
            used += size;
            *(volatile u8 *)block = (u8)i;
            total += *(volatile u8 *)block;
        }
        fold(result, total + used);
    }
    free(backing);
    return result;
}

// A bump allocator over a chain of malloc'd blocks, each twice the last,
// whose reset keeps the newest block, as core/zone does.
struct zone_block {
    zone_block *previous;
    size_t extent;
};

struct zone_state {
    zone_block *newest = nullptr;
    size_t used = 0;
};

static u8 *zone_allocate_bytes(zone_state &zone, size_t size) {
    size_t header = sizeof(zone_block);
    if (zone.newest) {
        size_t at = (zone.used + 7) & ~(size_t)7;
        if (at + size <= zone.newest->extent) {
            zone.used = at + size;
            return (u8 *)zone.newest + at;
        }
    }
    size_t extent = zone.newest ? 2 * zone.newest->extent : 4096;
    while (extent < header + size) extent *= 2;
    zone_block *block = (zone_block *)malloc(extent);
    if (!block) abort();
    block->previous = zone.newest;
    block->extent = extent;
    zone.newest = block;
    zone.used = header + size;
    return (u8 *)block + header;
}

static void zone_reset(zone_state &zone) {
    if (!zone.newest) return;
    zone_block *older = zone.newest->previous;
    while (older) {
        zone_block *previous = older->previous;
        free(older);
        older = previous;
    }
    zone.newest->previous = nullptr;
    zone.used = sizeof(zone_block);
}

static u64 zone_allocate(size_t n, size_t reps) {
    std::vector<u64> sizes = drawn(21, n, 0);
    zone_state zone;
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            size_t size = extent_of(sizes, i);
            u8 *block = zone_allocate_bytes(zone, size);
            *(volatile u8 *)block = (u8)i;
            total += *(volatile u8 *)block + size;
        }
        fold(result, total);
        zone_reset(zone);
    }
    if (zone.newest) free(zone.newest);
    return result;
}

// A region in C: every block malloc'd and its pointer kept in a growing
// array, all of them freed at the end.
static u64 region_allocate(size_t n, size_t reps) {
    std::vector<u64> sizes = drawn(22, n, 0);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        std::vector<u8 *> ledger;
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            size_t size = extent_of(sizes, i);
            u8 *block = (u8 *)malloc(size);
            if (!block) abort();
            ledger.push_back(block);
            *(volatile u8 *)block = (u8)i;
            total += *(volatile u8 *)block + size;
        }
        for (u8 *block : ledger) free(block);
        fold(result, total);
    }
    return result;
}

// A fixed pool of 64-byte slots with a free list threaded through the free
// slots, the C programmer's pool.
static u64 pool_allocate_free(size_t n, size_t slots, size_t reps) {
    std::vector<u64> choices = drawn(23, n, 0);
    std::vector<u8 *> blocks(slots);
    u8 *backing = (u8 *)aligned_alloc(64, 64 * slots);
    u64 result = fnv_offset;
    u64 allocations = 0;
    for (size_t rep = 0; rep < reps; rep++) {
        void *free_list = nullptr;
        for (size_t s = slots; s > 0; s--) {
            void **slot = (void **)(backing + 64 * (s - 1));
            *slot = free_list;
            free_list = slot;
        }
        size_t count = 0;
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            u64 choice = choices[i];
            if (count == 0 || (count < slots && (choice & 1) == 0)) {
                u8 *block = (u8 *)free_list;
                free_list = *(void **)free_list;
                allocations++;
                block[0] = (u8)i;
                blocks[count++] = block;
            } else {
                size_t at = (size_t)((choice >> 1) % count);
                total += blocks[at][0];
                *(void **)blocks[at] = free_list;
                free_list = blocks[at];
                blocks[at] = blocks[--count];
            }
        }
        fold(result, total + allocations);
    }
    free(backing);
    return result;
}

static u64 heap_allocate_free(size_t n, size_t window, size_t reps) {
    std::vector<u64> choices = drawn(24, n, 0);
    std::vector<u8 *> blocks(window, nullptr);
    u64 result = fnv_offset;
    for (size_t rep = 0; rep < reps; rep++) {
        u64 total = 0;
        for (size_t i = 0; i < n; i++) {
            u64 choice = choices[i];
            size_t at = (size_t)(choice % window);
            if (blocks[at]) {
                total += *(volatile u8 *)blocks[at];
                free(blocks[at]);
            }
            size_t size = 16 + (size_t)((choice >> 32) % 1009);
            u8 *block = (u8 *)malloc(size);
            if (!block) abort();
            *(volatile u8 *)block = (u8)i;
            blocks[at] = block;
        }
        for (size_t at = 0; at < window; at++)
            if (blocks[at]) {
                total += *(volatile u8 *)blocks[at];
                free(blocks[at]);
                blocks[at] = nullptr;
            }
        fold(result, total);
    }
    return result;
}


static const char *const names[] = {
    "map-count-u64", "map-lookup-u64", "map-remove-u64", "map-count-bytes",
    "cmp-hash-bytes", "cmp-hash-word", "sort-u64", "sort-f64",
    "sort-by-record", "vec-push-u64", "vec-append-bytes", "tree-build",
    "bits-ones-u64", "bits-multiply-wide-u64", "bits-uleb128",
    "bits-read-u32-big", "random-next", "random-shuffle", "random-normal",
    "arena-allocate", "zone-allocate", "region-allocate",
    "pool-allocate-free", "heap-allocate-free", "cache-clean-cacheless",
    "map-lookup-bytes"};
static const size_t operations = sizeof names / sizeof names[0];

static void run(size_t which, bool small, size_t reps) {
    size_t size = small ? 1000 : 100000;
    size_t large = small ? 1000 : 1000000;
    size_t messages = small ? 64 : 65536;
    u64 r = 0;
    switch (which) {
    case 0: r = map_count_u64(size, reps); break;
    case 1: r = map_lookup_u64(size, reps); break;
    case 2: r = map_remove_u64(size, reps); break;
    case 3: r = map_count_bytes(size, reps); break;
    case 4: r = cmp_hash_bytes(messages, reps); break;
    case 5: r = cmp_hash_word(large, reps); break;
    case 6: r = sort_u64(size, reps); break;
    case 7: r = sort_f64(size, reps); break;
    case 8: r = sort_by_record(size, reps); break;
    case 9: r = vec_push_u64(large, reps); break;
    case 10: r = vec_append_bytes(messages, reps); break;
    case 11: r = tree_build(size, reps); break;
    case 12: r = bits_ones_u64(large, reps); break;
    case 13: r = bits_multiply_wide_u64(large, reps); break;
    case 14: r = bits_uleb128(large, reps); break;
    case 15: r = bits_read_u32_big(large, reps); break;
    case 16: r = random_next(large, reps); break;
    case 17: r = random_shuffle(large, reps); break;
    case 18:
        printf("%s %.17g\n", names[which], random_normal(small ? 1000 : 200000, reps));
        return;
    case 19: r = arena_allocate(large, reps); break;
    case 20: r = zone_allocate(large, reps); break;
    case 21: r = region_allocate(size, reps); break;
    case 22: r = pool_allocate_free(large, small ? 64 : 4096, reps); break;
    case 23: r = heap_allocate_free(size, small ? 64 : 1024, reps); break;
    case 24:
        // No C library keeps caches in step portably; the operation is
        // core/cache's own range check and barrier.
        printf("%s -\n", names[which]);
        return;
    default: r = map_lookup_bytes(size, reps); break;
    }
    printf("%s %llu\n", names[which], (unsigned long long)r);
}

int main(int argc, char **argv) {
    if (argc < 2) {
        for (size_t which = 0; which < operations; which++) run(which, true, 1);
        return 0;
    }
    if (argc < 3) {
        fprintf(stderr, "usage: data [OP REPS | all REPS]\n");
        return 1;
    }
    size_t reps = (size_t)strtoull(argv[2], nullptr, 10);
    for (size_t which = 0; which < operations; which++)
        if (!strcmp(argv[1], "all") || !strcmp(argv[1], names[which])) {
            run(which, false, reps);
            if (strcmp(argv[1], "all")) return 0;
        }
    if (!strcmp(argv[1], "all")) return 0;
    fprintf(stderr, "data: no operation %s\n", argv[1]);
    return 1;
}
