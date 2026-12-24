/*  SHA-256 over 1 KiB, byte i being (31 i + 7) mod 256: BearSSL's
 *  br_sha256. */
#include "bench.h"
#include "bearssl.h"

int bench(void)
{
    static uint8_t input[1024];
    for (size_t i = 0; i < sizeof input; i++)
        input[i] = (uint8_t)(i * 31 + 7);
    br_sha256_context context;
    br_sha256_init(&context);
    br_sha256_update(&context, OPAQUE(input), sizeof input);
    uint8_t hash[32];
    br_sha256_out(&context, hash);
    bench_digest = fnv(2166136261u, hash, 32);
    return 42;
}
