/* Reference program for the crypto part of the library (D6917).
 *
 * Each operation has a portable C reference built without hardware
 * acceleration (BearSSL 0.6, libtomcrypt 1.18.2, Monocypher 4.0.3, and
 * a scalar portable C BLAKE3 below) and, beside it as OP@openssl or
 * OP@libblake3, the hardware-accelerated library (OpenSSL 3.6.3 or
 * libblake3 1.8.5).  Inputs and FNV-1a folding match
 * compiler/tests/fixtures/runtime/measure-library-crypto/main.ldn.
 */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include <bearssl.h>
#include <blake3.h>
#include <monocypher.h>
#include <monocypher-ed25519.h>
#include <openssl/evp.h>
#include <openssl/hmac.h>
#include <tomcrypt.h>

#define FNV_OFFSET UINT64_C(0xcbf29ce484222325)
#define FNV_PRIME  UINT64_C(0x100000001b3)

static uint64_t mix(uint64_t *state) {
    *state += UINT64_C(0x9e3779b97f4a7c15);
    uint64_t z = *state;
    z = (z ^ (z >> 30)) * UINT64_C(0xbf58476d1ce4e5b9);
    z = (z ^ (z >> 27)) * UINT64_C(0x94d049bb133111eb);
    return z ^ (z >> 31);
}

static void fold_bytes(uint64_t *hash, const uint8_t *data, size_t len) {
    for (size_t i = 0; i < len; i++) {
        *hash = (*hash ^ data[i]) * FNV_PRIME;
    }
}

static void fold_sampled(uint64_t *hash, const uint8_t *data, size_t len) {
    for (size_t i = 0; i < len; i += 64) {
        *hash = (*hash ^ data[i]) * FNV_PRIME;
    }
}

static void fill_bytes(uint64_t *state, uint8_t *out, size_t len) {
    size_t i = 0;
    while (i < len) {
        uint64_t word = mix(state);
        for (size_t k = 0; k < 8 && i < len; k++, i++) {
            out[i] = (uint8_t)((word >> (k * 8)) & 0xff);
        }
    }
}

static uint8_t *make_bytes(uint64_t *state, size_t len) {
    uint8_t *buf = (uint8_t *)malloc(len);
    if (!buf) {
        fprintf(stderr, "out of memory\n");
        exit(1);
    }
    fill_bytes(state, buf, len);
    return buf;
}

/* --- Scalar portable C BLAKE3 (RFC / official spec, no SIMD) ------------ */

#define B3_CHUNK_LEN   1024
#define B3_BLOCK_LEN   64
#define B3_CHUNK_START 1u
#define B3_CHUNK_END   2u
#define B3_PARENT      4u
#define B3_ROOT        8u

static const uint32_t B3_IV[8] = {
    0x6A09E667u, 0xBB67AE85u, 0x3C6EF372u, 0xA54FF53Au,
    0x510E527Fu, 0x9B05688Cu, 0x1F83D9ABu, 0x5BE0CD19u,
};

static const uint8_t B3_MSG_SCHEDULE[7][16] = {
    {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15},
    {2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8},
    {3, 4, 10, 12, 13, 2, 7, 14, 6, 5, 9, 0, 11, 15, 8, 1},
    {10, 7, 12, 9, 14, 3, 13, 15, 4, 0, 11, 2, 5, 8, 1, 6},
    {12, 13, 9, 11, 15, 10, 14, 8, 7, 2, 5, 3, 0, 1, 6, 4},
    {9, 14, 11, 5, 8, 12, 15, 1, 13, 3, 0, 10, 2, 6, 4, 7},
    {11, 15, 5, 0, 1, 9, 8, 6, 14, 10, 2, 12, 3, 4, 7, 13},
};

static inline uint32_t rotr32(uint32_t x, unsigned n) {
    return (x >> n) | (x << (32 - n));
}

static inline uint32_t load_le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8)
         | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static inline void store_le32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xff);
    p[1] = (uint8_t)((v >> 8) & 0xff);
    p[2] = (uint8_t)((v >> 16) & 0xff);
    p[3] = (uint8_t)((v >> 24) & 0xff);
}

