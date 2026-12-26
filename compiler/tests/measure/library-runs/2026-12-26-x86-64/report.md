# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- AMD EPYC-Milan Processor, Linux 6.12.122+deb13-cloud-amd64, core 3, 5 runs a side; refine dev (bc7c36e0), built from bc7c36e0e26a02b22ae1adfbeabc126f348d4918

Geometric means of positive primary ratios by part

| part | AMD EPYC-Milan Processor |
|---|---:|
| compression | 1.10× |
| corpora | 0.98× |
| crypto | 2.23× |
| data | 2.13× |
| images | 1.23× |
| linalg | 1.74× |
| methods | 1.10× |
| numbers | 2.05× |
| numerics | 2.68× |
| regex | 1.65× |
| scripts | 0.87× |
| sql | 1.06× |
| text | 1.38× |
| tls | 2.12× |
| wire | 1.24× |
| x509 | 0.48× |

| part | operation | stated size | Landin µs | reference | reference µs | × (AMD EPYC-Milan Processor) |
|---|---|---|---:|---|---:|---:|
| compression | `crc32` | CRC-32 over the 1 MiB server log | 331 | zlib crc32 | 191 | 1.73 |
| compression | `deflate-stored` | decode a 1 MiB server log in stored DEFLATE blocks of up to 65,535 bytes | 114 | zlib inflate raw | 96.6 | 1.18 |
| compression | `deflate-encode` | encode the 1 MiB server log to raw fixed Huffman DEFLATE, check the last round trip | 8,959 | zlib deflateInit2 level 1 Z_FIXED | 7,634 | 1.17 |
| compression | `gzip-small` | decode one gzip member holding at least 256 bytes of whole server-log lines | 1.09 | zlib inflate gzip | 0.943 | 1.15 |
| compression | `deflate-decode` | decode the 1 MiB server log from raw fixed Huffman DEFLATE | 3,613 | zlib inflate raw | 3,348 | 1.08 |
| compression | `adler32` | Adler-32 over the 1 MiB server log | 180 | zlib adler32 | 305 | 0.59 |
| corpora | `inflate-xml@libdeflate` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 7,041 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 2,587 | 2.72 |
| corpora | `inflate-dickens@libdeflate` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 33,961 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 12,973 | 2.62 |
| corpora | `inflate-xml@zlibng` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 7,041 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 3,168 | 2.22 |
| corpora | `inflate-dickens@zlibng` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 33,961 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 15,368 | 2.21 |
| corpora | `inflate-x-ray@libdeflate` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 43,463 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 20,794 | 2.09 |
| corpora | `inflate-x-ray@zlibng` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 43,463 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 24,247 | 1.79 |
| corpora | `inflate-x-ray@miniz` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 43,463 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 34,143 | 1.27 |
| corpora | `deflate-xml` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 28,835 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 25,318 | 1.14 |
| corpora | `inflate-x-ray` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 43,463 | zlib 1.3.2 inflate raw | 38,875 | 1.12 |
| corpora | `deflate-dickens` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 122,192 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 115,066 | 1.06 |
| corpora | `deflate-dickens@miniz` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 122,192 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 119,025 | 1.03 |
| corpora | `inflate-dickens` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 33,961 | zlib 1.3.2 inflate raw | 33,594 | 1.01 |
| corpora | `inflate-xml` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 7,041 | zlib 1.3.2 inflate raw | 6,968 | 1.01 |
| corpora | `inflate-xml@miniz` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 7,041 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 7,043 | 1.00 |
| corpora | `inflate-dickens@miniz` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 33,961 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 34,026 | 1.00 |
| corpora | `deflate-xml@miniz` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 28,835 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 33,134 | 0.87 |
| corpora | `deflate-x-ray@miniz` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 89,697 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 135,292 | 0.66 |
| corpora | `deflate-x-ray` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 89,697 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 138,264 | 0.65 |
| crypto | `gcm-seal-256@wolfssl` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 859 | wolfSSL 5.9.1 wc_AesGcmEncrypt 256-bit (accelerated) | 15.2 | 56.67 |
| crypto | `gcm-open-128@wolfssl` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 704 | wolfSSL 5.9.1 wc_AesGcmDecrypt 128-bit (accelerated) | 14 | 50.34 |
| crypto | `gcm-seal-128@wolfssl` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 702 | wolfSSL 5.9.1 wc_AesGcmEncrypt 128-bit (accelerated) | 14 | 50.29 |
| crypto | `blake3-hash@libblake3` | BLAKE3 of 64 KiB (65,536 bytes) | 649 | libblake3 1.8.5 blake3_hasher (SIMD-accelerated) | 19.8 | 32.72 |
| crypto | `curve25519-ed-sign@wolfssl` | 16 Ed25519 signatures over a 256-byte message | 5,347 | wolfSSL 5.9.1 wc_ed25519_sign_msg (accelerated) | 408 | 13.12 |
| crypto | `hmac-sha256@wolfssl` | HMAC-SHA256 of 64 KiB with a 32-byte key | 383 | wolfSSL 5.9.1 wc_Hmac (WC_SHA256, accelerated) | 38.1 | 10.05 |
| crypto | `sha2-256@wolfssl` | SHA-256 of 64 KiB (65,536 bytes) | 378 | wolfSSL 5.9.1 wc_Sha256 (accelerated) | 39.1 | 9.67 |
| crypto | `curve25519-ed-verify@wolfssl` | 16 Ed25519 verifications over a 256-byte message | 4,663 | wolfSSL 5.9.1 wc_ed25519_verify_msg (accelerated) | 515 | 9.06 |
| crypto | `curve25519-x25519@wolfssl` | 16 X25519 scalar multiplications | 2,908 | wolfSSL 5.9.1 wc_curve25519_generic (accelerated) | 382 | 7.62 |
| crypto | `sha3-256@wolfssl` | SHA3-256 of 64 KiB (65,536 bytes) | 1,215 | wolfSSL 5.9.1 wc_Sha3_256 (accelerated) | 180 | 6.76 |
| crypto | `sha3-512@wolfssl` | SHA3-512 of 64 KiB (65,536 bytes) | 2,275 | wolfSSL 5.9.1 wc_Sha3_512 (accelerated) | 341 | 6.68 |
| crypto | `blake3-hash` | BLAKE3 of 64 KiB (65,536 bytes) | 649 | portable C BLAKE3 (scalar compression, no SIMD) | 101 | 6.40 |
| crypto | `chacha-seal@wolfssl` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 205 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Encrypt (accelerated) | 37.7 | 5.45 |
| crypto | `chacha-open@wolfssl` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 207 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Decrypt (accelerated) | 38.2 | 5.42 |
| crypto | `hmac-sha512@wolfssl` | HMAC-SHA512 of 64 KiB with a 64-byte key | 345 | wolfSSL 5.9.1 wc_Hmac (WC_SHA512, accelerated) | 76.6 | 4.50 |
| crypto | `curve25519-ed-sign` | 16 Ed25519 signatures over a 256-byte message | 5,347 | Monocypher 4.0.3 crypto_ed25519_key_pair + crypto_ed25519_sign (portable C) | 1,195 | 4.47 |
| crypto | `sha2-512@wolfssl` | SHA-512 of 64 KiB (65,536 bytes) | 326 | wolfSSL 5.9.1 wc_Sha512 (accelerated) | 73.7 | 4.42 |
| crypto | `sha3-256` | SHA3-256 of 64 KiB (65,536 bytes) | 1,215 | libtomcrypt 1.18.2 sha3_256 (portable C) | 293 | 4.15 |
| crypto | `sha3-512` | SHA3-512 of 64 KiB (65,536 bytes) | 2,275 | libtomcrypt 1.18.2 sha3_512 (portable C) | 568 | 4.01 |
| crypto | `curve25519-ed-verify` | 16 Ed25519 verifications over a 256-byte message | 4,663 | Monocypher 4.0.3 crypto_ed25519_check (portable C) | 1,704 | 2.74 |
| crypto | `curve25519-x25519` | 16 X25519 scalar multiplications | 2,908 | Monocypher 4.0.3 crypto_x25519 (portable C) | 1,126 | 2.58 |
| crypto | `hmac-sha512` | HMAC-SHA512 of 64 KiB with a 64-byte key | 345 | BearSSL 0.6 br_hmac over br_sha512 (portable C) | 149 | 2.32 |
| crypto | `sha2-512` | SHA-512 of 64 KiB (65,536 bytes) | 326 | BearSSL 0.6 br_sha512 (portable C) | 146 | 2.23 |
| crypto | `sha2-256` | SHA-256 of 64 KiB (65,536 bytes) | 378 | BearSSL 0.6 br_sha256 (portable C) | 218 | 1.74 |
| crypto | `hmac-sha256` | HMAC-SHA256 of 64 KiB with a 32-byte key | 383 | BearSSL 0.6 br_hmac over br_sha256 (portable C) | 233 | 1.65 |
| crypto | `chacha-seal` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 205 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 140 | 1.47 |
| crypto | `chacha-open` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 207 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 142 | 1.46 |
| crypto | `gcm-seal-128` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 702 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 603 | 1.16 |
| crypto | `gcm-open-128` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 704 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 607 | 1.16 |
| crypto | `gcm-seal-256` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 859 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 760 | 1.13 |
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 3,701 | memcpy and __builtin_bswap32, as C reads one | 80.6 | 45.92 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 4,466 | unsigned __int128 multiplication | 478 | 9.34 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 1,584 | __builtin_popcountll at -march=native | 335 | 4.73 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 9,014 | klib khash (KHASH_MAP_INIT_INT64) | 2,305 | 3.91 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 6,744 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 1,727 | 3.91 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 20,662 | klib khash kh_put, kh_del | 5,486 | 3.77 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 4,772 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,267 | 3.77 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 2,724 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 903 | 3.02 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 3,469 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 1,236 | 2.81 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 3,770 | klib khash kh_get | 1,475 | 2.56 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 17,761 | none in a library: the plain C LEB128 loops | 6,976 | 2.55 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 14,194 | none in a library: a plain C free list threaded through the free slots | 5,784 | 2.45 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 3,799 | glibc malloc and free | 1,553 | 2.45 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 16,442 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 7,671 | 2.14 |
| data | `random-normal` | sum of 200,000 normal draws | 6,015 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 2,846 | 2.11 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 10,181 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 6,432 | 1.58 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 14,759 | C qsort with a comparison function | 10,325 | 1.43 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 8,264 | C++ std::vector push_back without reserve | 5,990 | 1.38 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 7,116 | klib khash kh_get (KHASH_MAP_INIT_STR) | 5,299 | 1.34 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 5,459 | C++ std::sort | 6,147 | 0.89 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 10,899 | SipHash reference C implementation of the word's 8 little-endian bytes | 14,164 | 0.77 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 3,519 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 5,534 | 0.64 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 1,916 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 3,219 | 0.60 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 4,525 | C++ std::sort | 7,629 | 0.59 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 1,593 | C++ std::vector<uint8_t>::insert at the end | 4,197 | 0.38 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 2,588 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — |
| images | `jpeg-encode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,356 | libjpeg-turbo with SIMD, the same tables | 10,266 | 5.10 |
| images | `jpeg-decode-420@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 21,906 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 5,712 | 3.83 |
| images | `jpeg-decode-444@simd` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 28,898 | libjpeg-turbo with SIMD, JDCT_ISLOW, chroma replicated | 7,696 | 3.75 |
| images | `jpeg-decode-420` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 21,906 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 9,856 | 2.22 |
| images | `jpeg-decode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 28,898 | libjpeg-turbo without SIMD (JSIMD_FORCENONE=1), JDCT_ISLOW, chroma replicated | 14,997 | 1.93 |
| images | `qoi-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 31,665 | qoi.h qoi_encode | 16,545 | 1.91 |
| images | `qoi-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 30,730 | qoi.h qoi_encode | 16,083 | 1.91 |
| images | `jpeg-decode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 28,898 | stb_image stbi_load_from_memory, smooth upsampling | 15,526 | 1.86 |
| images | `jpeg-decode-420@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 21,906 | stb_image stbi_load_from_memory, smooth upsampling | 12,492 | 1.75 |
| images | `qoi-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,249 | qoi.h qoi_decode | 10,183 | 1.60 |
| images | `qoi-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 15,447 | qoi.h qoi_decode | 10,385 | 1.49 |
| images | `png-decode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 47,760 | libspng spng_decode_image SPNG_FMT_PNG | 36,038 | 1.33 |
| images | `png-decode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 37,815 | libspng spng_decode_image SPNG_FMT_PNG | 28,744 | 1.32 |
| images | `png-decode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 37,815 | libpng png_read_image | 28,986 | 1.30 |
| images | `png-decode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 47,760 | libpng png_read_image | 36,665 | 1.30 |
| images | `png-decode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,564 | libpng png_read_image | 14,126 | 1.17 |
| images | `png-decode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 47,760 | stb_image stbi_load_from_memory | 43,564 | 1.10 |
| images | `png-decode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,564 | stb_image stbi_load_from_memory | 15,429 | 1.07 |
| images | `png-decode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 37,815 | stb_image stbi_load_from_memory | 35,629 | 1.06 |
| images | `png-decode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,564 | libspng spng_decode_image SPNG_FMT_PNG | 15,900 | 1.04 |
| images | `jpeg-encode-444` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,356 | libjpeg-turbo without SIMD, JDCT_ISLOW, every quantizer 2, 4:4:4, standard tables | 54,132 | 0.97 |
| images | `png-encode-rgba@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 71,296 | libpng, filter none, zlib level 1 Z_FIXED | 102,779 | 0.69 |
| images | `png-encode-rgba` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 71,296 | libspng, filter none, zlib level 1 Z_FIXED | 103,388 | 0.69 |
| images | `png-encode-rgb@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,154 | libpng, filter none, zlib level 1 Z_FIXED | 80,518 | 0.65 |
| images | `png-encode-rgb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,154 | libspng, filter none, zlib level 1 Z_FIXED | 81,348 | 0.64 |
| images | `jpeg-encode-444@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,356 | stb_image_write quality 100 (every quantizer 1), 4:4:4 | 94,632 | 0.55 |
| images | `png-encode-gray@libpng` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,354 | libpng, filter none, zlib level 1 Z_FIXED | 32,318 | 0.51 |
| images | `png-encode-gray` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,354 | libspng, filter none, zlib level 1 Z_FIXED | 33,393 | 0.49 |
| images | `png-encode-rgba@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 71,296 | stb_image_write, filter none, level 1 (its own deflate) | 255,927 | 0.28 |
| images | `png-encode-rgb@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 52,154 | stb_image_write, filter none, level 1 (its own deflate) | 204,863 | 0.25 |
| images | `png-encode-gray@stb` | 4 Kodak images of 768 by 512 pixels (one 512 by 768), each rep converts all four | 16,354 | stb_image_write, filter none, level 1 (its own deflate) | 85,054 | 0.19 |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 6,332 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,989 | 3.18 |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 752 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 270 | 2.78 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 625 | OpenBLAS LAPACKE_sgesv | 236 | 2.65 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 2,644 | none: a plain C loop | 1,020 | 2.59 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 3,966 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,607 | 2.47 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 452 | OpenBLAS LAPACKE_dpotrf 'L' | 187 | 2.42 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 6,545 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 2,769 | 2.36 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 8,997 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 4,173 | 2.16 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 921 | OpenBLAS LAPACKE_dgesv | 441 | 2.09 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 1,894 | GSL gsl_spblas_dgemv on CSR | 981 | 1.93 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,358 | OpenBLAS LAPACKE_dgels 'N' | 706 | 1.92 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 2,247 | OpenBLAS LAPACKE_dgeqrf | 1,192 | 1.88 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 4,531 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,532 | 1.79 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 2,828 | none: a plain C loop | 1,837 | 1.54 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 3,013 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,612 | 1.15 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 439 | OpenBLAS cblas_sgemm | 387 | 1.14 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 3,226 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,876 | 1.12 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 787 | OpenBLAS cblas_dgemm | 770 | 1.02 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 4,715 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 14,261 | 0.33 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 2,214 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 465 | 4.76 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 196 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 42.7 | 4.59 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 4,887 | GSL gsl_cdf_ugaussian_P | 1,156 | 4.23 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 4,161 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 1,248 | 3.33 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 271 | GSL gsl_cdf_tdist_Pinv | 83 | 3.27 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 3,074 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 1,182 | 2.60 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 7,388 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 3,028 | 2.44 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 2,341 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 1,218 | 1.92 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 3,978 | GSL gsl_cdf_gamma_P | 2,142 | 1.86 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 875 | none in GSL: a plain C loop over the same compressed rows | 500 | 1.75 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 3,728 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 2,514 | 1.48 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 13,972 | GSL gsl_fit_linear | 10,583 | 1.32 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 770 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 590 | 1.30 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 2,488 | none in FFTW or GSL: a plain C loop, the direct form | 1,943 | 1.28 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 540 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 458 | 1.18 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 690 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 630 | 1.09 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 494 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 493 | 1.00 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 11,329 | GSL gsl_spline_eval with a gsl_interp_accel | 13,187 | 0.86 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 3,535 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 4,210 | 0.84 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 3,117 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 5,368 | 0.58 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 3,330 | GSL gsl_multifit_linear on the features after a column of ones | 6,046 | 0.55 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,614 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 3,013 | 0.54 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 2,147 | GSL gsl_stats_variance | 16,728 | 0.13 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 1,896 | GSL gsl_stats_float_variance | 16,542 | 0.11 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 421 | none in GSL: a plain C brute-force loop | 13,282 | 0.03 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 139 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 17.2 | 8.09 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 307 | GMP mpz_mul | 72.5 | 4.24 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 1,097 | GSL gsl_sf_beta_inc | 315 | 3.48 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 206 | GMP mpz_tdiv_qr | 59.5 | 3.47 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 1,610 | openlibm expf | 492 | 3.27 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 2,106 | openlibm cexp | 688 | 3.06 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 749 | GMP mpz_powm | 248 | 3.02 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 613 | GMP mpz_get_str base 10 into a buffer made once | 223 | 2.75 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 3,397 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 1,310 | 2.59 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,750 | openlibm exp | 853 | 2.05 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 3,342 | openlibm sin | 1,704 | 1.96 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 51.3 | GMP mpz_gcd | 30.3 | 1.69 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 3,537 | GSL gsl_cheb_init, its series made once before the reps | 2,238 | 1.58 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 1,702 | openlibm cexpf | 1,141 | 1.49 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 2,407 | openlibm sinf | 1,637 | 1.47 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,648 | GSL gsl_sf_gamma_inc_P | 1,223 | 1.35 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 172 | C99 double complex `/` (libgcc __divdc3) | 140 | 1.23 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 757 | openlibm log | 625 | 1.21 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 5,228 | openlibm pow | 4,374 | 1.20 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 648 | GSL gsl_poly_eval | 692 | 0.94 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 2,880 | GSL gsl_sf_bessel_Jnu | 3,716 | 0.78 |
| numerics | `u128-modulo@clang` | 1,000,000 remainders of u128 by a u128 divisor | 61,166 | unsigned __int128 remainder (__umodti3), Clang | 3,684 | 16.60 |
| numerics | `u128-modulo` | 1,000,000 remainders of u128 by a u128 divisor | 61,166 | unsigned __int128 remainder (__umodti3), GCC | 3,771 | 16.22 |
| numerics | `masked-gain-f32-4k@o3` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 41.7 | the same C loop at -O3 | 2.66 | 15.67 |
| numerics | `masked-gain-f32-64k` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 664 | the plain C loops, GCC -O2 | 42.4 | 15.64 |
| numerics | `masked-gain-f32-4k` | scale 4,117 samples in 8-lane masked blocks, then sum them in order | 41.7 | the plain C loops, GCC -O2 | 2.67 | 15.64 |
| numerics | `masked-gain-f32-64k@o3` | scale 65,557 samples in 8-lane masked blocks, then sum them in order | 664 | the same C loop at -O3 | 42.5 | 15.62 |
| numerics | `masked-gain-f32-1m@o3` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 10,517 | the same C loop at -O3 | 735 | 14.31 |
| numerics | `masked-gain-f32-1m` | scale 1,048,597 samples in 8-lane masked blocks, then sum them in order | 10,517 | the plain C loops, GCC -O2 | 738 | 14.25 |
| numerics | `i128-multiply@clang` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 11,703 | __int128 multiplication, Clang | 904 | 12.94 |
| numerics | `i128-multiply` | 1,000,000 checked products of i128 pairs below 2^62 in magnitude | 11,703 | __int128 multiplication, GCC | 987 | 11.85 |
| numerics | `bits-multiply-wide@clang` | 1,000,000 128-bit products of u64 pairs | 5,001 | unsigned __int128 multiplication, Clang | 507 | 9.86 |
| numerics | `bits-multiply-wide` | 1,000,000 128-bit products of u64 pairs | 5,001 | unsigned __int128 multiplication, GCC | 543 | 9.21 |
| numerics | `u128-divide-by-u64@clang` | 1,000,000 quotients of u128 by a 64-bit divisor | 45,390 | unsigned __int128 division (__udivti3), Clang | 6,615 | 6.86 |
| numerics | `u128-modulo-by-u64@clang` | 1,000,000 remainders of u128 by a 64-bit divisor | 45,504 | unsigned __int128 remainder (__umodti3), Clang | 6,652 | 6.84 |
| numerics | `u128-divide-by-u64` | 1,000,000 quotients of u128 by a 64-bit divisor | 45,390 | unsigned __int128 division (__udivti3), GCC | 6,920 | 6.56 |
| numerics | `u128-modulo-by-u64` | 1,000,000 remainders of u128 by a 64-bit divisor | 45,504 | unsigned __int128 remainder (__umodti3), GCC | 6,987 | 6.51 |
| numerics | `i128-modulo@clang` | 1,000,000 remainders of i128 by an i128 divisor | 80,491 | __int128 remainder (__modti3), Clang | 12,462 | 6.46 |
| numerics | `i128-modulo` | 1,000,000 remainders of i128 by an i128 divisor | 80,491 | __int128 remainder (__modti3), GCC | 12,661 | 6.36 |
| numerics | `reduced-narrow-f16-mixed` | round 1,048,576 f32 of eight kinds to binary16 | 4,207 | float to _Float16, GCC | 737 | 5.70 |
| numerics | `u128-divide@clang` | 1,000,000 quotients of u128 by a u128 divisor | 61,041 | unsigned __int128 division (__udivti3), Clang | 11,078 | 5.51 |
| numerics | `u128-divide` | 1,000,000 quotients of u128 by a u128 divisor | 61,041 | unsigned __int128 division (__udivti3), GCC | 11,501 | 5.31 |
| numerics | `reduced-narrow-f16` | round 1,048,576 f32 in binary16's normal range | 3,536 | float to _Float16, GCC | 736 | 4.81 |
| numerics | `i128-divide` | 1,000,000 quotients of i128 by an i128 divisor | 80,176 | __int128 division (__divti3), GCC | 19,108 | 4.20 |
| numerics | `i128-divide@clang` | 1,000,000 quotients of i128 by an i128 divisor | 80,176 | __int128 division (__divti3), Clang | 19,188 | 4.18 |
| numerics | `u128-multiply@clang` | 1,000,000 wrapped products of u128 pairs | 2,599 | unsigned __int128 multiplication, Clang | 690 | 3.77 |
| numerics | `masked-invert-u8-4k` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 3.61 | the plain C loop, GCC -O2 | 1.18 | 3.07 |
| numerics | `masked-invert-u8-4k@o3` | invert 4,117 pixels in 32-lane masked blocks, a partial last | 3.61 | the same C loop at -O3 | 1.19 | 3.04 |
| numerics | `masked-invert-u8-64k` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 57.3 | the plain C loop, GCC -O2 | 18.9 | 3.03 |
| numerics | `masked-invert-u8-64k@o3` | invert 65,557 pixels in 32-lane masked blocks, a partial last | 57.3 | the same C loop at -O3 | 19.1 | 3.00 |
| numerics | `masked-invert-u8-1m` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 913 | the plain C loop, GCC -O2 | 310 | 2.94 |
| numerics | `masked-invert-u8-1m@o3` | invert 1,048,597 pixels in 32-lane masked blocks, a partial last | 913 | the same C loop at -O3 | 318 | 2.87 |
| numerics | `u128-multiply-wide-u64@clang` | 1,000,000 128-bit products of u64 pairs | 1,367 | unsigned __int128 multiplication, Clang | 507 | 2.70 |
| numerics | `slice-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 853 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 321 | 2.65 |
| numerics | `u128-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 1,367 | unsigned __int128 multiplication, GCC | 541 | 2.53 |
| numerics | `slice-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 1,033 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 441 | 2.34 |
| numerics | `u128-multiply` | 1,000,000 wrapped products of u128 pairs | 2,599 | unsigned __int128 multiplication, GCC | 1,186 | 2.19 |
| numerics | `reduced-widen-f16-mixed` | widen 1,048,576 binary16, every encoding sixteen times | 1,486 | _Float16 to float, GCC | 687 | 2.16 |
| numerics | `u128-add-carry@clang` | the sum of two 1,000,000-word u128 numbers with carries | 11,765 | unsigned __int128 addition with a carry, Clang | 5,459 | 2.15 |
| numerics | `reduced-widen-f16` | widen 1,048,576 normal finite binary16 to f32 | 1,418 | _Float16 to float, GCC | 684 | 2.07 |
| numerics | `u128-add-carry` | the sum of two 1,000,000-word u128 numbers with carries | 11,765 | unsigned __int128 addition with a carry, GCC | 6,421 | 1.83 |
| numerics | `view-reversed-read` | read a 1024 by 1024 f64 matrix from its last element back | 656 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 444 | 1.48 |
| numerics | `view-crop-read` | read the 1000 by 1000 box at (12, 12) of a 1024 by 1024 f64 matrix | 345 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 319 | 1.08 |
| numerics | `slice-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 5,767 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 7,283 | 0.79 |
| numerics | `view-transpose-copy` | copy the transpose of a 1024 by 1024 f64 matrix element by element | 5,165 | a C loop over a raw pointer with strides it reads from volatile storage, GCC | 7,275 | 0.71 |
| numerics | `reduced-narrow-bf16` | round 1,048,576 normal f32 to bfloat16 | 3,932 | float to __bf16, GCC | 9,526 | 0.41 |
| numerics | `reduced-widen-bf16` | widen 1,048,576 normal finite bfloat16 to f32 | 1,806 | __bf16 to float, GCC | 5,985 | 0.30 |
| numerics | `reduced-widen-bf16-mixed` | widen 1,048,576 bfloat16, every encoding sixteen times | 1,808 | __bf16 to float, GCC | 6,292 | 0.29 |
| numerics | `reduced-narrow-bf16-mixed` | round 1,048,576 f32 of eight kinds to bfloat16 | 4,444 | float to __bf16, GCC | 59,028 | 0.08 |
| regex | `rebar-words-ru@pcre2-jit` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 170,213 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 6,732 | 25.28 |
| regex | `rebar-words-ru@pcre2` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 170,213 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 12,843 | 13.25 |
| regex | `rebar-words-ru@re2` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 170,213 | RE2 2025-11-05 RE2::Match, in a loop, as '[\p{L}\p{M}\p{Nd}\p{Pc}]+' | 14,551 | 11.70 |
| regex | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 25.7 | PCRE2 10.47 pcre2_compile (PCRE2_UTF), its JIT off (the interpreter): the fair comparison | 2.48 | 10.36 |
| regex | `rebar-words-en@pcre2-jit` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 32,255 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 7,293 | 4.42 |
| regex | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 20,225 | Rust regex 1.13.2 Regex::find_iter, counted, for each pattern | 4,771 | 4.24 |
| regex | `rebar-literal-en` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 66.6 | Rust regex 1.13.2 Regex::find_iter, counted | 20 | 3.34 |
| regex | `regex-level@pcre2-jit` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 864 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 266 | 3.24 |
| regex | `rebar-alternation-casei-ru` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 2,322 | Rust regex 1.13.2 Regex::find_iter, counted | 769 | 3.02 |
| regex | `rebar-words-en@pcre2` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 32,255 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 11,288 | 2.86 |
| regex | `rebar-capture-en` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 399 | Rust regex 1.13.2 Regex::captures_read_at with CaptureLocations made once before the reps, in a loop | 141 | 2.84 |
| regex | `rebar-alternation-casei-en` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 500 | Rust regex 1.13.2 Regex::find_iter, counted | 192 | 2.61 |
| regex | `rebar-words-en` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 32,255 | Rust regex 1.13.2 Regex::find_iter, counted | 12,461 | 2.59 |
| regex | `rebar-words-ru` | count the matches of '\b\w+\b' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 170,213 | Rust regex 1.13.2 Regex::find_iter, counted | 67,146 | 2.54 |
| regex | `rebar-literal-ru` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 47.2 | Rust regex 1.13.2 Regex::find_iter, counted | 20 | 2.36 |
| regex | `rebar-literal-casei-ru@pcre2-jit` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 101 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 45.5 | 2.21 |
| regex | `regex-compile@re2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 25.7 | RE2 2025-11-05 the RE2 constructor | 12.6 | 2.04 |
| regex | `regex-replace@pcre2-jit` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,619 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once, with its JIT: the ceiling | 3,317 | 2.00 |
| regex | `regex-ip@pcre2-jit` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,155 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 1,095 | 1.97 |
| regex | `rebar-alternation-en` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 182 | Rust regex 1.13.2 Regex::find_iter, counted | 93.1 | 1.96 |
| regex | `rebar-alternation-ru` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 157 | Rust regex 1.13.2 Regex::find_iter, counted | 86.4 | 1.82 |
| regex | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,155 | Rust regex 1.13.2 Regex::find_iter, counted | 1,202 | 1.79 |
| regex | `rebar-letters-ru@pcre2-jit` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 5,532 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 3,141 | 1.76 |
| regex | `rebar-literal-en@re2` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 66.6 | RE2 2025-11-05 RE2::Match, in a loop | 38.1 | 1.75 |
| regex | `rebar-words-en@re2` | count the matches of '(?-u)\b[0-9A-Za-z_]+\b' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 32,255 | RE2 2025-11-05 RE2::Match, in a loop | 19,193 | 1.68 |
| regex | `rebar-literal-ru@pcre2-jit` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 47.2 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 28.3 | 1.67 |
| regex | `regex-captures@pcre2-jit` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 2,557 | PCRE2 10.47 pcre2_match, the ovector, with its JIT: the ceiling | 1,581 | 1.62 |
| regex | `rebar-literal-en@pcre2-jit` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 66.6 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 41.2 | 1.62 |
| regex | `rebar-letters-ru` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 5,532 | Rust regex 1.13.2 Regex::find_iter, counted | 3,539 | 1.56 |
| regex | `regex-level` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 864 | Rust regex 1.13.2 Regex::find_iter, counted | 580 | 1.49 |
| regex | `regex-script` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,644 | Rust regex 1.13.2 Regex::find_iter, counted | 3,122 | 1.49 |
| regex | `regex-variants@re2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 20,225 | RE2 2025-11-05 RE2::Match, in a loop | 14,272 | 1.42 |
| regex | `rebar-alternation-casei-ru@re2` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 2,322 | RE2 2025-11-05 RE2::Match, in a loop | 1,651 | 1.41 |
| regex | `regex-script@re2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,644 | RE2 2025-11-05 RE2::Match, in a loop | 3,332 | 1.39 |
| regex | `rebar-letters-ru@re2` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 5,532 | RE2 2025-11-05 RE2::Match, in a loop | 3,972 | 1.39 |
| regex | `regex-compile@pcre2-jit` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 25.7 | PCRE2 10.47 pcre2_compile and pcre2_jit_compile, with its JIT: the ceiling | 19.2 | 1.34 |
| regex | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,619 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once, its JIT off (the interpreter): the fair comparison | 5,230 | 1.27 |
| regex | `regex-script@pcre2-jit` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,644 | PCRE2 10.47 pcre2_match, \p{sc:Greek}+ for primary Script, with its JIT: the ceiling | 3,789 | 1.23 |
| regex | `regex-level@pcre2` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 864 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 750 | 1.15 |
| regex | `rebar-literal-casei-ru` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 101 | Rust regex 1.13.2 Regex::find_iter, counted | 95.8 | 1.05 |
| regex | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,619 | Rust regex 1.13.2 Regex::find_iter, copying the gaps and '#' into a String made once, counting the replacements | 6,629 | 1.00 |
| regex | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 2,557 | Rust regex 1.13.2 Regex::captures_read_at with CaptureLocations made once before the reps, in a loop | 3,014 | 0.85 |
| regex | `regex-level@re2` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 864 | RE2 2025-11-05 RE2::Match, in a loop | 1,127 | 0.77 |
| regex | `rebar-literal-casei-en` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 79.8 | Rust regex 1.13.2 Regex::find_iter, counted | 108 | 0.74 |
| regex | `regex-ip@re2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,155 | RE2 2025-11-05 RE2::Match, in a loop | 3,116 | 0.69 |
| regex | `rebar-alternation-casei-ru@pcre2-jit` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 2,322 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 3,718 | 0.62 |
| regex | `rebar-literal-en@pcre2` | count the matches of '(?-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 66.6 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 107 | 0.62 |
| regex | `rebar-capture-en@pcre2-jit` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 399 | PCRE2 10.47 pcre2_match, the ovector, with its JIT: the ceiling | 678 | 0.59 |
| regex | `regex-captures@re2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 2,557 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,737 | 0.54 |
| regex | `regex-replace@re2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,619 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 13,509 | 0.49 |
| regex | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,155 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 4,559 | 0.47 |
| regex | `rebar-letters-ru@pcre2` | count the matches of '\p{L}{8,13}' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 5,532 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 12,092 | 0.46 |
| regex | `regex-variants@pcre2-jit` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 20,225 | PCRE2 10.47 pcre2_match, PCRE2_NO_UTF_CHECK after one check, with its JIT: the ceiling | 45,695 | 0.44 |
| regex | `rebar-alternation-casei-en@re2` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 500 | RE2 2025-11-05 RE2::Match, in a loop | 1,557 | 0.32 |
| regex | `rebar-capture-en@re2` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 399 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 1,582 | 0.25 |
| regex | `regex-script@pcre2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,644 | PCRE2 10.47 pcre2_match, \p{sc:Greek}+ for primary Script, its JIT off (the interpreter): the fair comparison | 18,605 | 0.25 |
| regex | `rebar-alternation-casei-en@pcre2-jit` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 500 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 2,418 | 0.21 |
| regex | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 25.7 | Rust regex 1.13.2 Regex::new | 128 | 0.20 |
| regex | `rebar-alternation-en@pcre2` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 182 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 912 | 0.20 |
| regex | `rebar-capture-en@pcre2` | walk '(?-u)([A-Z][a-z]+)\s+(Holmes\|Watson\|Adler\|Lestrade\|Moriarty)' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71, folding where each group begins and ends | 399 | PCRE2 10.47 pcre2_match, the ovector, its JIT off (the interpreter): the fair comparison | 2,050 | 0.19 |
| regex | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, folding where each group begins and ends | 2,557 | PCRE2 10.47 pcre2_match, the ovector, its JIT off (the interpreter): the fair comparison | 13,731 | 0.19 |
| regex | `rebar-alternation-en@pcre2-jit` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 182 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 1,095 | 0.17 |
| regex | `rebar-alternation-ru@pcre2-jit` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 157 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, with its JIT: the ceiling | 1,102 | 0.14 |
| regex | `rebar-alternation-en@re2` | count the matches of '(?-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 182 | RE2 2025-11-05 RE2::Match, in a loop | 1,521 | 0.12 |
| regex | `rebar-alternation-ru@re2` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 157 | RE2 2025-11-05 RE2::Match, in a loop | 1,509 | 0.10 |
| regex | `rebar-alternation-casei-ru@pcre2` | count the matches of '(?i)Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 2,322 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 25,315 | 0.09 |
| regex | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 20,225 | PCRE2 10.47 pcre2_match, PCRE2_NO_UTF_CHECK after one check, its JIT off (the interpreter): the fair comparison | 223,857 | 0.09 |
| regex | `rebar-literal-casei-en@pcre2-jit` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 79.8 | PCRE2 10.47 pcre2_match, in a loop, with its JIT: the ceiling | 1,207 | 0.07 |
| regex | `rebar-alternation-casei-en@pcre2` | count the matches of '(?i-u)Sherlock Holmes\|John Watson\|Irene Adler\|Inspector Lestrade\|Professor Moriarty' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 500 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 7,592 | 0.07 |
| regex | `rebar-literal-casei-ru@re2` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 101 | RE2 2025-11-05 RE2::Match, in a loop | 1,584 | 0.06 |
| regex | `rebar-literal-casei-en@re2` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 79.8 | RE2 2025-11-05 RE2::Match, in a loop | 1,586 | 0.05 |
| regex | `rebar-literal-casei-en@pcre2` | count the matches of '(?i-u)Sherlock Holmes' in the English prose of 1 MiB (1,048,576 bytes, then to the end of a group of four tokens): words from 64, a name one token in 256 ('Sherlock Holmes', 'John Watson', 'Irene Adler', 'Inspector Lestrade', 'Professor Moriarty', the first in capitals and in lower case, 'Mrs Hudson'), a number one in 16; seed 0x5e71 | 79.8 | PCRE2 10.47 pcre2_match, in a loop, its JIT off (the interpreter): the fair comparison | 1,939 | 0.04 |
| regex | `rebar-literal-ru@re2` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 47.2 | RE2 2025-11-05 RE2::Match, in a loop | 1,609 | 0.03 |
| regex | `rebar-alternation-ru@pcre2` | count the matches of 'Шерлок Холмс\|Джон Уотсон\|Ирен Адлер\|инспектор Лестрейд\|профессор Мориарти' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 157 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 13,203 | 0.01 |
| regex | `rebar-literal-casei-ru@pcre2` | count the matches of '(?i)Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 101 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 9,848 | 0.01 |
| regex | `rebar-literal-ru@pcre2` | count the matches of 'Шерлок Холмс' in the Russian prose of 1 MiB made as the English is, from 32 Cyrillic words and eight names ('Шерлок Холмс', 'Джон Уотсон', 'Ирен Адлер', 'инспектор Лестрейд', 'профессор Мориарти', the first in capitals and in lower case, 'миссис Хадсон'); seed 0x7275 | 47.2 | PCRE2 10.47 pcre2_match (PCRE2_UCP), in a loop, its JIT off (the interpreter): the fair comparison | 6,232 | 0.01 |
| scripts | `regex-script` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,398 | RE2 2025-11-05 RE2::Match | 2,887 | 1.52 |
| scripts | `regex-script@pcre2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,398 | PCRE2 pcre2_match with its JIT, \p{sc:Greek}+ for primary Script | 3,461 | 1.27 |
| scripts | `unicode-script-lookup` | count the Greek primary Script among 100,000 scalars, each one splitmix64 draw from seed 0x5c71 modulo 0x3000, generated before the repetitions | 297 | ICU 78 uscript_getScript | 303 | 0.98 |
| scripts | `unicode-script-runs` | count scalars of Greek primary Script below U+3000 by summing the lengths of Greek ranges | 4.7 | ICU 78 ucpmap_getRange on the UCHAR_SCRIPT map | 10.8 | 0.43 |
| sql | `sqlite-scan` | one scan of 8,192 integer rows | 686 | raw SQLite full table scan | 607 | 1.13 |
| sql | `sqlite-point-select` | 8,192 primary-key selects | 15,694 | raw SQLite prepared point select | 14,793 | 1.06 |
| sql | `sqlite-insert` | 8,192 parameterized inserts in one transaction | 11,410 | raw SQLite prepared insert | 11,575 | 0.99 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 2,376 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 555 | 4.28 |
| text | `regex-level@pcre2` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 930 | PCRE2 10.47 pcre2_match with its JIT | 243 | 3.83 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 12,122 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 5,417 | 2.24 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 732 | glibc memmem, in a loop | 335 | 2.19 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 12,256 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 5,877 | 2.09 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,057 | PCRE2 10.47 pcre2_match with its JIT | 989 | 2.08 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 169 | glibc memchr, in a loop | 81.4 | 2.08 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 3,914 | ICU 78 u_strToUTF8 | 1,886 | 2.08 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 23.8 | RE2 2025-11-05, the RE2 constructor | 11.6 | 2.06 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 10,191 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 5,139 | 1.98 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,054 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 3,120 | 1.94 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 4,730 | ICU 78 u_strFromUTF8 | 2,448 | 1.93 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 29,885 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 15,548 | 1.92 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 13,148 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 7,067 | 1.86 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 8,284 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 4,597 | 1.80 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 10,768 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 6,075 | 1.77 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 2,406 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 1,408 | 1.71 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 24,041 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 14,197 | 1.69 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 18,429 | RE2 2025-11-05 RE2::Match, in a loop | 12,999 | 1.42 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 23.8 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 17.6 | 1.35 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 836 | none in libc: a memmem and memcpy loop into a buffer made once | 646 | 1.29 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 3,111 | glibc strtoll | 2,469 | 1.26 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 5,090 | ICU 78 ucasemap_utf8ToLower, root locale | 4,809 | 1.06 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 4,801 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 5,052 | 0.95 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 9,220 | glibc strtod | 10,760 | 0.86 |
| text | `regex-level` | count '(?i)\[(error\|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 930 | RE2 2025-11-05 RE2::Match, in a loop | 1,112 | 0.84 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 3,855 | glibc snprintf "%lld\n" | 5,310 | 0.73 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 2,057 | RE2 2025-11-05 RE2::Match, in a loop | 2,845 | 0.72 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 16,239 | glibc snprintf "%.17g\n" | 23,104 | 0.70 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 2,406 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,323 | 0.56 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,054 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 12,904 | 0.47 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 18,429 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 41,511 | 0.44 |
| tls | `tls-aes@wolfssl` | one 16384-byte AES-128-GCM record | 390 | wolfSSL dispatched | 8.67 | 45.05 |
| tls | `tls-aes@openssl` | one 16384-byte AES-128-GCM record | 390 | OpenSSL | 10.3 | 37.85 |
| tls | `tls-handshake@wolfssl` | both TLS 1.3 peers, X25519 and Ed25519 | 1,876 | wolfSSL dispatched | 228 | 8.24 |
| tls | `tls-chacha@wolfssl` | one 16384-byte ChaCha20-Poly1305 record | 115 | wolfSSL dispatched | 21.9 | 5.23 |
| tls | `tls-chacha@openssl` | one 16384-byte ChaCha20-Poly1305 record | 115 | OpenSSL | 22.1 | 5.19 |
| tls | `tls-handshake@openssl` | both TLS 1.3 peers, X25519 and Ed25519 | 1,876 | OpenSSL | 442 | 4.24 |
| tls | `tls-handshake` | both TLS 1.3 peers, X25519 and Ed25519 | 1,876 | wolfSSL portable | 623 | 3.01 |
| tls | `tls-small` | one 64-byte ChaCha20-Poly1305 record | 2.3 | wolfSSL portable | 1.02 | 2.24 |
| tls | `tls-aes` | one 16384-byte AES-128-GCM record | 390 | wolfSSL portable | 216 | 1.81 |
| tls | `tls-chacha` | one 16384-byte ChaCha20-Poly1305 record | 115 | wolfSSL portable | 69.1 | 1.66 |
| tls | `tls-small@wolfssl` | one 64-byte ChaCha20-Poly1305 record | 2.3 | wolfSSL dispatched | 1.5 | 1.53 |
| tls | `tls-small@openssl` | one 64-byte ChaCha20-Poly1305 record | 2.3 | OpenSSL | 1.98 | 1.16 |
| wire | `hex-decode` | hex decode of 2 MiB hex text (1 MiB payload) | 18,365 | libsodium 1.0.22 sodium_hex2bin | 3,022 | 6.08 |
| wire | `xml-dom` | parse 2,000 <item> elements into a retained DOM and traverse every attribute and child | 3,274 | pugixml 1.16 pugi::xml_document::load_buffer | 696 | 4.70 |
| wire | `hex-encode` | lowercase hex encode of 1 MiB (1,048,576 bytes) | 1,701 | libsodium 1.0.22 sodium_bin2hex | 406 | 4.19 |
| wire | `base64-decode` | standard padded base64 decode of 1 MiB payload (1,398,104 chars) | 22,679 | libsodium 1.0.22 sodium_base642bin | 6,203 | 3.66 |
| wire | `xml-read` | streaming parse of 2,000 <item id="..." kind="..."><name>...</name><value>...</value></item> elements | 2,933 | Expat 2.8.2 XML_Parse | 854 | 3.43 |
| wire | `xml-write` | write 2,000 <item> elements with attributes and child text | 2,758 | pugixml 1.16 pugi::xml_document::save (format_raw) | 981 | 2.81 |
| wire | `url-parse` | parse 20,000 RFC 3986 URLs and fold component lengths | 5,467 | uriparser 1.0.2 uriParseSingleUriExA | 2,353 | 2.32 |
| wire | `msgpack-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to MessagePack | 310 | msgpack-c 7.0.1 msgpack_pack_* | 134 | 2.31 |
| wire | `csv-read` | parse 10,000 RFC 4180 CSV rows of 6 fields (plain and quoted with commas and doubled quotes) | 2,010 | handwritten C++ RFC 4180 streaming loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,074 | 1.87 |
| wire | `json-read` | parse a JSON array of 2,000 objects (id, name, value, ok, tags[4]) and fold every field | 967 | yyjson 0.12.0 yyjson_read | 561 | 1.72 |
| wire | `toml-read` | parse a TOML document of 500 [section_N] tables (id, name, value, ok, tags[4]) | 2,156 | tomlplusplus 3.4.0 toml::parse | 1,261 | 1.71 |
| wire | `csv-write` | write 10,000 RFC 4180 CSV rows of 6 fields | 2,372 | handwritten C++ RFC 4180 writer loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,608 | 1.47 |
| wire | `url-resolve` | resolve 10,000 relative references against a base URL | 4,056 | uriparser 1.0.2 uriAddBaseUriA | 2,859 | 1.42 |
| wire | `url-encode` | percent-encode 10,000 strings of mixed ASCII and reserved bytes | 6,323 | uriparser 1.0.2 uriEscapeExA | 5,971 | 1.06 |
| wire | `url-decode` | percent-decode 10,000 percent-encoded strings | 3,238 | uriparser 1.0.2 uriUnescapeInPlaceExA | 3,116 | 1.04 |
| wire | `json-write` | serialize 2,000 objects (id, name, value, ok, tags[4]) to compact JSON | 453 | yyjson 0.12.0 yyjson_mut_write | 483 | 0.94 |
| wire | `msgpack-read` | decode a MessagePack array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 537 | msgpack-c 7.0.1 msgpack_unpack_next | 1,060 | 0.51 |
| wire | `date-parse-rfc3339` | parse 50,000 RFC 3339 timestamps with varied offsets | 4,109 | cctz 2.5 cctz::parse | 8,587 | 0.48 |
| wire | `date-format-rfc3339` | format 50,000 moments as RFC 3339 text | 4,420 | cctz 2.5 cctz::format | 10,117 | 0.44 |
| wire | `base64-encode` | standard padded base64 encode of 1 MiB (1,048,576 bytes) | 1,172 | libsodium 1.0.22 sodium_bin2base64 | 3,725 | 0.31 |
| wire | `toml-write` | write 500 TOML string and integer key-value pairs | 38.7 | tomlplusplus 3.4.0 toml::table serialization | 129 | 0.30 |
| wire | `cbor-read` | decode a CBOR array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 570 | libcbor 0.14.0 cbor_load | 2,020 | 0.28 |
| wire | `cbor-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to definite-length CBOR | 405 | libcbor 0.14.0 cbor_serialize | 2,075 | 0.20 |
| x509 | `x509-trust@openssl` | find the root in a one-certificate PEM bundle | 0.545 | OpenSSL | 0.0633 | 8.60 |
| x509 | `x509-chain@wolfssl` | verify one Ed25519 leaf against one trusted root | 322 | wolfSSL dispatched | 40.3 | 7.98 |
| x509 | `x509-chain` | verify one Ed25519 leaf against one trusted root | 322 | wolfSSL portable | 73.1 | 4.40 |
| x509 | `x509-chain@openssl` | verify one Ed25519 leaf against one trusted root | 322 | OpenSSL | 99 | 3.25 |
| x509 | `x509-trust@wolfssl` | find the root in a one-certificate PEM bundle | 0.545 | wolfSSL dispatched | 1.17 | 0.47 |
| x509 | `x509-trust` | find the root in a one-certificate PEM bundle | 0.545 | wolfSSL portable | 1.18 | 0.46 |
| x509 | `x509-parse` | parse the leaf without signature verification | 0.512 | wolfSSL portable | 2.62 | 0.20 |
| x509 | `x509-parse@wolfssl` | parse the leaf without signature verification | 0.512 | wolfSSL dispatched | 2.73 | 0.19 |
| x509 | `x509-malformed@wolfssl` | reject a leaf missing its last DER byte | 0.0268 | wolfSSL dispatched | 0.193 | 0.14 |
| x509 | `x509-malformed` | reject a leaf missing its last DER byte | 0.0268 | wolfSSL portable | 0.193 | 0.14 |
| x509 | `x509-malformed@openssl` | reject a leaf missing its last DER byte | 0.0268 | OpenSSL | 0.407 | 0.07 |
| x509 | `x509-parse@openssl` | parse the leaf without signature verification | 0.512 | OpenSSL | 10.2 | 0.05 |

