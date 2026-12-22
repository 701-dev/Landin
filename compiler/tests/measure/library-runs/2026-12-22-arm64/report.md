# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (45101bde), built from 45101bde7c4ee1c027f2aeb9d65792d9d7a177a1

Geometric means of positive primary ratios by part

| part | unknown |
|---|---:|
| compression | 21.80× |
| crypto | 11.51× |
| data | 2.23× |
| linalg | 2.07× |
| methods | 0.94× |
| numbers | 2.30× |
| scripts | 1.65× |
| sql | 1.10× |
| text | 1.78× |
| tls | 16.58× |
| wire | 1.63× |
| x509 | 1.01× |

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| compression | `crc32` | CRC-32 over the 1 MiB server log | 34,574 | zlib crc32 | 112 | 308.28 |
| compression | `deflate-stored` | decode a 1 MiB server log in stored DEFLATE blocks of up to 65,535 bytes | 7,292 | zlib inflate raw | 65.4 | 111.58 |
| compression | `adler32` | Adler-32 over the 1 MiB server log | 3,615 | zlib adler32 | 275 | 13.16 |
| compression | `gzip-small` | decode one gzip member holding at least 256 bytes of whole server-log lines | 9.34 | zlib inflate gzip | 0.807 | 11.58 |
| compression | `deflate-decode` | decode the 1 MiB server log from raw fixed Huffman DEFLATE | 22,562 | zlib inflate raw | 2,490 | 9.06 |
| compression | `deflate-encode` | encode the 1 MiB server log to raw fixed Huffman DEFLATE, check the last round trip | 11,590 | zlib deflateInit2 level 1 Z_FIXED | 5,133 | 2.26 |
| crypto | `gcm-seal-256@wolfssl` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 34,099 | wolfSSL 5.9.1 wc_AesGcmEncrypt 256-bit (accelerated) | 253 | 134.85 |
| crypto | `gcm-seal-256` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 34,099 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 411 | 82.94 |
| crypto | `gcm-open-128@wolfssl` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 24,566 | wolfSSL 5.9.1 wc_AesGcmDecrypt 128-bit (accelerated) | 306 | 80.28 |
| crypto | `gcm-seal-128@wolfssl` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 24,662 | wolfSSL 5.9.1 wc_AesGcmEncrypt 128-bit (accelerated) | 308 | 80.09 |
| crypto | `curve25519-ed-verify@wolfssl` | 16 Ed25519 verifications over a 256-byte message | 54,993 | wolfSSL 5.9.1 wc_ed25519_verify_msg (accelerated) | 693 | 79.30 |
| crypto | `gcm-seal-128` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 24,662 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 364 | 67.68 |
| crypto | `gcm-open-128` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 24,566 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 373 | 65.87 |
| crypto | `curve25519-ed-verify` | 16 Ed25519 verifications over a 256-byte message | 54,993 | Monocypher 4.0.3 crypto_ed25519_check (portable C) | 988 | 55.67 |
| crypto | `curve25519-ed-sign@wolfssl` | 16 Ed25519 signatures over a 256-byte message | 20,045 | wolfSSL 5.9.1 wc_ed25519_sign_msg (accelerated) | 592 | 33.89 |
| crypto | `curve25519-ed-sign` | 16 Ed25519 signatures over a 256-byte message | 20,045 | Monocypher 4.0.3 crypto_ed25519_key_pair + crypto_ed25519_sign (portable C) | 677 | 29.62 |
| crypto | `blake3-hash@libblake3` | BLAKE3 of 64 KiB (65,536 bytes) | 674 | libblake3 1.8.5 blake3_hasher (SIMD-accelerated) | 31.4 | 21.45 |
| crypto | `curve25519-x25519` | 16 X25519 scalar multiplications | 11,876 | Monocypher 4.0.3 crypto_x25519 (portable C) | 627 | 18.95 |
| crypto | `curve25519-x25519@wolfssl` | 16 X25519 scalar multiplications | 11,876 | wolfSSL 5.9.1 wc_curve25519_generic (accelerated) | 740 | 16.06 |
| crypto | `sha3-256@wolfssl` | SHA3-256 of 64 KiB (65,536 bytes) | 980 | wolfSSL 5.9.1 wc_Sha3_256 (accelerated) | 72.4 | 13.54 |
| crypto | `sha3-512@wolfssl` | SHA3-512 of 64 KiB (65,536 bytes) | 1,735 | wolfSSL 5.9.1 wc_Sha3_512 (accelerated) | 132 | 13.18 |
| crypto | `blake3-hash` | BLAKE3 of 64 KiB (65,536 bytes) | 674 | portable C BLAKE3 (scalar compression, no SIMD) | 69.2 | 9.74 |
| crypto | `chacha-open@wolfssl` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 971 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Decrypt (accelerated) | 105 | 9.29 |
| crypto | `chacha-seal@wolfssl` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 971 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Encrypt (accelerated) | 106 | 9.17 |
| crypto | `chacha-seal` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 971 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 123 | 7.87 |
| crypto | `chacha-open` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 971 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 124 | 7.83 |
| crypto | `sha3-256` | SHA3-256 of 64 KiB (65,536 bytes) | 980 | libtomcrypt 1.18.2 sha3_256 (portable C) | 158 | 6.19 |
| crypto | `sha3-512` | SHA3-512 of 64 KiB (65,536 bytes) | 1,735 | libtomcrypt 1.18.2 sha3_512 (portable C) | 290 | 5.98 |
| crypto | `sha2-512@wolfssl` | SHA-512 of 64 KiB (65,536 bytes) | 292 | wolfSSL 5.9.1 wc_Sha512 (accelerated) | 75.8 | 3.86 |
| crypto | `hmac-sha512@wolfssl` | HMAC-SHA512 of 64 KiB with a 64-byte key | 295 | wolfSSL 5.9.1 wc_Hmac (WC_SHA512, accelerated) | 76.4 | 3.86 |
| crypto | `sha2-512` | SHA-512 of 64 KiB (65,536 bytes) | 292 | BearSSL 0.6 br_sha512 (portable C) | 109 | 2.69 |
| crypto | `hmac-sha512` | HMAC-SHA512 of 64 KiB with a 64-byte key | 295 | BearSSL 0.6 br_hmac over br_sha512 (portable C) | 110 | 2.68 |
| crypto | `sha2-256` | SHA-256 of 64 KiB (65,536 bytes) | 357 | BearSSL 0.6 br_sha256 (portable C) | 168 | 2.12 |
| crypto | `hmac-sha256` | HMAC-SHA256 of 64 KiB with a 32-byte key | 358 | BearSSL 0.6 br_hmac over br_sha256 (portable C) | 169 | 2.11 |
| crypto | `sha2-256@wolfssl` | SHA-256 of 64 KiB (65,536 bytes) | 357 | wolfSSL 5.9.1 wc_Sha256 (accelerated) | 176 | 2.03 |
| crypto | `hmac-sha256@wolfssl` | HMAC-SHA256 of 64 KiB with a 32-byte key | 358 | wolfSSL 5.9.1 wc_Hmac (WC_SHA256, accelerated) | 178 | 2.01 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 4,604 | unsigned __int128 multiplication | 459 | 10.03 |
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 2,636 | memcpy and __builtin_bswap32, as C reads one | 301 | 8.76 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 18,073 | klib khash kh_put, kh_del | 2,857 | 6.33 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 3,645 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 634 | 5.75 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 6,499 | klib khash (KHASH_MAP_INIT_INT64) | 1,157 | 5.62 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 3,999 | klib khash kh_get | 907 | 4.41 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 10,062 | none in a library: a plain C free list threaded through the free slots | 2,798 | 3.60 |
| data | `random-normal` | sum of 200,000 normal draws | 5,401 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 1,731 | 3.12 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 4,412 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,523 | 2.90 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 2,556 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 897 | 2.85 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 2,826 | glibc malloc and free | 1,001 | 2.82 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 8,657 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 3,360 | 2.58 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 9,347 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 3,725 | 2.51 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 11,133 | none in a library: the plain C LEB128 loops | 4,495 | 2.48 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 1,141 | __builtin_popcountll at -march=native | 551 | 2.07 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 7,484 | klib khash kh_get (KHASH_MAP_INIT_STR) | 4,066 | 1.84 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 12,504 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 7,030 | 1.78 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 7,575 | C qsort with a comparison function | 5,642 | 1.34 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 6,387 | C++ std::vector push_back without reserve | 5,526 | 1.16 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 2,570 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 2,865 | 0.90 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 3,452 | C++ std::sort | 4,206 | 0.82 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 1,625 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 2,018 | 0.81 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 2,138 | C++ std::sort | 3,190 | 0.67 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 7,573 | SipHash reference C implementation of the word's 8 little-endian bytes | 11,821 | 0.64 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 1,149 | C++ std::vector<uint8_t>::insert at the end | 1,940 | 0.59 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 265 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 412 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 123 | 3.35 |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 5,259 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,612 | 3.26 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 1,564 | none: a plain C loop | 537 | 2.91 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 453 | OpenBLAS LAPACKE_dpotrf 'L' | 156 | 2.91 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 814 | OpenBLAS LAPACKE_dgesv | 291 | 2.80 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 3,302 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,190 | 2.78 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 1,920 | OpenBLAS LAPACKE_dgeqrf | 695 | 2.76 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 524 | OpenBLAS LAPACKE_sgesv | 196 | 2.67 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 4,338 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 1,713 | 2.53 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 6,019 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 2,415 | 2.49 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 1,570 | none: a plain C loop | 655 | 2.40 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,138 | OpenBLAS LAPACKE_dgels 'N' | 477 | 2.39 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 3,944 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,013 | 1.96 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 1,333 | GSL gsl_spblas_dgemv on CSR | 774 | 1.72 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 2,260 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 1,357 | 1.67 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 3,196 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,165 | 1.48 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 813 | OpenBLAS cblas_dgemm | 653 | 1.24 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 404 | OpenBLAS cblas_sgemm | 344 | 1.18 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 4,229 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 9,658 | 0.44 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 199 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 32.5 | 6.13 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 3,438 | GSL gsl_cdf_ugaussian_P | 670 | 5.13 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 3,357 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 890 | 3.77 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 1,035 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 332 | 3.12 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 2,606 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 861 | 3.03 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 179 | GSL gsl_cdf_tdist_Pinv | 63.2 | 2.84 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 876 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 324 | 2.71 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 4,835 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 2,096 | 2.31 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 542 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 244 | 2.22 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 3,146 | GSL gsl_cdf_gamma_P | 1,461 | 2.15 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 1,545 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 744 | 2.08 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 1,861 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 916 | 2.03 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 738 | none in GSL: a plain C loop over the same compressed rows | 453 | 1.63 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 3,003 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 1,975 | 1.52 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 2,093 | none in FFTW or GSL: a plain C loop, the direct form | 1,531 | 1.37 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 344 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 259 | 1.33 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 8,447 | GSL gsl_spline_eval with a gsl_interp_accel | 8,103 | 1.04 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 2,675 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 2,870 | 0.93 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 2,885 | GSL gsl_multifit_linear on the features after a column of ones | 5,790 | 0.50 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,027 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 2,091 | 0.49 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 2,635 | GSL gsl_fit_linear | 10,216 | 0.26 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 2,007 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 19,636 | 0.10 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 255 | none in GSL: a plain C brute-force loop | 3,409 | 0.07 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 2,049 | GSL gsl_stats_variance | 121,330 | 0.02 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 2,017 | GSL gsl_stats_float_variance | 121,480 | 0.02 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 136 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 11.9 | 11.40 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 277 | GMP mpz_mul | 65.6 | 4.23 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 659 | GSL gsl_sf_beta_inc | 209 | 3.15 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 180 | GMP mpz_tdiv_qr | 57.2 | 3.15 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 552 | GMP mpz_get_str base 10 into a buffer made once | 178 | 3.10 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 167 | C99 double complex `/` (libgcc __divdc3) | 62.6 | 2.67 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 1,857 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 726 | 2.56 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 1,067 | openlibm cexpf | 417 | 2.56 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 1,184 | openlibm cexp | 490 | 2.42 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 6,071 | openlibm pow | 2,576 | 2.36 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 514 | GMP mpz_powm | 219 | 2.34 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 797 | openlibm expf | 359 | 2.22 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 932 | openlibm log | 430 | 2.17 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,027 | openlibm exp | 510 | 2.01 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 2,486 | GSL gsl_cheb_init, its series made once before the reps | 1,412 | 1.76 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,277 | GSL gsl_sf_gamma_inc_P | 759 | 1.68 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 1,596 | openlibm sinf | 1,023 | 1.56 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 1,737 | openlibm sin | 1,180 | 1.47 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 695 | GSL gsl_poly_eval | 497 | 1.40 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 38.1 | GMP mpz_gcd | 27.6 | 1.38 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 2,182 | GSL gsl_sf_bessel_Jnu | 2,398 | 0.91 |
| scripts | `unicode-script-runs` | count scalars of Greek primary Script below U+3000 by summing the lengths of Greek ranges | 28.2 | ICU 78 ucpmap_getRange on the UCHAR_SCRIPT map | 9.16 | 3.08 |
| scripts | `unicode-script-lookup` | count the Greek primary Script among 100,000 scalars, each one splitmix64 draw from seed 0x5c71 modulo 0x3000, generated before the repetitions | 282 | ICU 78 uscript_getScript | 224 | 1.26 |
| scripts | `regex-script` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 3,263 | RE2 2025-11-05 RE2::Match | 2,798 | 1.17 |
| scripts | `regex-script@pcre2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 3,263 | PCRE2 pcre2_match with its JIT, \p{sc:Greek}+ for primary Script | 20,822 | 0.16 |
| sql | `sqlite-scan` | one scan of 8,192 integer rows | 856 | raw SQLite full table scan | 715 | 1.20 |
| sql | `sqlite-point-select` | 8,192 primary-key selects | 10,384 | raw SQLite prepared point select | 9,827 | 1.06 |
| sql | `sqlite-insert` | 8,192 parameterized inserts in one transaction | 8,534 | raw SQLite prepared insert | 8,082 | 1.06 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 35.7 | RE2 2025-11-05, the RE2 constructor | 8.07 | 4.42 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 3,512 | PCRE2 10.47 pcre2_match with its JIT | 924 | 3.80 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 10,279 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 2,901 | 3.54 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 9,444 | ICU 78 ucasemap_utf8ToLower, root locale | 2,837 | 3.33 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 6,633 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 2,043 | 3.25 |
| text | `regex-level@pcre2` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,048 | PCRE2 10.47 pcre2_match with its JIT | 331 | 3.17 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 9,469 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 2,999 | 3.16 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 35.7 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 11.9 | 3.01 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 10,088 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 3,596 | 2.81 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 7,464 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 2,899 | 2.58 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 3,309 | ICU 78 u_strFromUTF8 | 1,314 | 2.52 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 2,940 | ICU 78 u_strToUTF8 | 1,203 | 2.44 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 8,668 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 3,726 | 2.33 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 8,938 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 3,959 | 2.26 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 383 | glibc memmem, in a loop | 173 | 2.21 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 670 | none in libc: a memmem and memcpy loop into a buffer made once | 304 | 2.21 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 1,630 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 773 | 2.11 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 10,392 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 4,969 | 2.09 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 9,427 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 4,532 | 2.08 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 6,633 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,221 | 1.57 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 2,567 | glibc strtoll | 1,684 | 1.52 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 14,226 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 9,644 | 1.48 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 15,873 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 11,177 | 1.42 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 3,512 | RE2 2025-11-05 RE2::Match, in a loop | 2,674 | 1.31 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 15,952 | RE2 2025-11-05 RE2::Match, in a loop | 12,239 | 1.30 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 99.7 | glibc memchr, in a loop | 85.9 | 1.16 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 10,392 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 9,554 | 1.09 |
| text | `regex-level` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,048 | RE2 2025-11-05 RE2::Match, in a loop | 984 | 1.06 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 7,000 | glibc strtod | 8,065 | 0.87 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 3,517 | glibc snprintf "%lld\n" | 4,890 | 0.72 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 13,025 | glibc snprintf "%.17g\n" | 22,570 | 0.58 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 15,952 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 43,662 | 0.37 |
| tls | `tls-aes@openssl` | one 16384-byte AES-128-GCM record | 12,277 | OpenSSL | 4.15 | 2961.64 |
| tls | `tls-handshake@openssl` | both TLS 1.3 peers, X25519 and Ed25519 | 11,490 | OpenSSL | 269 | 42.77 |
| tls | `tls-aes` | one 16384-byte AES-128-GCM record | 12,277 | wolfSSL portable | 349 | 35.17 |
| tls | `tls-handshake@wolfssl` | both TLS 1.3 peers, X25519 and Ed25519 | 11,490 | wolfSSL dispatched | 337 | 34.06 |
| tls | `tls-aes@wolfssl` | one 16384-byte AES-128-GCM record | 12,277 | wolfSSL dispatched | 371 | 33.08 |
| tls | `tls-chacha@openssl` | one 16384-byte ChaCha20-Poly1305 record | 510 | OpenSSL | 16.1 | 31.68 |
| tls | `tls-handshake` | both TLS 1.3 peers, X25519 and Ed25519 | 11,490 | wolfSSL portable | 378 | 30.36 |
| tls | `tls-chacha` | one 16384-byte ChaCha20-Poly1305 record | 510 | wolfSSL portable | 52.5 | 9.72 |
| tls | `tls-chacha@wolfssl` | one 16384-byte ChaCha20-Poly1305 record | 510 | wolfSSL dispatched | 53.2 | 9.59 |
| tls | `tls-small` | one 64-byte ChaCha20-Poly1305 record | 5.69 | wolfSSL portable | 0.782 | 7.28 |
| tls | `tls-small@wolfssl` | one 64-byte ChaCha20-Poly1305 record | 5.69 | wolfSSL dispatched | 0.798 | 7.13 |
| tls | `tls-small@openssl` | one 64-byte ChaCha20-Poly1305 record | 5.69 | OpenSSL | 0.837 | 6.80 |
| wire | `hex-encode` | lowercase hex encode of 1 MiB (1,048,576 bytes) | 1,328 | libsodium 1.0.22 sodium_bin2hex | 190 | 7.00 |
| wire | `xml-dom` | parse 2,000 <item> elements into a retained DOM and traverse every attribute and child | 2,019 | pugixml 1.16 pugi::xml_document::load_buffer | 309 | 6.54 |
| wire | `base64-decode` | standard padded base64 decode of 1 MiB payload (1,398,104 chars) | 11,640 | libsodium 1.0.22 sodium_base642bin | 2,650 | 4.39 |
| wire | `hex-decode` | hex decode of 2 MiB hex text (1 MiB payload) | 9,192 | libsodium 1.0.22 sodium_hex2bin | 2,124 | 4.33 |
| wire | `csv-read` | parse 10,000 RFC 4180 CSV rows of 6 fields (plain and quoted with commas and doubled quotes) | 2,299 | handwritten C++ RFC 4180 streaming loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 701 | 3.28 |
| wire | `url-parse` | parse 20,000 RFC 3986 URLs and fold component lengths | 4,900 | uriparser 1.0.2 uriParseSingleUriExA | 1,511 | 3.24 |
| wire | `xml-read` | streaming parse of 2,000 <item id="..." kind="..."><name>...</name><value>...</value></item> elements | 1,736 | Expat 2.8.2 XML_Parse | 652 | 2.66 |
| wire | `xml-write` | write 2,000 <item> elements with attributes and child text | 1,626 | pugixml 1.16 pugi::xml_document::save (format_raw) | 615 | 2.65 |
| wire | `msgpack-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to MessagePack | 239 | msgpack-c 7.0.1 msgpack_pack_* | 94.2 | 2.54 |
| wire | `url-resolve` | resolve 10,000 relative references against a base URL | 4,010 | uriparser 1.0.2 uriAddBaseUriA | 1,823 | 2.20 |
| wire | `json-read` | parse a JSON array of 2,000 objects (id, name, value, ok, tags[4]) and fold every field | 830 | yyjson 0.12.0 yyjson_read | 378 | 2.20 |
| wire | `toml-read` | parse a TOML document of 500 [section_N] tables (id, name, value, ok, tags[4]) | 1,657 | tomlplusplus 3.4.0 toml::parse | 763 | 2.17 |
| wire | `json-write` | serialize 2,000 objects (id, name, value, ok, tags[4]) to compact JSON | 391 | yyjson 0.12.0 yyjson_mut_write | 229 | 1.71 |
| wire | `url-encode` | percent-encode 10,000 strings of mixed ASCII and reserved bytes | 5,772 | uriparser 1.0.2 uriEscapeExA | 3,529 | 1.64 |
| wire | `csv-write` | write 10,000 RFC 4180 CSV rows of 6 fields | 1,857 | handwritten C++ RFC 4180 writer loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,254 | 1.48 |
| wire | `url-decode` | percent-decode 10,000 percent-encoded strings | 2,664 | uriparser 1.0.2 uriUnescapeInPlaceExA | 1,895 | 1.41 |
| wire | `msgpack-read` | decode a MessagePack array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 445 | msgpack-c 7.0.1 msgpack_unpack_next | 451 | 0.99 |
| wire | `date-format-rfc3339` | format 50,000 moments as RFC 3339 text | 5,579 | cctz 2.5 cctz::format | 7,162 | 0.78 |
| wire | `date-parse-rfc3339` | parse 50,000 RFC 3339 timestamps with varied offsets | 3,488 | cctz 2.5 cctz::parse | 6,195 | 0.56 |
| wire | `toml-write` | write 500 TOML string and integer key-value pairs | 39.4 | tomlplusplus 3.4.0 toml::table serialization | 79.7 | 0.49 |
| wire | `base64-encode` | standard padded base64 encode of 1 MiB (1,048,576 bytes) | 831 | libsodium 1.0.22 sodium_bin2base64 | 1,833 | 0.45 |
| wire | `cbor-read` | decode a CBOR array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 481 | libcbor 0.14.0 cbor_load | 1,391 | 0.35 |
| wire | `cbor-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to definite-length CBOR | 305 | libcbor 0.14.0 cbor_serialize | 1,334 | 0.23 |
| x509 | `x509-chain@wolfssl` | verify one Ed25519 leaf against one trusted root | 3,613 | wolfSSL dispatched | 18.7 | 192.86 |
| x509 | `x509-chain` | verify one Ed25519 leaf against one trusted root | 3,613 | wolfSSL portable | 47.5 | 76.02 |
| x509 | `x509-chain@openssl` | verify one Ed25519 leaf against one trusted root | 3,613 | OpenSSL | 69.2 | 52.21 |
| x509 | `x509-trust@openssl` | find the root in a one-certificate PEM bundle | 0.499 | OpenSSL | 0.056 | 8.91 |
| x509 | `x509-trust@wolfssl` | find the root in a one-certificate PEM bundle | 0.499 | wolfSSL dispatched | 1.48 | 0.34 |
| x509 | `x509-trust` | find the root in a one-certificate PEM bundle | 0.499 | wolfSSL portable | 1.49 | 0.34 |
| x509 | `x509-parse@wolfssl` | parse the leaf without signature verification | 0.476 | wolfSSL dispatched | 1.98 | 0.24 |
| x509 | `x509-parse` | parse the leaf without signature verification | 0.476 | wolfSSL portable | 1.99 | 0.24 |
| x509 | `x509-malformed@wolfssl` | reject a leaf missing its last DER byte | 0.0216 | wolfSSL dispatched | 0.125 | 0.17 |
| x509 | `x509-malformed` | reject a leaf missing its last DER byte | 0.0216 | wolfSSL portable | 0.125 | 0.17 |
| x509 | `x509-malformed@openssl` | reject a leaf missing its last DER byte | 0.0216 | OpenSSL | 0.269 | 0.08 |
| x509 | `x509-parse@openssl` | parse the leaf without signature verification | 0.476 | OpenSSL | 6.45 | 0.07 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| compression | `crc32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-stored` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `adler32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| compression | `gzip-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-decode` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 3% |
| compression | `deflate-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `gcm-seal-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 2.22 | 11% |
| crypto | `gcm-seal-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.78 | 0% |
| crypto | `gcm-open-128@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.61 | 47% |
| crypto | `gcm-seal-128@wolfssl` | 0 | 0 | 0 | 0.077 | 0% | 0 | 0 | 0 | 1.54 | 0% |
| crypto | `curve25519-ed-verify@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.33 | 0% |
| crypto | `gcm-seal-128` | 0 | 0 | 0 | 0.077 | 0% | 0 | 0 | 0 | 1.31 | 7% |
| crypto | `gcm-open-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.15 | 2% |
| crypto | `curve25519-ed-verify` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `curve25519-ed-sign@wolfssl` | 0 | 0 | 0 | 0.125 | 0% | 0 | 0 | 0 | 0.5 | 0% |
| crypto | `curve25519-ed-sign` | 0 | 0 | 0 | 0.125 | 0% | 0 | 0 | 0 | 0 | 12% |
| crypto | `blake3-hash@libblake3` | 0 | 0 | 0 | 0 | 0% | 0 | 0.002 | 0 | 0.005 | 0% |
| crypto | `curve25519-x25519` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `curve25519-x25519@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0.077 | 0 | 0 | 0.385 | 0% |
| crypto | `sha3-256@wolfssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.01 | 2% |
| crypto | `sha3-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.023 | 0% |
| crypto | `blake3-hash` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| crypto | `chacha-open@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.061 | 1% |
| crypto | `chacha-seal@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.058 | 2% |
| crypto | `chacha-seal` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.045 | 0% |
| crypto | `chacha-open` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.049 | 0% |
| crypto | `sha3-256` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| crypto | `sha3-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.012 | 1% |
| crypto | `sha2-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.008 | 2% |
| crypto | `hmac-sha512@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| crypto | `sha2-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| crypto | `hmac-sha512` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.002 | 1% |
| crypto | `sha2-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| crypto | `hmac-sha256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| crypto | `sha2-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.006 | 0% |
| crypto | `hmac-sha256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| data | `bits-multiply-wide-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| data | `bits-read-u32-big` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| data | `map-remove-u64` | 1.81 | 0 | 0 | 222 | 1% | 0.125 | 0.125 | 4.69 | 472 | 14% |
| data | `random-next` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `map-count-u64` | 0.522 | 0 | 0 | 19 | 0% | 0.043 | 0.043 | 3.91 | 220 | 16% |
| data | `map-lookup-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `pool-allocate-free` | 0 | 0 | 0 | 0.6 | 1% | 0 | 0 | 0 | 2.17 | 0% |
| data | `random-normal` | 0 | 0 | 0 | 0 | 0% | 0 | 0.018 | 0 | 0.053 | 0% |
| data | `arena-allocate` | 0 | 0 | 0 | 169 | 6% | 0 | 0 | 0 | 169 | 17% |
| data | `cmp-hash-bytes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `heap-allocate-free` | 0.121 | 0 | 0 | 1.94 | 0% | 0 | 0 | 0.047 | 1.74 | 1% |
| data | `random-shuffle` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.029 | 0% |
| data | `zone-allocate` | 1.06 | 0.125 | 0 | 1.58e+03 | 26% | 0.625 | 0.625 | 0 | 1.57e+03 | 64% |
| data | `bits-uleb128` | 0 | 0 | 0 | 44.7 | 1% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-ones-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `map-lookup-bytes` | 0 | 0 | 0 | 0.027 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `map-count-bytes` | 0.72 | 0 | 0 | 40.2 | 0% | 0.08 | 0.08 | 3.84 | 220 | 1% |
| data | `sort-by-record` | 0 | 0 | 0 | 0.098 | 0% | 0.024 | 0.024 | 0.024 | 9.49 | 0% |
| data | `vec-push-u64` | 0.152 | 0 | 0.239 | 44.6 | 1% | 0.152 | 0.152 | 7.83 | 3.97e+03 | 84% |
| data | `region-allocate` | 1.28 | 0 | 0 | 20.5 | 1% | 0.036 | 0.036 | 29.9 | 1.29e+03 | 36% |
| data | `sort-f64` | 0 | 0 | 0 | 0.045 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `tree-build` | 0.023 | 0 | 0.062 | 9.74 | 1% | 0.034 | 0.034 | 6.96 | 1.83e+03 | 89% |
| data | `sort-u64` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `cmp-hash-word` | 0 | 0 | 0 | 0.024 | 1% | 0 | 0 | 0 | 0 | 0% |
| data | `vec-append-bytes` | 0.03 | 0 | 0.038 | 2.4 | 0% | 0.019 | 0.019 | 6.98 | 1.27e+03 | 47% |
| data | `cache-clean-cacheless` | 0 | 0 | 0 | 0 | 0% | — | — | — | — | — |
| linalg | `geometry-rotate-f32` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0 | 1% |
| linalg | `dense-singular-values-f64` | 0 | 0 | 0 | 0.155 | 0% | 0.017 | 0.017 | 0 | 2.28 | 0% |
| linalg | `geometry-multiply4-f32` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-cholesky-f64` | 0 | 0 | 0 | 0.009 | 0% | 0.001 | 0.001 | 0 | 0.284 | 0% |
| linalg | `dense-lu-solve-f64` | 0 | 0 | 0 | 0.025 | 0% | 0.003 | 0.005 | 0 | 0.643 | 0% |
| linalg | `sparse-cg-f64` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-qr-f64` | 0 | 0 | 0 | 0.05 | 0% | 0.006 | 0.006 | 0 | 1.33 | 1% |
| linalg | `dense-lu-solve-f32` | 0 | 0 | 0 | 0.016 | 0% | 0.002 | 0.002 | 0 | 0.215 | 0% |
| linalg | `dense-symmetric-eigen-f64` | 0 | 0 | 0 | 0.186 | 0% | 0.029 | 0.029 | 0.014 | 6.16 | 0% |
| linalg | `dense-eigenvalues-f64` | 0 | 0 | 0 | 0.3 | 0% | 0.02 | 0.02 | 0 | 1.32 | 0% |
| linalg | `geometry-multiply4-f64` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-least-squares-f64` | 0 | 0 | 0 | 0.03 | 0% | 0.004 | 0.004 | 0 | 0.429 | 0% |
| linalg | `dense-symmetric-eigenvalues-f64` | 0 | 0 | 0 | 0.117 | 0% | 0.013 | 0.013 | 0 | 2.46 | 1% |
| linalg | `sparse-multiply-vector-f64` | 0 | 0 | 0 | 0.004 | 1% | 0 | 0 | 0 | 0 | 2% |
| linalg | `geometry-inverse4-f64` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0.007 | 0 | 0.007 | 0% |
| linalg | `geometry-inverse4-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-multiply-f64` | 0 | 0 | 0 | 0.011 | 0% | 0.003 | 0.003 | 0 | 0.62 | 0% |
| linalg | `dense-multiply-f32` | 0 | 0 | 0 | 0.007 | 0% | 0.001 | 0 | 0 | 0.221 | 0% |
| linalg | `sparse-gmres-f64` | 0 | 0 | 0 | 0.041 | 0% | 0.014 | 0.014 | 0 | 0.973 | 0% |
| methods | `optimize-bfgs-f64` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| methods | `distribution-normal-below-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.044 | 0% |
| methods | `ode-rodas-f64` | 0 | 0 | 0 | 0.056 | 0% | 0 | 0 | 0 | 0.122 | 0% |
| methods | `fourier-real-f64` | 0 | 0 | 0 | 2.76 | 0% | 0 | 0 | 0 | 0.914 | 1% |
| methods | `ode-dormand-prince-f64` | 0 | 0 | 0 | 0.019 | 0% | 0 | 0 | 0 | 0.037 | 0% |
| methods | `distribution-student-t-quantile-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| methods | `fourier-forward-f64` | 0 | 0 | 0 | 1.52 | 0% | 0 | 0 | 0 | 0.772 | 0% |
| methods | `calculus-integrate-f64` | 0 | 0 | 0 | 0.032 | 0% | 0 | 0 | 0 | 0.111 | 0% |
| methods | `fourier-forward-f32` | 0 | 0 | 0 | 0.466 | 0% | 0 | 0 | 0 | 0.465 | 1% |
| methods | `distribution-gamma-below-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.115 | 0% |
| methods | `learn-kmeans-f64` | 0 | 0 | 0 | 0.113 | 0% | 0 | 0 | 0 | 0.108 | 0% |
| methods | `pde-grid-diffusion-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0.006 | 0 | 4.55 | 0% |
| methods | `pde-rate-f64` | 0 | 0 | 0 | 0.765 | 0% | 0 | 0 | 0 | 0.76 | 0% |
| methods | `calculus-root-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0.02 | 0% |
| methods | `filter-fir-f64` | 0 | 0 | 0 | 1.38 | 0% | 0 | 0 | 0 | 1.38 | 0% |
| methods | `fourier-prepare-f64` | 0 | 0 | 0 | 0.296 | 0% | 0.001 | 0.001 | 0.002 | 0.316 | 0% |
| methods | `interpolation-cubic-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.027 | 0% |
| methods | `filter-cascade-f64` | 0 | 0 | 0 | 9.49 | 0% | 0 | 0 | 0 | 9.48 | 0% |
| methods | `learn-least-squares-f64` | 0 | 0 | 0 | 2.78 | 0% | 0 | 0 | 0 | 2.7 | 0% |
| methods | `interpolation-natural-spline-f64` | 0 | 0 | 0 | 1.34 | 0% | 0.014 | 0.014 | 5.98 | 753 | 48% |
| methods | `statistics-regression-f64` | 0 | 0 | 0 | 0.033 | 0% | 0 | 0 | 0 | 0.008 | 0% |
| methods | `optimize-nelder-mead-f64` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0.013 | 0% |
| methods | `learn-nearest-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `statistics-variance-f64` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| methods | `statistics-variance-f32` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| numbers | `complex-multiply-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `big-multiply` | 0.002 | 0 | 0 | 0.016 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| numbers | `special-beta-lower-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| numbers | `big-divide` | 0.001 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0.008 | 0% |
| numbers | `big-decimal` | 0.004 | 0 | 0 | 0.057 | 0% | 0 | 0 | 0 | 0.039 | 0% |
| numbers | `complex-divide-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `polynomial-roots-f64` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0.006 | 0 | 0.006 | 0% |
| numbers | `complex-exp-f32` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| numbers | `complex-exp-f64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0.004 | 0 | 0.008 | 0% |
| numbers | `math-pow-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0.02 | 0 | 0.04 | 0% |
| numbers | `big-power-modulo` | 0.005 | 0 | 0 | 0.087 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| numbers | `math-exp-f32` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-log-f64` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-exp-f64` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| numbers | `polynomial-chebyshev-fit-f64` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0.017 | 0% |
| numbers | `special-gamma-lower-f64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.026 | 1% |
| numbers | `math-sin-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 1% |
| numbers | `math-sin-f64` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.006 | 0% |
| numbers | `polynomial-evaluate-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0.002 | 0 | 0.002 | 0% |
| numbers | `big-gcd` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-bessel-j-f64` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.066 | 0% |
| scripts | `unicode-script-runs` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| scripts | `unicode-script-lookup` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| scripts | `regex-script` | 0 | 0 | 0 | 0.174 | 0% | 0 | 0 | 0 | 0 | 0% |
| scripts | `regex-script@pcre2` | 0 | 0 | 0 | 0.174 | 0% | 0 | 0 | 0 | 0.033 | 0% |
| sql | `sqlite-scan` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| sql | `sqlite-point-select` | 0 | 0 | 0 | 0.069 | 0% | 0 | 0 | 0 | 0 | 0% |
| sql | `sqlite-insert` | 0 | 0 | 0 | 0.639 | 0% | 0 | 0 | 0.056 | 0.667 | 0% |
| text | `regex-compile` | 0.001 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| text | `regex-ip@pcre2` | 0 | 0 | 0 | 0.102 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-decode-windows-1252` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.034 | 1% |
| text | `unicode-lower` | 0 | 0 | 0 | 0.031 | 0% | 0 | 0 | 0 | 0.125 | 0% |
| text | `regex-captures@pcre2` | 0 | 0 | 0 | 0.128 | 0% | 0 | 0 | 0 | 0.021 | 0% |
| text | `regex-level@pcre2` | 0 | 0 | 0 | 0.035 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `unicode-fold` | 0 | 0 | 0 | 0.061 | 0% | 0 | 0 | 0 | 0.091 | 1% |
| text | `regex-compile@pcre2` | 0.001 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| text | `encoding-decode-shift-jis` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.033 | 0% |
| text | `locale-integer-de` | 0.073 | 0 | 0.171 | 2.46 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-utf16-from-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-utf16-to-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-nfc` | 0 | 0 | 0 | 0.027 | 0% | 0 | 0 | 0 | 0.027 | 0% |
| text | `locale-decimal-de` | 0.088 | 0 | 0.176 | 2.23 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-find` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `text-replace` | 0.002 | 0 | 0.018 | 0.565 | 0% | 0 | 0 | 0 | 0.002 | 1% |
| text | `text-split` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-replace@pcre2` | 0.034 | 0 | 0.276 | 7.62 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-nfd` | 0 | 0 | 0 | 0.032 | 0% | 0 | 0 | 0 | 0.065 | 0% |
| text | `regex-captures` | 0 | 0 | 0 | 0.128 | 0% | 0 | 0 | 0 | 0.021 | 0% |
| text | `text-parse-i64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| text | `unicode-words` | 0 | 0 | 0 | 0.045 | 0% | 0 | 0 | 0 | 0.227 | 0% |
| text | `unicode-graphemes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.05 | 0% |
| text | `regex-ip` | 0 | 0 | 0 | 0.102 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-variants` | 0 | 0 | 0 | 5.32 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-find-byte` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-replace` | 0.034 | 0 | 0.276 | 7.62 | 0% | 0.103 | 0.103 | 6.86 | 819 | 6% |
| text | `regex-level` | 0 | 0 | 0 | 0.035 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-parse-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `text-format-i64` | 0.035 | 0 | 0.106 | 3.56 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-f64` | 0.087 | 0 | 0.391 | 22.4 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-variants@pcre2` | 0 | 0 | 0 | 5.32 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-aes@openssl` | 0 | 0 | 0 | 0.077 | 0% | 0 | 0 | 0 | 0.308 | 118% |
| tls | `tls-handshake@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.111 | 1.7 | 0% |
| tls | `tls-aes` | 0 | 0 | 0 | 0.077 | 0% | 0 | 0 | 0 | 0.385 | 0% |
| tls | `tls-handshake@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.037 | 1.78 | 2% |
| tls | `tls-aes@wolfssl` | 0 | 0 | 0 | 0.077 | 0% | 0 | 0 | 0 | 0.423 | 12% |
| tls | `tls-chacha@openssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0.002 | 0 | 0.012 | 0% |
| tls | `tls-handshake` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.037 | 1.85 | 6% |
| tls | `tls-chacha` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.017 | 0% |
| tls | `tls-chacha@wolfssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.017 | 0% |
| tls | `tls-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| tls | `tls-small@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-small@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| wire | `hex-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0.004 | 0 | 0 | 0% |
| wire | `xml-dom` | 0 | 0 | 0 | 0 | 0% | 0.007 | 0.007 | 6.99 | 201 | 53% |
| wire | `base64-decode` | 0 | 0 | 0 | 0.038 | 0% | 0 | 0 | 0 | 0.038 | 0% |
| wire | `hex-decode` | 0 | 0 | 0 | 0.03 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `csv-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.008 | 0% |
| wire | `url-parse` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.017 | 0% |
| wire | `xml-read` | 0 | 0 | 0 | 0.006 | 0% | 0.006 | 0.006 | 0.012 | 0.456 | 1% |
| wire | `xml-write` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 7 | 225 | 26% |
| wire | `msgpack-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.002 | 0.021 | 0% |
| wire | `url-resolve` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.013 | 1% |
| wire | `json-read` | 0 | 0 | 0 | 0 | 0% | 0.003 | 0.003 | 3.99 | 127 | 48% |
| wire | `toml-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.039 | 0.989 | 0% |
| wire | `json-write` | 0 | 0 | 0 | 0 | 0% | 0.004 | 0.003 | 4 | 154 | 46% |
| wire | `url-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `csv-write` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.758 | 0% |
| wire | `url-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `msgpack-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 83 | 150 | 53% |
| wire | `date-format-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `date-parse-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| wire | `toml-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| wire | `base64-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `cbor-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `cbor-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.022 | 0.666 | 0% |
| x509 | `x509-chain@wolfssl` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0.214 | 0% |
| x509 | `x509-chain` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0.226 | 33% |
| x509 | `x509-chain@openssl` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0.024 | 1.75 | 0% |
| x509 | `x509-trust@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-trust@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-trust` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