static inline void b3_g(uint32_t s[16], size_t a, size_t b, size_t c, size_t d,
                        uint32_t mx, uint32_t my) {
    s[a] = s[a] + s[b] + mx;
    s[d] = rotr32(s[d] ^ s[a], 16);
    s[c] = s[c] + s[d];
    s[b] = rotr32(s[b] ^ s[c], 12);
    s[a] = s[a] + s[b] + my;
    s[d] = rotr32(s[d] ^ s[a], 8);
    s[c] = s[c] + s[d];
    s[b] = rotr32(s[b] ^ s[c], 7);
}

static void b3_compress(const uint32_t cv[8], const uint32_t m[16],
                        uint64_t counter, uint32_t block_len, uint32_t flags,
                        uint32_t out[16]) {
    uint32_t s[16] = {
        cv[0], cv[1], cv[2], cv[3], cv[4], cv[5], cv[6], cv[7],
        B3_IV[0], B3_IV[1], B3_IV[2], B3_IV[3],
        (uint32_t)counter, (uint32_t)(counter >> 32), block_len, flags,
    };
    for (int r = 0; r < 7; r++) {
        const uint8_t *sch = B3_MSG_SCHEDULE[r];
        b3_g(s, 0, 4,  8, 12, m[sch[ 0]], m[sch[ 1]]);
        b3_g(s, 1, 5,  9, 13, m[sch[ 2]], m[sch[ 3]]);
        b3_g(s, 2, 6, 10, 14, m[sch[ 4]], m[sch[ 5]]);
        b3_g(s, 3, 7, 11, 15, m[sch[ 6]], m[sch[ 7]]);
        b3_g(s, 0, 5, 10, 15, m[sch[ 8]], m[sch[ 9]]);
        b3_g(s, 1, 6, 11, 12, m[sch[10]], m[sch[11]]);
        b3_g(s, 2, 7,  8, 13, m[sch[12]], m[sch[13]]);
        b3_g(s, 3, 4,  9, 14, m[sch[14]], m[sch[15]]);
    }
    for (int i = 0; i < 8; i++) {
        out[i]     = s[i] ^ s[i + 8];
        out[i + 8] = s[i + 8] ^ cv[i];
    }
}

typedef struct {
    uint32_t cv[8];
    uint64_t chunk_counter;
    uint8_t  buf[B3_BLOCK_LEN];
    uint8_t  buf_len;
    uint8_t  blocks_compressed;
    uint32_t cv_stack[54][8];
    uint8_t  cv_stack_len;
} b3_portable_state;

static void b3_portable_init(b3_portable_state *st) {
    memcpy(st->cv, B3_IV, sizeof(B3_IV));
    st->chunk_counter = 0;
    st->buf_len = 0;
    st->blocks_compressed = 0;
    st->cv_stack_len = 0;
}

static void b3_portable_push_cv(b3_portable_state *st, uint32_t new_cv[8],
                                uint64_t total_chunks) {
    uint32_t out[16];
    uint32_t words[16];
    while ((total_chunks & 1u) == 0) {
        st->cv_stack_len--;
        memcpy(words, st->cv_stack[st->cv_stack_len], 32);
        memcpy(words + 8, new_cv, 32);
        b3_compress(B3_IV, words, 0, B3_BLOCK_LEN, B3_PARENT, out);
        memcpy(new_cv, out, 32);
        total_chunks >>= 1;
    }
    memcpy(st->cv_stack[st->cv_stack_len], new_cv, 32);
    st->cv_stack_len++;
}

static void b3_portable_update(b3_portable_state *st, const uint8_t *input, size_t len) {
    uint32_t words[16];
    uint32_t out[16];
    while (len > 0) {
        if ((size_t)st->blocks_compressed * B3_BLOCK_LEN + st->buf_len == B3_CHUNK_LEN) {
            for (int i = 0; i < 16; i++) words[i] = load_le32(st->buf + i * 4);
            uint32_t flags = B3_CHUNK_END | (st->blocks_compressed == 0 ? B3_CHUNK_START : 0);
            b3_compress(st->cv, words, st->chunk_counter, B3_BLOCK_LEN, flags, out);
            uint32_t chunk_cv[8];
            memcpy(chunk_cv, out, 32);
            uint64_t total = st->chunk_counter + 1;
            b3_portable_push_cv(st, chunk_cv, total);
            memcpy(st->cv, B3_IV, sizeof(B3_IV));
            st->chunk_counter = total;
            st->buf_len = 0;
            st->blocks_compressed = 0;
        }
        if (st->buf_len == B3_BLOCK_LEN) {
            for (int i = 0; i < 16; i++) words[i] = load_le32(st->buf + i * 4);
            uint32_t flags = (st->blocks_compressed == 0 ? B3_CHUNK_START : 0);
            b3_compress(st->cv, words, st->chunk_counter, B3_BLOCK_LEN, flags, out);
            memcpy(st->cv, out, 32);
            st->buf_len = 0;
            st->blocks_compressed++;
        }
        size_t take = B3_BLOCK_LEN - st->buf_len;
        if (take > len) take = len;
        memcpy(st->buf + st->buf_len, input, take);
        st->buf_len += (uint8_t)take;
        input += take;
        len -= take;
    }
}

