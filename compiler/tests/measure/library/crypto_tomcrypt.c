/* Isolated translation unit for libtomcrypt 1.18.2 SHA-3 (D6917).
 *
 * Kept separate from crypto.c because <tomcrypt.h> and wolfSSL's wolfcrypt
 * headers define colliding macros and prototypes (byte, XMALLOC, blake2s_init,
 * blake2b_init).  Using the real <tomcrypt.h> header here ensures hash_state
 * has its exact ABI size and alignment.
 */

#include <stddef.h>
#include <stdint.h>
#include <tomcrypt.h>

void ltc_sha3_256(const uint8_t *msg, size_t len, uint8_t out[32]) {
    hash_state hs;
    sha3_256_init(&hs);
    sha3_process(&hs, msg, (unsigned long)len);
    sha3_done(&hs, out);
}

void ltc_sha3_512(const uint8_t *msg, size_t len, uint8_t out[64]) {
    hash_state hs;
    sha3_512_init(&hs);
    sha3_process(&hs, msg, (unsigned long)len);
    sha3_done(&hs, out);
}
