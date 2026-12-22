# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- AMD EPYC-Milan Processor, Linux 6.12.122+deb13-cloud-amd64, core 3, 5 runs a side; refine dev (86f76b26), built from 86f76b264014e7c1268e475523b1ef4d5e198d38

Geometric means of positive primary ratios by part

| part | AMD EPYC-Milan Processor |
|---|---:|
| compression | 20.19× |
| crypto | 9.56× |
| data | 2.15× |
| linalg | 1.73× |
| methods | 1.10× |
| numbers | 2.07× |
| scripts | 1.80× |
| sql | 1.15× |
| text | 1.76× |
| tls | 19.05× |
| wire | 1.25× |
| x509 | 1.08× |

| part | operation | stated size | Landin µs | reference | reference µs | × (AMD EPYC-Milan Processor) |
|---|---|---|---:|---|---:|---:|
| compression | `crc32` | CRC-32 over the 1 MiB server log | 44,225 | zlib crc32 | 215 | 205.43 |
| compression | `deflate-stored` | decode a 1 MiB server log in stored DEFLATE blocks of up to 65,535 bytes | 9,487 | zlib inflate raw | 90.3 | 105.01 |
| compression | `adler32` | Adler-32 over the 1 MiB server log | 6,029 | zlib adler32 | 308 | 19.60 |
| compression | `gzip-small` | decode one gzip member holding at least 256 bytes of whole server-log lines | 8.43 | zlib inflate gzip | 0.949 | 8.88 |
| compression | `deflate-decode` | decode the 1 MiB server log from raw fixed Huffman DEFLATE | 27,655 | zlib inflate raw | 3,212 | 8.61 |
| compression | `deflate-encode` | encode the 1 MiB server log to raw fixed Huffman DEFLATE, check the last round trip | 15,321 | zlib deflateInit2 level 1 Z_FIXED | 7,318 | 2.09 |
| crypto | `gcm-open-128@wolfssl` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 29,591 | wolfSSL 5.9.1 wc_AesGcmDecrypt 128-bit (accelerated) | 19.5 | 1519.34 |
| crypto | `gcm-seal-128@wolfssl` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 28,363 | wolfSSL 5.9.1 wc_AesGcmEncrypt 128-bit (accelerated) | 21.6 | 1311.62 |
| crypto | `gcm-seal-256@wolfssl` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 40,335 | wolfSSL 5.9.1 wc_AesGcmEncrypt 256-bit (accelerated) | 34.5 | 1167.59 |
| crypto | `curve25519-ed-verify@wolfssl` | 16 Ed25519 verifications over a 256-byte message | 105,188 | wolfSSL 5.9.1 wc_ed25519_verify_msg (accelerated) | 589 | 178.46 |
| crypto | `curve25519-ed-sign@wolfssl` | 16 Ed25519 signatures over a 256-byte message | 38,682 | wolfSSL 5.9.1 wc_ed25519_sign_msg (accelerated) | 396 | 97.76 |
| crypto | `curve25519-ed-verify` | 16 Ed25519 verifications over a 256-byte message | 105,188 | Monocypher 4.0.3 crypto_ed25519_check (portable C) | 1,521 | 69.17 |
| crypto | `curve25519-x25519@wolfssl` | 16 X25519 scalar multiplications | 22,090 | wolfSSL 5.9.1 wc_curve25519_generic (accelerated) | 355 | 62.28 |
| crypto | `gcm-seal-256` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 40,335 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 704 | 57.31 |
| crypto | `gcm-open-128` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 29,591 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 586 | 50.51 |
| crypto | `gcm-seal-128` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 28,363 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 582 | 48.73 |
| crypto | `blake3-hash@libblake3` | BLAKE3 of 64 KiB (65,536 bytes) | 615 | libblake3 1.8.5 blake3_hasher (SIMD-accelerated) | 18.5 | 33.23 |
| crypto | `curve25519-ed-sign` | 16 Ed25519 signatures over a 256-byte message | 38,682 | Monocypher 4.0.3 crypto_ed25519_key_pair + crypto_ed25519_sign (portable C) | 1,172 | 33.01 |
| crypto | `chacha-seal@wolfssl` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 966 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Encrypt (accelerated) | 36.5 | 26.43 |
| crypto | `chacha-open@wolfssl` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 948 | wolfSSL 5.9.1 wc_ChaCha20Poly1305_Decrypt (accelerated) | 36.7 | 25.85 |
| crypto | `curve25519-x25519` | 16 X25519 scalar multiplications | 22,090 | Monocypher 4.0.3 crypto_x25519 (portable C) | 1,063 | 20.79 |
| crypto | `sha2-256@wolfssl` | SHA-256 of 64 KiB (65,536 bytes) | 374 | wolfSSL 5.9.1 wc_Sha256 (accelerated) | 38.2 | 9.79 |
| crypto | `hmac-sha256@wolfssl` | HMAC-SHA256 of 64 KiB with a 32-byte key | 364 | wolfSSL 5.9.1 wc_Hmac (WC_SHA256, accelerated) | 38.3 | 9.52 |
| crypto | `chacha-seal` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 966 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 131 | 7.40 |
| crypto | `chacha-open` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 948 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 133 | 7.13 |
| crypto | `sha3-256@wolfssl` | SHA3-256 of 64 KiB (65,536 bytes) | 1,178 | wolfSSL 5.9.1 wc_Sha3_256 (accelerated) | 169 | 6.96 |
| crypto | `sha3-512@wolfssl` | SHA3-512 of 64 KiB (65,536 bytes) | 2,200 | wolfSSL 5.9.1 wc_Sha3_512 (accelerated) | 318 | 6.93 |
| crypto | `blake3-hash` | BLAKE3 of 64 KiB (65,536 bytes) | 615 | portable C BLAKE3 (scalar compression, no SIMD) | 93.3 | 6.59 |
| crypto | `sha2-512@wolfssl` | SHA-512 of 64 KiB (65,536 bytes) | 317 | wolfSSL 5.9.1 wc_Sha512 (accelerated) | 73.1 | 4.34 |
| crypto | `hmac-sha512@wolfssl` | HMAC-SHA512 of 64 KiB with a 64-byte key | 313 | wolfSSL 5.9.1 wc_Hmac (WC_SHA512, accelerated) | 73.1 | 4.28 |
| crypto | `sha3-256` | SHA3-256 of 64 KiB (65,536 bytes) | 1,178 | libtomcrypt 1.18.2 sha3_256 (portable C) | 285 | 4.13 |
| crypto | `sha3-512` | SHA3-512 of 64 KiB (65,536 bytes) | 2,200 | libtomcrypt 1.18.2 sha3_512 (portable C) | 556 | 3.96 |
| crypto | `sha2-512` | SHA-512 of 64 KiB (65,536 bytes) | 317 | BearSSL 0.6 br_sha512 (portable C) | 140 | 2.27 |
| crypto | `hmac-sha512` | HMAC-SHA512 of 64 KiB with a 64-byte key | 313 | BearSSL 0.6 br_hmac over br_sha512 (portable C) | 141 | 2.22 |
| crypto | `sha2-256` | SHA-256 of 64 KiB (65,536 bytes) | 374 | BearSSL 0.6 br_sha256 (portable C) | 227 | 1.65 |
| crypto | `hmac-sha256` | HMAC-SHA256 of 64 KiB with a 32-byte key | 364 | BearSSL 0.6 br_hmac over br_sha256 (portable C) | 225 | 1.62 |
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 3,494 | memcpy and __builtin_bswap32, as C reads one | 76.8 | 45.47 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 4,496 | unsigned __int128 multiplication | 447 | 10.06 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 1,493 | __builtin_popcountll at -march=native | 316 | 4.73 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 8,990 | klib khash (KHASH_MAP_INIT_INT64) | 2,198 | 4.09 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 21,301 | klib khash kh_put, kh_del | 5,339 | 3.99 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 4,610 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,223 | 3.77 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 6,479 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 1,719 | 3.77 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 2,614 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 862 | 3.03 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 3,278 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 1,190 | 2.75 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 3,793 | klib khash kh_get | 1,432 | 2.65 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 16,926 | none in a library: the plain C LEB128 loops | 6,684 | 2.53 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 13,063 | none in a library: a plain C free list threaded through the free slots | 5,243 | 2.49 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 3,501 | glibc malloc and free | 1,457 | 2.40 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 16,648 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 7,662 | 2.17 |
| data | `random-normal` | sum of 200,000 normal draws | 5,788 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 2,699 | 2.14 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 9,987 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 6,223 | 1.60 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 13,825 | C qsort with a comparison function | 9,609 | 1.44 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 7,364 | klib khash kh_get (KHASH_MAP_INIT_STR) | 5,170 | 1.42 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 7,579 | C++ std::vector push_back without reserve | 5,520 | 1.37 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 5,209 | C++ std::sort | 5,883 | 0.89 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 10,616 | SipHash reference C implementation of the word's 8 little-endian bytes | 13,554 | 0.78 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 3,327 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 5,254 | 0.63 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 4,310 | C++ std::sort | 7,166 | 0.60 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 1,799 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 3,038 | 0.59 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 1,538 | C++ std::vector<uint8_t>::insert at the end | 3,936 | 0.39 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 2,312 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 6,092 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,926 | 3.16 |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 725 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 258 | 2.81 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 592 | OpenBLAS LAPACKE_sgesv | 225 | 2.64 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 2,520 | none: a plain C loop | 987 | 2.55 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 3,823 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,541 | 2.48 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 422 | OpenBLAS LAPACKE_dpotrf 'L' | 174 | 2.42 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 6,357 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 2,679 | 2.37 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 8,763 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 4,077 | 2.15 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 852 | OpenBLAS LAPACKE_dgesv | 424 | 2.01 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,286 | OpenBLAS LAPACKE_dgels 'N' | 673 | 1.91 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 2,087 | OpenBLAS LAPACKE_dgeqrf | 1,096 | 1.91 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 1,827 | GSL gsl_spblas_dgemv on CSR | 961 | 1.90 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 4,439 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,470 | 1.80 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 2,731 | none: a plain C loop | 1,765 | 1.55 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 2,893 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,500 | 1.16 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 3,099 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,756 | 1.12 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 417 | OpenBLAS cblas_sgemm | 372 | 1.12 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 745 | OpenBLAS cblas_dgemm | 718 | 1.04 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 4,503 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 13,718 | 0.33 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 2,352 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 491 | 4.79 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 209 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 44.4 | 4.71 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 5,125 | GSL gsl_cdf_ugaussian_P | 1,165 | 4.40 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 4,370 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 1,304 | 3.35 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 275 | GSL gsl_cdf_tdist_Pinv | 87.4 | 3.15 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 3,159 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 1,240 | 2.55 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 7,849 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 3,083 | 2.55 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 2,475 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 1,313 | 1.89 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 3,906 | GSL gsl_cdf_gamma_P | 2,118 | 1.84 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 921 | none in GSL: a plain C loop over the same compressed rows | 512 | 1.80 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 3,828 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 2,560 | 1.50 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 758 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 562 | 1.35 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 14,486 | GSL gsl_fit_linear | 11,207 | 1.29 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 2,408 | none in FFTW or GSL: a plain C loop, the direct form | 1,871 | 1.29 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 518 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 444 | 1.17 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 681 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 602 | 1.13 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 486 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 494 | 0.98 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 12,206 | GSL gsl_spline_eval with a gsl_interp_accel | 13,772 | 0.89 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 3,382 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 4,048 | 0.84 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 3,169 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 5,368 | 0.59 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,677 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 3,134 | 0.54 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 3,464 | GSL gsl_multifit_linear on the features after a column of ones | 6,648 | 0.52 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 2,069 | GSL gsl_stats_variance | 16,066 | 0.13 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 1,956 | GSL gsl_stats_float_variance | 16,138 | 0.12 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 422 | none in GSL: a plain C brute-force loop | 13,739 | 0.03 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 140 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 17.6 | 8.00 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 305 | GMP mpz_mul | 71.3 | 4.28 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 1,105 | GSL gsl_sf_beta_inc | 308 | 3.58 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 204 | GMP mpz_tdiv_qr | 61.9 | 3.30 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 2,064 | openlibm cexp | 672 | 3.07 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 1,585 | openlibm expf | 520 | 3.04 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 729 | GMP mpz_powm | 243 | 3.00 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 593 | GMP mpz_get_str base 10 into a buffer made once | 214 | 2.77 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 3,344 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 1,278 | 2.62 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,693 | openlibm exp | 825 | 2.05 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 3,232 | openlibm sin | 1,615 | 2.00 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 49.5 | GMP mpz_gcd | 29.5 | 1.68 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 3,443 | GSL gsl_cheb_init, its series made once before the reps | 2,236 | 1.54 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 2,365 | openlibm sinf | 1,569 | 1.51 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 1,670 | openlibm cexpf | 1,118 | 1.49 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,609 | GSL gsl_sf_gamma_inc_P | 1,189 | 1.35 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 181 | C99 double complex `/` (libgcc __divdc3) | 137 | 1.33 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 5,228 | openlibm pow | 4,245 | 1.23 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 754 | openlibm log | 622 | 1.21 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 691 | GSL gsl_poly_eval | 683 | 1.01 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 3,020 | GSL gsl_sf_bessel_Jnu | 3,788 | 0.80 |
| scripts | `unicode-script-runs` | count scalars of Greek primary Script below U+3000 by summing the lengths of Greek ranges | 38.4 | ICU 78 ucpmap_getRange on the UCHAR_SCRIPT map | 10.5 | 3.66 |
| scripts | `regex-script` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,731 | RE2 2025-11-05 RE2::Match | 2,971 | 1.59 |
| scripts | `regex-script@pcre2` | count maximal matches of \p{Greek}+ in the 1 MiB mixed-script text of unicode-nfc, pattern compiled once | 4,731 | PCRE2 pcre2_match with its JIT, \p{sc:Greek}+ for primary Script | 3,638 | 1.30 |
| scripts | `unicode-script-lookup` | count the Greek primary Script among 100,000 scalars, each one splitmix64 draw from seed 0x5c71 modulo 0x3000, generated before the repetitions | 298 | ICU 78 uscript_getScript | 301 | 0.99 |
| sql | `sqlite-scan` | one scan of 8,192 integer rows | 848 | raw SQLite full table scan | 602 | 1.41 |
| sql | `sqlite-point-select` | 8,192 primary-key selects | 15,515 | raw SQLite prepared point select | 14,843 | 1.05 |
| sql | `sqlite-insert` | 8,192 parameterized inserts in one transaction | 11,663 | raw SQLite prepared insert | 11,336 | 1.03 |
| text | `regex-level@pcre2` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,633 | PCRE2 10.47 pcre2_match with its JIT | 251 | 6.50 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 8,590 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 1,496 | 5.74 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 5,157 | PCRE2 10.47 pcre2_match with its JIT | 1,053 | 4.90 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 15,195 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 3,130 | 4.85 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 2,209 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 532 | 4.15 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 48.8 | RE2 2025-11-05, the RE2 constructor | 12 | 4.07 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 48.8 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 18.5 | 2.64 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 12,502 | ICU 78 ucasemap_utf8ToLower, root locale | 5,088 | 2.46 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 12,657 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 5,315 | 2.38 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 12,307 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 5,625 | 2.19 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 174 | glibc memchr, in a loop | 79.6 | 2.18 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 11,846 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 5,471 | 2.17 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 12,796 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 6,034 | 2.12 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 4,069 | ICU 78 u_strToUTF8 | 1,997 | 2.04 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 4,918 | ICU 78 u_strFromUTF8 | 2,427 | 2.03 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 13,909 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 6,910 | 2.01 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 656 | glibc memmem, in a loop | 336 | 1.95 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 8,590 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,495 | 1.91 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 8,665 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 4,551 | 1.90 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 31,116 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 16,587 | 1.88 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 10,830 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 6,148 | 1.76 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 5,157 | RE2 2025-11-05 RE2::Match, in a loop | 3,027 | 1.70 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 25,239 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 14,960 | 1.69 |
| text | `regex-level` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,633 | RE2 2025-11-05 RE2::Match, in a loop | 1,070 | 1.53 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 19,650 | RE2 2025-11-05 RE2::Match, in a loop | 13,639 | 1.44 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 3,174 | glibc strtoll | 2,431 | 1.31 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 809 | none in libc: a memmem and memcpy loop into a buffer made once | 637 | 1.27 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 15,195 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 12,926 | 1.18 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 9,654 | glibc strtod | 11,328 | 0.85 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 4,070 | glibc snprintf "%lld\n" | 5,562 | 0.73 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 16,792 | glibc snprintf "%.17g\n" | 23,955 | 0.70 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 19,650 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 43,620 | 0.45 |
| tls | `tls-aes@openssl` | one 16384-byte AES-128-GCM record | 14,656 | OpenSSL | 12.4 | 1186.42 |
| tls | `tls-aes@wolfssl` | one 16384-byte AES-128-GCM record | 14,656 | wolfSSL dispatched | 15.7 | 932.85 |
| tls | `tls-handshake@wolfssl` | both TLS 1.3 peers, X25519 and Ed25519 | 21,693 | wolfSSL dispatched | 268 | 80.93 |
| tls | `tls-aes` | one 16384-byte AES-128-GCM record | 14,656 | wolfSSL portable | 197 | 74.25 |
| tls | `tls-handshake@openssl` | both TLS 1.3 peers, X25519 and Ed25519 | 21,693 | OpenSSL | 436 | 49.76 |
| tls | `tls-handshake` | both TLS 1.3 peers, X25519 and Ed25519 | 21,693 | wolfSSL portable | 582 | 37.28 |
| tls | `tls-chacha@openssl` | one 16384-byte ChaCha20-Poly1305 record | 496 | OpenSSL | 20.7 | 23.94 |
| tls | `tls-chacha@wolfssl` | one 16384-byte ChaCha20-Poly1305 record | 496 | wolfSSL dispatched | 22 | 22.58 |
| tls | `tls-chacha` | one 16384-byte ChaCha20-Poly1305 record | 496 | wolfSSL portable | 62.4 | 7.96 |
| tls | `tls-small` | one 64-byte ChaCha20-Poly1305 record | 5.63 | wolfSSL portable | 0.943 | 5.98 |
| tls | `tls-small@wolfssl` | one 64-byte ChaCha20-Poly1305 record | 5.63 | wolfSSL dispatched | 1.43 | 3.93 |
| tls | `tls-small@openssl` | one 64-byte ChaCha20-Poly1305 record | 5.63 | OpenSSL | 1.92 | 2.93 |
| wire | `hex-decode` | hex decode of 2 MiB hex text (1 MiB payload) | 18,480 | libsodium 1.0.22 sodium_hex2bin | 3,125 | 5.91 |
| wire | `xml-dom` | parse 2,000 <item> elements into a retained DOM and traverse every attribute and child | 3,253 | pugixml 1.16 pugi::xml_document::load_buffer | 675 | 4.82 |
| wire | `hex-encode` | lowercase hex encode of 1 MiB (1,048,576 bytes) | 1,677 | libsodium 1.0.22 sodium_bin2hex | 421 | 3.99 |
| wire | `base64-decode` | standard padded base64 decode of 1 MiB payload (1,398,104 chars) | 22,153 | libsodium 1.0.22 sodium_base642bin | 5,970 | 3.71 |
| wire | `xml-read` | streaming parse of 2,000 <item id="..." kind="..."><name>...</name><value>...</value></item> elements | 2,894 | Expat 2.8.2 XML_Parse | 834 | 3.47 |
| wire | `xml-write` | write 2,000 <item> elements with attributes and child text | 2,910 | pugixml 1.16 pugi::xml_document::save (format_raw) | 1,059 | 2.75 |
| wire | `msgpack-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to MessagePack | 308 | msgpack-c 7.0.1 msgpack_pack_* | 130 | 2.37 |
| wire | `url-parse` | parse 20,000 RFC 3986 URLs and fold component lengths | 5,417 | uriparser 1.0.2 uriParseSingleUriExA | 2,313 | 2.34 |
| wire | `csv-read` | parse 10,000 RFC 4180 CSV rows of 6 fields (plain and quoted with commas and doubled quotes) | 2,019 | handwritten C++ RFC 4180 streaming loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,039 | 1.94 |
| wire | `json-read` | parse a JSON array of 2,000 objects (id, name, value, ok, tags[4]) and fold every field | 1,022 | yyjson 0.12.0 yyjson_read | 550 | 1.86 |
| wire | `toml-read` | parse a TOML document of 500 [section_N] tables (id, name, value, ok, tags[4]) | 2,064 | tomlplusplus 3.4.0 toml::parse | 1,250 | 1.65 |
| wire | `csv-write` | write 10,000 RFC 4180 CSV rows of 6 fields | 2,291 | handwritten C++ RFC 4180 writer loop (no C streaming CSV library in nixpkgs; rapidcsv 8.99 is DOM-only) | 1,568 | 1.46 |
| wire | `url-resolve` | resolve 10,000 relative references against a base URL | 4,045 | uriparser 1.0.2 uriAddBaseUriA | 2,912 | 1.39 |
| wire | `url-encode` | percent-encode 10,000 strings of mixed ASCII and reserved bytes | 6,584 | uriparser 1.0.2 uriEscapeExA | 6,233 | 1.06 |
| wire | `url-decode` | percent-decode 10,000 percent-encoded strings | 3,396 | uriparser 1.0.2 uriUnescapeInPlaceExA | 3,341 | 1.02 |
| wire | `json-write` | serialize 2,000 objects (id, name, value, ok, tags[4]) to compact JSON | 447 | yyjson 0.12.0 yyjson_mut_write | 488 | 0.92 |
| wire | `msgpack-read` | decode a MessagePack array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 524 | msgpack-c 7.0.1 msgpack_unpack_next | 1,028 | 0.51 |
| wire | `date-parse-rfc3339` | parse 50,000 RFC 3339 timestamps with varied offsets | 4,312 | cctz 2.5 cctz::parse | 8,691 | 0.50 |
| wire | `date-format-rfc3339` | format 50,000 moments as RFC 3339 text | 4,739 | cctz 2.5 cctz::format | 9,881 | 0.48 |
| wire | `base64-encode` | standard padded base64 encode of 1 MiB (1,048,576 bytes) | 1,201 | libsodium 1.0.22 sodium_bin2base64 | 3,655 | 0.33 |
| wire | `toml-write` | write 500 TOML string and integer key-value pairs | 37.4 | tomlplusplus 3.4.0 toml::table serialization | 135 | 0.28 |
| wire | `cbor-read` | decode a CBOR array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 572 | libcbor 0.14.0 cbor_load | 2,109 | 0.27 |
| wire | `cbor-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to definite-length CBOR | 405 | libcbor 0.14.0 cbor_serialize | 1,992 | 0.20 |
| x509 | `x509-chain@wolfssl` | verify one Ed25519 leaf against one trusted root | 6,741 | wolfSSL dispatched | 69.5 | 96.99 |
| x509 | `x509-chain` | verify one Ed25519 leaf against one trusted root | 6,741 | wolfSSL portable | 87.3 | 77.25 |
| x509 | `x509-chain@openssl` | verify one Ed25519 leaf against one trusted root | 6,741 | OpenSSL | 145 | 46.61 |
| x509 | `x509-trust@openssl` | find the root in a one-certificate PEM bundle | 0.733 | OpenSSL | 0.0612 | 11.98 |
| x509 | `x509-trust@wolfssl` | find the root in a one-certificate PEM bundle | 0.733 | wolfSSL dispatched | 1.11 | 0.66 |
| x509 | `x509-trust` | find the root in a one-certificate PEM bundle | 0.733 | wolfSSL portable | 1.13 | 0.65 |
| x509 | `x509-parse@wolfssl` | parse the leaf without signature verification | 0.544 | wolfSSL dispatched | 2.67 | 0.20 |
| x509 | `x509-parse` | parse the leaf without signature verification | 0.544 | wolfSSL portable | 2.75 | 0.20 |
| x509 | `x509-malformed@wolfssl` | reject a leaf missing its last DER byte | 0.0253 | wolfSSL dispatched | 0.181 | 0.14 |
| x509 | `x509-malformed` | reject a leaf missing its last DER byte | 0.0253 | wolfSSL portable | 0.183 | 0.14 |
| x509 | `x509-malformed@openssl` | reject a leaf missing its last DER byte | 0.0253 | OpenSSL | 0.396 | 0.06 |
| x509 | `x509-parse@openssl` | parse the leaf without signature verification | 0.544 | OpenSSL | 9.71 | 0.06 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| compression | `crc32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.286 | 0% |
| compression | `deflate-stored` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `adler32` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0 | 24% |
| compression | `gzip-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 11% |
| compression | `deflate-decode` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.273 | 0% |
| compression | `deflate-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `gcm-open-128@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.91 | 100% |
| crypto | `gcm-seal-128@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 2.09 | 100% |
| crypto | `gcm-seal-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 3 | 100% |
| crypto | `curve25519-ed-verify@wolfssl` | 0 | 0 | 0 | 0.667 | 0% | 0 | 0 | 0 | 3 | 49% |
| crypto | `curve25519-ed-sign@wolfssl` | 0 | 0 | 0 | 0.125 | 0% | 0 | 0 | 0 | 1 | 0% |
| crypto | `curve25519-ed-verify` | 0 | 0 | 0 | 0.667 | 0% | 0 | 0 | 0 | 0.333 | 65% |
| crypto | `curve25519-x25519@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.286 | 69% |
| crypto | `gcm-seal-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 2.62 | 0% |
| crypto | `gcm-open-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.46 | 9% |
| crypto | `gcm-seal-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.73 | 50% |
| crypto | `blake3-hash@libblake3` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `curve25519-ed-sign` | 0 | 0 | 0 | 0.125 | 0% | 0 | 0 | 0 | 0.25 | 49% |
| crypto | `chacha-seal@wolfssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.072 | 0% |
| crypto | `chacha-open@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.072 | 35% |
| crypto | `curve25519-x25519` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `sha2-256@wolfssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.003 | 12% |
| crypto | `hmac-sha256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 13% |
| crypto | `chacha-seal` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.043 | 10% |
| crypto | `chacha-open` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.053 | 0% |
| crypto | `sha3-256@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.024 | 9% |
| crypto | `sha3-512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.037 | 0% |
| crypto | `blake3-hash` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `sha2-512@wolfssl` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.006 | 0% |
| crypto | `hmac-sha512@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| crypto | `sha3-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| crypto | `sha3-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `sha2-512` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 3% |
| crypto | `hmac-sha512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| crypto | `sha2-256` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| crypto | `hmac-sha256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| data | `bits-read-u32-big` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| data | `bits-multiply-wide-u64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-ones-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `map-count-u64` | 0.75 | 0 | 0 | 27.2 | 1% | 0.062 | 0.062 | 3.88 | 220 | 24% |
| data | `map-remove-u64` | 2.07 | 0 | 0 | 218 | 0% | 0.143 | 0.143 | 4.64 | 472 | 11% |
| data | `arena-allocate` | 0 | 0 | 0 | 5.89 | 4% | 0 | 0 | 0 | 2.95 | 4% |
| data | `zone-allocate` | 0.459 | 0.054 | 0 | 16.4 | 5% | 0.27 | 0.27 | 0 | 92.2 | 12% |
| data | `random-next` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.017 | 4% |
| data | `cmp-hash-bytes` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| data | `map-lookup-u64` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-uleb128` | 0 | 0 | 0 | 13.7 | 0% | 0 | 0 | 0 | 0.053 | 1% |
| data | `pool-allocate-free` | 0 | 0 | 0 | 22.8 | 0% | 0 | 0 | 0 | 2.74 | 0% |
| data | `heap-allocate-free` | 0.149 | 0 | 0 | 2.41 | 0% | 0 | 0 | 0.057 | 2.15 | 1% |
| data | `map-count-bytes` | 1.06 | 0 | 0 | 59.2 | 0% | 0.118 | 0.118 | 3.77 | 220 | 3% |
| data | `random-normal` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0.078 | 3% |
| data | `random-shuffle` | 0 | 0 | 0 | 0.067 | 1% | 0 | 0 | 0 | 0.1 | 0% |
| data | `sort-by-record` | 0 | 0 | 0 | 0.25 | 0% | 0.042 | 0.042 | 0.042 | 16.3 | 2% |
| data | `map-lookup-bytes` | 0 | 0 | 0 | 1.65 | 0% | 0 | 0 | 0 | 0.023 | 0% |
| data | `vec-push-u64` | 0.184 | 0 | 0.289 | 40.9 | 1% | 0.184 | 0.184 | 7.79 | 1.93e+03 | 66% |
| data | `sort-u64` | 0 | 0 | 0 | 0.051 | 0% | 0 | 0 | 0 | 0.034 | 0% |
| data | `cmp-hash-word` | 0 | 0 | 0 | 0.034 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `region-allocate` | 1.76 | 0 | 0 | 28.2 | 2% | 0.05 | 0.05 | 29.8 | 1.29e+03 | 41% |
| data | `sort-f64` | 0 | 0 | 0 | 0.041 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `tree-build` | 0.027 | 0 | 0.074 | 9.84 | 2% | 0.041 | 0.041 | 6.95 | 1.32e+03 | 81% |
| data | `vec-append-bytes` | 0.045 | 0 | 0.057 | 3.59 | 0% | 0.028 | 0.028 | 6.97 | 1.27e+03 | 53% |
| data | `cache-clean-cacheless` | 0 | 0 | 0 | 0 | 0% | — | — | — | — | — |
| linalg | `dense-singular-values-f64` | 0 | 0 | 0 | 0.163 | 0% | 0.02 | 0.02 | 0 | 2.43 | 0% |
| linalg | `geometry-rotate-f32` | 0 | 0 | 0 | 1.23 | 0% | 0 | 0 | 0 | 0 | 1% |
| linalg | `dense-lu-solve-f32` | 0 | 0 | 0 | 0.016 | 0% | 0.002 | 0.002 | 0 | 0.153 | 0% |
| linalg | `geometry-multiply4-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `sparse-cg-f64` | 0 | 0 | 0 | 0.013 | 1% | 0 | 0 | 0 | 0.013 | 0% |
| linalg | `dense-cholesky-f64` | 0 | 0 | 0 | 0.013 | 0% | 0.001 | 0.001 | 0 | 0.193 | 3% |
| linalg | `dense-symmetric-eigen-f64` | 0 | 0 | 0 | 0.255 | 0% | 0.043 | 0.043 | 0.021 | 8.62 | 0% |
| linalg | `dense-eigenvalues-f64` | 0 | 0 | 0 | 0.371 | 0% | 0.029 | 0.029 | 0 | 1.89 | 0% |
| linalg | `dense-lu-solve-f64` | 0 | 0 | 0 | 0.029 | 0% | 0.003 | 0.006 | 0 | 0.429 | 0% |
| linalg | `dense-least-squares-f64` | 0 | 0 | 0 | 0.034 | 0% | 0.004 | 0 | 0 | 0.391 | 0% |
| linalg | `dense-qr-f64` | 0 | 0 | 0 | 0.062 | 1% | 0.007 | 0.007 | 0 | 1.22 | 0% |
| linalg | `sparse-multiply-vector-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.019 | 0% |
| linalg | `dense-symmetric-eigenvalues-f64` | 0 | 0 | 0 | 0.116 | 0% | 0.014 | 0 | 0 | 2.42 | 2% |
| linalg | `geometry-multiply4-f32` | 0 | 0 | 0 | 0.009 | 1% | 0 | 0 | 0 | 0 | 2% |
| linalg | `geometry-inverse4-f64` | 0 | 0 | 0 | 0.029 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `geometry-inverse4-f32` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| linalg | `dense-multiply-f32` | 0 | 0 | 0 | 0.006 | 1% | 0.001 | 0.001 | 0 | 0.098 | 0% |
| linalg | `dense-multiply-f64` | 0 | 0 | 0 | 0.007 | 1% | 0.002 | 0.002 | 0 | 0.32 | 0% |
| linalg | `sparse-gmres-f64` | 0 | 0 | 0 | 0.045 | 0% | 0.015 | 0.03 | 0 | 1.06 | 0% |
| methods | `learn-kmeans-f64` | 0 | 0 | 0 | 0.124 | 0% | 0 | 0 | 0 | 0.07 | 0% |
| methods | `optimize-bfgs-f64` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.003 | 6% |
| methods | `distribution-normal-below-f64` | 0 | 0 | 0 | 0.034 | 0% | 0 | 0 | 0 | 0.136 | 0% |
| methods | `ode-rodas-f64` | 0 | 0 | 0 | 0.059 | 0% | 0 | 0 | 0 | 0.176 | 0% |
| methods | `distribution-student-t-quantile-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| methods | `ode-dormand-prince-f64` | 0 | 0 | 0 | 0.074 | 0% | 0 | 0 | 0 | 0.053 | 0% |
| methods | `calculus-integrate-f64` | 0 | 0 | 0 | 0.103 | 0% | 0 | 0 | 0 | 0.231 | 3% |
| methods | `pde-grid-diffusion-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.377 | 0% |
| methods | `distribution-gamma-below-f64` | 0 | 0 | 0 | 0.026 | 1% | 0 | 0 | 0 | 0.118 | 2% |
| methods | `pde-rate-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.161 | 0% |
| methods | `calculus-root-f64` | 0 | 0 | 0 | 0.051 | 0% | 0 | 0 | 0 | 0.077 | 0% |
| methods | `fourier-real-f64` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0.643 | 0% |
| methods | `statistics-regression-f64` | 0 | 0 | 0 | 0.19 | 0% | 0 | 0 | 0 | 5.14 | 2% |
| methods | `filter-fir-f64` | 0 | 0 | 0 | 0.024 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `fourier-prepare-f64` | 0 | 0 | 0 | 0.003 | 0% | 0.003 | 0.003 | 0.007 | 0.608 | 0% |
| methods | `fourier-forward-f64` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.584 | 2% |
| methods | `fourier-forward-f32` | 0 | 0 | 0 | 0.246 | 0% | 0 | 0 | 0 | 0.41 | 0% |
| methods | `interpolation-cubic-f64` | 0 | 0 | 0 | 0.12 | 0% | 0 | 0 | 0 | 0.04 | 0% |
| methods | `filter-cascade-f64` | 0 | 0 | 0 | 0.045 | 0% | 0 | 0 | 0 | 0.034 | 0% |
| methods | `optimize-nelder-mead-f64` | 0 | 0 | 0 | 0.052 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| methods | `interpolation-natural-spline-f64` | 0 | 0 | 0 | 0.028 | 0% | 0.022 | 0.022 | 5.97 | 756 | 44% |
| methods | `learn-least-squares-f64` | 0 | 0 | 0 | 0.126 | 0% | 0 | 0 | 0 | 3.31 | 0% |
| methods | `statistics-variance-f64` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.473 | 0% |
| methods | `statistics-variance-f32` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| methods | `learn-nearest-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| numbers | `complex-multiply-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `big-multiply` | 0.002 | 0 | 0 | 0.018 | 0% | 0 | 0 | 0 | 0.018 | 3% |
| numbers | `special-beta-lower-f64` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.025 | 0% |
| numbers | `big-divide` | 0.001 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.01 | 2% |
| numbers | `complex-exp-f64` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| numbers | `math-exp-f32` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.016 | 4% |
| numbers | `big-power-modulo` | 0.007 | 0 | 0 | 0.122 | 0% | 0 | 0 | 0 | 0.014 | 4% |
| numbers | `big-decimal` | 0.004 | 0 | 0 | 0.058 | 0% | 0 | 0 | 0 | 0.044 | 0% |
| numbers | `polynomial-roots-f64` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0.044 | 0% |
| numbers | `math-exp-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.429 | 1% |
| numbers | `math-sin-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `big-gcd` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `polynomial-chebyshev-fit-f64` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0.033 | 2% |
| numbers | `math-sin-f32` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| numbers | `complex-exp-f32` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-gamma-lower-f64` | 0 | 0 | 0 | 0.005 | 1% | 0 | 0 | 0 | 0 | 0% |
| numbers | `complex-divide-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-pow-f64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 1.4 | 0% |
| numbers | `math-log-f64` | 0 | 0 | 0 | 0.008 | 1% | 0 | 0 | 0 | 0.139 | 1% |
| numbers | `polynomial-evaluate-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 1% |
| numbers | `special-bessel-j-f64` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 0 | 0.069 | 0% |
| scripts | `unicode-script-runs` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 5% |
| scripts | `regex-script` | 0 | 0 | 0 | 0.262 | 0% | 0 | 0 | 0 | 0.046 | 2% |
| scripts | `regex-script@pcre2` | 0 | 0 | 0 | 0.262 | 0% | 0 | 0 | 0 | 0.062 | 1% |
| scripts | `unicode-script-lookup` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| sql | `sqlite-scan` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 2% |
| sql | `sqlite-point-select` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| sql | `sqlite-insert` | 0 | 0 | 0 | 0.962 | 0% | 0 | 0 | 0.077 | 1.04 | 0% |
| text | `regex-level@pcre2` | 0 | 0 | 0 | 0.044 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| text | `regex-captures@pcre2` | 0 | 0 | 0 | 0.114 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-ip@pcre2` | 0 | 0 | 0 | 0.155 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-replace@pcre2` | 0.05 | 0 | 0.4 | 11.2 | 0% | 0 | 0 | 0 | 0.15 | 7% |
| text | `text-split` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0 | 2% |
| text | `regex-compile` | 0.002 | 0 | 0 | 0.023 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| text | `regex-compile@pcre2` | 0.002 | 0 | 0 | 0.023 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| text | `unicode-lower` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.125 | 0% |
| text | `unicode-fold` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.125 | 0% |
| text | `encoding-decode-windows-1252` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.043 | 0% |
| text | `text-find-byte` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-nfc` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.08 | 0% |
| text | `encoding-decode-shift-jis` | 0 | 0 | 0 | 21.2 | 0% | 0 | 0 | 0 | 0 | 3% |
| text | `encoding-utf16-to-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.013 | 0% |
| text | `encoding-utf16-from-utf8` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 1% |
| text | `unicode-nfd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.091 | 0% |
| text | `text-find` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-captures` | 0 | 0 | 0 | 0.114 | 0% | 0 | 0 | 0 | 0.057 | 1% |
| text | `locale-integer-de` | 0.086 | 0 | 0.2 | 2.89 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-graphemes` | 0 | 0 | 0 | 0.2 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `locale-decimal-de` | 0.107 | 0 | 0.214 | 2.75 | 1% | 0 | 0 | 0 | 0.036 | 2% |
| text | `regex-ip` | 0 | 0 | 0 | 0.155 | 0% | 0 | 0 | 0 | 0.034 | 0% |
| text | `unicode-words` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.615 | 0% |
| text | `regex-level` | 0 | 0 | 0 | 0.044 | 0% | 0 | 0 | 0 | 0 | 2% |
| text | `regex-variants` | 0 | 0 | 0 | 6.25 | 0% | 0 | 0 | 0 | 0.188 | 0% |
| text | `text-parse-i64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `text-replace` | 0.003 | 0 | 0.022 | 0.688 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-replace` | 0.05 | 0 | 0.4 | 11.2 | 0% | 0.15 | 0.15 | 6.8 | 816 | 12% |
| text | `text-parse-f64` | 0 | 0 | 0 | 0.065 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-i64` | 0.041 | 0 | 0.122 | 4.08 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| text | `text-format-f64` | 0.118 | 0 | 0.529 | 30.3 | 1% | 0 | 0 | 0 | 0.059 | 0% |
| text | `regex-variants@pcre2` | 0 | 0 | 0 | 6.25 | 0% | 0 | 0 | 0 | 0 | 1% |
| tls | `tls-aes@openssl` | 0 | 0 | 0 | 0.091 | 0% | 0 | 0 | 0 | 0.409 | 5020% |
| tls | `tls-aes@wolfssl` | 0 | 0 | 0 | 0.091 | 0% | 0 | 0 | 0 | 0.455 | 0% |
| tls | `tls-handshake@wolfssl` | 0 | 0 | 0 | 0.133 | 0% | 0 | 0 | 0.067 | 3.87 | 35% |
| tls | `tls-aes` | 0 | 0 | 0 | 0.091 | 0% | 0 | 0 | 0 | 0.455 | 83% |
| tls | `tls-handshake@openssl` | 0 | 0 | 0 | 0.133 | 0% | 0 | 0 | 0.2 | 3.27 | 0% |
| tls | `tls-handshake` | 0 | 0 | 0 | 0.133 | 0% | 0 | 0 | 0.067 | 3.4 | 6% |
| tls | `tls-chacha@openssl` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.012 | 0% |
| tls | `tls-chacha@wolfssl` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.017 | 6% |
| tls | `tls-chacha` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| tls | `tls-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| tls | `tls-small@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| tls | `tls-small@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `hex-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-dom` | 0 | 0 | 0 | 0.043 | 1% | 0.011 | 0.011 | 6.99 | 201 | 53% |
| wire | `hex-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `base64-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-read` | 0 | 0 | 0 | 0 | 1% | 0.009 | 0.009 | 0.019 | 0.755 | 0% |
| wire | `xml-write` | 0 | 0 | 0 | 0.019 | 0% | 0 | 0 | 7.01 | 226 | 37% |
| wire | `msgpack-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.003 | 0.025 | 0% |
| wire | `url-parse` | 0 | 0 | 0 | 0.035 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `csv-read` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.013 | 0% |
| wire | `json-read` | 0 | 0 | 0 | 0.003 | 1% | 0.003 | 0.003 | 3.98 | 127 | 37% |
| wire | `toml-read` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.045 | 1.16 | 0% |
| wire | `csv-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.842 | 0% |
| wire | `url-resolve` | 0 | 0 | 0 | 0.04 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `url-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.043 | 0% |
| wire | `url-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.022 | 0% |
| wire | `json-write` | 0 | 0 | 0 | 0.003 | 1% | 0.004 | 0.004 | 4 | 154 | 59% |
| wire | `msgpack-read` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 83 | 150 | 52% |
| wire | `date-parse-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| wire | `date-format-rfc3339` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| wire | `base64-encode` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| wire | `toml-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| wire | `cbor-read` | 0 | 0 | 0 | 0.002 | 1% | 0 | 0 | 0 | 0 | 0% |
| wire | `cbor-write` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.028 | 0.864 | 0% |
| x509 | `x509-chain@wolfssl` | 0 | 0 | 0 | 0.067 | 0% | 0 | 0 | 0 | 0.489 | 28% |
| x509 | `x509-chain` | 0 | 0 | 0 | 0.067 | 0% | 0 | 0 | 0 | 0.489 | 166% |
| x509 | `x509-chain@openssl` | 0 | 0 | 0 | 0.067 | 0% | 0 | 0 | 0.044 | 3.31 | 0% |
| x509 | `x509-trust@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-trust@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-trust` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed@wolfssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-malformed@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| x509 | `x509-parse@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