static void b3_portable_finalize(const b3_portable_state *st, uint8_t digest[32]) {
    uint8_t block[B3_BLOCK_LEN];
    memset(block, 0, sizeof(block));
    memcpy(block, st->buf, st->buf_len);
    uint32_t words[16];
    for (int i = 0; i < 16; i++) words[i] = load_le32(block + i * 4);
    uint32_t flags = B3_CHUNK_END | (st->blocks_compressed == 0 ? B3_CHUNK_START : 0);
    uint32_t out[16];
    if (st->cv_stack_len == 0) {
        b3_compress(st->cv, words, st->chunk_counter, st->buf_len, flags | B3_ROOT, out);
    } else {
        b3_compress(st->cv, words, st->chunk_counter, st->buf_len, flags, out);
        uint32_t cur[8];
        memcpy(cur, out, 32);
        for (int i = (int)st->cv_stack_len - 1; i >= 0; i--) {
            memcpy(words, st->cv_stack[i], 32);
            memcpy(words + 8, cur, 32);
            uint32_t pflags = B3_PARENT | (i == 0 ? B3_ROOT : 0);
            b3_compress(B3_IV, words, 0, B3_BLOCK_LEN, pflags, out);
            memcpy(cur, out, 32);
        }
    }
    for (int i = 0; i < 8; i++) store_le32(digest + i * 4, out[i]);
}

/* --- Operations ---------------------------------------------------------- */

static uint64_t op_sha2_256(size_t size, size_t reps, int accel) {
    uint64_t st = 1;
    uint8_t *msg = make_bytes(&st, size);
    uint8_t digest[32];
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            br_sha256_context ctx;
            br_sha256_init(&ctx);
            br_sha256_update(&ctx, msg, size);
            br_sha256_out(&ctx, digest);
            fold_bytes(&hash, digest, 32);
        }
    } else {
        EVP_MD_CTX *ctx = EVP_MD_CTX_new();
        const EVP_MD *md = EVP_sha256();
        unsigned int dlen = 0;
        for (size_t r = 0; r < reps; r++) {
            EVP_DigestInit_ex(ctx, md, NULL);
            EVP_DigestUpdate(ctx, msg, size);
            EVP_DigestFinal_ex(ctx, digest, &dlen);
            fold_bytes(&hash, digest, 32);
        }
        EVP_MD_CTX_free(ctx);
    }
    free(msg);
    return hash;
}

static uint64_t op_sha2_512(size_t size, size_t reps, int accel) {
    uint64_t st = 2;
    uint8_t *msg = make_bytes(&st, size);
    uint8_t digest[64];
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            br_sha512_context ctx;
            br_sha512_init(&ctx);
            br_sha512_update(&ctx, msg, size);
            br_sha512_out(&ctx, digest);
            fold_bytes(&hash, digest, 64);
        }
    } else {
        EVP_MD_CTX *ctx = EVP_MD_CTX_new();
        const EVP_MD *md = EVP_sha512();
        unsigned int dlen = 0;
        for (size_t r = 0; r < reps; r++) {
            EVP_DigestInit_ex(ctx, md, NULL);
            EVP_DigestUpdate(ctx, msg, size);
            EVP_DigestFinal_ex(ctx, digest, &dlen);
            fold_bytes(&hash, digest, 64);
        }
        EVP_MD_CTX_free(ctx);
    }
    free(msg);
    return hash;
}

static uint64_t op_sha3_256(size_t size, size_t reps, int accel) {
    uint64_t st = 3;
    uint8_t *msg = make_bytes(&st, size);
    uint8_t digest[32];
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            hash_state hs;
            sha3_256_init(&hs);
            sha3_process(&hs, msg, (unsigned long)size);
            sha3_done(&hs, digest);
            fold_bytes(&hash, digest, 32);
        }
    } else {
        EVP_MD_CTX *ctx = EVP_MD_CTX_new();
        const EVP_MD *md = EVP_sha3_256();
        unsigned int dlen = 0;
        for (size_t r = 0; r < reps; r++) {
            EVP_DigestInit_ex(ctx, md, NULL);
            EVP_DigestUpdate(ctx, msg, size);
            EVP_DigestFinal_ex(ctx, digest, &dlen);
            fold_bytes(&hash, digest, 32);
        }
        EVP_MD_CTX_free(ctx);
    }
    free(msg);
    return hash;
}