## Landin against Landin

Landin's time for an operation over Landin's for another of its part's on the same inputs.

| part | operation | against | × (AMD EPYC-Milan Processor) |
|---|---|---|---:|
| numerics | `u128-multiply-wide-u64` | `bits-multiply-wide` | 0.27 |
| numerics | `view-transpose-copy` | `slice-transpose-copy` | 0.90 |
| numerics | `view-crop-read` | `slice-crop-read` | 0.40 |
| numerics | `view-reversed-read` | `slice-reversed-read` | 0.63 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| compression | `crc32` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-stored` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-encode` | 0 | 0 | 0 | 0.027 | 0% | 0 | 0 | 0 | 0.054 | 0% |
| compression | `gzip-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-decode` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `adler32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| corpora | `inflate-xml@libdeflate` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-dickens@libdeflate` | 0 | 0 | 0 | 0.111 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml@zlibng` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-dickens@zlibng` | 0 | 0 | 0 | 0.111 | 1% | 0 | 0 | 0 | 0.111 | 0% |
| corpora | `inflate-x-ray@libdeflate` | 0 | 0 | 0 | 0.429 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-x-ray@zlibng` | 0 | 0 | 0 | 0.429 | 0% | 0 | 0 | 0 | 0.571 | 0% |
| corpora | `inflate-x-ray@miniz` | 0 | 0 | 0 | 0.429 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `deflate-xml` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 4 | 32.8 | 1% |
| corpora | `inflate-x-ray` | 0 | 0 | 0 | 0.429 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `deflate-dickens` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 4 | 33 | 0% |
| corpora | `deflate-dickens@miniz` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.333 | 23 | 0% |
| corpora | `inflate-dickens` | 0 | 0 | 0 | 0.111 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0.023 | 0% |
| corpora | `inflate-xml@miniz` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0.023 | 0% |
| corpora | `inflate-dickens@miniz` | 0 | 0 | 0 | 0.111 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `deflate-xml@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.091 | 6.36 | 0% |
| corpora | `deflate-x-ray@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.25 | 17.5 | 1% |
| corpora | `deflate-x-ray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 4 | 33 | 1% |
| crypto | `gcm-seal-256@wolfssl` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.074 | 64% |
| crypto | `gcm-open-128@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.059 | 0% |
| crypto | `gcm-seal-128@wolfssl` | 0 | 0 | 0 | 0.007 | 1% | 0 | 0 | 0 | 0.058 | 0% |
| crypto | `blake3-hash@libblake3` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.002 | 0% |
| crypto | `curve25519-ed-sign@wolfssl` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.241 | 0% |
| crypto | `hmac-sha256@wolfssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.004 | 5% |
| crypto | `sha2-256@wolfssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| crypto | `curve25519-ed-verify@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.185 | 4% |
| crypto | `curve25519-x25519@wolfssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.038 | 0% |
| crypto | `sha3-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| crypto | `sha3-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.036 | 0% |
| crypto | `blake3-hash` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 3% |
| crypto | `chacha-seal@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.015 | 2% |
| crypto | `chacha-open@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.016 | 2% |
| crypto | `hmac-sha512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.008 | 2% |
| crypto | `curve25519-ed-sign` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0 | 6% |
| crypto | `sha2-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| crypto | `sha3-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.008 | 2% |
| crypto | `sha3-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `curve25519-ed-verify` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 7% |
| crypto | `curve25519-x25519` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.009 | 1% |
| crypto | `hmac-sha512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| crypto | `sha2-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| crypto | `sha2-256` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| crypto | `hmac-sha256` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.006 | 2% |
| crypto | `chacha-seal` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| crypto | `chacha-open` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| crypto | `gcm-seal-128` | 0 | 0 | 0 | 0.007 | 1% | 0 | 0 | 0 | 0.044 | 2% |
| crypto | `gcm-open-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.033 | 0% |
| crypto | `gcm-seal-256` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.051 | 2% |
| data | `bits-read-u32-big` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 56% |
| data | `bits-multiply-wide-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-ones-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| data | `map-count-u64` | 0.727 | 0 | 0 | 26.5 | 0% | 0.061 | 0.061 | 3.88 | 220 | 22% |
| data | `zone-allocate` | 0.436 | 0.051 | 0 | 15.5 | 3% | 0.256 | 0.256 | 0 | 90.7 | 11% |
| data | `map-remove-u64` | 2.42 | 0 | 0 | 254 | 2% | 0.167 | 0.167 | 4.58 | 471 | 12% |
| data | `arena-allocate` | 0 | 0 | 0 | 5.08 | 0% | 0 | 0 | 0 | 3.19 | 0% |
| data | `random-next` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| data | `cmp-hash-bytes` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| data | `map-lookup-u64` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| data | `bits-uleb128` | 0 | 0 | 0 | 15.3 | 1% | 0 | 0 | 0 | 0 | 0% |
| data | `pool-allocate-free` | 0 | 0 | 0 | 0.818 | 0% | 0 | 0 | 0 | 2.82 | 0% |
| data | `heap-allocate-free` | 0.167 | 0 | 0 | 2.67 | 0% | 0 | 0 | 0.064 | 2.38 | 0% |
| data | `map-count-bytes` | 1.06 | 0 | 0 | 59.2 | 0% | 0.118 | 0.118 | 3.77 | 220 | 6% |
| data | `random-normal` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.082 | 3% |
| data | `random-shuffle` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `sort-by-record` | 0 | 0 | 0 | 0.19 | 0% | 0.048 | 0.048 | 0.048 | 18.7 | 0% |
| data | `vec-push-u64` | 0.2 | 0 | 0.314 | 44 | 1% | 0.2 | 0.2 | 7.77 | 1.91e+03 | 61% |
| data | `map-lookup-bytes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `sort-u64` | 0 | 0 | 0 | 0.089 | 0% | 0 | 0 | 0 | 0.018 | 0% |
| data | `cmp-hash-word` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.037 | 0% |
| data | `region-allocate` | 1.93 | 0 | 0 | 30.9 | 3% | 0.055 | 0.055 | 29.8 | 1.29e+03 | 38% |
| data | `tree-build` | 0.028 | 0 | 0.076 | 9.4 | 0% | 0.041 | 0.041 | 6.95 | 1.31e+03 | 76% |
| data | `sort-f64` | 0 | 0 | 0 | 0.091 | 1% | 0 | 0 | 0 | 0.015 | 0% |
| data | `vec-append-bytes` | 0.044 | 0 | 0.055 | 3.51 | 1% | 0.028 | 0.028 | 6.97 | 1.27e+03 | 52% |
| data | `cache-clean-cacheless` | 0 | 0 | 0 | 0 | 0% | — | — | — | — | — |
| images | `jpeg-encode-444@simd` | 0 | 0 | 0 | 0 | 3% | 0 | 0 | 0 | 44.5 | 6% |
| images | `jpeg-decode-420@simd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.214 | 0% |
| images | `jpeg-decode-444@simd` | 0 | 0 | 0 | 0.273 | 1% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-420` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `jpeg-decode-444` | 0 | 0 | 0 | 0.273 | 1% | 0 | 0 | 0 | 0 | 0% |
| images | `qoi-encode-rgba` | 0 | 0 | 0 | 0.111 | 0% | 0 | 0 | 0.444 | 84.2 | 5% |
| images | `qoi-encode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.4 | 73 | 2% |
| images | `jpeg-decode-444@stb` | 0 | 0 | 0 | 0.273 | 1% | 0 | 0 | 1.46 | 232 | 2% |
| images | `jpeg-decode-420@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `qoi-decode-rgba` | 0 | 0 | 0 | 0.105 | 1% | 0 | 0 | 0 | 0.158 | 4% |
| images | `qoi-decode-rgb` | 0 | 0 | 0 | 25.6 | 2% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgba` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.143 | 2% |
| images | `png-decode-rgb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.375 | 0% |
| images | `png-decode-rgb@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| images | `png-decode-rgba@libpng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| images | `png-decode-gray@libpng` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 1% |
| images | `png-decode-rgba@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.429 | 105 | 0% |
| images | `png-decode-gray@stb` | 0 | 0 | 0 | 0 | 1% | 0.053 | 0.053 | 0.053 | 8.58 | 0% |
| images | `png-decode-rgb@stb` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.375 | 68.1 | 0% |
| images | `png-decode-gray` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.053 | 0% |
| images | `jpeg-encode-444` | 0 | 0 | 0 | 0 | 3% | 0 | 0 | 0 | 44.8 | 0% |
| images | `png-encode-rgba@libpng` | 0 | 0 | 0 | 0.6 | 1% | 0 | 0 | 0 | 187 | 0% |
| images | `png-encode-rgba` | 0 | 0 | 0 | 0.6 | 1% | 0 | 0 | 0 | 218 | 0% |
| images | `png-encode-rgb@libpng` | 0 | 0 | 0 | 85 | 1% | 0 | 0 | 0 | 13 | 0% |
| images | `png-encode-rgb` | 0 | 0 | 0 | 85 | 1% | 0 | 0 | 0 | 155 | 2% |
| images | `jpeg-encode-444@stb` | 0 | 0 | 0 | 0 | 3% | 0 | 0 | 0 | 36.5 | 1% |
| images | `png-encode-gray@libpng` | 0 | 0 | 0 | 0.053 | 0% | 0 | 0 | 0 | 7.37 | 0% |
| images | `png-encode-gray` | 0 | 0 | 0 | 0.053 | 0% | 0 | 0 | 16 | 534 | 2% |
| images | `png-encode-rgba@stb` | 0 | 0 | 0 | 0.6 | 1% | 0 | 0 | 0.4 | 303 | 0% |
| images | `png-encode-rgb@stb` | 0 | 0 | 0 | 85 | 1% | 0 | 0 | 0.5 | 146 | 0% |
| images | `png-encode-gray@stb` | 0 | 0 | 0 | 0.053 | 0% | 0 | 0 | 36 | 1.45e+03 | 5% |
| linalg | `dense-singular-values-f64` | 0 | 0 | 0 | 0.229 | 0% | 0.021 | 0.021 | 0 | 2.48 | 0% |
| linalg | `geometry-rotate-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| linalg | `dense-lu-solve-f32` | 0 | 0 | 0 | 0.023 | 0% | 0.002 | 0.002 | 0 | 0.159 | 0% |
| linalg | `geometry-multiply4-f64` | 0 | 0 | 0 | 4.43 | 1% | 0 | 0 | 0 | 0.009 | 0% |
| linalg | `sparse-cg-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| linalg | `dense-cholesky-f64` | 0 | 0 | 0 | 0.011 | 1% | 0.002 | 0 | 0 | 0.216 | 0% |
| linalg | `dense-symmetric-eigen-f64` | 0 | 0 | 0 | 0.308 | 0% | 0.051 | 0.051 | 0.026 | 10.4 | 0% |
| linalg | `dense-eigenvalues-f64` | 0 | 0 | 0 | 0.441 | 0% | 0.029 | 0.029 | 0 | 2.06 | 0% |
| linalg | `dense-lu-solve-f64` | 0 | 0 | 0 | 0.03 | 1% | 0.003 | 0.003 | 0 | 0.436 | 0% |
| linalg | `sparse-multiply-vector-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.006 | 0% |
| linalg | `dense-least-squares-f64` | 0 | 0 | 0 | 0.041 | 0% | 0.005 | 0 | 0 | 0.416 | 0% |
| linalg | `dense-qr-f64` | 0 | 0 | 0 | 0.082 | 0% | 0.007 | 0.015 | 0 | 1.29 | 0% |
| linalg | `dense-symmetric-eigenvalues-f64` | 0 | 0 | 0 | 0.182 | 0% | 0.015 | 0.015 | 0 | 2.54 | 1% |
| linalg | `geometry-multiply4-f32` | 0 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0 | 2% |
| linalg | `geometry-inverse4-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| linalg | `dense-multiply-f32` | 0 | 0 | 0 | 0.006 | 0% | 0.001 | 0.001 | 0 | 0.102 | 1% |
| linalg | `geometry-inverse4-f32` | 0 | 0 | 0 | 0.011 | 1% | 0 | 0 | 0 | 0.011 | 0% |
| linalg | `dense-multiply-f64` | 0 | 0 | 0 | 0.008 | 0% | 0.003 | 0 | 0 | 0.361 | 0% |
| linalg | `sparse-gmres-f64` | 0 | 0 | 0 | 0 | 0% | 0.016 | 0.016 | 0 | 1.16 | 0% |
| methods | `learn-kmeans-f64` | 0 | 0 | 0 | 0.103 | 0% | 0 | 0 | 0 | 0.059 | 0% |
| methods | `optimize-bfgs-f64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| methods | `distribution-normal-below-f64` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0.097 | 0% |
| methods | `ode-rodas-f64` | 0 | 0 | 0 | 0.074 | 0% | 0 | 0 | 0 | 0.147 | 0% |
| methods | `distribution-student-t-quantile-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| methods | `ode-dormand-prince-f64` | 0 | 0 | 0 | 0.03 | 0% | 0 | 0 | 0 | 0.061 | 1% |
| methods | `calculus-integrate-f64` | 0 | 0 | 0 | 0.073 | 0% | 0 | 0 | 0 | 0.195 | 0% |
| methods | `pde-grid-diffusion-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.04 | 0% |
| methods | `distribution-gamma-below-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.145 | 0% |
| methods | `pde-rate-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| methods | `calculus-root-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.063 | 0% |
| methods | `statistics-regression-f64` | 0 | 0 | 0 | 0.227 | 0% | 0 | 0 | 0 | 5.82 | 1% |
| methods | `fourier-real-f64` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.66 | 0% |
| methods | `filter-fir-f64` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `fourier-prepare-f64` | 0 | 0 | 0 | 0.004 | 0% | 0.004 | 0.004 | 0.007 | 0.645 | 2% |
| methods | `fourier-forward-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.609 | 1% |
| methods | `fourier-forward-f32` | 0 | 0 | 0 | 0.26 | 0% | 0 | 0 | 0 | 0.427 | 1% |
| methods | `interpolation-cubic-f64` | 0 | 0 | 0 | 0.037 | 0% | 0 | 0 | 0 | 0.148 | 0% |
| methods | `filter-cascade-f64` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.048 | 0% |
| methods | `optimize-nelder-mead-f64` | 0 | 0 | 0 | 0.049 | 0% | 0 | 0 | 0 | 0.019 | 0% |
| methods | `learn-least-squares-f64` | 0 | 0 | 0 | 0.133 | 0% | 0 | 0 | 0 | 3.18 | 0% |
| methods | `interpolation-natural-spline-f64` | 0 | 0 | 0 | 0.026 | 0% | 0.021 | 0.021 | 5.97 | 755 | 44% |
| methods | `statistics-variance-f64` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0.589 | 0% |
| methods | `statistics-variance-f32` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| methods | `learn-nearest-f64` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `complex-multiply-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `big-multiply` | 0.002 | 0 | 0 | 0.019 | 0% | 0 | 0 | 0 | 0.022 | 0% |
| numbers | `special-beta-lower-f64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.047 | 0% |
| numbers | `big-divide` | 0.001 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| numbers | `math-exp-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| numbers | `complex-exp-f64` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0 | 4% |
| numbers | `big-power-modulo` | 0.008 | 0 | 0 | 0.131 | 0% | 0 | 0 | 0 | 0.026 | 0% |
| numbers | `big-decimal` | 0.004 | 0 | 0 | 0.062 | 0% | 0 | 0 | 0 | 0.046 | 0% |
| numbers | `polynomial-roots-f64` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-exp-f64` | 0 | 0 | 0 | 0.018 | 1% | 0 | 0 | 0 | 0.705 | 0% |
| numbers | `math-sin-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| numbers | `big-gcd` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 2% |
| numbers | `polynomial-chebyshev-fit-f64` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0.024 | 2% |
| numbers | `complex-exp-f32` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-sin-f32` | 0 | 0 | 0 | 0.025 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-gamma-lower-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.027 | 0% |
| numbers | `complex-divide-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-log-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| numbers | `math-pow-f64` | 0 | 0 | 0 | 0.035 | 0% | 0 | 0 | 0 | 0 | 2% |
| numbers | `polynomial-evaluate-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.127 | 0% |
| numbers | `special-bessel-j-f64` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 0 | 0.121 | 0% |
| numerics | `u128-modulo@clang` | 0 | 0 | 0 | 0.4 | 1% | 0 | 0 | 0 | 0 | 5% |
| numerics | `u128-modulo` | 0 | 0 | 0 | 0.4 | 1% | 0 | 0 | 0 | 0 | 21% |
| numerics | `masked-gain-f32-4k@o3` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-64k` | 0 | 0 | 0 | 0.002 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-4k` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-gain-f32-64k@o3` | 0 | 0 | 0 | 0.002 | 1% | 0 | 0 | 0 | 0.004 | 0% |
| numerics | `masked-gain-f32-1m@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.077 | 0% |
| numerics | `masked-gain-f32-1m` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 19% |
| numerics | `i128-multiply@clang` | 0 | 0 | 0 | 0.077 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-multiply` | 0 | 0 | 0 | 0.077 | 1% | 0 | 0 | 0 | 0 | 1% |
| numerics | `bits-multiply-wide@clang` | 0 | 0 | 0 | 0.034 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `bits-multiply-wide` | 0 | 0 | 0 | 0.034 | 1% | 0 | 0 | 0 | 0 | 2% |
| numerics | `u128-divide-by-u64@clang` | 0 | 0 | 0 | 0.286 | 3% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-modulo-by-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 16% |
| numerics | `u128-divide-by-u64` | 0 | 0 | 0 | 0.286 | 3% | 0 | 0 | 0 | 0 | 8% |
| numerics | `u128-modulo-by-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-modulo@clang` | 0 | 0 | 0 | 0.5 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-modulo` | 0 | 0 | 0 | 0.5 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-f16-mixed` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.027 | 0% |
| numerics | `u128-divide@clang` | 0 | 0 | 0 | 0.2 | 0% | 0 | 0 | 0 | 0.2 | 0% |
| numerics | `u128-divide` | 0 | 0 | 0 | 0.2 | 0% | 0 | 0 | 0 | 0.2 | 0% |
| numerics | `reduced-narrow-f16` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-divide` | 0 | 0 | 0 | 0.5 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `i128-divide@clang` | 0 | 0 | 0 | 0.5 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply@clang` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.017 | 0% |
| numerics | `masked-invert-u8-4k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| numerics | `masked-invert-u8-4k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-64k` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-64k@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| numerics | `masked-invert-u8-1m` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `masked-invert-u8-1m@o3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply-wide-u64@clang` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 1% |
| numerics | `slice-crop-read` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply-wide-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| numerics | `slice-reversed-read` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-multiply` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.009 | 3% |
| numerics | `reduced-widen-f16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 1% |
| numerics | `u128-add-carry@clang` | 0 | 0 | 0 | 0.037 | 1% | 0 | 0 | 0 | 0.037 | 0% |
| numerics | `reduced-widen-f16` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `u128-add-carry` | 0 | 0 | 0 | 0.037 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-reversed-read` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-crop-read` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.002 | 0% |
| numerics | `slice-transpose-copy` | 0 | 0 | 0 | 0.038 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `view-transpose-copy` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.051 | 0% |
| numerics | `reduced-narrow-bf16` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-bf16` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-widen-bf16-mixed` | 0 | 0 | 0 | 0.006 | 1% | 0 | 0 | 0 | 0 | 0% |
| numerics | `reduced-narrow-bf16-mixed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.029 | 0% |
| regex | `rebar-words-ru@pcre2-jit` | 0 | 0 | 0 | 9.5 | 0% | 0 | 0 | 0 | 2 | 23% |
| regex | `rebar-words-ru@pcre2` | 0 | 0 | 0 | 9.5 | 0% | 0 | 0 | 0 | 0.5 | 0% |
| regex | `rebar-words-ru@re2` | 0 | 0 | 0 | 9.5 | 0% | 0 | 0 | 0 | 0.5 | 11% |
| regex | `regex-compile@pcre2` | 0.001 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-words-en@pcre2-jit` | 0 | 0 | 0 | 0.7 | 1% | 0 | 0 | 0 | 0.3 | 6% |
| regex | `regex-variants` | 0 | 0 | 0 | 6.73 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-en` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0 | 5% |
| regex | `regex-level@pcre2-jit` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.012 | 1% |
| regex | `rebar-alternation-casei-ru` | 0 | 0 | 0 | 0.236 | 0% | 0 | 0 | 0.008 | 0.291 | 4% |
| regex | `rebar-words-en@pcre2` | 0 | 0 | 0 | 0.7 | 1% | 0 | 0 | 0 | 0.1 | 0% |
| regex | `rebar-capture-en` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0 | 4% |
| regex | `rebar-alternation-casei-en` | 0 | 0 | 0 | 0.003 | 1% | 0 | 0 | 0.005 | 0.017 | 3% |
| regex | `rebar-words-en` | 0 | 0 | 0 | 0.7 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-words-ru` | 0 | 0 | 0 | 9.5 | 0% | 0 | 0 | 1 | 31 | 0% |
| regex | `rebar-literal-ru` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-ru@pcre2-jit` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-compile@re2` | 0.001 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-replace@pcre2-jit` | 0 | 0 | 0 | 4.8 | 1% | 0 | 0 | 0 | 0.067 | 0% |
| regex | `regex-ip@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.029 | 0% |
| regex | `rebar-alternation-en` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-alternation-ru` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-ip` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-letters-ru@pcre2-jit` | 0 | 0 | 0 | 2.33 | 0% | 0 | 0 | 0 | 0.02 | 1% |
| regex | `rebar-literal-en@re2` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0.001 | 3% |
| regex | `rebar-words-en@re2` | 0 | 0 | 0 | 0.7 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-ru@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-captures@pcre2-jit` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0.035 | 0% |
| regex | `rebar-literal-en@pcre2-jit` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-letters-ru` | 0 | 0 | 0 | 2.33 | 0% | 0 | 0 | 0.02 | 0.224 | 0% |
| regex | `regex-level` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 1% |
| regex | `regex-script` | 0 | 0 | 0 | 0.246 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-variants@re2` | 0 | 0 | 0 | 6.73 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-casei-ru@re2` | 0 | 0 | 0 | 0.236 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-script@re2` | 0 | 0 | 0 | 0.246 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-letters-ru@re2` | 0 | 0 | 0 | 2.33 | 0% | 0 | 0 | 0.02 | 4.22 | 0% |
| regex | `regex-compile@pcre2-jit` | 0.001 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-replace@pcre2` | 0 | 0 | 0 | 4.8 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-script@pcre2-jit` | 0 | 0 | 0 | 0.246 | 1% | 0 | 0 | 0 | 0.077 | 1% |
| regex | `regex-level@pcre2` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| regex | `rebar-literal-casei-ru` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 1% |
| regex | `regex-replace` | 0 | 0 | 0 | 4.8 | 1% | 0 | 0 | 0 | 4.8 | 1% |
| regex | `regex-captures` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-level@re2` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-en` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-ip@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| regex | `rebar-alternation-casei-ru@pcre2-jit` | 0 | 0 | 0 | 0.236 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| regex | `rebar-literal-en@pcre2` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-capture-en@pcre2-jit` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0.005 | 1% |
| regex | `regex-captures@re2` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-replace@re2` | 0 | 0 | 0 | 4.8 | 1% | 0.067 | 0.067 | 6.91 | 822 | 12% |
| regex | `regex-ip@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| regex | `rebar-letters-ru@pcre2` | 0 | 0 | 0 | 2.33 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-variants@pcre2-jit` | 0 | 0 | 0 | 6.73 | 0% | 0 | 0 | 0 | 0.133 | 0% |
| regex | `rebar-alternation-casei-en@re2` | 0 | 0 | 0 | 0.003 | 1% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-capture-en@re2` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `regex-script@pcre2` | 0 | 0 | 0 | 0.246 | 1% | 0 | 0 | 0 | 0.046 | 0% |
| regex | `rebar-alternation-casei-en@pcre2-jit` | 0 | 0 | 0 | 0.003 | 1% | 0 | 0 | 0 | 0.005 | 0% |
| regex | `regex-compile` | 0.001 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| regex | `rebar-alternation-en@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-capture-en@pcre2` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `regex-captures@pcre2` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0.018 | 0% |
| regex | `rebar-alternation-en@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| regex | `rebar-alternation-ru@pcre2-jit` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| regex | `rebar-alternation-en@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-alternation-ru@re2` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-alternation-casei-ru@pcre2` | 0 | 0 | 0 | 0.236 | 0% | 0 | 0 | 0 | 0.008 | 0% |
| regex | `regex-variants@pcre2` | 0 | 0 | 0 | 6.73 | 0% | 0 | 0 | 0 | 0.067 | 0% |
| regex | `rebar-literal-casei-en@pcre2-jit` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-alternation-casei-en@pcre2` | 0 | 0 | 0 | 0.003 | 1% | 0 | 0 | 0 | 0.003 | 0% |
| regex | `rebar-literal-casei-ru@re2` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-casei-en@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-literal-casei-en@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-literal-ru@re2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| regex | `rebar-alternation-ru@pcre2` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-literal-casei-ru@pcre2` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| regex | `rebar-literal-ru@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| scripts | `regex-script` | 0 | 0 | 0 | 0.25 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| scripts | `regex-script@pcre2` | 0 | 0 | 0 | 0.25 | 0% | 0 | 0 | 0 | 0.078 | 0% |
| scripts | `unicode-script-lookup` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 2% |
| scripts | `unicode-script-runs` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| sql | `sqlite-scan` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| sql | `sqlite-point-select` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| sql | `sqlite-insert` | 0 | 0 | 0 | 0.893 | 1% | 0 | 0 | 0.071 | 0.893 | 0% |
| text | `text-split` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-level@pcre2` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 2% |
| text | `encoding-decode-windows-1252` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.087 | 1% |
| text | `text-find` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| text | `encoding-decode-shift-jis` | 0 | 0 | 0 | 0.04 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-ip@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `text-find-byte` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `encoding-utf16-to-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.013 | 0% |
| text | `regex-compile` | 0.001 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| text | `unicode-nfc` | 0 | 0 | 0 | 0.033 | 0% | 0 | 0 | 0 | 0.1 | 0% |
| text | `regex-replace@pcre2` | 0.021 | 0 | 0.167 | 4.5 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `encoding-utf16-from-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| text | `unicode-graphemes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.1 | 3% |
| text | `unicode-nfd` | 0 | 0 | 0 | 0.04 | 1% | 0 | 0 | 0 | 0.12 | 0% |
| text | `locale-integer-de` | 0.083 | 0 | 0.194 | 2.72 | 1% | 0 | 0 | 0 | 0.083 | 0% |
| text | `locale-decimal-de` | 0.111 | 0 | 0.222 | 2.85 | 0% | 0 | 0 | 0 | 0 | 3% |
| text | `regex-captures@pcre2` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| text | `unicode-words` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.385 | 0% |
| text | `regex-variants` | 0 | 0 | 0 | 5.76 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-compile@pcre2` | 0.001 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| text | `text-replace` | 0.003 | 0 | 0.023 | 0.701 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-parse-i64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-lower` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.065 | 1% |
| text | `unicode-fold` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.048 | 1% |
| text | `text-parse-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.031 | 1% |
| text | `regex-level` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-i64` | 0.042 | 0 | 0.125 | 4.18 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-ip` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| text | `text-format-f64` | 0.105 | 0 | 0.474 | 27.2 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-captures` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.031 | 0% |
| text | `regex-replace` | 0.021 | 0 | 0.167 | 4.5 | 0% | 0.062 | 0.062 | 6.92 | 821 | 12% |
| text | `regex-variants@pcre2` | 0 | 0 | 0 | 5.76 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-aes@wolfssl` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| tls | `tls-aes@openssl` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.008 | 44% |
| tls | `tls-handshake@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.006 | 0.348 | 0% |
| tls | `tls-chacha@wolfssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.005 | 0% |
| tls | `tls-chacha@openssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.002 | 0% |
| tls | `tls-handshake@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.019 | 0.316 | 0% |
| tls | `tls-handshake` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.006 | 0.31 | 3% |
| tls | `tls-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-aes` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.012 | 2% |
| tls | `tls-chacha` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.004 | 0% |
| tls | `tls-small@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-small@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| wire | `hex-decode` | 0 | 0 | 0 | 0.056 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-dom` | 0 | 0 | 0 | 0.022 | 0% | 0.011 | 0.011 | 6.99 | 201 | 50% |
| wire | `hex-encode` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 3.01 | 3% |
| wire | `base64-decode` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.071 | 1% |
| wire | `xml-read` | 0 | 0 | 0 | 0 | 0% | 0.01 | 0.01 | 0.02 | 0.806 | 5% |
| wire | `xml-write` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 7.01 | 226 | 45% |
| wire | `url-parse` | 0 | 0 | 0 | 0 | 2% | 0 | 0 | 0 | 0 | 0% |
| wire | `msgpack-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.003 | 0.028 | 0% |
| wire | `csv-read` | 0 | 0 | 0 | 0.014 | 1% | 0 | 0 | 0 | 0.021 | 0% |
| wire | `json-read` | 0 | 0 | 0 | 0 | 0% | 0.003 | 0.003 | 3.98 | 127 | 49% |
| wire | `toml-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.043 | 1.29 | 0% |
| wire | `csv-write` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0.968 | 0% |
| wire | `url-resolve` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0.056 | 0% |
| wire | `url-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `url-decode` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `json-write` | 0 | 0 | 0 | 0.002 | 0% | 0.005 | 0.005 | 4 | 154 | 57% |
| wire | `msgpack-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 83 | 150 | 54% |
| wire | `date-parse-rfc3339` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0.027 | 0% |
| wire | `date-format-rfc3339` | 0 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `base64-encode` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| wire | `toml-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| wire | `cbor-read` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `cbor-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.028 | 0.858 | 0% |
| x509 | `x509-trust@openssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 11% |
| x509 | `x509-chain@wolfssl` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.024 | 0% |
| x509 | `x509-chain` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.022 | 6% |
| x509 | `x509-chain@openssl` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0.002 | 0.156 | 4% |
| x509 | `x509-trust@wolfssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 1% |
| x509 | `x509-trust` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
