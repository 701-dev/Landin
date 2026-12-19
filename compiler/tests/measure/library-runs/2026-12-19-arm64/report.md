# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (d840bef0), built from d840bef0ea230a8d911135d0fdf8f9304ab658ec

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| crypto | `gcm-seal-256@openssl` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 42,046 | OpenSSL 3.6.3 EVP_aes_256_gcm encrypt (accelerated) | 108 | 389.40 |
| crypto | `gcm-open-128@openssl` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 30,230 | OpenSSL 3.6.3 EVP_aes_128_gcm decrypt (accelerated) | 91.4 | 330.67 |
| crypto | `gcm-seal-128@openssl` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 30,184 | OpenSSL 3.6.3 EVP_aes_128_gcm encrypt (accelerated) | 94.7 | 318.73 |
| crypto | `curve25519-ed-sign@openssl` | 16 Ed25519 signatures over a 256-byte message | 50,264 | OpenSSL 3.6.3 EVP_DigestSign Ed25519 (accelerated) | 536 | 93.85 |
| crypto | `gcm-seal-256` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 42,046 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 465 | 90.36 |
| crypto | `curve25519-ed-verify@openssl` | 16 Ed25519 verifications over a 256-byte message | 73,382 | OpenSSL 3.6.3 EVP_DigestVerify Ed25519 (accelerated) | 857 | 85.66 |
| crypto | `gcm-open-128` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 30,230 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 369 | 81.85 |
| crypto | `gcm-seal-128` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 30,184 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 379 | 79.70 |
| crypto | `curve25519-ed-sign` | 16 Ed25519 signatures over a 256-byte message | 50,264 | Monocypher 4.0.3 crypto_ed25519_key_pair + crypto_ed25519_sign (portable C) | 681 | 73.77 |
| crypto | `curve25519-ed-verify` | 16 Ed25519 verifications over a 256-byte message | 73,382 | Monocypher 4.0.3 crypto_ed25519_check (portable C) | 1,065 | 68.91 |
| crypto | `chacha-open@openssl` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 800 | OpenSSL 3.6.3 EVP_chacha20_poly1305 decrypt (accelerated) | 29.9 | 26.72 |
| crypto | `chacha-seal@openssl` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 800 | OpenSSL 3.6.3 EVP_chacha20_poly1305 encrypt (accelerated) | 30.2 | 26.45 |
| crypto | `curve25519-x25519@openssl` | 16 X25519 scalar multiplications | 13,594 | OpenSSL 3.6.3 EVP_PKEY_derive X25519 (accelerated) | 615 | 22.11 |
| crypto | `curve25519-x25519` | 16 X25519 scalar multiplications | 13,594 | Monocypher 4.0.3 crypto_x25519 (portable C) | 634 | 21.45 |
| crypto | `sha3-256@openssl` | SHA3-256 of 64 KiB (65,536 bytes) | 966 | OpenSSL 3.6.3 EVP_Digest (EVP_sha3_256, accelerated) | 60.4 | 15.98 |
| crypto | `blake3-hash@libblake3` | BLAKE3 of 64 KiB (65,536 bytes) | 484 | libblake3 1.8.5 blake3_hasher (SIMD-accelerated) | 30.9 | 15.68 |
| crypto | `sha3-512@openssl` | SHA3-512 of 64 KiB (65,536 bytes) | 1,714 | OpenSSL 3.6.3 EVP_Digest (EVP_sha3_512, accelerated) | 112 | 15.24 |
| crypto | `sha2-256@openssl` | SHA-256 of 64 KiB (65,536 bytes) | 365 | OpenSSL 3.6.3 EVP_Digest (EVP_sha256, accelerated) | 27.1 | 13.44 |
| crypto | `hmac-sha256@openssl` | HMAC-SHA256 of 64 KiB with a 32-byte key | 367 | OpenSSL 3.6.3 HMAC (EVP_sha256, accelerated) | 28 | 13.13 |
| crypto | `sha2-512@openssl` | SHA-512 of 64 KiB (65,536 bytes) | 324 | OpenSSL 3.6.3 EVP_Digest (EVP_sha512, accelerated) | 43.9 | 7.37 |
| crypto | `hmac-sha512@openssl` | HMAC-SHA512 of 64 KiB with a 64-byte key | 326 | OpenSSL 3.6.3 HMAC (EVP_sha512, accelerated) | 44.3 | 7.36 |
| crypto | `blake3-hash` | BLAKE3 of 64 KiB (65,536 bytes) | 484 | portable C BLAKE3 (scalar compression, no SIMD) | 68.6 | 7.05 |
| crypto | `chacha-seal` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 800 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 123 | 6.51 |
| crypto | `chacha-open` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 800 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 124 | 6.48 |
| crypto | `sha3-256` | SHA3-256 of 64 KiB (65,536 bytes) | 966 | libtomcrypt 1.18.2 sha3_256 (portable C) | 155 | 6.23 |
| crypto | `sha3-512` | SHA3-512 of 64 KiB (65,536 bytes) | 1,714 | libtomcrypt 1.18.2 sha3_512 (portable C) | 292 | 5.86 |
| crypto | `sha2-512` | SHA-512 of 64 KiB (65,536 bytes) | 324 | BearSSL 0.6 br_sha512 (portable C) | 109 | 2.97 |
| crypto | `hmac-sha512` | HMAC-SHA512 of 64 KiB with a 64-byte key | 326 | BearSSL 0.6 br_hmac over br_sha512 (portable C) | 110 | 2.97 |
| crypto | `sha2-256` | SHA-256 of 64 KiB (65,536 bytes) | 365 | BearSSL 0.6 br_sha256 (portable C) | 168 | 2.16 |
| crypto | `hmac-sha256` | HMAC-SHA256 of 64 KiB with a 32-byte key | 367 | BearSSL 0.6 br_hmac over br_sha256 (portable C) | 170 | 2.16 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 4,577 | unsigned __int128 multiplication | 466 | 9.83 |
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 2,607 | memcpy and __builtin_bswap32, as C reads one | 292 | 8.93 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 18,236 | klib khash kh_put, kh_del | 2,868 | 6.36 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 6,589 | klib khash (KHASH_MAP_INIT_INT64) | 1,164 | 5.66 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 3,641 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 645 | 5.64 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 4,041 | klib khash kh_get | 892 | 4.53 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 10,127 | none in a library: a plain C free list threaded through the free slots | 2,792 | 3.63 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 3,574 | glibc malloc and free | 1,005 | 3.56 |
| data | `random-normal` | sum of 200,000 normal draws | 5,399 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 1,716 | 3.15 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 4,628 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,614 | 2.87 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 2,365 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 901 | 2.63 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 8,769 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 3,351 | 2.62 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 9,563 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 3,917 | 2.44 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 11,104 | none in a library: the plain C LEB128 loops | 4,564 | 2.43 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 1,164 | __builtin_popcountll at -march=native | 589 | 1.98 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 7,686 | klib khash kh_get (KHASH_MAP_INIT_STR) | 4,055 | 1.90 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 12,533 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 6,914 | 1.81 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 7,629 | C qsort with a comparison function | 5,659 | 1.35 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 6,425 | C++ std::vector push_back without reserve | 5,413 | 1.19 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 4,159 | C++ std::sort | 4,221 | 0.99 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 2,797 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 3,190 | 0.88 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 1,621 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 2,074 | 0.78 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 2,146 | C++ std::sort | 3,188 | 0.67 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 7,622 | SipHash reference C implementation of the word's 8 little-endian bytes | 11,870 | 0.64 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 1,145 | C++ std::vector<uint8_t>::insert at the end | 1,901 | 0.60 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 265 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 411 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 122 | 3.38 |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 5,283 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,617 | 3.27 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 1,573 | none: a plain C loop | 532 | 2.95 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 451 | OpenBLAS LAPACKE_dpotrf 'L' | 156 | 2.90 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 819 | OpenBLAS LAPACKE_dgesv | 292 | 2.81 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 3,300 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,185 | 2.78 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 1,920 | OpenBLAS LAPACKE_dgeqrf | 692 | 2.77 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 524 | OpenBLAS LAPACKE_sgesv | 198 | 2.65 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 4,371 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 1,714 | 2.55 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 6,010 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 2,424 | 2.48 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,136 | OpenBLAS LAPACKE_dgels 'N' | 478 | 2.37 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 1,574 | none: a plain C loop | 680 | 2.32 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 3,929 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,016 | 1.95 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 1,333 | GSL gsl_spblas_dgemv on CSR | 749 | 1.78 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 2,282 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 1,353 | 1.69 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 3,191 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,160 | 1.48 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 812 | OpenBLAS cblas_dgemm | 654 | 1.24 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 405 | OpenBLAS cblas_sgemm | 344 | 1.18 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 4,225 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 9,634 | 0.44 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 199 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 32.3 | 6.17 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 3,895 | GSL gsl_cdf_ugaussian_P | 682 | 5.71 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 5,792 | GSL gsl_cdf_gamma_P | 1,471 | 3.94 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 3,381 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 882 | 3.83 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 2,531 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 750 | 3.38 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 1,032 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 328 | 3.14 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 2,605 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 858 | 3.04 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 177 | GSL gsl_cdf_tdist_Pinv | 63.1 | 2.81 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 879 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 320 | 2.75 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 4,840 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 2,092 | 2.31 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 540 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 244 | 2.22 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 1,858 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 915 | 2.03 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 733 | none in GSL: a plain C loop over the same compressed rows | 456 | 1.61 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 3,010 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 1,974 | 1.52 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 2,086 | none in FFTW or GSL: a plain C loop, the direct form | 1,534 | 1.36 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 344 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 259 | 1.33 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 8,410 | GSL gsl_spline_eval with a gsl_interp_accel | 8,158 | 1.03 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 2,682 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 2,856 | 0.94 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 2,868 | GSL gsl_multifit_linear on the features after a column of ones | 5,783 | 0.50 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,029 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 2,076 | 0.50 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 2,625 | GSL gsl_fit_linear | 10,209 | 0.26 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 2,010 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 19,550 | 0.10 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 256 | none in GSL: a plain C brute-force loop | 3,409 | 0.08 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 2,051 | GSL gsl_stats_variance | 121,335 | 0.02 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 1,996 | GSL gsl_stats_float_variance | 121,510 | 0.02 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 137 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 12 | 11.38 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 280 | GMP mpz_mul | 66.6 | 4.20 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 1,382 | openlibm cexpf | 419 | 3.30 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 180 | GMP mpz_tdiv_qr | 57.7 | 3.12 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 1,525 | openlibm cexp | 489 | 3.12 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 553 | GMP mpz_get_str base 10 into a buffer made once | 179 | 3.09 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 640 | GSL gsl_sf_beta_inc | 209 | 3.06 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 167 | C99 double complex `/` (libgcc __divdc3) | 62.7 | 2.66 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 1,869 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 735 | 2.54 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 6,088 | openlibm pow | 2,580 | 2.36 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 513 | GMP mpz_powm | 219 | 2.34 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 799 | openlibm expf | 361 | 2.21 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 935 | openlibm log | 431 | 2.17 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,030 | openlibm exp | 514 | 2.01 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 2,490 | GSL gsl_cheb_init, its series made once before the reps | 1,404 | 1.77 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,287 | GSL gsl_sf_gamma_inc_P | 762 | 1.69 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 1,721 | openlibm sinf | 1,029 | 1.67 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 1,743 | openlibm sin | 1,194 | 1.46 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 706 | GSL gsl_poly_eval | 500 | 1.41 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 38 | GMP mpz_gcd | 27.6 | 1.38 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 2,172 | GSL gsl_sf_bessel_Jnu | 2,415 | 0.90 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 39.8 | RE2 2025-11-05, the RE2 constructor | 8.03 | 4.95 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 4,978 | PCRE2 10.47 pcre2_match with its JIT | 1,133 | 4.39 |
| text | `regex-level@pcre2` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,367 | PCRE2 10.47 pcre2_match with its JIT | 332 | 4.12 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 19,950 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 4,914 | 4.06 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 7,972 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 2,042 | 3.90 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 2,916 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 760 | 3.83 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,139 | none in libc: a memmem and memcpy loop into a buffer made once | 303 | 3.76 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 10,270 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 2,897 | 3.55 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 39.8 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 11.7 | 3.41 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 9,399 | ICU 78 ucasemap_utf8ToLower, root locale | 2,838 | 3.31 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 9,326 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 2,996 | 3.11 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 10,115 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 3,624 | 2.79 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 7,456 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 2,914 | 2.56 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 3,343 | ICU 78 u_strFromUTF8 | 1,310 | 2.55 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 2,896 | ICU 78 u_strToUTF8 | 1,214 | 2.39 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 8,707 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 3,702 | 2.35 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 8,967 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 3,941 | 2.28 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 384 | glibc memmem, in a loop | 171 | 2.24 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 9,450 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 4,530 | 2.09 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 19,950 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 9,603 | 2.08 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 4,978 | RE2 2025-11-05 RE2::Match, in a loop | 2,585 | 1.93 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 7,972 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,199 | 1.90 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 22,168 | RE2 2025-11-05 RE2::Match, in a loop | 12,213 | 1.82 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 2,563 | glibc strtoll | 1,677 | 1.53 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 14,269 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 9,640 | 1.48 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 16,238 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 11,143 | 1.46 |
| text | `regex-level` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,367 | RE2 2025-11-05 RE2::Match, in a loop | 989 | 1.38 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 98.2 | glibc memchr, in a loop | 86 | 1.14 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 7,018 | glibc strtod | 8,052 | 0.87 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 3,516 | glibc snprintf "%lld\n" | 4,870 | 0.72 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 12,980 | glibc snprintf "%.17g\n" | 22,524 | 0.58 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 22,168 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 43,841 | 0.51 |
| wire | `hex-encode` | lowercase hex encode of 1 MiB (1,048,576 bytes) | 1,325 | libsodium 1.0.22 sodium_bin2hex | 189 | 7.01 |
| wire | `xml-dom` | parse 2,000 <item> elements into a retained DOM and traverse every attribute and child | 1,969 | pugixml 1.16 pugi::xml_document::load_buffer | 313 | 6.29 |
| wire | `base64-decode` | standard padded base64 decode of 1 MiB payload (1,398,104 chars) | 11,786 | libsodium 1.0.22 sodium_base642bin | 2,644 | 4.46 |
| wire | `hex-decode` | hex decode of 2 MiB hex text (1 MiB payload) | 9,188 | libsodium 1.0.22 sodium_hex2bin | 2,130 | 4.31 |
| wire | `csv-read` | parse 10,000 RFC 4180 CSV rows of 6 fields (plain and quoted with commas and doubled quotes) | 2,295 | plain C RFC 4180 streaming loop (no C streaming CSV library in nixpkgs) | 698 | 3.29 |
| wire | `url-parse` | parse 20,000 RFC 3986 URLs and fold component lengths | 4,846 | uriparser 1.0.2 uriParseSingleUriExA | 1,478 | 3.28 |
| wire | `json-read` | parse a JSON array of 2,000 objects (id, name, value, ok, tags[4]) and fold every field | 831 | yyjson 0.12.0 yyjson_read | 301 | 2.76 |
| wire | `xml-read` | streaming parse of 2,000 <item id="..." kind="..."><name>...</name><value>...</value></item> elements | 1,717 | Expat 2.8.2 XML_Parse | 624 | 2.75 |
| wire | `xml-write` | write 2,000 <item> elements with attributes and child text | 1,620 | pugixml 1.16 pugi::xml_document::save (format_raw) | 599 | 2.71 |
| wire | `msgpack-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to MessagePack | 238 | msgpack-c 7.0.1 msgpack_pack_* | 93.2 | 2.55 |
| wire | `url-resolve` | resolve 10,000 relative references against a base URL | 4,027 | uriparser 1.0.2 uriAddBaseUriA | 1,818 | 2.22 |
| wire | `toml-read` | parse a TOML document of 500 [section_N] tables (id, name, value, ok, tags[4]) | 1,647 | tomlplusplus 3.4.0 toml::parse | 754 | 2.18 |
| wire | `json-write` | serialize 2,000 objects (id, name, value, ok, tags[4]) to compact JSON | 387 | yyjson 0.12.0 yyjson_mut_write | 228 | 1.70 |
| wire | `url-encode` | percent-encode 10,000 strings of mixed ASCII and reserved bytes | 5,725 | uriparser 1.0.2 uriEscapeExA | 3,490 | 1.64 |
| wire | `csv-write` | write 10,000 RFC 4180 CSV rows of 6 fields | 1,884 | plain C RFC 4180 writer loop (no C streaming CSV library in nixpkgs) | 1,266 | 1.49 |
| wire | `url-decode` | percent-decode 10,000 percent-encoded strings | 2,723 | uriparser 1.0.2 uriUnescapeInPlaceExA | 1,896 | 1.44 |
| wire | `msgpack-read` | decode a MessagePack array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 444 | msgpack-c 7.0.1 msgpack_unpack_next | 432 | 1.03 |
| wire | `date-format-rfc3339` | format 50,000 moments as RFC 3339 text | 5,577 | cctz 2.5 cctz::format | 7,089 | 0.79 |
| wire | `date-parse-rfc3339` | parse 50,000 RFC 3339 timestamps with varied offsets | 3,496 | cctz 2.5 cctz::parse | 6,206 | 0.56 |
| wire | `toml-write` | write 500 TOML string and integer key-value pairs | 39.7 | tomlplusplus 3.4.0 toml::table serialization | 80 | 0.50 |
| wire | `base64-encode` | standard padded base64 encode of 1 MiB (1,048,576 bytes) | 835 | libsodium 1.0.22 sodium_bin2base64 | 1,841 | 0.45 |
| wire | `cbor-read` | decode a CBOR array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 483 | libcbor 0.14.0 cbor_load | 1,390 | 0.35 |
| wire | `cbor-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to definite-length CBOR | 310 | libcbor 0.14.0 cbor_serialize | 1,336 | 0.23 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| crypto | `gcm-seal-256@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.25 | 17.4 | 2% |
| crypto | `gcm-open-128@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.3 | 13.9 | 0% |
| crypto | `gcm-seal-128@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.2 | 13.8 | 0% |
| crypto | `curve25519-ed-sign@openssl` | 0 | 0 | 0 | 0.286 | 0% | 0 | 0 | 0.286 | 17.9 | 5% |
| crypto | `gcm-seal-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 2.12 | 0% |
| crypto | `curve25519-ed-verify@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.4 | 25 | 3% |
| crypto | `gcm-open-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.5 | 0% |
| crypto | `gcm-seal-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.6 | 21% |
| crypto | `curve25519-ed-sign` | 0 | 0 | 0 | 0.286 | 0% | 0 | 0 | 0 | 0.143 | 17% |
| crypto | `curve25519-ed-verify` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.2 | 14% |
| crypto | `chacha-open@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.008 | 0.366 | 0% |
| crypto | `chacha-seal@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.005 | 0.366 | 9% |
| crypto | `curve25519-x25519@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.045 | 4.59 | 7% |
| crypto | `curve25519-x25519` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.045 | 8% |
| crypto | `sha3-256@openssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0.006 | 0.294 | 1% |
| crypto | `blake3-hash@libblake3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| crypto | `sha3-512@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.011 | 0.514 | 5% |
| crypto | `sha2-256@openssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0.002 | 0.11 | 3% |
| crypto | `hmac-sha256@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.002 | 0.118 | 4% |
| crypto | `sha2-512@openssl` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0.002 | 0.096 | 0% |
| crypto | `hmac-sha512@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.002 | 0.103 | 0% |
| crypto | `blake3-hash` | 0 | 0 | 0 | 0 | 0% | 0 | 0.002 | 0 | 0.002 | 0% |
| crypto | `chacha-seal` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.042 | 2% |
| crypto | `chacha-open` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.042 | 0% |
| crypto | `sha3-256` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.006 | 0% |
| crypto | `sha3-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.017 | 0% |
| crypto | `sha2-512` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| crypto | `hmac-sha512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.003 | 1% |
| crypto | `sha2-256` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| crypto | `hmac-sha256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-multiply-wide-u64` | 0 | 0 | 0 | 0.015 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| data | `bits-read-u32-big` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 6% |
| data | `map-remove-u64` | 1.81 | 0 | 0 | 222 | 1% | 0.125 | 0.125 | 4.69 | 472 | 15% |
| data | `map-count-u64` | 0.545 | 0 | 0 | 19.8 | 0% | 0.045 | 0.045 | 3.91 | 220 | 14% |
| data | `random-next` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0.012 | 2% |
| data | `map-lookup-u64` | 0 | 0 | 0 | 0.014 | 1% | 0 | 0 | 0 | 0 | 0% |
| data | `pool-allocate-free` | 0 | 0 | 0 | 0.633 | 0% | 0 | 0 | 0 | 2.1 | 1% |
| data | `heap-allocate-free` | 0.155 | 0 | 0 | 2.46 | 0% | 0 | 0 | 0.06 | 2.21 | 0% |
| data | `random-normal` | 0 | 0 | 0 | 0.018 | 0% | 0 | 0 | 0 | 0.054 | 1% |
| data | `arena-allocate` | 0 | 0 | 0 | 220 | 8% | 0 | 0 | 0 | 220 | 21% |
| data | `cmp-hash-bytes` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| data | `random-shuffle` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `zone-allocate` | 1.13 | 0.133 | 0 | 1.68e+03 | 28% | 0.667 | 0.667 | 0 | 1.68e+03 | 65% |
| data | `bits-uleb128` | 0 | 0 | 0 | 46.4 | 1% | 0 | 0 | 0 | 0 | 2% |
| data | `bits-ones-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 1% |
| data | `map-lookup-bytes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `map-count-bytes` | 0.75 | 0 | 0 | 41.9 | 1% | 0.083 | 0.042 | 3.83 | 220 | 2% |
| data | `sort-by-record` | 0 | 0 | 0 | 0.1 | 1% | 0.025 | 0.025 | 0.025 | 9.75 | 0% |
| data | `vec-push-u64` | 0.152 | 0 | 0.239 | 44.6 | 0% | 0.152 | 0.152 | 7.83 | 3.97e+03 | 81% |
| data | `sort-f64` | 0 | 0 | 0 | 0.056 | 0% | 0 | 0 | 0 | 0.014 | 0% |
| data | `region-allocate` | 1.47 | 0 | 0 | 23.5 | 2% | 0.042 | 0.042 | 29.9 | 1.29e+03 | 40% |
| data | `tree-build` | 0.023 | 0 | 0.064 | 9.92 | 1% | 0.035 | 0.035 | 6.96 | 1.83e+03 | 90% |
| data | `sort-u64` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `cmp-hash-word` | 0 | 0 | 0 | 0.026 | 0% | 0 | 0 | 0 | 0.026 | 0% |
| data | `vec-append-bytes` | 0.031 | 0 | 0.039 | 2.48 | 1% | 0.02 | 0.02 | 6.98 | 1.27e+03 | 47% |
| data | `cache-clean-cacheless` | 0 | 0 | 0 | 0 | 0% | — | — | — | — | — |
| linalg | `geometry-rotate-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-singular-values-f64` | 0 | 0 | 0 | 0.155 | 0% | 0.017 | 0.017 | 0 | 2.31 | 0% |
| linalg | `geometry-multiply4-f32` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-cholesky-f64` | 0 | 0 | 0 | 0.012 | 0% | 0.001 | 0.001 | 0 | 0.286 | 0% |
| linalg | `dense-lu-solve-f64` | 0 | 0 | 0 | 0.03 | 0% | 0.003 | 0.003 | 0 | 0.654 | 1% |
| linalg | `sparse-cg-f64` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-qr-f64` | 0 | 0 | 0 | 0.051 | 0% | 0.006 | 0.006 | 0 | 1.36 | 0% |
| linalg | `dense-lu-solve-f32` | 0 | 0 | 0 | 0.017 | 0% | 0.002 | 0.002 | 0 | 0.214 | 1% |
| linalg | `dense-symmetric-eigen-f64` | 0 | 0 | 0 | 0.2 | 0% | 0.029 | 0.029 | 0.014 | 6.17 | 0% |
| linalg | `dense-eigenvalues-f64` | 0 | 0 | 0 | 0.294 | 0% | 0.02 | 0.02 | 0 | 1.29 | 0% |
| linalg | `dense-least-squares-f64` | 0 | 0 | 0 | 0.038 | 0% | 0.004 | 0.004 | 0 | 0.432 | 0% |
| linalg | `geometry-multiply4-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-symmetric-eigenvalues-f64` | 0 | 0 | 0 | 0.117 | 0% | 0.013 | 0.013 | 0 | 2.47 | 0% |
| linalg | `sparse-multiply-vector-f64` | 0 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `geometry-inverse4-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0.007 | 0 | 0 | 0% |
| linalg | `geometry-inverse4-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-multiply-f64` | 0 | 0 | 0 | 0.013 | 0% | 0.003 | 0.003 | 0 | 0.62 | 0% |
| linalg | `dense-multiply-f32` | 0 | 0 | 0 | 0.004 | 0% | 0.001 | 0.001 | 0 | 0.222 | 0% |
| linalg | `sparse-gmres-f64` | 0 | 0 | 0 | 0.042 | 0% | 0.014 | 0.014 | 0 | 0.972 | 0% |
| methods | `optimize-bfgs-f64` | 0 | 0 | 0 | 0.008 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| methods | `distribution-normal-below-f64` | 0 | 0 | 0 | 0.025 | 0% | 0 | 0 | 0 | 0.051 | 0% |
| methods | `distribution-gamma-below-f64` | 0 | 0 | 0 | 0.019 | 0% | 0 | 0 | 0 | 0.192 | 0% |
| methods | `ode-rodas-f64` | 0 | 0 | 0 | 0.056 | 0% | 0 | 0 | 0 | 0.122 | 0% |
| methods | `learn-kmeans-f64` | 0 | 0 | 0 | 0.198 | 0% | 0 | 0 | 0 | 0.165 | 1% |
| methods | `fourier-real-f64` | 0 | 0 | 0 | 2.61 | 0% | 0 | 0 | 0 | 0.864 | 0% |
| methods | `ode-dormand-prince-f64` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.034 | 0% |
| methods | `distribution-student-t-quantile-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| methods | `fourier-forward-f64` | 0 | 0 | 0 | 1.49 | 0% | 0 | 0 | 0 | 0.746 | 1% |
| methods | `calculus-integrate-f64` | 0 | 0 | 0 | 0.048 | 0% | 0 | 0 | 0 | 0.111 | 0% |
| methods | `fourier-forward-f32` | 0 | 0 | 0 | 0.461 | 0% | 0 | 0 | 0 | 0.461 | 1% |
| methods | `pde-grid-diffusion-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 4.64 | 0% |
| methods | `pde-rate-f64` | 0 | 0 | 0 | 0.778 | 0% | 0 | 0 | 0 | 0.781 | 0% |
| methods | `calculus-root-f64` | 0 | 0 | 0 | 0.03 | 0% | 0 | 0 | 0 | 0.03 | 0% |
| methods | `filter-fir-f64` | 0 | 0 | 0 | 1.46 | 0% | 0 | 0 | 0 | 1.45 | 1% |
| methods | `fourier-prepare-f64` | 0 | 0 | 0 | 0.299 | 0% | 0.001 | 0.001 | 0.002 | 0.317 | 0% |
| methods | `interpolation-cubic-f64` | 0 | 0 | 0 | 0.028 | 0% | 0 | 0 | 0 | 0.028 | 0% |
| methods | `filter-cascade-f64` | 0 | 0 | 0 | 9.68 | 1% | 0 | 0 | 0 | 9.68 | 1% |
| methods | `learn-least-squares-f64` | 0 | 0 | 0 | 2.72 | 0% | 0 | 0 | 0 | 2.66 | 0% |
| methods | `interpolation-natural-spline-f64` | 0 | 0 | 0 | 1.31 | 0% | 0.013 | 0.013 | 5.98 | 753 | 48% |
| methods | `statistics-regression-f64` | 0 | 0 | 0 | 0.026 | 0% | 0 | 0.009 | 0 | 0.009 | 0% |
| methods | `optimize-nelder-mead-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0.02 | 0% |
| methods | `learn-nearest-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `statistics-variance-f64` | 0 | 0 | 0 | 0.014 | 1% | 0 | 0.007 | 0 | 0.007 | 0% |
| methods | `statistics-variance-f32` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| numbers | `complex-multiply-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `big-multiply` | 0.002 | 0 | 0 | 0.018 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| numbers | `complex-exp-f32` | 0 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| numbers | `big-divide` | 0.001 | 0 | 0 | 0.01 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| numbers | `complex-exp-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0.005 | 0 | 0.015 | 1% |
| numbers | `big-decimal` | 0.004 | 0 | 0 | 0.054 | 0% | 0 | 0 | 0 | 0.037 | 0% |
| numbers | `special-beta-lower-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.013 | 0% |
| numbers | `complex-divide-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `polynomial-roots-f64` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0 | 1% |
| numbers | `math-pow-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0.02 | 1% |
| numbers | `big-power-modulo` | 0.005 | 0 | 0 | 0.089 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| numbers | `math-exp-f32` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 1% |
| numbers | `math-log-f64` | 0 | 0 | 0 | 0.006 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| numbers | `math-exp-f64` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.003 | 0% |
| numbers | `polynomial-chebyshev-fit-f64` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.009 | 0% |
| numbers | `special-gamma-lower-f64` | 0 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0.031 | 0% |
| numbers | `math-sin-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.006 | 0% |
| numbers | `math-sin-f64` | 0 | 0 | 0 | 0.012 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `polynomial-evaluate-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| numbers | `big-gcd` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-bessel-j-f64` | 0 | 0 | 0 | 0.015 | 0% | 0 | 0 | 0 | 0.074 | 0% |
| text | `regex-compile` | 0.001 | 0 | 0 | 0.019 | 0% | 0 | 0 | 0 | 0.001 | 0% |
| text | `regex-ip@pcre2` | 0 | 0 | 0 | 0.129 | 0% | 0 | 0 | 0 | 0.016 | 0% |
| text | `regex-level@pcre2` | 0 | 0 | 0 | 0.041 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-replace@pcre2` | 0.062 | 0 | 0.5 | 13.9 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-captures@pcre2` | 0 | 0 | 0 | 0.154 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-split` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `text-replace` | 0.004 | 0 | 0.029 | 0.919 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-decode-windows-1252` | 0 | 0 | 0 | 0.034 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-compile@pcre2` | 0.001 | 0 | 0 | 0.019 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| text | `unicode-lower` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.125 | 0% |
| text | `unicode-fold` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.091 | 1% |
| text | `encoding-decode-shift-jis` | 0 | 0 | 0 | 0.033 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `locale-integer-de` | 0.073 | 0 | 0.171 | 2.49 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-utf16-from-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `encoding-utf16-to-utf8` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `unicode-nfc` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.057 | 1% |
| text | `locale-decimal-de` | 0.088 | 0 | 0.176 | 2.29 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `text-find` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `unicode-nfd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.062 | 1% |
| text | `regex-replace` | 0.062 | 0 | 0.5 | 13.9 | 0% | 0.188 | 0.188 | 6.75 | 814 | 7% |
| text | `regex-ip` | 0 | 0 | 0 | 0.129 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-captures` | 0 | 0 | 0 | 0.154 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-variants` | 0 | 0 | 0 | 7.07 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-parse-i64` | 0 | 0 | 0 | 0.009 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-words` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.273 | 0% |
| text | `unicode-graphemes` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.05 | 1% |
| text | `regex-level` | 0 | 0 | 0 | 0.041 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-find-byte` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-parse-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.061 | 0% |
| text | `text-format-i64` | 0.035 | 0 | 0.105 | 3.51 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-f64` | 0.087 | 0 | 0.391 | 22.5 | 0% | 0 | 0 | 0 | 0.043 | 0% |
| text | `regex-variants@pcre2` | 0 | 0 | 0 | 7.07 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `hex-encode` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-dom` | 0 | 0 | 0 | 0 | 0% | 0.006 | 0.013 | 6.99 | 201 | 45% |
| wire | `base64-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `hex-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0.03 | 0 | 0 | 1% |
| wire | `csv-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `url-parse` | 0 | 0 | 0 | 0.032 | 0% | 0 | 0 | 0 | 0.016 | 1% |
| wire | `json-read` | 0 | 0 | 0 | 0 | 0% | 0.003 | 0.003 | 3.99 | 127 | 34% |
| wire | `xml-read` | 0 | 0 | 0 | 0 | 0% | 0.006 | 0.006 | 0.011 | 0.446 | 1% |
| wire | `xml-write` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 7 | 225 | 23% |
| wire | `msgpack-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.002 | 0.02 | 0% |
| wire | `url-resolve` | 0 | 0 | 0 | 0.013 | 0% | 0 | 0 | 0 | 0.013 | 0% |
| wire | `toml-read` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0.005 | 0.033 | 0.967 | 0% |
| wire | `json-write` | 0 | 0 | 0 | 0 | 0% | 0.004 | 0.004 | 4 | 154 | 41% |
| wire | `url-encode` | 0 | 0 | 0 | 0.038 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `csv-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.73 | 0% |
| wire | `url-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `msgpack-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 83 | 150 | 57% |
| wire | `date-format-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `date-parse-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `toml-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| wire | `base64-encode` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `cbor-read` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0.002 | 0 | 0 | 0% |
| wire | `cbor-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.022 | 0.667 | 0% |