static uint64_t op_sha3_512(size_t size, size_t reps, int accel) {
    uint64_t st = 4;
    uint8_t *msg = make_bytes(&st, size);
    uint8_t digest[64];
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            hash_state hs;
            sha3_512_init(&hs);
            sha3_process(&hs, msg, (unsigned long)size);
            sha3_done(&hs, digest);
            fold_bytes(&hash, digest, 64);
        }
    } else {
        EVP_MD_CTX *ctx = EVP_MD_CTX_new();
        const EVP_MD *md = EVP_sha3_512();
        unsigned int dlen = 0;
        for (size_t r = 0; r < reps; r++) {
            EVP_DigestInit_ex(ctx, md, NULL);
            EVP_DigestUpdate(ctx, msg, size);
            EVP_DigestFinal_ex(ctx, digest, &dlen);
            fold_bytes(&hash, digest, 64);
        }
        EVP_MD_CTX_free(ctx);
    }
    free(msg);
    return hash;
}

static uint64_t op_blake3(size_t size, size_t reps, int accel) {
    uint64_t st = 5;
    uint8_t *msg = make_bytes(&st, size);
    uint8_t digest[32];
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            b3_portable_state b3;
            b3_portable_init(&b3);
            b3_portable_update(&b3, msg, size);
            b3_portable_finalize(&b3, digest);
            fold_bytes(&hash, digest, 32);
        }
    } else {
        for (size_t r = 0; r < reps; r++) {
            blake3_hasher hasher;
            blake3_hasher_init(&hasher);
            blake3_hasher_update(&hasher, msg, size);
            blake3_hasher_finalize(&hasher, digest, 32);
            fold_bytes(&hash, digest, 32);
        }
    }
    free(msg);
    return hash;
}

static uint64_t op_hmac_256(size_t size, size_t reps, int accel) {
    uint64_t st = 6;
    uint8_t key[32];
    fill_bytes(&st, key, 32);
    uint8_t *msg = make_bytes(&st, size);
    uint8_t mac[32];
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            br_hmac_key_context kc;
            br_hmac_context ctx;
            br_hmac_key_init(&kc, &br_sha256_vtable, key, 32);
            br_hmac_init(&ctx, &kc, 0);
            br_hmac_update(&ctx, msg, size);
            br_hmac_out(&ctx, mac);
            fold_bytes(&hash, mac, 32);
        }
    } else {
        unsigned int mlen = 0;
        for (size_t r = 0; r < reps; r++) {
            HMAC(EVP_sha256(), key, 32, msg, size, mac, &mlen);
            fold_bytes(&hash, mac, 32);
        }
    }
    free(msg);
    return hash;
}

static uint64_t op_hmac_512(size_t size, size_t reps, int accel) {
    uint64_t st = 7;
    uint8_t key[64];
    fill_bytes(&st, key, 64);
    uint8_t *msg = make_bytes(&st, size);
    uint8_t mac[64];
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            br_hmac_key_context kc;
            br_hmac_context ctx;
            br_hmac_key_init(&kc, &br_sha512_vtable, key, 64);
            br_hmac_init(&ctx, &kc, 0);
            br_hmac_update(&ctx, msg, size);
            br_hmac_out(&ctx, mac);
            fold_bytes(&hash, mac, 64);
        }
    } else {
        unsigned int mlen = 0;
        for (size_t r = 0; r < reps; r++) {
            HMAC(EVP_sha512(), key, 64, msg, size, mac, &mlen);
            fold_bytes(&hash, mac, 64);
        }
    }
    free(msg);
    return hash;
}

