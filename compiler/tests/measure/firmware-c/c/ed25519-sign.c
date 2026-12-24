/*  Ed25519 signing, RFC 8032 section 7.1, TEST 2: Monocypher 4's
 *  optional Ed25519, the key pair from the seed, then the signature of
 *  the one-byte message. */
#include <string.h>
#include "bench.h"
#include "monocypher-ed25519.h"

const uint8_t seed[32] = {
    0x4c, 0xcd, 0x08, 0x9b, 0x28, 0xff, 0x96, 0xda, 0x9d, 0xb6, 0xc3, 0x46,
    0xec, 0x11, 0x4e, 0x0f, 0x5b, 0x8a, 0x31, 0x9f, 0x35, 0xab, 0xa6, 0x24,
    0xda, 0x8c, 0xf6, 0xed, 0x4f, 0xb8, 0xa6, 0xfb
};
const uint8_t message[1] = {
    0x72
};

int bench(void)
{
    uint8_t copy[32], secret[64], public[32], signature[64];
    memcpy(copy, OPAQUE(seed), 32); /* the key pair wipes its seed */
    crypto_ed25519_key_pair(secret, public, copy);
    crypto_ed25519_sign(signature, secret, OPAQUE(message), sizeof message);
    bench_digest = fnv(2166136261u, signature, 64);
    return 42;
}
