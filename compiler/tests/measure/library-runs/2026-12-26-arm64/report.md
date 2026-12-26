# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (79b2d36c), built from 79b2d36c97f2f7c4411f6095c86bbf964b38cdfb

Geometric means of positive primary ratios by part

| part | unknown |
|---|---:|
| compression | 1.37× |
| corpora | 1.09× |
| crypto | 2.80× |
| data | 2.20× |
| images | 1.56× |
| linalg | 2.08× |
| methods | 0.94× |
| numbers | 2.30× |
| numerics | 3.12× |
| regex | 1.29× |
| scripts | 0.91× |
| sql | 1.04× |
| text | 1.37× |
| tls | 1.85× |
| wire | 1.65× |
| x509 | 0.46× |

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| compression | `deflate-stored` | decode a 1 MiB server log in stored DEFLATE blocks of up to 65,535 bytes | 197 | zlib inflate raw | 63.2 | 3.11 |
| compression | `crc32` | CRC-32 over the 1 MiB server log | 282 | zlib crc32 | 141 | 2.00 |
| compression | `gzip-small` | decode one gzip member holding at least 256 bytes of whole server-log lines | 1.22 | zlib inflate gzip | 0.803 | 1.52 |
| compression | `deflate-decode` | decode the 1 MiB server log from raw fixed Huffman DEFLATE | 3,269 | zlib inflate raw | 2,429 | 1.35 |
| compression | `deflate-encode` | encode the 1 MiB server log to raw fixed Huffman DEFLATE, check the last round trip | 6,099 | zlib deflateInit2 level 1 Z_FIXED | 5,092 | 1.20 |
| compression | `adler32` | Adler-32 over the 1 MiB server log | 118 | zlib adler32 | 271 | 0.43 |
| corpora | `inflate-xml@libdeflate` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 4,622 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 1,512 | 3.06 |
| corpora | `inflate-dickens@libdeflate` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 23,700 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 8,055 | 2.94 |
| corpora | `inflate-x-ray@libdeflate` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 33,372 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 13,376 | 2.50 |
| corpora | `inflate-dickens@zlibng` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 23,700 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 11,672 | 2.03 |
| corpora | `inflate-xml@zlibng` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 4,622 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 2,375 | 1.95 |
| corpora | `inflate-x-ray@zlibng` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 33,372 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 18,167 | 1.84 |
| corpora | `inflate-x-ray@miniz` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 33,372 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 21,911 | 1.52 |
| corpora | `inflate-x-ray` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 33,372 | zlib 1.3.2 inflate raw | 25,472 | 1.31 |
| corpora | `deflate-xml` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 20,286 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 16,083 | 1.26 |
| corpora | `inflate-dickens@miniz` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 23,700 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 19,127 | 1.24 |
| corpora | `inflate-dickens` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 23,700 | zlib 1.3.2 inflate raw | 19,494 | 1.22 |
| corpora | `inflate-xml@miniz` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 4,622 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 3,977 | 1.16 |
| corpora | `inflate-xml` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 4,622 | zlib 1.3.2 inflate raw | 4,011 | 1.15 |
| corpora | `deflate-dickens` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 84,810 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 75,873 | 1.12 |
| corpora | `deflate-dickens@miniz` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 84,810 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 78,054 | 1.09 |
| corpora | `deflate-xml@miniz` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 20,286 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 22,231 | 0.91 |
| corpora | `deflate-x-ray@miniz` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 64,169 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 94,683 | 0.68 |
| corpora | `deflate-x-ray` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 64,169 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 98,964 | 0.65 |
| crypto | `blake3-hash@libblake3` | BLAKE3 of 64 KiB (65,536 bytes) | 561 | libblake3 1.8.5 blake3_hasher (SIMD-accelerated) | 32.5 | 17.27 |
| crypto | `sha3-256@wolfssl` | SHA3-256 of 64 KiB (65,536 bytes) | 974 | wolfSSL 5.9.1 wc_Sha3_256 (accelerated) | 70.9 | 13.73 |
| crypto | `sha3-512@wolfssl` | SHA3-512 of 64 KiB (65,536 bytes) | 1,726 | wolfSSL 5.9.1 wc_Sha3_512 (accelerated) | 135 | 12.75 |
| crypto | `blake3-hash` | BLAKE3 of 64 KiB (65,536 bytes) | 561 | portable C BLAKE3 (scalar compression, no SIMD) | 69.2 | 8.11 |
| crypto | `sha3-256` | SHA3-256 of 64 KiB (65,536 bytes) | 974 | libtomcrypt 1.18.2 sha3_256 (portable C) | 157 | 6.18 |
| crypto | `sha3-512` | SHA3-512 of 64 KiB (65,536 bytes) | 1,726 | libtomcrypt 1.18.2 sha3_512 (portable C) | 294 | 5.88 |
| crypto | `curve25519-ed-sign@wolfssl` | 16 Ed25519 signatures over a 256-byte message | 3,434 | wolfSSL 5.9.1 wc_ed25519_sign_msg (accelerated) | 591 | 5.81 |
| crypto | `curve25519-ed-sign` | 16 Ed25519 signatures over a 256-byte message | 3,434 | Monocypher 4.0.3 crypto_ed25519_key_pair + crypto_ed25519_sign (portable C) | 679 | 5.05 |
| crypto | `curve25519-ed-verify@wolfssl` | 16 Ed25519 verifications over a 256-byte message | 2,941 | wolfSSL 5.9.1 wc_ed25519_verify_msg (accelerated) | 679 | 4.33 |
| crypto | `sha2-512@wolfssl` | SHA-512 of 64 KiB (65,536 bytes) | 301 | wolfSSL 5.9.1 wc_Sha512 (accelerated) | 75.1 | 4.01 |
| crypto | `hmac-sha512@wolfssl` | HMAC-SHA512 of 64 KiB with a 64-byte key | 294 | wolfSSL 5.9.1 wc_Hmac (WC_SHA512, accelerated) | 76 | 3.87 |
| crypto | `curve25519-ed-verify` | 16 Ed25519 verifications over a 256-byte message | 2,941 | Monocypher 4.0.3 crypto_ed25519_check (portable C) | 948 | 3.10 |
| crypto | `curve25519-x25519` | 16 X25519 scalar multiplications | 1,853 | Monocypher 4.0.3 crypto_x25519 (portable C) | 627 | 2.95 |
| crypto | `sha2-512` | SHA-512 of 64 KiB (65,536 bytes) | 301 | BearSSL 0.6 br_sha512 (portable C) | 110 | 2.75 |
| crypto | `hmac-sha512` | HMAC-SHA512 of 64 KiB with a 64-byte key | 294 | BearSSL 0.6 br_hmac over br_sha512 (portable C) | 110 | 2.68 |
| crypto | `gcm-seal-256@wolfssl` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 894 | wolfSSL 5.9.1 wc_AesGcmEncrypt 256-bit (accelerated) | 352 | 2.54 |
| crypto | `curve25519-x25519@wolfssl` | 16 X25519 scalar multiplications | 1,853 | wolfSSL 5.9.1 wc_curve25519_generic (accelerated) | 738 | 2.51 |
| crypto | `gcm-seal-128@wolfssl` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 696 | wolfSSL 5.9.1 wc_AesGcmEncrypt 128-bit (accelerated) | 302 | 2.31 |
| crypto | `gcm-open-128@wolfssl` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 695 | wolfSSL 5.9.1 wc_AesGcmDecrypt 128-bit (accelerated) | 302 | 2.30 |
| crypto | `hmac-sha256` | HMAC-SHA256 of 64 KiB with a 32-byte key | 342 | BearSSL 0.6 br_hmac over br_sha256 (portable C) | 169 | 2.03 |
| crypto | `sha2-256` | SHA-256 of 64 KiB (65,536 bytes) | 342 | BearSSL 0.6 br_sha256 (portable C) | 168 | 2.03 |
| crypto | `sha2-256@wolfssl` | SHA-256 of 64 KiB (65,536 bytes) | 342 | wolfSSL 5.9.1 wc_Sha256 (accelerated) | 176 | 1.94 |
| crypto | `gcm-seal-256` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 894 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 463 | 1.93 |
| crypto | `hmac-sha256@wolfssl` | HMAC-SHA256 of 64 KiB with a 32-byte key | 342 | wolfSSL 5.9.1 wc_Hmac (WC_SHA256, accelerated) | 178 | 1.93 |
| crypto | `gcm-seal-128` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 696 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 367 | 1.90 |
| crypto | `gcm-open-128` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 695 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 371 | 1.88 |
| crypto | `chacha-open@wolfssl` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 162 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Decrypt (accelerated) | 104 | 1.55 |
| crypto | `chacha-seal@wolfssl` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 163 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Encrypt (accelerated) | 106 | 1.54 |
| crypto | `chacha-open` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 162 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 123 | 1.32 |
| crypto | `chacha-seal` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 163 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 123 | 1.32 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 4,400 | unsigned __int128 multiplication | 469 | 9.39 |
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 2,605 | memcpy and __builtin_bswap32, as C reads one | 289 | 9.02 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 18,065 | klib khash kh_put, kh_del | 2,845 | 6.35 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 3,668 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 638 | 5.75 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 6,648 | klib khash (KHASH_MAP_INIT_INT64) | 1,172 | 5.67 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 4,000 | klib khash kh_get | 893 | 4.48 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 10,077 | none in a library: a plain C free list threaded through the free slots | 2,814 | 3.58 |
| data | `random-normal` | sum of 200,000 normal draws | 5,389 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 1,720 | 3.13 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 4,510 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,562 | 2.89 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 2,824 | glibc malloc and free | 995 | 2.84 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 2,368 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 898 | 2.64 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 8,568 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 3,375 | 2.54 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 10,936 | none in a library: the plain C LEB128 loops | 4,539 | 2.41 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 9,386 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 3,948 | 2.38 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 1,137 | __builtin_popcountll at -march=native | 557 | 2.04 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 7,400 | klib khash kh_get (KHASH_MAP_INIT_STR) | 4,053 | 1.83 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 12,534 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 6,993 | 1.79 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 7,588 | C qsort with a comparison function | 5,640 | 1.35 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 6,394 | C++ std::vector push_back without reserve | 5,737 | 1.11 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 2,581 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 3,035 | 0.85 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 3,446 | C++ std::sort | 4,205 | 0.82 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 1,572 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 1,990 | 0.79 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 2,135 | C++ std::sort | 3,180 | 0.67 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 7,606 | SipHash reference C implementation of the word's 8 little-endian bytes | 11,844 | 0.64 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 1,137 | C++ std::vector<uint8_t>::insert at the end | 2,084 | 0.55 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 265 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — |
| images | `jpeg-encode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 39,764 | libjpeg-turbo with SIMD, the same tables | 8,035 | 4.95 |
| images | `jpeg-decode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 25,218 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 5,392 | 4.68 |
| images | `jpeg-decode-420@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 18,312 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 3,983 | 4.60 |
| images | `jpeg-decode-420` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 18,312 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 6,261 | 2.92 |
| images | `jpeg-encode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 39,764 | libjpeg-turbo without SIMD, JDCT_ISLOW, every quantizer 2, 4:4:4, standard tables | 14,573 | 2.73 |
| images | `qoi-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 21,943 | qoi.h qoi_encode | 8,045 | 2.73 |
| images | `qoi-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 22,226 | qoi.h qoi_encode | 8,294 | 2.68 |
| images | `jpeg-decode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 25,218 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 9,437 | 2.67 |
| images | `jpeg-decode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 25,218 | stb_image stbi_load_from_memory, smooth upsampling | 11,221 | 2.25 |
| images | `jpeg-decode-420@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 18,312 | stb_image stbi_load_from_memory, smooth upsampling | 8,931 | 2.05 |
| images | `qoi-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 9,331 | qoi.h qoi_decode | 4,879 | 1.91 |
| images | `qoi-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 9,103 | qoi.h qoi_decode | 5,137 | 1.77 |
| images | `png-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 32,707 | libspng spng_decode_image SPNG_FMT_PNG | 22,359 | 1.46 |
| images | `png-decode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 32,707 | libpng png_read_image | 22,373 | 1.46 |
| images | `png-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 26,767 | libspng spng_decode_image SPNG_FMT_PNG | 18,466 | 1.45 |
| images | `png-decode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 26,767 | libpng png_read_image | 18,524 | 1.45 |
| images | `png-decode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 11,703 | libpng png_read_image | 9,207 | 1.27 |
| images | `png-decode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 11,703 | libspng spng_decode_image SPNG_FMT_PNG | 9,885 | 1.18 |
| images | `png-decode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 32,707 | stb_image stbi_load_from_memory | 31,601 | 1.03 |
| images | `png-decode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 11,703 | stb_image stbi_load_from_memory | 11,978 | 0.98 |
| images | `png-decode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 26,767 | stb_image stbi_load_from_memory | 27,423 | 0.98 |
| images | `jpeg-encode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 39,764 | stb_image_write quality 100 (every quantizer 1), 4:4:4 | 45,066 | 0.88 |
| images | `png-encode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 48,985 | libpng, filter none, zlib level 1 Z_FIXED | 68,746 | 0.71 |
| images | `png-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 48,985 | libspng, filter none, zlib level 1 Z_FIXED | 69,031 | 0.71 |
| images | `png-encode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 36,886 | libpng, filter none, zlib level 1 Z_FIXED | 54,589 | 0.68 |
| images | `png-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 36,886 | libspng, filter none, zlib level 1 Z_FIXED | 54,695 | 0.67 |
| images | `png-encode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 11,769 | libpng, filter none, zlib level 1 Z_FIXED | 22,112 | 0.53 |
| images | `png-encode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 11,769 | libspng, filter none, zlib level 1 Z_FIXED | 22,983 | 0.51 |
| images | `png-encode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 48,985 | stb_image_write, filter none, level 1 (its own deflate) | 156,228 | 0.31 |
| images | `png-encode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 36,886 | stb_image_write, filter none, level 1 (its own deflate) | 124,767 | 0.30 |
| images | `png-encode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 11,769 | stb_image_write, filter none, level 1 (its own deflate) | 51,136 | 0.23 |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 412 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 122 | 3.37 |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 5,284 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,617 | 3.27 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 1,564 | none: a plain C loop | 534 | 2.93 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 451 | OpenBLAS LAPACKE_dpotrf 'L' | 155 | 2.91 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 815 | OpenBLAS LAPACKE_dgesv | 290 | 2.81 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 3,302 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,193 | 2.77 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 1,917 | OpenBLAS LAPACKE_dgeqrf | 695 | 2.76 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 523 | OpenBLAS LAPACKE_sgesv | 197 | 2.65 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 4,354 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 1,712 | 2.54 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 6,009 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 2,430 | 2.47 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 1,583 | none: a plain C loop | 650 | 2.44 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,140 | OpenBLAS LAPACKE_dgels 'N' | 477 | 2.39 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 3,950 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,009 | 1.97 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 1,331 | GSL gsl_spblas_dgemv on CSR | 758 | 1.76 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 2,270 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 1,358 | 1.67 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 3,198 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,167 | 1.48 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 812 | OpenBLAS cblas_dgemm | 655 | 1.24 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 405 | OpenBLAS cblas_sgemm | 344 | 1.18 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 4,228 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 9,619 | 0.44 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 199 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 32.1 | 6.19 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 3,433 | GSL gsl_cdf_ugaussian_P | 679 | 5.06 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 3,251 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 891 | 3.65 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 1,036 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 330 | 3.14 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 2,603 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 864 | 3.01 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 179 | GSL gsl_cdf_tdist_Pinv | 63.1 | 2.84 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 874 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 321 | 2.72 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 4,822 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 2,093 | 2.30 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 540 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 242 | 2.23 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 3,152 | GSL gsl_cdf_gamma_P | 1,462 | 2.15 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 1,564 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 739 | 2.12 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 1,870 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 916 | 2.04 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 735 | none in GSL: a plain C loop over the same compressed rows | 451 | 1.63 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 3,001 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 1,976 | 1.52 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 2,102 | none in FFTW or GSL: a plain C loop, the direct form | 1,527 | 1.38 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 344 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 259 | 1.33 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 8,431 | GSL gsl_spline_eval with a gsl_interp_accel | 8,256 | 1.02 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 2,643 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 2,856 | 0.93 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,029 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 1,959 | 0.53 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 2,867 | GSL gsl_multifit_linear on the features after a column of ones | 5,836 | 0.49 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 2,637 | GSL gsl_fit_linear | 10,207 | 0.26 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 1,993 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 19,683 | 0.10 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 254 | none in GSL: a plain C brute-force loop | 3,408 | 0.07 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 2,037 | GSL gsl_stats_variance | 121,330 | 0.02 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 1,998 | GSL gsl_stats_float_variance | 121,522 | 0.02 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 136 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 12 | 11.34 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 278 | GMP mpz_mul | 65.8 | 4.23 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 661 | GSL gsl_sf_beta_inc | 210 | 3.15 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 180 | GMP mpz_tdiv_qr | 57.7 | 3.13 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 553 | GMP mpz_get_str base 10 into a buffer made once | 179 | 3.09 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 168 | C99 double complex `/` (libgcc __divdc3) | 62.3 | 2.69 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 1,861 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 726 | 2.56 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 1,070 | openlibm cexpf | 420 | 2.55 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 1,186 | openlibm cexp | 491 | 2.41 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 6,090 | openlibm pow | 2,593 | 2.35 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 515 | GMP mpz_powm | 220 | 2.34 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 799 | openlibm expf | 361 | 2.21 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 934 | openlibm log | 432 | 2.16 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,031 | openlibm exp | 514 | 2.01 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 2,489 | GSL gsl_cheb_init, its series made once before the reps | 1,415 | 1.76 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,281 | GSL gsl_sf_gamma_inc_P | 760 | 1.68 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 1,602 | openlibm sinf | 1,027 | 1.56 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 1,727 | openlibm sin | 1,188 | 1.45 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 697 | GSL gsl_poly_eval | 505 | 1.38 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 38 | GMP mpz_gcd | 27.6 | 1.38 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 2,190 | GSL gsl_sf_bessel_Jnu | 2,406 | 0.91 |
| numerics | `bits-multiply-wide@clang` | 1,000,000 128-bit products of u64 pairs | 4,187 | unsigned __int128 multiplication, Clang | 376 | 11.13 |
| numerics | `masked-gain-f32-64k@o3` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 343 | the same C loop at -O3 | 31.8 | 10.79 |
| numerics | `masked-gain-f32-4k@o3` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 21.5 | the same C loop at -O3 | 2.01 | 10.73 |
| numerics | `i128-multiply@clang` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 7,919 | __int128 multiplication, Clang | 780 | 10.15 |
| numerics | `masked-gain-f32-1m@o3` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 5,504 | the same C loop at -O3 | 558 | 9.86 |
| numerics | `masked-gain-f32-64k` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 343 | the plain C loops, GCC -O2 | 36.2 | 9.48 |
| numerics | `masked-gain-f32-4k` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 21.5 | the plain C loops, GCC -O2 | 2.28 | 9.45 |
| numerics | `masked-gain-f32-1m` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 5,504 | the plain C loops, GCC -O2 | 620 | 8.88 |
| numerics | `masked-invert-u8-64k@o3` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 69.2 | the same C loop at -O3 | 7.88 | 8.77 |
| numerics | `masked-invert-u8-4k@o3` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 4.39 | the same C loop at -O3 | 0.503 | 8.73 |
| numerics | `i128-multiply` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 7,919 | __int128 multiplication, GCC | 908 | 8.72 |
| numerics | `masked-invert-u8-1m@o3` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 1,114 | the same C loop at -O3 | 133 | 8.38 |
| numerics | `bits-multiply-wide` | 1,000,000 128-bit products of u64 pairs | 4,187 | unsigned __int128 multiplication, GCC | 503 | 8.32 |
| numerics | `u128-divide` | 1,000,000 quotients of u128 by a u128 divisor | 45,083 | unsigned __int128 division (__udivti3), GCC | 7,043 | 6.40 |
| numerics | `u128-divide@clang` | 1,000,000 quotients of u128 by a u128 divisor | 45,083 | unsigned __int128 division (__udivti3), Clang | 7,100 | 6.35 |
| numerics | `masked-invert-u8-64k` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 69.2 | the plain C loop, GCC -O2 | 11.1 | 6.24 |
| numerics | `i128-divide@clang` | 1,000,000 quotients of i128 by an i128 divisor | 56,874 | __int128 division (__divti3), Clang | 9,218 | 6.17 |
| numerics | `masked-invert-u8-4k` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 4.39 | the plain C loop, GCC -O2 | 0.716 | 6.13 |
| numerics | `i128-divide` | 1,000,000 quotients of i128 by an i128 divisor | 56,874 | __int128 division (__divti3), GCC | 9,295 | 6.12 |
| numerics | `masked-invert-u8-1m` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 1,114 | the plain C loop, GCC -O2 | 185 | 6.02 |
| numerics | `u128-modulo` | 1,000,000 remainders of u128 by a u128 divisor | 44,837 | unsigned __int128 remainder (__umodti3), GCC | 7,655 | 5.86 |
| numerics | `i128-modulo` | 1,000,000 remainders of i128 by an i128 divisor | 56,693 | __int128 remainder (__modti3), GCC | 9,712 | 5.84 |
| numerics | `i128-modulo@clang` | 1,000,000 remainders of i128 by an i128 divisor | 56,693 | __int128 remainder (__modti3), Clang | 9,751 | 5.81 |
| numerics | `u128-modulo@clang` | 1,000,000 remainders of u128 by a u128 divisor | 44,837 | unsigned __int128 remainder (__umodti3), Clang | 7,891 | 5.68 |
| numerics | `reduced-narrow-f16-mixed` | round 1,048,576 f32 of eight kinds to binary16 | 2,392 | float to _Float16, GCC | 532 | 4.50 |
| numerics | `u128-add-carry@clang` | the sum of two 1,000,000-word u128 numbers with carries | 8,576 | unsigned __int128 addition with a carry, Clang | 2,333 | 3.68 |
| numerics | `u128-multiply@clang` | 1,000,000 wrapped products of u128 pairs | 1,929 | unsigned __int128 multiplication, Clang | 639 | 3.02 |
| numerics | `reduced-narrow-f16` | round 1,048,576 f32 in binary16's normal range | 1,478 | float to _Float16, GCC | 532 | 2.78 |
| numerics | `reduced-widen-f16` | widen 1,048,576 normal finite binary16 to f32 | 1,395 | _Float16 to float, GCC | 535 | 2.61 |
| numerics | `u128-multiply-wide-u64@clang` | 1,000,000 128-bit products of u64 pairs | 992 | unsigned __int128 multiplication, Clang | 380 | 2.61 |
| numerics | `u128-multiply` | 1,000,000 wrapped products of u128 pairs | 1,929 | unsigned __int128 multiplication, GCC | 754 | 2.56 |
| numerics | `slice-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 678 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 270 | 2.51 |
| numerics | `u128-divide-by-u64@clang` | 1,000,000 quotients of u128 by a 64-bit divisor | 29,532 | unsigned __int128 division (__udivti3), Clang | 11,972 | 2.47 |
| numerics | `u128-divide-by-u64` | 1,000,000 quotients of u128 by a 64-bit divisor | 29,532 | unsigned __int128 division (__udivti3), GCC | 12,066 | 2.45 |
| numerics | `u128-modulo-by-u64` | 1,000,000 remainders of u128 by a 64-bit divisor | 29,335 | unsigned __int128 remainder (__umodti3), GCC | 12,130 | 2.42 |
| numerics | `reduced-widen-f16-mixed` | widen 1,048,576 binary16, every encoding sixteen times | 1,282 | _Float16 to float, GCC | 534 | 2.40 |
| numerics | `u128-modulo-by-u64@clang` | 1,000,000 remainders of u128 by a 64-bit divisor | 29,335 | unsigned __int128 remainder (__umodti3), Clang | 12,529 | 2.34 |
| numerics | `slice-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 814 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 354 | 2.30 |
| numerics | `reduced-widen-bf16-mixed` | widen 1,048,576 bfloat16, every encoding sixteen times | 1,674 | __bf16 to float, GCC | 748 | 2.24 |
| numerics | `reduced-widen-bf16` | widen 1,048,576 normal finite bfloat16 to f32 | 1,674 | __bf16 to float, GCC | 751 | 2.23 |
| numerics | `u128-add-carry` | the sum of two 1,000,000-word u128 numbers with carries | 8,576 | unsigned __int128 addition with a carry, GCC | 4,133 | 2.07 |
| numerics | `u128-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 992 | unsigned __int128 multiplication, GCC | 505 | 1.97 |
| numerics | `view-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 3,338 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 1,820 | 1.83 |
| numerics | `view-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 514 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 356 | 1.44 |
| numerics | `view-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 344 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 270 | 1.27 |
| numerics | `slice-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 2,169 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 1,820 | 1.19 |
| numerics | `reduced-narrow-bf16` | round 1,048,576 normal f32 to bfloat16 | 2,457 | float to __bf16, GCC | 5,339 | 0.46 |
| numerics | `reduced-narrow-bf16-mixed` | round 1,048,576 f32 of eight kinds to bfloat16 | 2,851 | float to __bf16, GCC | 6,321 | 0.45 |
| regex | `rebar-words-ru@pcre2-jit` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 133,336 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 4,064 | 32.81 |
| regex | `rebar-words-ru@pcre2` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 133,336 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 9,499 | 14.04 |
| regex | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 19.2 | PCRE2 10.47 pcre2_compile (PCRE2_UTF), its JIT off (the interpreter): the fair comparison | 1.59 | 12.06 |
| regex | `rebar-words-ru@re2` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 133,336 | RE2 2025-11-05 RE2::Match, in a loop, as '[\p{L}\p{M}\p{Nd}\p{Pc}]+' | 13,308 | 10.02 |
| regex | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 15,367 | Rust regex 1.13.2 Regex::find_iter, counted, for each pattern | 2,827 | 5.44 |
| regex | `rebar-words-en@pcre2-jit` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 21,085 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 4,177 | 5.05 |
| regex | `regex-level@pcre2-jit` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 566 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 148 | 3.82 |
| regex | `rebar-alternation-casei-ru` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 1,765 | Rust regex 1.13.2 Regex::find_iter, counted | 467 | 3.78 |
| regex | `rebar-words-ru` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 133,336 | Rust regex 1.13.2 Regex::find_iter, counted | 48,445 | 2.75 |
| regex | `rebar-words-en` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 21,085 | Rust regex 1.13.2 Regex::find_iter, counted | 8,094 | 2.60 |
| regex | `rebar-literal-casei-ru@pcre2-jit` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 70.8 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 29.5 | 2.40 |
| regex | `rebar-words-en@pcre2` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 21,085 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 8,953 | 2.35 |
| regex | `regex-replace@pcre2-jit` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 4,384 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once, with its JIT: the ceiling | 1,889 | 2.32 |
| regex | `regex-compile@re2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 19.2 | RE2 2025-11-05 the RE2 constructor | 8.3 | 2.31 |
| regex | `rebar-capture-en` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 270 | Rust regex 1.13.2 Regex::captures_read_at with CaptureLocations made once before the reps, in a loop | 139 | 1.94 |
| regex | `rebar-literal-en@pcre2-jit` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 46.3 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 24.6 | 1.88 |
| regex | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,294 | Rust regex 1.13.2 Regex::find_iter, counted | 735 | 1.76 |
| regex | `regex-ip@pcre2-jit` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,294 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 735 | 1.76 |
| regex | `rebar-letters-ru@pcre2-jit` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 4,324 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 2,518 | 1.72 |
| regex | `regex-compile@pcre2-jit` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 19.2 | PCRE2 10.47 pcre2_compile and pcre2_jit_compile, with its JIT: the ceiling | 11.5 | 1.67 |
| regex | `regex-level` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 566 | Rust regex 1.13.2 Regex::find_iter, counted | 354 | 1.60 |
| regex | `rebar-letters-ru` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 4,324 | Rust regex 1.13.2 Regex::find_iter, counted | 2,743 | 1.58 |
| regex | `regex-captures@pcre2-jit` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 1,657 | PCRE2 10.47 pcre2_match, the ovector, with its JIT: the ceiling | 1,067 | 1.55 |
| regex | `rebar-literal-en` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 46.3 | Rust regex 1.13.2 Regex::find_iter, counted | 30.2 | 1.54 |
| regex | `regex-script` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 3,226 | Rust regex 1.13.2 Regex::find_iter, counted | 2,178 | 1.48 |
| regex | `rebar-alternation-en` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 129 | Rust regex 1.13.2 Regex::find_iter, counted | 101 | 1.27 |
| regex | `regex-variants@re2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 15,367 | RE2 2025-11-05 RE2::Match, in a loop | 12,240 | 1.26 |
| regex | `rebar-alternation-casei-ru@re2` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 1,765 | RE2 2025-11-05 RE2::Match, in a loop | 1,413 | 1.25 |
| regex | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 4,384 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once, its JIT off (the interpreter): the fair comparison | 3,695 | 1.19 |
| regex | `regex-script@re2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 3,226 | RE2 2025-11-05 RE2::Match, in a loop | 2,752 | 1.17 |
| regex | `rebar-letters-ru@re2` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 4,324 | RE2 2025-11-05 RE2::Match, in a loop | 3,777 | 1.14 |
| regex | `regex-script@pcre2-jit` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 3,226 | PCRE2 10.47 pcre2_match, \p{sc:Greek}+ for primary Script, with its JIT: the ceiling | 2,867 | 1.13 |
| regex | `rebar-literal-ru@pcre2-jit` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 29.3 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 26.3 | 1.12 |
| regex | `rebar-words-en@re2` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 21,085 | RE2 2025-11-05 RE2::Match, in a loop | 19,053 | 1.11 |
| regex | `rebar-literal-en@re2` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 46.3 | RE2 2025-11-05 RE2::Match, in a loop | 44.7 | 1.04 |
| regex | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 4,384 | Rust regex 1.13.2 Regex::find_iter, copying the gaps and '#' into a String made once, counting the replacements | 4,443 | 0.99 |
| regex | `rebar-literal-ru` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 29.3 | Rust regex 1.13.2 Regex::find_iter, counted | 30 | 0.98 |
| regex | `regex-level@pcre2` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 566 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 591 | 0.96 |
| regex | `rebar-alternation-ru` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 95.6 | Rust regex 1.13.2 Regex::find_iter, counted | 114 | 0.84 |
| regex | `rebar-literal-casei-ru` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 70.8 | Rust regex 1.13.2 Regex::find_iter, counted | 98.1 | 0.72 |
| regex | `rebar-alternation-casei-en` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 265 | Rust regex 1.13.2 Regex::find_iter, counted | 367 | 0.72 |
| regex | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 1,657 | Rust regex 1.13.2 Regex::captures_read_at with CaptureLocations made once before the reps, in a loop | 2,405 | 0.69 |
| regex | `rebar-literal-en@pcre2` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 46.3 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 72.9 | 0.64 |
| regex | `rebar-alternation-casei-ru@pcre2-jit` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 1,765 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 3,094 | 0.57 |
| regex | `regex-level@re2` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 566 | RE2 2025-11-05 RE2::Match, in a loop | 997 | 0.57 |
| regex | `rebar-literal-casei-en` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 56.4 | Rust regex 1.13.2 Regex::find_iter, counted | 106 | 0.53 |
| regex | `rebar-letters-ru@pcre2` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 4,324 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 8,224 | 0.53 |
| regex | `rebar-capture-en@pcre2-jit` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 270 | PCRE2 10.47 pcre2_match, the ovector, with its JIT: the ceiling | 529 | 0.51 |
| regex | `regex-ip@re2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,294 | RE2 2025-11-05 RE2::Match, in a loop | 2,633 | 0.49 |
| regex | `regex-replace@re2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 4,384 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 9,819 | 0.45 |
| regex | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,294 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 3,224 | 0.40 |
| regex | `regex-captures@re2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 1,657 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,201 | 0.39 |
| regex | `regex-variants@pcre2-jit` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 15,367 | PCRE2 10.47 pcre2_match, PCRE2_NO_UTF_CHECK after one check, with its JIT: the ceiling | 39,251 | 0.39 |
| regex | `regex-script@pcre2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 3,226 | PCRE2 10.47 pcre2_match, \p{sc:Greek}+ for primary Script, its JIT off (the interpreter): the fair comparison | 10,617 | 0.30 |
| regex | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 19.2 | Rust regex 1.13.2 Regex::new | 85.7 | 0.22 |
| regex | `rebar-capture-en@re2` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 270 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 1,427 | 0.19 |
| regex | `rebar-alternation-casei-en@re2` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 265 | RE2 2025-11-05 RE2::Match, in a loop | 1,422 | 0.19 |
| regex | `rebar-alternation-en@pcre2` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 129 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 717 | 0.18 |
| regex | `rebar-capture-en@pcre2` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 270 | PCRE2 10.47 pcre2_match, the ovector, its JIT off (the interpreter): the fair comparison | 1,563 | 0.17 |
| regex | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 1,657 | PCRE2 10.47 pcre2_match, the ovector, its JIT off (the interpreter): the fair comparison | 9,891 | 0.17 |
| regex | `rebar-alternation-casei-en@pcre2-jit` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 265 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 1,595 | 0.17 |
| regex | `rebar-alternation-en@pcre2-jit` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 129 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 867 | 0.15 |
| regex | `rebar-alternation-ru@pcre2-jit` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 95.6 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 778 | 0.12 |
| regex | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 15,367 | PCRE2 10.47 pcre2_match, PCRE2_NO_UTF_CHECK after one check, its JIT off (the interpreter): the fair comparison | 153,033 | 0.10 |
| regex | `rebar-alternation-en@re2` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 129 | RE2 2025-11-05 RE2::Match, in a loop | 1,407 | 0.09 |
| regex | `rebar-alternation-casei-ru@pcre2` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 1,765 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 20,409 | 0.09 |
| regex | `rebar-literal-casei-en@pcre2-jit` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 56.4 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 807 | 0.07 |
| regex | `rebar-alternation-ru@re2` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 95.6 | RE2 2025-11-05 RE2::Match, in a loop | 1,396 | 0.07 |
| regex | `rebar-literal-casei-ru@re2` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 70.8 | RE2 2025-11-05 RE2::Match, in a loop | 1,371 | 0.05 |
| regex | `rebar-alternation-casei-en@pcre2` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 265 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 5,819 | 0.05 |
| regex | `rebar-literal-casei-en@re2` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 56.4 | RE2 2025-11-05 RE2::Match, in a loop | 1,381 | 0.04 |
| regex | `rebar-literal-casei-en@pcre2` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 56.4 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 1,497 | 0.04 |
| regex | `rebar-literal-ru@re2` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 29.3 | RE2 2025-11-05 RE2::Match, in a loop | 2,021 | 0.01 |
| regex | `rebar-literal-casei-ru@pcre2` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 70.8 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 7,098 | 0.01 |
| regex | `rebar-alternation-ru@pcre2` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 95.6 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 11,914 | 0.01 |
| regex | `rebar-literal-ru@pcre2` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 29.3 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 4,477 | 0.01 |
| scripts | `unicode-script-lookup` | count the Greek primary Script among 100,000 scalars, each one splitmix64 draw from seed 0x5c71 modulo 0x3000, generated before the repetitions | 283 | ICU 78 uscript_getScript | 225 | 1.26 |
| scripts | `regex-script` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 3,189 | RE2 2025-11-05 RE2::Match | 2,731 | 1.17 |
| scripts | `unicode-script-runs` | count scalars of Greek primary Script below U+3000 by summing the lengths of Greek ranges | 4.78 | ICU 78 ucpmap_getRange on the UCHAR_SCRIPT map | 9.23 | 0.52 |
| scripts | `regex-script@pcre2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 3,189 | PCRE2 pcre2_match with its JIT, \p{sc:Greek}+ for primary Script | 20,823 | 0.15 |
| sql | `sqlite-insert` | 8,192 parameterized inserts in one transaction | 8,616 | raw SQLite prepared insert | 8,139 | 1.06 |
| sql | `sqlite-point-select` | 8,192 primary-key selects | 10,113 | raw SQLite prepared point select | 9,733 | 1.04 |
| sql | `sqlite-scan` | one scan of 8,192 integer rows | 738 | raw SQLite full table scan | 713 | 1.03 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 10,269 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 2,894 | 3.55 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 10,035 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 3,619 | 2.77 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 7,425 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 2,954 | 2.51 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 3,283 | ICU 78 u_strFromUTF8 | 1,315 | 2.50 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 2,930 | ICU 78 u_strToUTF8 | 1,201 | 2.44 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 19.1 | RE2 2025-11-05, the RE2 constructor | 8.02 | 2.38 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 8,930 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 3,978 | 2.24 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 387 | glibc memmem, in a loop | 173 | 2.23 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 677 | none in libc: a memmem and memcpy loop into a buffer made once | 307 | 2.21 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 1,626 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 771 | 2.11 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 7,006 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 3,696 | 1.90 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 8,416 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 4,535 | 1.86 |
| text | `regex-level@pcre2` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 565 | PCRE2 10.47 pcre2_match with its JIT | 331 | 1.70 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 19.1 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 11.6 | 1.65 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 2,495 | glibc strtoll | 1,685 | 1.48 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 14,200 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 9,690 | 1.47 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 16,176 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 11,176 | 1.45 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,295 | PCRE2 10.47 pcre2_match with its JIT | 933 | 1.39 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 15,418 | RE2 2025-11-05 RE2::Match, in a loop | 12,315 | 1.25 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 3,476 | ICU 78 ucasemap_utf8ToLower, root locale | 2,819 | 1.23 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 3,619 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 2,986 | 1.21 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 101 | glibc memchr, in a loop | 85.8 | 1.18 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 4,395 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 4,767 | 0.92 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 7,016 | glibc strtod | 8,052 | 0.87 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 3,510 | glibc snprintf "%lld\n" | 4,890 | 0.72 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 12,988 | glibc snprintf "%.17g\n" | 22,541 | 0.58 |
| text | `regex-level` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 565 | RE2 2025-11-05 RE2::Match, in a loop | 1,023 | 0.55 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,295 | RE2 2025-11-05 RE2::Match, in a loop | 2,625 | 0.49 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 1,647 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 3,509 | 0.47 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 4,395 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 9,667 | 0.45 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 1,647 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,038 | 0.41 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 15,418 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 43,889 | 0.35 |
| tls | `tls-aes@openssl` | one 16384-byte AES-128-GCM record | 382 | OpenSSL | 6.21 | 61.43 |
| tls | `tls-chacha@openssl` | one 16384-byte ChaCha20-Poly1305 record | 92 | OpenSSL | 16.2 | 5.66 |
| tls | `tls-handshake@openssl` | both TLS 1.3 peers, X25519 and Ed25519 | 1,265 | OpenSSL | 262 | 4.83 |
| tls | `tls-handshake` | both TLS 1.3 peers, X25519 and Ed25519 | 1,265 | wolfSSL portable | 391 | 3.24 |
| tls | `tls-handshake@wolfssl` | both TLS 1.3 peers, X25519 and Ed25519 | 1,265 | wolfSSL dispatched | 399 | 3.17 |
| tls | `tls-small` | one 64-byte ChaCha20-Poly1305 record | 1.61 | wolfSSL portable | 0.776 | 2.08 |
| tls | `tls-small@wolfssl` | one 64-byte ChaCha20-Poly1305 record | 1.61 | wolfSSL dispatched | 0.789 | 2.04 |
| tls | `tls-small@openssl` | one 64-byte ChaCha20-Poly1305 record | 1.61 | OpenSSL | 0.827 | 1.95 |
| tls | `tls-chacha` | one 16384-byte ChaCha20-Poly1305 record | 92 | wolfSSL portable | 54.5 | 1.69 |
| tls | `tls-chacha@wolfssl` | one 16384-byte ChaCha20-Poly1305 record | 92 | wolfSSL dispatched | 54.6 | 1.69 |
| tls | `tls-aes` | one 16384-byte AES-128-GCM record | 382 | wolfSSL portable | 370 | 1.03 |
| tls | `tls-aes@wolfssl` | one 16384-byte AES-128-GCM record | 382 | wolfSSL dispatched | 376 | 1.02 |
| wire | `hex-encode` | lowercase hex encode of 1 MiB (1,048,576 bytes) | 1,328 | libsodium 1.0.22 sodium_bin2hex | 189 | 7.04 |
| wire | `xml-dom` | parse 2,000 <item> elements into a retained DOM and traverse every attribute and child | 1,991 | pugixml 1.16 pugi::xml_document::load_buffer | 322 | 6.18 |
| wire | `base64-decode` | standard padded base64 decode of 1 MiB payload (1,398,104 chars) | 11,813 | libsodium 1.0.22 sodium_base642bin | 2,648 | 4.46 |
| wire | `hex-decode` | hex decode of 2 MiB hex text (1 MiB payload) | 9,249 | libsodium 1.0.22 sodium_hex2bin | 2,129 | 4.34 |
| wire | `csv-read` | parse 10,000 RFC 4180 CSV rows of 6 fields (plain and quoted with commas and doubled quotes) | 2,278 | handwritten C++ RFC 4180 streaming loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 693 | 3.29 |
| wire | `url-parse` | parse 20,000 RFC 3986 URLs and fold component lengths | 4,858 | uriparser 1.0.2 uriParseSingleUriExA | 1,482 | 3.28 |
| wire | `xml-read` | streaming parse of 2,000 <item id="..." kind="..."><name>...</name><value>...</value></item> elements | 1,738 | Expat 2.8.2 XML_Parse | 627 | 2.77 |
| wire | `xml-write` | write 2,000 <item> elements with attributes and child text | 1,628 | pugixml 1.16 pugi::xml_document::save (format_raw) | 601 | 2.71 |
| wire | `json-read` | parse a JSON array of 2,000 objects (id, name, value, ok, tags[4]) and fold every field | 831 | yyjson 0.12.0 yyjson_read | 307 | 2.70 |
| wire | `msgpack-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to MessagePack | 237 | msgpack-c 7.0.1 msgpack_pack_* | 95.2 | 2.50 |
| wire | `url-resolve` | resolve 10,000 relative references against a base URL | 4,036 | uriparser 1.0.2 uriAddBaseUriA | 1,814 | 2.23 |
| wire | `toml-read` | parse a TOML document of 500 [section_N] tables (id, name, value, ok, tags[4]) | 1,642 | tomlplusplus 3.4.0 toml::parse | 762 | 2.15 |
| wire | `json-write` | serialize 2,000 objects (id, name, value, ok, tags[4]) to compact JSON | 386 | yyjson 0.12.0 yyjson_mut_write | 229 | 1.69 |
| wire | `url-encode` | percent-encode 10,000 strings of mixed ASCII and reserved bytes | 5,736 | uriparser 1.0.2 uriEscapeExA | 3,516 | 1.63 |
| wire | `csv-write` | write 10,000 RFC 4180 CSV rows of 6 fields | 1,850 | handwritten C++ RFC 4180 writer loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,253 | 1.48 |
| wire | `url-decode` | percent-decode 10,000 percent-encoded strings | 2,697 | uriparser 1.0.2 uriUnescapeInPlaceExA | 1,897 | 1.42 |
| wire | `msgpack-read` | decode a MessagePack array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 445 | msgpack-c 7.0.1 msgpack_unpack_next | 445 | 1.00 |
| wire | `date-format-rfc3339` | format 50,000 moments as RFC 3339 text | 5,584 | cctz 2.5 cctz::format | 7,143 | 0.78 |
| wire | `date-parse-rfc3339` | parse 50,000 RFC 3339 timestamps with varied offsets | 3,535 | cctz 2.5 cctz::parse | 6,198 | 0.57 |
| wire | `toml-write` | write 500 TOML string and integer key-value pairs | 39.3 | tomlplusplus 3.4.0 toml::table serialization | 79.6 | 0.49 |
| wire | `base64-encode` | standard padded base64 encode of 1 MiB (1,048,576 bytes) | 833 | libsodium 1.0.22 sodium_bin2base64 | 1,832 | 0.45 |
| wire | `cbor-read` | decode a CBOR array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 484 | libcbor 0.14.0 cbor_load | 1,390 | 0.35 |
| wire | `cbor-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to definite-length CBOR | 306 | libcbor 0.14.0 cbor_serialize | 1,332 | 0.23 |
| x509 | `x509-trust@openssl` | find the root in a one-certificate PEM bundle | 0.35 | OpenSSL | 0.056 | 6.25 |
| x509 | `x509-chain` | verify one Ed25519 leaf against one trusted root | 203 | wolfSSL portable | 45.8 | 4.44 |
| x509 | `x509-chain@wolfssl` | verify one Ed25519 leaf against one trusted root | 203 | wolfSSL dispatched | 46.8 | 4.34 |
| x509 | `x509-chain@openssl` | verify one Ed25519 leaf against one trusted root | 203 | OpenSSL | 61.2 | 3.32 |
| x509 | `x509-parse` | parse the leaf without signature verification | 0.475 | wolfSSL portable | 1.97 | 0.24 |
| x509 | `x509-parse@wolfssl` | parse the leaf without signature verification | 0.475 | wolfSSL dispatched | 2 | 0.24 |
| x509 | `x509-trust@wolfssl` | find the root in a one-certificate PEM bundle | 0.35 | wolfSSL dispatched | 1.48 | 0.24 |
| x509 | `x509-trust` | find the root in a one-certificate PEM bundle | 0.35 | wolfSSL portable | 1.49 | 0.24 |
| x509 | `x509-malformed` | reject a leaf missing its last DER byte | 0.0216 | wolfSSL portable | 0.125 | 0.17 |
| x509 | `x509-malformed@wolfssl` | reject a leaf missing its last DER byte | 0.0216 | wolfSSL dispatched | 0.127 | 0.17 |
| x509 | `x509-malformed@openssl` | reject a leaf missing its last DER byte | 0.0216 | OpenSSL | 0.268 | 0.08 |
| x509 | `x509-parse@openssl` | parse the leaf without signature verification | 0.475 | OpenSSL | 6.44 | 0.07 |

## Landin against Landin

Landin's time for an operation over Landin's for another of its part's on the same inputs.

| part | operation | against | × (unknown) |
|---|---|---|---:|
| numerics | `u128-multiply-wide-u64` | `bits-multiply-wide` | 0.24 |
| numerics | `view-transpose-copy` | `slice-transpose-copy` | 1.54 |
| numerics | `view-crop-read` | `slice-crop-read` | 0.51 |
| numerics | `view-reversed-read` | `slice-reversed-read` | 0.63 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| compression | `deflate-stored` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `crc32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `gzip-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| compression | `deflate-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `adler32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml@libdeflate` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-dickens@libdeflate` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-x-ray@libdeflate` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| corpora | `inflate-dickens@zlibng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.077 | 0% |
| corpora | `inflate-xml@zlibng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-x-ray@zlibng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-x-ray@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| corpora | `inflate-x-ray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| corpora | `deflate-xml` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 4 | 33.1 | 0% |
| corpora | `inflate-dickens@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| corpora | `inflate-dickens` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| corpora | `deflate-dickens` | 0 | 0 | 0 | 0.25 | 0% | 0 | 0 | 4 | 33 | 0% |
| corpora | `deflate-dickens@miniz` | 0 | 0 | 0 | 0.25 | 0% | 0 | 0 | 0.25 | 17.2 | 1% |
| corpora | `deflate-xml@miniz` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.067 | 4.67 | 0% |
| corpora | `deflate-x-ray@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.2 | 14.2 | 0% |
| corpora | `deflate-x-ray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 4 | 33 | 0% |
| crypto | `blake3-hash@libblake3` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| crypto | `sha3-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| crypto | `sha3-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.017 | 0% |
| crypto | `blake3-hash` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `sha3-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.006 | 0% |
| crypto | `sha3-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.017 | 0% |
| crypto | `curve25519-ed-sign@wolfssl` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.1 | 0% |
| crypto | `curve25519-ed-sign` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `curve25519-ed-verify@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.077 | 0% |
| crypto | `sha2-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| crypto | `hmac-sha512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| crypto | `curve25519-ed-verify` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `curve25519-x25519` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| crypto | `sha2-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| crypto | `hmac-sha512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| crypto | `gcm-seal-256@wolfssl` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.062 | 0% |
| crypto | `curve25519-x25519@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0.012 | 0.006 | 0 | 0.055 | 1% |
| crypto | `gcm-seal-128@wolfssl` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0.002 | 0 | 0.044 | 0% |
| crypto | `gcm-open-128@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.047 | 0% |
| crypto | `hmac-sha256` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| crypto | `sha2-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| crypto | `sha2-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| crypto | `gcm-seal-256` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0.003 | 0 | 0.05 | 1% |
| crypto | `hmac-sha256@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| crypto | `gcm-seal-128` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.034 | 0% |
| crypto | `gcm-open-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.035 | 0% |
| crypto | `chacha-open@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| crypto | `chacha-seal@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| crypto | `chacha-open` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.008 | 0% |
| crypto | `chacha-seal` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0.001 | 0 | 0.008 | 0% |
| data | `bits-multiply-wide-u64` | 0 | 0 | 0 | 0.015 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-read-u32-big` | 0 | 0 | 0 | 0 | 0% | 0 | 0.008 | 0 | 0.008 | 2% |
| data | `map-remove-u64` | 1.81 | 0 | 0 | 222 | 2% | 0.125 | 0.125 | 4.69 | 472 | 8% |
| data | `random-next` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.012 | 2% |
| data | `map-count-u64` | 0.533 | 0 | 0 | 19.4 | 0% | 0.044 | 0.044 | 3.91 | 220 | 13% |
| data | `map-lookup-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| data | `pool-allocate-free` | 0 | 0 | 0 | 0.6 | 0% | 0 | 0 | 0 | 2.13 | 1% |
| data | `random-normal` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.036 | 0% |
| data | `arena-allocate` | 0 | 0 | 0 | 179 | 7% | 0 | 0 | 0 | 179 | 20% |
| data | `heap-allocate-free` | 0.121 | 0 | 0 | 1.94 | 0% | 0 | 0 | 0.047 | 1.74 | 0% |
| data | `cmp-hash-bytes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.008 | 0% |
| data | `random-shuffle` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-uleb128` | 0 | 0 | 0 | 44.7 | 1% | 0 | 0 | 0 | 0.037 | 0% |
| data | `zone-allocate` | 1.13 | 0.133 | 0 | 1.68e+03 | 27% | 0.667 | 0.667 | 0 | 1.68e+03 | 66% |
| data | `bits-ones-u64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `map-lookup-bytes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `map-count-bytes` | 0.75 | 0 | 0 | 41.9 | 1% | 0.083 | 0.083 | 3.83 | 220 | 2% |
| data | `sort-by-record` | 0 | 0 | 0 | 0.075 | 0% | 0.025 | 0.025 | 0.025 | 9.78 | 0% |
| data | `vec-push-u64` | 0.152 | 0 | 0.239 | 44.6 | 1% | 0.152 | 0.152 | 7.83 | 3.97e+03 | 82% |
| data | `region-allocate` | 1.33 | 0 | 0 | 21.3 | 1% | 0.038 | 0.038 | 29.9 | 1.29e+03 | 40% |
| data | `sort-f64` | 0 | 0 | 0 | 0.045 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| data | `tree-build` | 0.022 | 0 | 0.06 | 9.38 | 1% | 0.033 | 0.033 | 6.96 | 1.83e+03 | 88% |
| data | `sort-u64` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `cmp-hash-word` | 0 | 0 | 0 | 0.025 | 0% | 0 | 0 | 0 | 0.025 | 0% |
| data | `vec-append-bytes` | 0.032 | 0 | 0.04 | 2.51 | 0% | 0.02 | 0.02 | 6.98 | 1.27e+03 | 50% |
| data | `cache-clean-cacheless` | 0 | 0 | 0 | 0 | 0% | — | — | — | — | — |
| images | `jpeg-encode-444@simd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 33.4 | 3% |
| images | `jpeg-decode-444@simd` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.167 | 0% |
| images | `jpeg-decode-420@simd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.062 | 0% |
| images | `jpeg-decode-420` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-encode-444` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 33.2 | 0% |
| images | `qoi-encode-rgb` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.308 | 56.1 | 1% |
| images | `qoi-encode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.308 | 58.2 | 2% |
| images | `jpeg-decode-444` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-444@stb` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 1.5 | 234 | 3% |
| images | `jpeg-decode-420@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0.062 | 0 | 0.062 | 0% |
| images | `qoi-decode-rgba` | 0 | 0 | 0 | 0.033 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `qoi-decode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| images | `png-decode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| images | `png-decode-rgba@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.111 | 0% |
| images | `png-decode-rgb` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgb@libpng` | 0 | 0 | 0 | 0 | 1% | 0 | 0.083 | 0 | 0 | 0% |
| images | `png-decode-gray@libpng` | 0 | 0 | 0 | 0.038 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-gray` | 0 | 0 | 0 | 0.038 | 0% | 0 | 0 | 0 | 0.038 | 0% |
| images | `png-decode-rgba@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.333 | 81.9 | 0% |
| images | `png-decode-gray@stb` | 0 | 0 | 0 | 0.038 | 0% | 0.038 | 0.038 | 0.038 | 6.23 | 0% |
| images | `png-decode-rgb@stb` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.25 | 45.3 | 0% |
| images | `jpeg-encode-444@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 27.6 | 0% |
| images | `png-encode-rgba@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 156 | 0% |
| images | `png-encode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 182 | 0% |
| images | `png-encode-rgb@libpng` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 9.62 | 0% |
| images | `png-encode-rgb` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 116 | 0% |
| images | `png-encode-gray@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0.04 | 0 | 5.64 | 0% |
| images | `png-encode-gray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 16 | 529 | 3% |
| images | `png-encode-rgba@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.333 | 252 | 0% |
| images | `png-encode-rgb@stb` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.375 | 110 | 0% |
| images | `png-encode-gray@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 36 | 1.45e+03 | 2% |
| linalg | `geometry-rotate-f32` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.001 | 2% |
| linalg | `dense-singular-values-f64` | 0 | 0 | 0 | 0.155 | 0% | 0.017 | 0.017 | 0 | 2.26 | 1% |
| linalg | `geometry-multiply4-f32` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-cholesky-f64` | 0 | 0 | 0 | 0.01 | 0% | 0.001 | 0.001 | 0 | 0.281 | 2% |
| linalg | `dense-lu-solve-f64` | 0 | 0 | 0 | 0.027 | 0% | 0.003 | 0.003 | 0 | 0.641 | 2% |
| linalg | `sparse-cg-f64` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0 | 1% |
| linalg | `dense-qr-f64` | 0 | 0 | 0 | 0.051 | 0% | 0.006 | 0.006 | 0 | 1.36 | 0% |
| linalg | `dense-lu-solve-f32` | 0 | 0 | 0 | 0.017 | 0% | 0.002 | 0.002 | 0 | 0.215 | 0% |
| linalg | `dense-symmetric-eigen-f64` | 0 | 0 | 0 | 0.171 | 0% | 0.029 | 0.029 | 0.014 | 6.19 | 1% |
| linalg | `dense-eigenvalues-f64` | 0 | 0 | 0 | 0.255 | 0% | 0.02 | 0.02 | 0 | 1.29 | 0% |
| linalg | `geometry-multiply4-f64` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 1% |
| linalg | `dense-least-squares-f64` | 0 | 0 | 0 | 0.033 | 0% | 0.004 | 0.004 | 0 | 0.431 | 0% |
| linalg | `dense-symmetric-eigenvalues-f64` | 0 | 0 | 0 | 0.104 | 0% | 0.013 | 0.026 | 0 | 2.49 | 0% |
| linalg | `sparse-multiply-vector-f64` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0 | 0% |
| linalg | `geometry-inverse4-f64` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| linalg | `geometry-inverse4-f32` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| linalg | `dense-multiply-f64` | 0 | 0 | 0 | 0.011 | 0% | 0.003 | 0.003 | 0 | 0.618 | 0% |
| linalg | `dense-multiply-f32` | 0 | 0 | 0 | 0.005 | 0% | 0.001 | 0.001 | 0 | 0.218 | 0% |
| linalg | `sparse-gmres-f64` | 0 | 0 | 0 | 0.042 | 0% | 0.014 | 0 | 0 | 0.972 | 0% |
| methods | `optimize-bfgs-f64` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| methods | `distribution-normal-below-f64` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0.067 | 1% |
| methods | `ode-rodas-f64` | 0 | 0 | 0 | 0.053 | 0% | 0 | 0 | 0 | 0.117 | 0% |
| methods | `fourier-real-f64` | 0 | 0 | 0 | 2.65 | 0% | 0 | 0.003 | 0 | 0.879 | 0% |
| methods | `ode-dormand-prince-f64` | 0 | 0 | 0 | 0.026 | 0% | 0 | 0 | 0 | 0.043 | 0% |
| methods | `distribution-student-t-quantile-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| methods | `fourier-forward-f64` | 0 | 0 | 0 | 1.55 | 0% | 0 | 0 | 0 | 0.778 | 0% |
| methods | `calculus-integrate-f64` | 0 | 0 | 0 | 0.032 | 0% | 0 | 0 | 0 | 0.127 | 0% |
| methods | `fourier-forward-f32` | 0 | 0 | 0 | 0.46 | 0% | 0 | 0 | 0 | 0.46 | 0% |
| methods | `distribution-gamma-below-f64` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 0 | 0.103 | 0% |
| methods | `learn-kmeans-f64` | 0 | 0 | 0 | 0.126 | 0% | 0 | 0 | 0 | 0.099 | 0% |
| methods | `pde-grid-diffusion-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 4.58 | 1% |
| methods | `pde-rate-f64` | 0 | 0 | 0 | 0.788 | 0% | 0 | 0 | 0 | 0.788 | 1% |
| methods | `calculus-root-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0.01 | 0 | 0.04 | 0% |
| methods | `filter-fir-f64` | 0 | 0 | 0 | 1.47 | 0% | 0 | 0 | 0 | 1.44 | 0% |
| methods | `fourier-prepare-f64` | 0 | 0 | 0 | 0.291 | 0% | 0.001 | 0.001 | 0.002 | 0.31 | 0% |
| methods | `interpolation-cubic-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.029 | 0% |
| methods | `filter-cascade-f64` | 0 | 0 | 0 | 8.79 | 1% | 0 | 0 | 0 | 8.8 | 0% |
| methods | `interpolation-natural-spline-f64` | 0 | 0 | 0 | 1.36 | 0% | 0.014 | 0.014 | 5.98 | 753 | 47% |
| methods | `learn-least-squares-f64` | 0 | 0 | 0 | 2.73 | 0% | 0 | 0 | 0 | 2.66 | 0% |
| methods | `statistics-regression-f64` | 0 | 0 | 0 | 0.034 | 0% | 0 | 0.009 | 0 | 0.009 | 0% |
| methods | `optimize-nelder-mead-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0.027 | 0% |
| methods | `learn-nearest-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `statistics-variance-f64` | 0 | 0 | 0 | 0.007 | 1% | 0 | 0 | 0 | 0.007 | 0% |
| methods | `statistics-variance-f32` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `complex-multiply-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `big-multiply` | 0.002 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.014 | 1% |
| numbers | `special-beta-lower-f64` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| numbers | `big-divide` | 0.001 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0.007 | 1% |
| numbers | `big-decimal` | 0.004 | 0 | 0 | 0.057 | 0% | 0 | 0.002 | 0 | 0.035 | 0% |
| numbers | `complex-divide-f64` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| numbers | `polynomial-roots-f64` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `complex-exp-f32` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| numbers | `complex-exp-f64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0.004 | 0 | 0.008 | 0% |
| numbers | `math-pow-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0 | 1% |
| numbers | `big-power-modulo` | 0.005 | 0 | 0 | 0.088 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| numbers | `math-exp-f32` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-log-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| numbers | `math-exp-f64` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `polynomial-chebyshev-fit-f64` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.017 | 0% |
| numbers | `special-gamma-lower-f64` | 0 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0.021 | 0% |
| numbers | `math-sin-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| numbers | `math-sin-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0.006 | 0 | 0.006 | 0% |
| numbers | `polynomial-evaluate-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| numbers | `big-gcd` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-bessel-j-f64` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.067 | 0% |
| numerics | `bits-multiply-wide@clang` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-64k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0.001 | 0 | 0.001 | 0% |
| numerics | `masked-gain-f32-4k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-multiply@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 7% |
| numerics | `masked-gain-f32-1m@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-64k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-4k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-1m` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-64k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-4k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-multiply` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.026 | 3% |
| numerics | `masked-invert-u8-1m@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `bits-multiply-wide` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0 | 3% |
| numerics | `u128-divide` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-divide@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-64k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-divide@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0.167 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-4k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-divide` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 8% |
| numerics | `masked-invert-u8-1m` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-modulo` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-modulo` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-modulo@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-modulo@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-f16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-add-carry@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-f16` | 0 | 0 | 0 | 0.005 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-f16` | 0 | 0 | 0 | 0 | 0% | 0 | 0.004 | 0 | 0 | 0% |
| numerics | `u128-multiply-wide-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| numerics | `u128-multiply` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.006 | 0% |
| numerics | `slice-crop-read` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-divide-by-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-divide-by-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.1 | 0% |
| numerics | `u128-modulo-by-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `reduced-widen-f16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| numerics | `u128-modulo-by-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.091 | 0% |
| numerics | `slice-reversed-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-bf16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-bf16` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.006 | 1% |
| numerics | `u128-add-carry` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `u128-multiply-wide-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-transpose-copy` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-reversed-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| numerics | `view-crop-read` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0 | 1% |
| numerics | `slice-transpose-copy` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-bf16` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-bf16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| regex | `rebar-words-ru@pcre2-jit` | 0 | 0 | 0 | 6.33 | 0% | 0 | 0 | 0 | 1 | 1% |
| regex | `rebar-words-ru@pcre2` | 0 | 0 | 0 | 6.33 | 0% | 0 | 0 | 0 | 0.667 | 0% |
| regex | `regex-compile@pcre2` | 0.001 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-words-ru@re2` | 0 | 0 | 0 | 6.33 | 0% | 0 | 0 | 0 | 0 | 2% |
| regex | `regex-variants` | 0 | 0 | 0 | 5.21 | 0% | 0 | 0 | 0 | 0.105 | 0% |
| regex | `rebar-words-en@pcre2-jit` | 0 | 0 | 0 | 0.467 | 0% | 0 | 0 | 0 | 0.267 | 0% |
| regex | `regex-level@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| regex | `rebar-alternation-casei-ru` | 0 | 0 | 0 | 0.171 | 0% | 0 | 0 | 0.006 | 0.206 | 0% |
| regex | `rebar-words-ru` | 0 | 0 | 0 | 6.33 | 0% | 0 | 0 | 0.667 | 20.3 | 0% |
| regex | `rebar-words-en` | 0 | 0 | 0 | 0.467 | 0% | 0 | 0 | 0 | 0.067 | 0% |
| regex | `rebar-literal-casei-ru@pcre2-jit` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-words-en@pcre2` | 0 | 0 | 0 | 0.467 | 0% | 0 | 0 | 0 | 0.067 | 0% |
| regex | `regex-replace@pcre2-jit` | 0 | 0 | 0 | 3.21 | 0% | 0 | 0 | 0 | 0.03 | 1% |
| regex | `regex-compile@re2` | 0.001 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-capture-en` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-en@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-ip` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-ip@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.013 | 0% |
| regex | `rebar-letters-ru@pcre2-jit` | 0 | 0 | 0 | 1.67 | 0% | 0 | 0 | 0 | 0.043 | 0% |
| regex | `regex-compile@pcre2-jit` | 0.001 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-level` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-letters-ru` | 0 | 0 | 0 | 1.67 | 0% | 0 | 0 | 0.014 | 0.159 | 0% |
| regex | `regex-captures@pcre2-jit` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-en` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-script` | 0 | 0 | 0 | 0.16 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| regex | `rebar-alternation-en` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-variants@re2` | 0 | 0 | 0 | 5.21 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-casei-ru@re2` | 0 | 0 | 0 | 0.171 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-replace@pcre2` | 0 | 0 | 0 | 3.21 | 0% | 0 | 0 | 0 | 0.03 | 0% |
| regex | `regex-script@re2` | 0 | 0 | 0 | 0.16 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-letters-ru@re2` | 0 | 0 | 0 | 1.67 | 0% | 0 | 0 | 0.029 | 3.13 | 0% |
| regex | `regex-script@pcre2-jit` | 0 | 0 | 0 | 0.16 | 0% | 0 | 0 | 0 | 0.043 | 0% |
| regex | `rebar-literal-ru@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-words-en@re2` | 0 | 0 | 0 | 0.467 | 0% | 0 | 0 | 0 | 0.067 | 0% |
| regex | `rebar-literal-en@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-replace` | 0 | 0 | 0 | 3.21 | 0% | 0 | 0.015 | 0 | 3.21 | 0% |
| regex | `rebar-literal-ru` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-level@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-ru` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-literal-casei-ru` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-casei-en` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.003 | 0.011 | 0% |
| regex | `regex-captures` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-en@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-casei-ru@pcre2-jit` | 0 | 0 | 0 | 0.171 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| regex | `regex-level@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| regex | `rebar-literal-casei-en` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-letters-ru@pcre2` | 0 | 0 | 0 | 1.67 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| regex | `rebar-capture-en@pcre2-jit` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-ip@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0.004 | 0 | 0 | 0% |
| regex | `regex-replace@re2` | 0 | 0 | 0 | 3.21 | 0% | 0.045 | 0.045 | 6.94 | 823 | 6% |
| regex | `regex-ip@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| regex | `regex-captures@re2` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-variants@pcre2-jit` | 0 | 0 | 0 | 5.21 | 0% | 0 | 0 | 0 | 0.105 | 0% |
| regex | `regex-script@pcre2` | 0 | 0 | 0 | 0.16 | 0% | 0 | 0 | 0 | 0.021 | 0% |
| regex | `regex-compile` | 0.001 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| regex | `rebar-capture-en@re2` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-casei-en@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-alternation-en@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-capture-en@pcre2` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-captures@pcre2` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-casei-en@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| regex | `rebar-alternation-en@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-ru@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-variants@pcre2` | 0 | 0 | 0 | 5.21 | 0% | 0 | 0 | 0 | 0.053 | 0% |
| regex | `rebar-alternation-en@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-casei-ru@pcre2` | 0 | 0 | 0 | 0.171 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| regex | `rebar-literal-casei-en@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-ru@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-ru@re2` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-casei-en@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-en@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-en@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-ru@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-ru@pcre2` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-ru@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-ru@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| scripts | `unicode-script-lookup` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| scripts | `regex-script` | 0 | 0 | 0 | 0.183 | 0% | 0 | 0 | 0 | 0 | 0% |
| scripts | `unicode-script-runs` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| scripts | `regex-script@pcre2` | 0 | 0 | 0 | 0.183 | 0% | 0 | 0 | 0 | 0.022 | 0% |
| sql | `sqlite-insert` | 0 | 0 | 0 | 0.657 | 0% | 0 | 0 | 0.057 | 0.657 | 0% |
| sql | `sqlite-point-select` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| sql | `sqlite-scan` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-decode-windows-1252` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-decode-shift-jis` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `locale-integer-de` | 0.075 | 0 | 0.175 | 2.55 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `encoding-utf16-from-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-utf16-to-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-compile` | 0.001 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `locale-decimal-de` | 0.091 | 0 | 0.182 | 2.36 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `text-find` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| text | `text-replace` | 0.002 | 0 | 0.019 | 0.608 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| text | `text-split` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-nfc` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-nfd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.056 | 0% |
| text | `regex-level@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-compile@pcre2` | 0.001 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| text | `text-parse-i64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-words` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.136 | 0% |
| text | `unicode-graphemes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.05 | 1% |
| text | `regex-ip@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| text | `regex-variants` | 0 | 0 | 0 | 4.95 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-lower` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.047 | 0% |
| text | `unicode-fold` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.048 | 0% |
| text | `text-find-byte` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-replace@pcre2` | 0.014 | 0 | 0.116 | 3.16 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| text | `text-parse-f64` | 0 | 0 | 0 | 0.024 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-i64` | 0.034 | 0 | 0.103 | 3.48 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-f64` | 0.087 | 0 | 0.391 | 22.4 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-level` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-ip` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-captures@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-replace` | 0.014 | 0 | 0.116 | 3.16 | 0% | 0.043 | 0.043 | 6.94 | 822 | 7% |
| text | `regex-captures` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-variants@pcre2` | 0 | 0 | 0 | 4.95 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-aes@openssl` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.009 | 1% |
| tls | `tls-chacha@openssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.002 | 2% |
| tls | `tls-handshake@openssl` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0.013 | 0.193 | 2% |
| tls | `tls-handshake` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0.004 | 0.21 | 0% |
| tls | `tls-handshake@wolfssl` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0.004 | 0.202 | 0% |
| tls | `tls-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-small@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-small@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-chacha` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| tls | `tls-chacha@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| tls | `tls-aes` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0.001 | 0 | 0.014 | 0% |
| tls | `tls-aes@wolfssl` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| wire | `hex-encode` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-dom` | 0 | 0 | 0 | 0 | 0% | 0.007 | 0.007 | 6.99 | 201 | 44% |
| wire | `base64-decode` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| wire | `hex-decode` | 0 | 0 | 0 | 0.031 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `csv-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0.008 | 0 | 0 | 0% |
| wire | `url-parse` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| wire | `xml-read` | 0 | 0 | 0 | 0 | 0% | 0.006 | 0.006 | 0.012 | 0.439 | 0% |
| wire | `xml-write` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 7 | 225 | 26% |
| wire | `json-read` | 0 | 0 | 0 | 0 | 0% | 0.003 | 0.005 | 3.99 | 127 | 36% |
| wire | `msgpack-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.002 | 0.02 | 0% |
| wire | `url-resolve` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| wire | `toml-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.033 | 0.967 | 0% |
| wire | `json-write` | 0 | 0 | 0 | 0 | 0% | 0.004 | 0.004 | 4 | 154 | 46% |
| wire | `url-encode` | 0 | 0 | 0 | 0.019 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `csv-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.73 | 0% |
| wire | `url-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `msgpack-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 83 | 150 | 56% |
| wire | `date-format-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `date-parse-rfc3339` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `toml-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| wire | `base64-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `cbor-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| wire | `cbor-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.021 | 0.646 | 0% |
| x509 | `x509-trust@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-chain` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| x509 | `x509-chain@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| x509 | `x509-chain@openssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0.001 | 0.1 | 0% |
| x509 | `x509-parse` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-trust@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-trust` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| x509 | `x509-malformed@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