static uint64_t op_chacha_seal(size_t size, size_t reps, int accel) {
    uint64_t st = 8;
    uint8_t key[32], nonce[12], aad[64], tag[16];
    fill_bytes(&st, key, 32);
    fill_bytes(&st, nonce, 12);
    fill_bytes(&st, aad, 64);
    uint8_t *plain = make_bytes(&st, size);
    uint8_t *cipher = (uint8_t *)malloc(size);
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            memcpy(cipher, plain, size);
            br_poly1305_ctmul_run(key, nonce, cipher, size, aad, 64, tag,
                                  br_chacha20_ct_run, 1);
            fold_bytes(&hash, tag, 16);
            fold_sampled(&hash, cipher, size);
        }
    } else {
        EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
        int outl = 0;
        for (size_t r = 0; r < reps; r++) {
            EVP_EncryptInit_ex(ctx, EVP_chacha20_poly1305(), NULL, NULL, NULL);
            EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_AEAD_SET_IVLEN, 12, NULL);
            EVP_EncryptInit_ex(ctx, NULL, NULL, key, nonce);
            EVP_EncryptUpdate(ctx, NULL, &outl, aad, 64);
            EVP_EncryptUpdate(ctx, cipher, &outl, plain, (int)size);
            EVP_EncryptFinal_ex(ctx, cipher + outl, &outl);
            EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_AEAD_GET_TAG, 16, tag);
            fold_bytes(&hash, tag, 16);
            fold_sampled(&hash, cipher, size);
        }
        EVP_CIPHER_CTX_free(ctx);
    }
    free(plain);
    free(cipher);
    return hash;
}

static uint64_t op_chacha_open(size_t size, size_t reps, int accel) {
    uint64_t st = 9;
    uint8_t key[32], nonce[12], aad[64], tag[16];
    fill_bytes(&st, key, 32);
    fill_bytes(&st, nonce, 12);
    fill_bytes(&st, aad, 64);
    uint8_t *plain = make_bytes(&st, size);
    uint8_t *cipher = (uint8_t *)malloc(size);
    uint8_t *out = (uint8_t *)malloc(size);
    memcpy(cipher, plain, size);
    br_poly1305_ctmul_run(key, nonce, cipher, size, aad, 64, tag,
                          br_chacha20_ct_run, 1);
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        uint8_t check[16];
        for (size_t r = 0; r < reps; r++) {
            memcpy(out, cipher, size);
            br_poly1305_ctmul_run(key, nonce, out, size, aad, 64, check,
                                  br_chacha20_ct_run, 0);
            uint8_t diff = 0;
            for (int i = 0; i < 16; i++) diff |= (uint8_t)(check[i] ^ tag[i]);
            uint8_t flag = (diff == 0) ? 1 : 0;
            fold_bytes(&hash, &flag, 1);
            fold_sampled(&hash, out, size);
        }
    } else {
        EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
        int outl = 0;
        for (size_t r = 0; r < reps; r++) {
            EVP_DecryptInit_ex(ctx, EVP_chacha20_poly1305(), NULL, NULL, NULL);
            EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_AEAD_SET_IVLEN, 12, NULL);
            EVP_DecryptInit_ex(ctx, NULL, NULL, key, nonce);
            EVP_DecryptUpdate(ctx, NULL, &outl, aad, 64);
            EVP_DecryptUpdate(ctx, out, &outl, cipher, (int)size);
            EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_AEAD_SET_TAG, 16, tag);
            int ok = EVP_DecryptFinal_ex(ctx, out + outl, &outl) > 0;
            uint8_t flag = ok ? 1 : 0;
            fold_bytes(&hash, &flag, 1);
            fold_sampled(&hash, out, size);
        }
        EVP_CIPHER_CTX_free(ctx);
    }
    free(plain);
    free(cipher);
    free(out);
    return hash;
}

static uint64_t op_gcm_seal(uint64_t seed, size_t key_len, size_t size,
                            size_t reps, int accel) {
    uint64_t st = seed;
    uint8_t key[32], nonce[12], aad[64], tag[16];
    fill_bytes(&st, key, key_len);
    fill_bytes(&st, nonce, 12);
    fill_bytes(&st, aad, 64);
    uint8_t *plain = make_bytes(&st, size);
    uint8_t *cipher = (uint8_t *)malloc(size);
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            br_aes_ct64_ctr_keys bc;
            br_gcm_context gc;
            br_aes_ct64_ctr_init(&bc, key, key_len);
            br_gcm_init(&gc, &bc.vtable, br_ghash_ctmul64);
            br_gcm_reset(&gc, nonce, 12);
            br_gcm_aad_inject(&gc, aad, 64);
            br_gcm_flip(&gc);
            memcpy(cipher, plain, size);
            br_gcm_run(&gc, 1, cipher, size);
            br_gcm_get_tag(&gc, tag);
            fold_bytes(&hash, tag, 16);
            fold_sampled(&hash, cipher, size);
        }
    } else {
        EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
        const EVP_CIPHER *c = (key_len == 16) ? EVP_aes_128_gcm() : EVP_aes_256_gcm();
        int outl = 0;
        for (size_t r = 0; r < reps; r++) {
            EVP_EncryptInit_ex(ctx, c, NULL, NULL, NULL);
            EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_IVLEN, 12, NULL);
            EVP_EncryptInit_ex(ctx, NULL, NULL, key, nonce);
            EVP_EncryptUpdate(ctx, NULL, &outl, aad, 64);
            EVP_EncryptUpdate(ctx, cipher, &outl, plain, (int)size);
            EVP_EncryptFinal_ex(ctx, cipher + outl, &outl);
            EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_GET_TAG, 16, tag);
            fold_bytes(&hash, tag, 16);
            fold_sampled(&hash, cipher, size);
        }
        EVP_CIPHER_CTX_free(ctx);
    }
    free(plain);
    free(cipher);
    return hash;
}

static uint64_t op_gcm_open_128(size_t size, size_t reps, int accel) {
    uint64_t st = 11;
    uint8_t key[16], nonce[12], aad[64], tag[16];
    fill_bytes(&st, key, 16);
    fill_bytes(&st, nonce, 12);
    fill_bytes(&st, aad, 64);
    uint8_t *plain = make_bytes(&st, size);
    uint8_t *cipher = (uint8_t *)malloc(size);
    uint8_t *out = (uint8_t *)malloc(size);
    {
        br_aes_ct64_ctr_keys bc;
        br_gcm_context gc;
        br_aes_ct64_ctr_init(&bc, key, 16);
        br_gcm_init(&gc, &bc.vtable, br_ghash_ctmul64);
        br_gcm_reset(&gc, nonce, 12);
        br_gcm_aad_inject(&gc, aad, 64);
        br_gcm_flip(&gc);
        memcpy(cipher, plain, size);
        br_gcm_run(&gc, 1, cipher, size);
        br_gcm_get_tag(&gc, tag);
    }
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            br_aes_ct64_ctr_keys bc;
            br_gcm_context gc;
            br_aes_ct64_ctr_init(&bc, key, 16);
            br_gcm_init(&gc, &bc.vtable, br_ghash_ctmul64);
            br_gcm_reset(&gc, nonce, 12);
            br_gcm_aad_inject(&gc, aad, 64);
            br_gcm_flip(&gc);
            memcpy(out, cipher, size);
            br_gcm_run(&gc, 0, out, size);
            uint8_t flag = br_gcm_check_tag(&gc, tag) ? 1 : 0;
            fold_bytes(&hash, &flag, 1);
            fold_sampled(&hash, out, size);
        }
    } else {
        EVP_CIPHER_CTX *ctx = EVP_CIPHER_CTX_new();
        int outl = 0;
        for (size_t r = 0; r < reps; r++) {
            EVP_DecryptInit_ex(ctx, EVP_aes_128_gcm(), NULL, NULL, NULL);
            EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_IVLEN, 12, NULL);
            EVP_DecryptInit_ex(ctx, NULL, NULL, key, nonce);
            EVP_DecryptUpdate(ctx, NULL, &outl, aad, 64);
            EVP_DecryptUpdate(ctx, out, &outl, cipher, (int)size);
            EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_GCM_SET_TAG, 16, tag);
            int ok = EVP_DecryptFinal_ex(ctx, out + outl, &outl) > 0;
            uint8_t flag = ok ? 1 : 0;
            fold_bytes(&hash, &flag, 1);
            fold_sampled(&hash, out, size);
        }
        EVP_CIPHER_CTX_free(ctx);
    }
    free(plain);
    free(cipher);
    free(out);
    return hash;
}

static uint64_t op_x25519(size_t count, size_t reps, int accel) {
    uint64_t st = 13;
    uint8_t scalars[16][32];
    uint8_t peers[16][32];
    for (size_t i = 0; i < count; i++) {
        uint8_t peer_priv[32];
        fill_bytes(&st, scalars[i], 32);
        fill_bytes(&st, peer_priv, 32);
        crypto_x25519_public_key(peers[i], peer_priv);
    }
    uint8_t shared[32];
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            for (size_t i = 0; i < count; i++) {
                crypto_x25519(shared, scalars[i], peers[i]);
                uint8_t nz = 0;
                for (int k = 0; k < 32; k++) nz |= shared[k];
                uint8_t flag = nz ? 1 : 0;
                fold_bytes(&hash, &flag, 1);
                fold_bytes(&hash, shared, 32);
            }
        }
    } else {
        for (size_t r = 0; r < reps; r++) {
            for (size_t i = 0; i < count; i++) {
                EVP_PKEY *priv = EVP_PKEY_new_raw_private_key(EVP_PKEY_X25519, NULL, scalars[i], 32);
                EVP_PKEY *pub  = EVP_PKEY_new_raw_public_key(EVP_PKEY_X25519, NULL, peers[i], 32);
                EVP_PKEY_CTX *ctx = EVP_PKEY_CTX_new(priv, NULL);
                size_t slen = 32;
                int ok = EVP_PKEY_derive_init(ctx) > 0
                      && EVP_PKEY_derive_set_peer(ctx, pub) > 0
                      && EVP_PKEY_derive(ctx, shared, &slen) > 0;
                uint8_t flag = ok ? 1 : 0;
                fold_bytes(&hash, &flag, 1);
                fold_bytes(&hash, shared, 32);
                EVP_PKEY_CTX_free(ctx);
                EVP_PKEY_free(pub);
                EVP_PKEY_free(priv);
            }
        }
    }
    return hash;
}

static uint64_t op_ed_sign(size_t count, size_t reps, int accel) {
    uint64_t st = 14;
    uint8_t seeds[16][32];
    uint8_t msg[256];
    for (size_t i = 0; i < count; i++) fill_bytes(&st, seeds[i], 32);
    fill_bytes(&st, msg, 256);
    uint8_t sig[64];
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            for (size_t i = 0; i < count; i++) {
                uint8_t seed_copy[32], sk[64], pk[32];
                memcpy(seed_copy, seeds[i], 32);
                crypto_ed25519_key_pair(sk, pk, seed_copy);
                crypto_ed25519_sign(sig, sk, msg, 256);
                fold_bytes(&hash, sig, 64);
            }
        }
    } else {
        EVP_MD_CTX *ctx = EVP_MD_CTX_new();
        for (size_t r = 0; r < reps; r++) {
            for (size_t i = 0; i < count; i++) {
                EVP_PKEY *pkey = EVP_PKEY_new_raw_private_key(EVP_PKEY_ED25519, NULL, seeds[i], 32);
                size_t slen = 64;
                EVP_MD_CTX_reset(ctx);
                EVP_DigestSignInit(ctx, NULL, NULL, NULL, pkey);
                EVP_DigestSign(ctx, sig, &slen, msg, 256);
                fold_bytes(&hash, sig, 64);
                EVP_PKEY_free(pkey);
            }
        }
        EVP_MD_CTX_free(ctx);
    }
    return hash;
}

static uint64_t op_ed_verify(size_t count, size_t reps, int accel) {
    uint64_t st = 15;
    uint8_t seeds[16][32], keys[16][32], sigs[16][64], msg[256];
    for (size_t i = 0; i < count; i++) fill_bytes(&st, seeds[i], 32);
    fill_bytes(&st, msg, 256);
    for (size_t i = 0; i < count; i++) {
        uint8_t seed_copy[32], sk[64];
        memcpy(seed_copy, seeds[i], 32);
        crypto_ed25519_key_pair(sk, keys[i], seed_copy);
        crypto_ed25519_sign(sigs[i], sk, msg, 256);
    }
    uint64_t hash = FNV_OFFSET;
    if (!accel) {
        for (size_t r = 0; r < reps; r++) {
            for (size_t i = 0; i < count; i++) {
                int ok = crypto_ed25519_check(sigs[i], keys[i], msg, 256) == 0;
                uint8_t flag = ok ? 1 : 0;
                fold_bytes(&hash, &flag, 1);
            }
        }
    } else {
        EVP_MD_CTX *ctx = EVP_MD_CTX_new();
        for (size_t r = 0; r < reps; r++) {
            for (size_t i = 0; i < count; i++) {
                EVP_PKEY *pkey = EVP_PKEY_new_raw_public_key(EVP_PKEY_ED25519, NULL, keys[i], 32);
                EVP_MD_CTX_reset(ctx);
                EVP_DigestVerifyInit(ctx, NULL, NULL, NULL, pkey);
                int ok = EVP_DigestVerify(ctx, sigs[i], 64, msg, 256) == 1;
                uint8_t flag = ok ? 1 : 0;
                fold_bytes(&hash, &flag, 1);
                EVP_PKEY_free(pkey);
            }
        }
        EVP_MD_CTX_free(ctx);
    }
    return hash;
}

typedef struct {
    const char *name;
    int kind;
    int accel;
} op_entry;

static const op_entry OPS[] = {
    {"sha2-256",               0, 0},
    {"sha2-256@openssl",       0, 1},
    {"sha2-512",               1, 0},
    {"sha2-512@openssl",       1, 1},
    {"sha3-256",               2, 0},
    {"sha3-256@openssl",       2, 1},
    {"sha3-512",               3, 0},
    {"sha3-512@openssl",       3, 1},
    {"blake3-hash",            4, 0},
    {"blake3-hash@libblake3",  4, 1},
    {"hmac-sha256",            5, 0},
    {"hmac-sha256@openssl",    5, 1},
    {"hmac-sha512",            6, 0},
    {"hmac-sha512@openssl",    6, 1},
    {"chacha-seal",            7, 0},
    {"chacha-seal@openssl",    7, 1},
    {"chacha-open",            8, 0},
    {"chacha-open@openssl",    8, 1},
    {"gcm-seal-128",           9, 0},
    {"gcm-seal-128@openssl",   9, 1},
    {"gcm-open-128",          10, 0},
    {"gcm-open-128@openssl",  10, 1},
    {"gcm-seal-256",          11, 0},
    {"gcm-seal-256@openssl",  11, 1},
    {"curve25519-x25519",     12, 0},
    {"curve25519-x25519@openssl", 12, 1},
    {"curve25519-ed-sign",    13, 0},
    {"curve25519-ed-sign@openssl", 13, 1},
    {"curve25519-ed-verify",  14, 0},
    {"curve25519-ed-verify@openssl", 14, 1},
};

static uint64_t run_one(int kind, int accel, int small, size_t reps) {
    size_t size = small ? 256 : 65536;
    size_t count = small ? 1 : 16;
    switch (kind) {
        case  0: return op_sha2_256(size, reps, accel);
        case  1: return op_sha2_512(size, reps, accel);
        case  2: return op_sha3_256(size, reps, accel);
        case  3: return op_sha3_512(size, reps, accel);
        case  4: return op_blake3(size, reps, accel);
        case  5: return op_hmac_256(size, reps, accel);
        case  6: return op_hmac_512(size, reps, accel);
        case  7: return op_chacha_seal(size, reps, accel);
        case  8: return op_chacha_open(size, reps, accel);
        case  9: return op_gcm_seal(10, 16, size, reps, accel);
        case 10: return op_gcm_open_128(size, reps, accel);
        case 11: return op_gcm_seal(12, 32, size, reps, accel);
        case 12: return op_x25519(count, reps, accel);
        case 13: return op_ed_sign(count, reps, accel);
        case 14: return op_ed_verify(count, reps, accel);
        default: return 0;
    }
}

int main(int argc, char **argv) {
    size_t n_ops = sizeof(OPS) / sizeof(OPS[0]);
    if (argc == 1) {
        for (size_t i = 0; i < n_ops; i++) {
            if (OPS[i].accel) continue;
            uint64_t h = run_one(OPS[i].kind, 0, 1, 1);
            printf("%s %llu\n", OPS[i].name, (unsigned long long)h);
        }
        return 0;
    }
    if (argc != 3) {
        fprintf(stderr, "usage: crypto [OP REPS | all REPS]\n");
        return 1;
    }
    const char *op = argv[1];
    size_t reps = (size_t)strtoull(argv[2], NULL, 10);
    if (strcmp(op, "all") == 0) {
        for (size_t i = 0; i < n_ops; i++) {
            if (OPS[i].accel) continue;
            uint64_t h = run_one(OPS[i].kind, 0, 0, reps);
            printf("%s %llu\n", OPS[i].name, (unsigned long long)h);
        }
        return 0;
    }
    for (size_t i = 0; i < n_ops; i++) {
        if (strcmp(op, OPS[i].name) == 0) {
            uint64_t h = run_one(OPS[i].kind, OPS[i].accel, 0, reps);
            printf("%s %llu\n", OPS[i].name, (unsigned long long)h);
            return 0;
        }
    }
    fprintf(stderr, "unknown operation: %s\n", op);
    return 1;
}
