# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- AMD EPYC-Milan Processor, Linux 6.12.121+deb13-cloud-amd64, core 3, 5 runs a side; refine dev (dd41c6b7), built from dd41c6b70f21c8be659c4a6e0ab185c273818227

| part | operation | stated size | Landin µs | reference | reference µs | × (AMD EPYC-Milan Processor) |
|---|---|---|---:|---|---:|---:|
| crypto | `gcm-seal-128@openssl` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 30,520 | OpenSSL 3.6.3 EVP_aes_128_gcm encrypt (accelerated) | 140 | 218.55 |
| crypto | `gcm-seal-256@openssl` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 40,833 | OpenSSL 3.6.3 EVP_aes_256_gcm encrypt (accelerated) | 188 | 216.89 |
| crypto | `gcm-open-128@openssl` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 30,395 | OpenSSL 3.6.3 EVP_aes_128_gcm decrypt (accelerated) | 146 | 208.27 |
| crypto | `curve25519-ed-verify` | 16 Ed25519 verifications over a 256-byte message | 154,566 | Monocypher 4.0.3 crypto_ed25519_check (portable C) | 1,556 | 99.33 |
| crypto | `curve25519-ed-sign` | 16 Ed25519 signatures over a 256-byte message | 105,211 | Monocypher 4.0.3 crypto_ed25519_key_pair + crypto_ed25519_sign (portable C) | 1,110 | 94.78 |
| crypto | `curve25519-ed-verify@openssl` | 16 Ed25519 verifications over a 256-byte message | 154,566 | OpenSSL 3.6.3 EVP_DigestVerify Ed25519 (accelerated) | 1,725 | 89.63 |
| crypto | `curve25519-ed-sign@openssl` | 16 Ed25519 signatures over a 256-byte message | 105,211 | OpenSSL 3.6.3 EVP_DigestSign Ed25519 (accelerated) | 1,186 | 88.71 |
| crypto | `gcm-seal-256` | AES-256-GCM seal of 64 KiB plaintext with 64 bytes AAD | 40,833 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 722 | 56.56 |
| crypto | `gcm-open-128` | AES-128-GCM open of 64 KiB ciphertext with 64 bytes AAD | 30,395 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 582 | 52.20 |
| crypto | `gcm-seal-128` | AES-128-GCM seal of 64 KiB plaintext with 64 bytes AAD | 30,520 | BearSSL 0.6 br_gcm with br_aes_ct64_ctr and br_ghash_ctmul64 (portable C) | 611 | 49.97 |
| crypto | `curve25519-x25519@openssl` | 16 X25519 scalar multiplications | 30,076 | OpenSSL 3.6.3 EVP_PKEY_derive X25519 (accelerated) | 923 | 32.57 |
| crypto | `curve25519-x25519` | 16 X25519 scalar multiplications | 30,076 | Monocypher 4.0.3 crypto_x25519 (portable C) | 1,080 | 27.85 |
| crypto | `blake3-hash@libblake3` | BLAKE3 of 64 KiB (65,536 bytes) | 459 | libblake3 1.8.5 blake3_hasher (SIMD-accelerated) | 19.2 | 23.87 |
| crypto | `chacha-seal@openssl` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 902 | OpenSSL 3.6.3 EVP_chacha20_poly1305 encrypt (accelerated) | 41.1 | 21.95 |
| crypto | `chacha-open@openssl` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 898 | OpenSSL 3.6.3 EVP_chacha20_poly1305 decrypt (accelerated) | 41.1 | 21.88 |
| crypto | `sha2-256@openssl` | SHA-256 of 64 KiB (65,536 bytes) | 462 | OpenSSL 3.6.3 EVP_Digest (EVP_sha256, accelerated) | 40.6 | 11.40 |
| crypto | `hmac-sha256@openssl` | HMAC-SHA256 of 64 KiB with a 32-byte key | 441 | OpenSSL 3.6.3 HMAC (EVP_sha256, accelerated) | 42.1 | 10.48 |
| crypto | `sha3-256@openssl` | SHA3-256 of 64 KiB (65,536 bytes) | 1,154 | OpenSSL 3.6.3 EVP_Digest (EVP_sha3_256, accelerated) | 127 | 9.12 |
| crypto | `sha3-512@openssl` | SHA3-512 of 64 KiB (65,536 bytes) | 2,106 | OpenSSL 3.6.3 EVP_Digest (EVP_sha3_512, accelerated) | 236 | 8.92 |
| crypto | `chacha-seal` | ChaCha20-Poly1305 seal of 64 KiB plaintext with 64 bytes AAD | 902 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 138 | 6.56 |
| crypto | `chacha-open` | ChaCha20-Poly1305 open of 64 KiB ciphertext with 64 bytes AAD | 898 | BearSSL 0.6 br_poly1305_ctmul_run with br_chacha20_ct_run (portable C) | 139 | 6.47 |
| crypto | `sha2-512@openssl` | SHA-512 of 64 KiB (65,536 bytes) | 380 | OpenSSL 3.6.3 EVP_Digest (EVP_sha512, accelerated) | 65.8 | 5.79 |
| crypto | `hmac-sha512@openssl` | HMAC-SHA512 of 64 KiB with a 64-byte key | 391 | OpenSSL 3.6.3 HMAC (EVP_sha512, accelerated) | 70.3 | 5.56 |
| crypto | `blake3-hash` | BLAKE3 of 64 KiB (65,536 bytes) | 459 | portable C BLAKE3 (scalar compression, no SIMD) | 95.6 | 4.80 |
| crypto | `sha3-256` | SHA3-256 of 64 KiB (65,536 bytes) | 1,154 | libtomcrypt 1.18.2 sha3_256 (portable C) | 280 | 4.12 |
| crypto | `sha3-512` | SHA3-512 of 64 KiB (65,536 bytes) | 2,106 | libtomcrypt 1.18.2 sha3_512 (portable C) | 560 | 3.76 |
| crypto | `sha2-512` | SHA-512 of 64 KiB (65,536 bytes) | 380 | BearSSL 0.6 br_sha512 (portable C) | 136 | 2.79 |
| crypto | `hmac-sha512` | HMAC-SHA512 of 64 KiB with a 64-byte key | 391 | BearSSL 0.6 br_hmac over br_sha512 (portable C) | 145 | 2.69 |
| crypto | `sha2-256` | SHA-256 of 64 KiB (65,536 bytes) | 462 | BearSSL 0.6 br_sha256 (portable C) | 229 | 2.02 |
| crypto | `hmac-sha256` | HMAC-SHA256 of 64 KiB with a 32-byte key | 441 | BearSSL 0.6 br_hmac over br_sha256 (portable C) | 226 | 1.96 |
| data | `bits-read-u32-big` | 1,000,000 big-endian u32 read from 4 MiB of bytes | 3,494 | memcpy and __builtin_bswap32, as C reads one | 78.6 | 44.43 |
| data | `bits-multiply-wide-u64` | 1,000,000 128-bit products of u64 pairs | 5,109 | unsigned __int128 multiplication | 466 | 10.97 |
| data | `map-remove-u64` | 100,000 distinct u64 keys inserted into a fresh map, every other one removed, the rest walked | 29,720 | klib khash kh_put, kh_del | 5,561 | 5.34 |
| data | `bits-ones-u64` | set bits of 1,000,000 u64 | 1,546 | __builtin_popcountll at -march=native | 335 | 4.61 |
| data | `map-count-u64` | 100,000 u64 keys below 50,000 counted into a fresh map, then walked | 9,105 | klib khash (KHASH_MAP_INIT_INT64) | 2,250 | 4.05 |
| data | `zone-allocate` | 1,000,000 allocations of 8 to 64 bytes, then a reset that keeps the newest block | 6,638 | none in a library: a plain C bump allocator over a chain of malloc'd blocks, each twice the last, whose reset keeps the newest | 1,759 | 3.77 |
| data | `arena-allocate` | 1,000,000 allocations of 8 to 64 bytes from one 64 MiB block, then released at once | 4,690 | none in a library: a plain C bump allocator over one aligned_alloc block | 1,326 | 3.54 |
| data | `random-next` | 1,000,000 xoshiro256** draws | 2,608 | xoshiro256** 1.0 reference C (prng.di.unimi.it), seeded through splitmix64 as random.new is | 872 | 2.99 |
| data | `map-lookup-u64` | 100,000 lookups in a map of 100,000 u64 keys, half present | 4,303 | klib khash kh_get | 1,449 | 2.97 |
| data | `map-lookup-bytes` | 100,000 lookups of 16-byte keys in a map of 100,000, half present | 15,713 | klib khash kh_get (KHASH_MAP_INIT_STR) | 5,503 | 2.86 |
| data | `cmp-hash-bytes` | SipHash-1-3 of 65,536 messages of 64 bytes (4 MiB) | 3,460 | SipHash reference C implementation, cROUNDS 1, dROUNDS 3 | 1,224 | 2.83 |
| data | `heap-allocate-free` | 100,000 steps each freeing a block of a 1,024-block window and allocating one of 16 to 1,024 bytes in its place | 3,918 | glibc malloc and free | 1,494 | 2.62 |
| data | `bits-uleb128` | 1,000,000 u64 of 1 to 64 bits written as LEB128 and read back | 17,052 | none in a library: the plain C LEB128 loops | 6,695 | 2.55 |
| data | `pool-allocate-free` | 1,000,000 steps allocating or freeing 64-byte slots of a 4,096-slot pool | 13,773 | none in a library: a plain C free list threaded through the free slots | 5,578 | 2.47 |
| data | `map-count-bytes` | 100,000 16-byte hexadecimal keys, 50,000 different, counted into a fresh map | 18,844 | klib khash (KHASH_MAP_INIT_STR) over the same keys as NUL-terminated strings | 7,984 | 2.36 |
| data | `random-normal` | sum of 200,000 normal draws | 5,747 | Marsaglia's polar method in C over the xoshiro256** reference and glibc log and sqrt, as random.normal computes it | 2,784 | 2.06 |
| data | `random-shuffle` | Fisher-Yates shuffle of 1,000,000 u32 | 9,903 | the same shuffle in C over the xoshiro256** reference, drawing below a bound by mask and rejection as random.below does | 6,250 | 1.58 |
| data | `sort-by-record` | 100,000 records of a u32 key and index, ordered by a comparison passed by value | 14,404 | C qsort with a comparison function | 9,945 | 1.45 |
| data | `vec-push-u64` | 1,000,000 u64 pushed onto a fresh list, then released | 7,787 | C++ std::vector push_back without reserve | 6,200 | 1.26 |
| data | `sort-u64` | 100,000 u64, a fresh copy sorted each rep | 5,324 | C++ std::sort | 6,008 | 0.89 |
| data | `cmp-hash-word` | SipHash-1-3 of 1,000,000 u64 words | 10,758 | SipHash reference C implementation of the word's 8 little-endian bytes | 13,846 | 0.78 |
| data | `sort-f64` | 100,000 f64 in [-1e6, 1e6), a fresh copy sorted each rep | 5,626 | C++ std::sort | 7,449 | 0.76 |
| data | `region-allocate` | 100,000 allocations of 8 to 64 bytes recorded, then all freed | 3,841 | glibc malloc for each, the pointers kept in a std::vector and freed at the end | 5,672 | 0.68 |
| data | `tree-build` | a tree of 100,000 leaves under branches of 16, level by level to one root, then every node read | 1,947 | none in a library: a plain std::vector of nodes with names, leaf totals and child ranges | 3,295 | 0.59 |
| data | `vec-append-bytes` | 65,536 chunks of 1 to 64 bytes appended to a fresh byte list (about 2 MiB) | 1,572 | C++ std::vector<uint8_t>::insert at the end | 3,676 | 0.43 |
| data | `cache-clean-cacheless` | 100,000 cleans of a 64 KiB range of 64-byte lines | 2,418 | none: C has no portable cache maintenance; the operation is core/cache's range check and barrier | — | — |
| linalg | `dense-singular-values-f64` | singular values of a 192×192 f64 matrix | 6,195 | OpenBLAS LAPACKE_dgesvd 'N' 'N' | 1,948 | 3.18 |
| linalg | `geometry-rotate-f32` | 100,000 f32 vectors each rotated by its own unit quaternion | 748 | none: a plain C loop, v + w·t + u × t with t = 2·(u × v) | 267 | 2.80 |
| linalg | `dense-lu-solve-f32` | A·x = b, 256×256 f32 | 629 | OpenBLAS LAPACKE_sgesv | 232 | 2.71 |
| linalg | `geometry-multiply4-f64` | 100,000 products of 4×4 f64 matrices | 2,564 | none: a plain C loop | 1,000 | 2.56 |
| linalg | `dense-cholesky-f64` | Cholesky of a 256×256 f64 SPD matrix, lower | 449 | OpenBLAS LAPACKE_dpotrf 'L' | 183 | 2.45 |
| linalg | `sparse-cg-f64` | unpreconditioned CG, Poisson on a 48×48 grid (2,304 rows) to 1e-10 | 3,874 | none in GSL: a plain C loop, Barrett et al.'s unpreconditioned CG over GSL's CSR arrays | 1,599 | 2.42 |
| linalg | `dense-symmetric-eigen-f64` | eigenvalues and eigenvectors of a 192×192 f64 symmetric matrix, divide and conquer | 6,481 | OpenBLAS LAPACKE_dsyevd 'V' 'L' | 2,808 | 2.31 |
| linalg | `dense-eigenvalues-f64` | eigenvalues of a 128×128 f64 general matrix | 8,673 | OpenBLAS LAPACKE_dgeev 'N' 'N' | 4,071 | 2.13 |
| linalg | `dense-lu-solve-f64` | A·x = b, 256×256 f64 | 915 | OpenBLAS LAPACKE_dgesv | 441 | 2.08 |
| linalg | `dense-least-squares-f64` | least squares, 256×128 f64, one right-hand side | 1,315 | OpenBLAS LAPACKE_dgels 'N' | 690 | 1.91 |
| linalg | `dense-qr-f64` | QR of a 256×256 f64 matrix | 2,218 | OpenBLAS LAPACKE_dgeqrf | 1,185 | 1.87 |
| linalg | `dense-symmetric-eigenvalues-f64` | eigenvalues of a 256×256 f64 symmetric matrix | 4,432 | OpenBLAS LAPACKE_dsyev 'N' 'L' | 2,474 | 1.79 |
| linalg | `sparse-multiply-vector-f64` | y = A·x, five-point operator on a 512×512 grid, 262,144 rows, 1,308,672 stored, by rows | 2,049 | GSL gsl_spblas_dgemv on CSR | 1,289 | 1.59 |
| linalg | `geometry-multiply4-f32` | 100,000 products of 4×4 f32 matrices | 2,713 | none: a plain C loop | 1,761 | 1.54 |
| linalg | `dense-multiply-f32` | C = A·B, 256×256 f32 by columns | 442 | OpenBLAS cblas_sgemm | 387 | 1.14 |
| linalg | `geometry-inverse4-f64` | 100,000 inverses of 4×4 f64 matrices | 2,884 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,556 | 1.13 |
| linalg | `geometry-inverse4-f32` | 100,000 inverses of 4×4 f32 matrices | 3,099 | none: a plain C loop, MESA's gluInvertMatrix cofactors | 2,762 | 1.12 |
| linalg | `dense-multiply-f64` | C = A·B, 256×256 f64 by columns | 781 | OpenBLAS cblas_dgemm | 751 | 1.04 |
| linalg | `sparse-gmres-f64` | unpreconditioned GMRES(30), convection-diffusion on a 32×32 grid (1,024 rows) to 1e-10 | 4,606 | GSL gsl_splinalg_itersolve_gmres, restart 30, iterated to convergence | 13,706 | 0.34 |
| methods | `learn-kmeans-f64` | k-means of 5,000 samples of 4 features into 8 clusters, at most 10 iterations | 3,710 | none in GSL: a plain C loop of Lloyd's iterations as learn.kmeans takes them | 485 | 7.65 |
| methods | `distribution-normal-below-f64` | standard normal distribution function at 50,000 points | 5,998 | GSL gsl_cdf_ugaussian_P | 1,204 | 4.98 |
| methods | `optimize-bfgs-f64` | extended Rosenbrock of 64 variables from (-1.2, 1, ...), gradient's largest element at most 1e-8 | 206 | GSL multimin gsl_multimin_fdfminimizer_vector_bfgs2, first step 0.01, line tolerance 0.1, the same stopping test | 44.7 | 4.61 |
| methods | `distribution-gamma-below-f64` | gamma distribution function at 10,000 (x, shape) pairs | 7,438 | GSL gsl_cdf_gamma_P | 2,137 | 3.48 |
| methods | `ode-rodas-f64` | Van der Pol, mu 1000, from (2, 0) over [0, 3000] to relative 1e-8, absolute 1e-10 | 4,446 | GSL odeiv2 driver, gsl_odeiv2_step_msbdf with the analytic Jacobian | 1,298 | 3.42 |
| methods | `distribution-student-t-quantile-f64` | Student's t quantile at 100 (p, degrees) pairs | 261 | GSL gsl_cdf_tdist_Pinv | 87.9 | 2.97 |
| methods | `ode-dormand-prince-f64` | Van der Pol, mu 1, from (2, 0) over [0, 200] to relative 1e-10, absolute 1e-12 | 3,257 | GSL odeiv2 driver, gsl_odeiv2_step_rkf45 (GSL has no Dormand-Prince 5(4)) | 1,258 | 2.59 |
| methods | `calculus-integrate-f64` | 400 integrals of e^(-ax) cos(bx) over [0, 10] to relative 1e-10 | 7,864 | GSL gsl_integration_qag, GSL_INTEG_GAUSS15, 1,000 intervals | 3,056 | 2.57 |
| methods | `pde-grid-diffusion-f64` | assembly of diffusion on a 250×250 grid of the unit square | 2,495 | none in GSL: a plain C loop assembling the same five-point system in compressed rows | 1,316 | 1.90 |
| methods | `pde-rate-f64` | (b - A·φ)/V of diffusion on a 400×400 grid | 986 | none in GSL: a plain C loop over the same compressed rows | 620 | 1.59 |
| methods | `calculus-root-f64` | 10,000 roots of cos x = a x in [0, 2] | 3,809 | GSL gsl_root_fsolver_brent until the bracket is within 4 epsilon relative | 2,594 | 1.47 |
| methods | `fourier-real-f64` | transform of 131,072 real f64 points | 758 | FFTW fftw_plan_dft_r2c_1d FFTW_ESTIMATE, fftw_execute | 578 | 1.31 |
| methods | `filter-fir-f64` | 64-tap FIR filter over 100,000 f64 samples | 2,403 | none in FFTW or GSL: a plain C loop, the direct form | 1,876 | 1.28 |
| methods | `fourier-prepare-f64` | plan of a complex transform of 65,536 f64 points | 520 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE and fftw_destroy_plan | 447 | 1.16 |
| methods | `fourier-forward-f64` | complex transform of 65,536 f64 points, forward | 675 | FFTW fftw_plan_dft_1d FFTW_ESTIMATE in place, fftw_execute | 615 | 1.10 |
| methods | `fourier-forward-f32` | complex transform of 65,536 f32 points, forward | 490 | FFTW fftwf_plan_dft_1d FFTW_ESTIMATE in place, fftwf_execute | 488 | 1.01 |
| methods | `interpolation-cubic-f64` | 100,000 evaluations of a natural cubic spline through 100,000 nodes | 12,947 | GSL gsl_spline_eval with a gsl_interp_accel | 13,877 | 0.93 |
| methods | `filter-cascade-f64` | eighth-order Butterworth lowpass, cutoff 0.2, as 4 sections over 500,000 f64 samples | 3,412 | none in FFTW or GSL: a plain C loop, direct form II transposed, the sections designed in C as scipy.signal.butter does, each scaled to gain 1 at zero frequency | 4,090 | 0.83 |
| methods | `optimize-nelder-mead-f64` | Nelder-Mead on Σ (i + 1)(x_i - 1)² in 16 variables from 0, steps 0.5, tolerance 1e-8 | 3,097 | GSL multimin gsl_multimin_fminimizer_nmsimplex2 until its size is at most 1e-8 | 5,501 | 0.56 |
| methods | `learn-least-squares-f64` | least squares with intercept on 8,000 samples of 16 features | 3,430 | GSL gsl_multifit_linear on the features after a column of ones | 6,385 | 0.54 |
| methods | `interpolation-natural-spline-f64` | natural cubic spline through 100,000 f64 nodes | 1,674 | GSL gsl_spline_init with gsl_interp_cspline (then gsl_spline_eval at 16 points) | 3,230 | 0.52 |
| methods | `statistics-regression-f64` | least-squares line through 1,000,000 f64 points | 3,184 | GSL gsl_fit_linear | 11,438 | 0.28 |
| methods | `statistics-variance-f32` | sample variance of 1,000,000 f32 | 2,014 | GSL gsl_stats_float_variance | 16,324 | 0.12 |
| methods | `statistics-variance-f64` | sample variance of 1,000,000 f64 | 1,990 | GSL gsl_stats_variance | 16,375 | 0.12 |
| methods | `learn-nearest-f64` | 5 nearest of 20,000 samples of 3 features for 300 points | 427 | none in GSL: a plain C brute-force loop | 13,846 | 0.03 |
| numbers | `complex-multiply-f64` | 20,000 f64 products z·w, parts in [-1, 1) | 142 | C99 double complex `*` (gcc inline, libgcc __muldc3 for NaN) | 18.1 | 7.84 |
| numbers | `complex-exp-f64` | exp of 20,000 f64 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 3,090 | openlibm cexp | 684 | 4.52 |
| numbers | `big-multiply` | the product of two 65,536-bit integers | 306 | GMP mpz_mul | 71.6 | 4.28 |
| numbers | `big-divide` | a 65,536-bit integer by a 32,768-bit one, quotient and remainder | 204 | GMP mpz_tdiv_qr | 63.1 | 3.23 |
| numbers | `math-exp-f32` | exp of 100,000 f32 in [-10, 10] | 1,639 | openlibm expf | 528 | 3.11 |
| numbers | `special-beta-lower-f64` | regularized incomplete beta I_x(a, b) of 1,000 triples, a and b in [0.5, 50.5), x in [0, 1) | 942 | GSL gsl_sf_beta_inc | 313 | 3.01 |
| numbers | `big-power-modulo` | a 1,024-bit power modulo a 1,024-bit odd modulus | 738 | GMP mpz_powm | 246 | 3.00 |
| numbers | `big-decimal` | the decimal text of a 65,536-bit integer (about 19,700 digits) | 609 | GMP mpz_get_str base 10 into a buffer made once | 214 | 2.85 |
| numbers | `polynomial-roots-f64` | every root of 50 polynomials of degree 20 | 3,397 | GSL gsl_poly_complex_solve (companion matrix QR), its workspace made once before the reps | 1,269 | 2.68 |
| numbers | `math-exp-f64` | exp of 100,000 f64 in [-10, 10] | 1,744 | openlibm exp | 849 | 2.05 |
| numbers | `math-sin-f64` | sin of 100,000 f64 in [-1e3, 1e3] | 3,310 | openlibm sin | 1,645 | 2.01 |
| numbers | `complex-exp-f32` | exp of 20,000 f32 complex numbers, real part in [-10, 10), imaginary in [-1e3, 1e3) | 2,054 | openlibm cexpf | 1,127 | 1.82 |
| numbers | `big-gcd` | the gcd of two 8,192-bit integers with a 2,048-bit common factor | 50.6 | GMP mpz_gcd | 30.6 | 1.66 |
| numbers | `polynomial-chebyshev-fit-f64` | 50 Chebyshev fits of e^(a x) on [-1, 1] by 64 terms | 3,439 | GSL gsl_cheb_init, its series made once before the reps | 2,250 | 1.53 |
| numbers | `math-sin-f32` | sin of 100,000 f32 in [-1e3, 1e3] | 2,440 | openlibm sinf | 1,607 | 1.52 |
| numbers | `special-gamma-lower-f64` | regularized lower incomplete gamma P(a, x) of 5,000 pairs, a in [0.01, 100.01), x in [0, 200) | 1,616 | GSL gsl_sf_gamma_inc_P | 1,197 | 1.35 |
| numbers | `complex-divide-f64` | 20,000 f64 quotients z/w, parts in [-1, 1) | 179 | C99 double complex `/` (libgcc __divdc3) | 138 | 1.30 |
| numbers | `math-pow-f64` | pow of 100,000 f64 pairs, x in [0.1, 10.1), y in [-10, 10) | 5,313 | openlibm pow | 4,276 | 1.24 |
| numbers | `math-log-f64` | log of 100,000 f64 in (0, 1e6] | 761 | openlibm log | 627 | 1.21 |
| numbers | `polynomial-evaluate-f64` | a degree-15 polynomial at 100,000 points in [-1, 1) | 679 | GSL gsl_poly_eval | 680 | 1.00 |
| numbers | `special-bessel-j-f64` | Bessel J_nu(x) of 10,000 pairs, nu in [0, 20), x in [0, 50) | 3,037 | GSL gsl_sf_bessel_Jnu | 3,882 | 0.78 |
| text | `regex-level@pcre2` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,771 | PCRE2 10.47 pcre2_match with its JIT | 253 | 7.01 |
| text | `text-split` | split a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c at ' ', counting the parts and summing their lengths | 3,663 | none in libc (strtok skips empty parts): a memchr loop, as a C programmer writes it | 548 | 6.68 |
| text | `regex-captures@pcre2` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 9,569 | PCRE2 10.47 pcre2_match with its JIT, the ovector | 1,482 | 6.46 |
| text | `regex-replace@pcre2` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 20,516 | PCRE2 10.47 pcre2_substitute, PCRE2_SUBSTITUTE_GLOBAL, into a buffer made once | 3,179 | 6.45 |
| text | `regex-ip@pcre2` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,085 | PCRE2 10.47 pcre2_match with its JIT | 1,065 | 5.71 |
| text | `regex-compile` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 51.3 | RE2 2025-11-05, the RE2 constructor | 12.3 | 4.17 |
| text | `regex-compile@pcre2` | compile the four log patterns of regex-ip, regex-captures, regex-level and regex-replace | 51.3 | PCRE2 10.47 pcre2_compile (PCRE2_UTF) and pcre2_jit_compile | 18.8 | 2.73 |
| text | `unicode-lower` | full lowercase of the text unicode-nfc takes | 12,656 | ICU 78 ucasemap_utf8ToLower, root locale | 5,135 | 2.46 |
| text | `unicode-fold` | full case folding of the text unicode-nfc takes | 12,502 | ICU 78 ucasemap_utf8FoldCase, U_FOLD_CASE_DEFAULT | 5,361 | 2.33 |
| text | `text-find` | count 'status=500' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 793 | glibc memmem, in a loop | 354 | 2.24 |
| text | `text-replace` | replace every 'status=' by 'code=' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,512 | none in libc: a memmem and memcpy loop into a buffer made once | 675 | 2.24 |
| text | `encoding-decode-windows-1252` | decode 1 MiB of windows-1252 (printable ASCII and every byte from 0x80 it defines; seed 0x1252) to UTF-8, as one piece | 12,527 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "windows-1252" converter) | 5,651 | 2.22 |
| text | `text-find-byte` | count the lines of a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, a newline search at a time | 181 | glibc memchr, in a loop | 82.1 | 2.21 |
| text | `regex-captures` | walk '([a-z]+)=([0-9]+)' over a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c, summing where group 1 begins and group 2 ends | 9,569 | RE2 2025-11-05 RE2::Match with three submatches, in a loop | 4,444 | 2.15 |
| text | `unicode-nfc` | NFC of 1 MiB of words of mixed scripts (ASCII, Latin precomposed and decomposed with marks out of canonical order, Greek, Cyrillic, Hangul, scalars with special case mappings), from seed 0xc0de | 11,901 | ICU 78 icu::Normalizer2::getNFCInstance()->normalizeUTF8 | 5,573 | 2.14 |
| text | `encoding-decode-shift-jis` | decode 1 MiB of Shift_JIS (ASCII letters, hiragana, katakana, the first row of level-1 kanji; seed 0x5715) to UTF-8, as one piece | 12,773 | ICU 78 ucnv_toAlgorithmic(UCNV_UTF8, "Shift_JIS" converter) | 6,161 | 2.07 |
| text | `regex-ip` | count '[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 6,085 | RE2 2025-11-05 RE2::Match, in a loop | 2,941 | 2.07 |
| text | `encoding-utf16-to-utf8` | that UTF-16 back in UTF-8, into a buffer made once | 4,105 | ICU 78 u_strToUTF8 | 2,015 | 2.04 |
| text | `unicode-nfd` | NFD of the text unicode-nfc takes | 14,117 | ICU 78 icu::Normalizer2::getNFDInstance()->normalizeUTF8 | 7,068 | 2.00 |
| text | `encoding-utf16-from-utf8` | the text unicode-nfc takes in UTF-16, into a buffer made once | 4,942 | ICU 78 u_strFromUTF8 | 2,513 | 1.97 |
| text | `locale-integer-de` | write 20,000 integers, drawn as text-parse-i64 draws them (seed 0x10ca1e), in German, each with a newline | 8,575 | ICU 78 unum_formatInt64, UNUM_DECIMAL, "de" | 4,612 | 1.86 |
| text | `unicode-graphemes` | count the extended grapheme clusters of the text unicode-nfc takes | 31,298 | ICU 78 ubrk UBRK_CHARACTER over utext_openUTF8 | 16,952 | 1.85 |
| text | `regex-variants` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 24,888 | RE2 2025-11-05 RE2::Match, in a loop | 13,787 | 1.81 |
| text | `locale-decimal-de` | write 20,000 f64, drawn as text-parse-f64 draws them (seed 0x10ca1e), in German to three places, each with a newline | 11,036 | ICU 78 unum_formatDouble, UNUM_DECIMAL, "de", minimum and maximum fraction digits 3 | 6,272 | 1.76 |
| text | `unicode-words` | count the UAX #29 word segments of the text unicode-nfc takes | 25,042 | ICU 78 ubrk UBRK_WORD, root locale, over utext_openUTF8 | 14,942 | 1.68 |
| text | `regex-level` | count '(?i)\[(error|warn)\]' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 1,771 | RE2 2025-11-05 RE2::Match, in a loop | 1,077 | 1.64 |
| text | `regex-replace` | replace every '[0-9]+' by '#' in a server log of 1 MiB (1,048,576 bytes, then to the end of the line): lines 'A.B.C.D - userU [LEVEL] METHOD /W/W status=S bytes=N msg: W W', two draws a line from seed 0x10c | 20,516 | RE2 2025-11-05 RE2::GlobalReplace on a copy of the log | 13,121 | 1.56 |
| text | `text-parse-i64` | parse 100,000 decimal integers of every length, signed, one a line (magnitude splitmix64 >> (r & 63) >> 1, sign bit 6 of r; seed 0x1640) | 3,138 | glibc strtoll | 2,480 | 1.27 |
| text | `text-parse-f64` | parse 100,000 f64 written to 17 significant digits, '1.2345678901234567e-5' ((splitmix64 >> 11) * 2^-53 * 2^k, k = (r & 0x3ff) % 61 - 30, sign bit 10 of r; seed 0xf64) | 10,086 | glibc strtod | 11,438 | 0.88 |
| text | `text-format-i64` | write 100,000 integers, as text-parse-i64 draws them (seed 0x1641), each with a newline | 4,089 | glibc snprintf "%lld\n" | 5,643 | 0.72 |
| text | `text-format-f64` | write 100,000 f64, as text-parse-f64 draws them, each with a newline | 16,949 | glibc snprintf "%.17g\n" | 24,610 | 0.69 |
| text | `regex-variants@pcre2` | count the nine regex-redux variants, compiled before the reps, over 1 MiB of random DNA (acgt, 32 bases a draw; seed 0xd7a) | 24,888 | PCRE2 10.47 pcre2_match with its JIT, PCRE2_NO_UTF_CHECK after one check | 43,598 | 0.57 |
| wire | `hex-decode` | hex decode of 2 MiB hex text (1 MiB payload) | 18,401 | libsodium 1.0.22 sodium_hex2bin | 3,319 | 5.54 |
| wire | `xml-dom` | parse 2,000 <item> elements into a retained DOM and traverse every attribute and child | 3,308 | pugixml 1.16 pugi::xml_document::load_buffer | 658 | 5.02 |
| wire | `hex-encode` | lowercase hex encode of 1 MiB (1,048,576 bytes) | 1,690 | libsodium 1.0.22 sodium_bin2hex | 423 | 4.00 |
| wire | `xml-read` | streaming parse of 2,000 <item id="..." kind="..."><name>...</name><value>...</value></item> elements | 2,908 | Expat 2.8.2 XML_Parse | 844 | 3.44 |
| wire | `base64-decode` | standard padded base64 decode of 1 MiB payload (1,398,104 chars) | 20,904 | libsodium 1.0.22 sodium_base642bin | 6,146 | 3.40 |
| wire | `xml-write` | write 2,000 <item> elements with attributes and child text | 2,875 | pugixml 1.16 pugi::xml_document::save (format_raw) | 1,033 | 2.78 |
| wire | `url-parse` | parse 20,000 RFC 3986 URLs and fold component lengths | 5,698 | uriparser 1.0.2 uriParseSingleUriExA | 2,328 | 2.45 |
| wire | `msgpack-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to MessagePack | 302 | msgpack-c 7.0.1 msgpack_pack_* | 128 | 2.36 |
| wire | `csv-read` | parse 10,000 RFC 4180 CSV rows of 6 fields (plain and quoted with commas and doubled quotes) | 2,049 | plain C RFC 4180 streaming loop (no C streaming CSV library in nixpkgs) | 1,037 | 1.98 |
| wire | `json-read` | parse a JSON array of 2,000 objects (id, name, value, ok, tags[4]) and fold every field | 1,016 | yyjson 0.12.0 yyjson_read | 550 | 1.85 |
| wire | `toml-read` | parse a TOML document of 500 [section_N] tables (id, name, value, ok, tags[4]) | 1,976 | tomlplusplus 3.4.0 toml::parse | 1,247 | 1.58 |
| wire | `url-resolve` | resolve 10,000 relative references against a base URL | 4,191 | uriparser 1.0.2 uriAddBaseUriA | 2,883 | 1.45 |
| wire | `csv-write` | write 10,000 RFC 4180 CSV rows of 6 fields | 2,265 | plain C RFC 4180 writer loop (no C streaming CSV library in nixpkgs) | 1,619 | 1.40 |
| wire | `url-encode` | percent-encode 10,000 strings of mixed ASCII and reserved bytes | 6,726 | uriparser 1.0.2 uriEscapeExA | 6,296 | 1.07 |
| wire | `url-decode` | percent-decode 10,000 percent-encoded strings | 3,437 | uriparser 1.0.2 uriUnescapeInPlaceExA | 3,375 | 1.02 |
| wire | `json-write` | serialize 2,000 objects (id, name, value, ok, tags[4]) to compact JSON | 453 | yyjson 0.12.0 yyjson_mut_write | 475 | 0.95 |
| wire | `date-parse-rfc3339` | parse 50,000 RFC 3339 timestamps with varied offsets | 4,323 | cctz 2.5 cctz::parse | 8,685 | 0.50 |
| wire | `msgpack-read` | decode a MessagePack array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 517 | msgpack-c 7.0.1 msgpack_unpack_next | 1,045 | 0.49 |
| wire | `date-format-rfc3339` | format 50,000 moments as RFC 3339 text | 4,742 | cctz 2.5 cctz::format | 9,917 | 0.48 |
| wire | `base64-encode` | standard padded base64 encode of 1 MiB (1,048,576 bytes) | 1,212 | libsodium 1.0.22 sodium_bin2base64 | 3,653 | 0.33 |
| wire | `toml-write` | write 500 TOML string and integer key-value pairs | 38.6 | tomlplusplus 3.4.0 toml::table serialization | 130 | 0.30 |
| wire | `cbor-read` | decode a CBOR array of 2,000 maps (id, name, value, ok, tags[4]) and fold every field | 553 | libcbor 0.14.0 cbor_load | 2,161 | 0.26 |
| wire | `cbor-write` | encode 2,000 maps (id, name, value, ok, tags[4]) to definite-length CBOR | 415 | libcbor 0.14.0 cbor_serialize | 2,031 | 0.20 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| crypto | `gcm-seal-128@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.2 | 14.2 | 0% |
| crypto | `gcm-seal-256@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.25 | 17.5 | 0% |
| crypto | `gcm-open-128@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.2 | 14.2 | 100% |
| crypto | `curve25519-ed-verify` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 17% |
| crypto | `curve25519-ed-sign` | 0 | 0 | 0 | 0.667 | 0% | 0 | 0 | 0 | 0 | 112% |
| crypto | `curve25519-ed-verify@openssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.667 | 42.3 | 15% |
| crypto | `curve25519-ed-sign@openssl` | 0 | 0 | 0 | 0.667 | 0% | 0 | 0 | 0.667 | 42.7 | 0% |
| crypto | `gcm-seal-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 2.12 | 0% |
| crypto | `gcm-open-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.8 | 64% |
| crypto | `gcm-seal-128` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 1.7 | 118% |
| crypto | `curve25519-x25519@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.091 | 9.64 | 0% |
| crypto | `curve25519-x25519` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.091 | 0% |
| crypto | `blake3-hash@libblake3` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| crypto | `chacha-seal@openssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0.006 | 0.412 | 0% |
| crypto | `chacha-open@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.006 | 0.405 | 27% |
| crypto | `sha2-256@openssl` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0.003 | 0.137 | 0% |
| crypto | `hmac-sha256@openssl` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.003 | 0.153 | 0% |
| crypto | `sha3-256@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.008 | 0.352 | 4% |
| crypto | `sha3-512@openssl` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.014 | 0.634 | 13% |
| crypto | `chacha-seal` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.042 | 9% |
| crypto | `chacha-open` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.038 | 9% |
| crypto | `sha2-512@openssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0.003 | 0.112 | 0% |
| crypto | `hmac-sha512@openssl` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0.003 | 0.127 | 0% |
| crypto | `blake3-hash` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.002 | 6% |
| crypto | `sha3-256` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| crypto | `sha3-512` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.021 | 0% |
| crypto | `sha2-512` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| crypto | `hmac-sha512` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| crypto | `sha2-256` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0 | 0% |
| crypto | `hmac-sha256` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.006 | 1% |
| data | `bits-read-u32-big` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `bits-multiply-wide-u64` | 0 | 0 | 0 | 0.017 | 0% | 0 | 0 | 0 | 0.033 | 0% |
| data | `map-remove-u64` | 3.22 | 0 | 0 | 339 | 1% | 0.222 | 0.222 | 4.44 | 469 | 8% |
| data | `bits-ones-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.005 | 0% |
| data | `map-count-u64` | 0.75 | 0 | 0 | 27.2 | 1% | 0.062 | 0.062 | 3.88 | 220 | 12% |
| data | `zone-allocate` | 0.447 | 0.053 | 0 | 16 | 5% | 0.263 | 0.263 | 0 | 93.1 | 16% |
| data | `arena-allocate` | 0 | 0 | 0 | 3.28 | 3% | 0 | 0 | 0 | 3.28 | 5% |
| data | `random-next` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 4% |
| data | `map-lookup-u64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.015 | 0% |
| data | `map-lookup-bytes` | 0 | 0 | 0 | 2.42 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `cmp-hash-bytes` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| data | `heap-allocate-free` | 0.173 | 0 | 0 | 2.77 | 0% | 0 | 0 | 0.067 | 2.48 | 0% |
| data | `bits-uleb128` | 0 | 0 | 0 | 13.4 | 0% | 0 | 0 | 0 | 0.056 | 0% |
| data | `pool-allocate-free` | 0 | 0 | 0 | 0.739 | 0% | 0 | 0 | 0 | 2.83 | 0% |
| data | `map-count-bytes` | 1.39 | 0 | 0 | 77.4 | 0% | 0.154 | 0.154 | 3.69 | 220 | 4% |
| data | `random-normal` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| data | `random-shuffle` | 0 | 0 | 0 | 0.1 | 1% | 0 | 0 | 0 | 0.067 | 0% |
| data | `sort-by-record` | 0 | 0 | 0 | 0.143 | 0% | 0.048 | 0.048 | 0.048 | 18.6 | 0% |
| data | `vec-push-u64` | 0.194 | 0 | 0.306 | 42.8 | 1% | 0.194 | 0.194 | 7.78 | 1.93e+03 | 67% |
| data | `sort-u64` | 0 | 0 | 0 | 0.089 | 1% | 0 | 0 | 0 | 0.018 | 0% |
| data | `cmp-hash-word` | 0 | 0 | 0 | 0.071 | 0% | 0 | 0 | 0 | 0.036 | 0% |
| data | `sort-f64` | 0 | 0 | 0 | 0.056 | 1% | 0 | 0 | 0 | 0.019 | 1% |
| data | `region-allocate` | 2.2 | 0 | 0 | 35.3 | 3% | 0.062 | 0.062 | 29.8 | 1.28e+03 | 36% |
| data | `tree-build` | 0.029 | 0 | 0.079 | 9.21 | 0% | 0.043 | 0.043 | 6.95 | 1.32e+03 | 76% |
| data | `vec-append-bytes` | 0.045 | 0 | 0.056 | 3.58 | 1% | 0.028 | 0.028 | 6.97 | 991 | 48% |
| data | `cache-clean-cacheless` | 0 | 0 | 0 | 0 | 0% | — | — | — | — | — |
| linalg | `dense-singular-values-f64` | 0 | 0 | 0 | 0.229 | 0% | 0.021 | 0.021 | 0 | 2.5 | 0% |
| linalg | `geometry-rotate-f32` | 0 | 0 | 0 | 1.2 | 1% | 0 | 0 | 0 | 0.005 | 4% |
| linalg | `dense-lu-solve-f32` | 0 | 0 | 0 | 0.021 | 0% | 0.002 | 0.004 | 0 | 0.165 | 4% |
| linalg | `geometry-multiply4-f64` | 0 | 0 | 0 | 0.017 | 1% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-cholesky-f64` | 0 | 0 | 0 | 0.007 | 0% | 0.001 | 0.001 | 0 | 0.208 | 0% |
| linalg | `sparse-cg-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-symmetric-eigen-f64` | 0 | 0 | 0 | 0.304 | 1% | 0.043 | 0.022 | 0.022 | 8.76 | 0% |
| linalg | `dense-eigenvalues-f64` | 0 | 0 | 0 | 0.429 | 0% | 0.029 | 0.029 | 0 | 1.91 | 1% |
| linalg | `dense-lu-solve-f64` | 0 | 0 | 0 | 0.027 | 0% | 0.003 | 0.006 | 0 | 0.429 | 1% |
| linalg | `dense-least-squares-f64` | 0 | 0 | 0 | 0.043 | 0% | 0.004 | 0.009 | 0 | 0.4 | 0% |
| linalg | `dense-qr-f64` | 0 | 0 | 0 | 0.088 | 1% | 0.007 | 0.007 | 0 | 1.28 | 0% |
| linalg | `dense-symmetric-eigenvalues-f64` | 0 | 0 | 0 | 0.174 | 0% | 0.014 | 0 | 0 | 2.41 | 0% |
| linalg | `sparse-multiply-vector-f64` | 0 | 0 | 0 | 0.013 | 1% | 0 | 0 | 0 | 0.006 | 2% |
| linalg | `geometry-multiply4-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| linalg | `dense-multiply-f32` | 0 | 0 | 0 | 0.005 | 0% | 0.002 | 0.003 | 0 | 0.103 | 2% |
| linalg | `geometry-inverse4-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.056 | 1% |
| linalg | `geometry-inverse4-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.01 | 0% |
| linalg | `dense-multiply-f64` | 0 | 0 | 0 | 0.013 | 1% | 0.003 | 0.003 | 0 | 0.365 | 0% |
| linalg | `sparse-gmres-f64` | 0 | 0 | 0 | 0.046 | 0% | 0.015 | 0.015 | 0 | 1.11 | 0% |
| methods | `learn-kmeans-f64` | 0 | 0 | 0 | 0.183 | 1% | 0 | 0 | 0 | 0.085 | 2% |
| methods | `distribution-normal-below-f64` | 0 | 0 | 0 | 0.041 | 0% | 0 | 0 | 0 | 0.102 | 1% |
| methods | `optimize-bfgs-f64` | 0 | 0 | 0 | 0.002 | 0% | 0 | 0 | 0 | 0.002 | 0% |
| methods | `distribution-gamma-below-f64` | 0 | 0 | 0 | 0.049 | 1% | 0 | 0 | 0 | 0.293 | 0% |
| methods | `ode-rodas-f64` | 0 | 0 | 0 | 0.104 | 0% | 0 | 0 | 0 | 0.164 | 1% |
| methods | `distribution-student-t-quantile-f64` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| methods | `ode-dormand-prince-f64` | 0 | 0 | 0 | 0.042 | 0% | 0 | 0 | 0 | 0.053 | 1% |
| methods | `calculus-integrate-f64` | 0 | 0 | 0 | 0.128 | 0% | 0 | 0 | 0 | 0.256 | 0% |
| methods | `pde-grid-diffusion-f64` | 0 | 0 | 0 | 0.025 | 1% | 0 | 0 | 0 | 0 | 0% |
| methods | `pde-rate-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.386 | 0% |
| methods | `calculus-root-f64` | 0 | 0 | 0 | 0.026 | 1% | 0 | 0 | 0 | 0.064 | 0% |
| methods | `fourier-real-f64` | 0 | 0 | 0 | 0.005 | 0% | 0 | 0 | 0 | 0.658 | 2% |
| methods | `filter-fir-f64` | 0 | 0 | 0 | 0.025 | 0% | 0 | 0 | 0 | 0 | 2% |
| methods | `fourier-prepare-f64` | 0 | 0 | 0 | 0.002 | 0% | 0.003 | 0.003 | 0.007 | 0.618 | 0% |
| methods | `fourier-forward-f64` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.585 | 3% |
| methods | `fourier-forward-f32` | 0 | 0 | 0 | 0.259 | 1% | 0 | 0 | 0 | 0.423 | 0% |
| methods | `interpolation-cubic-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| methods | `filter-cascade-f64` | 0 | 0 | 0 | 0.045 | 1% | 0 | 0 | 0 | 0.067 | 0% |
| methods | `optimize-nelder-mead-f64` | 0 | 0 | 0 | 0.062 | 0% | 0 | 0 | 0 | 0.021 | 0% |
| methods | `learn-least-squares-f64` | 0 | 0 | 0 | 0.149 | 0% | 0 | 0 | 0 | 3.3 | 1% |
| methods | `interpolation-natural-spline-f64` | 0 | 0 | 0 | 0.022 | 0% | 0.022 | 0.022 | 5.97 | 756 | 40% |
| methods | `statistics-regression-f64` | 0 | 0 | 0 | 0.042 | 0% | 0 | 0 | 0 | 0.4 | 1% |
| methods | `statistics-variance-f32` | 0 | 0 | 0 | 0.014 | 0% | 0 | 0 | 0 | 0.007 | 0% |
| methods | `statistics-variance-f64` | 0 | 0 | 0 | 0.026 | 0% | 0 | 0 | 0 | 0 | 0% |
| methods | `learn-nearest-f64` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| numbers | `complex-multiply-f64` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `complex-exp-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0 | 6% |
| numbers | `big-multiply` | 0.002 | 0 | 0 | 0.018 | 0% | 0 | 0 | 0 | 0.018 | 0% |
| numbers | `big-divide` | 0.001 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0.01 | 4% |
| numbers | `math-exp-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-beta-lower-f64` | 0 | 0 | 0 | 0.016 | 1% | 0 | 0 | 0 | 0.022 | 4% |
| numbers | `big-power-modulo` | 0.007 | 0 | 0 | 0.125 | 0% | 0 | 0 | 0 | 0.012 | 1% |
| numbers | `big-decimal` | 0.004 | 0 | 0 | 0.069 | 0% | 0 | 0 | 0 | 0.048 | 0% |
| numbers | `polynomial-roots-f64` | 0 | 0 | 0 | 0.022 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| numbers | `math-exp-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.011 | 0% |
| numbers | `math-sin-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.044 | 0% |
| numbers | `complex-exp-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.034 | 2% |
| numbers | `big-gcd` | 0 | 0 | 0 | 0.003 | 0% | 0 | 0 | 0 | 0 | 4% |
| numbers | `polynomial-chebyshev-fit-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.023 | 0% |
| numbers | `math-sin-f32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| numbers | `special-gamma-lower-f64` | 0 | 0 | 0 | 0.021 | 0% | 0 | 0 | 0 | 0.021 | 2% |
| numbers | `complex-divide-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.038 | 2% |
| numbers | `math-pow-f64` | 0 | 0 | 0 | 0.035 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `math-log-f64` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| numbers | `polynomial-evaluate-f64` | 0 | 0 | 0 | 0.002 | 1% | 0 | 0 | 0 | 0 | 0% |
| numbers | `special-bessel-j-f64` | 0 | 0 | 0 | 0.02 | 0% | 0 | 0 | 0 | 0.133 | 0% |
| text | `regex-level@pcre2` | 0 | 0 | 0 | 0.059 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-split` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-captures@pcre2` | 0 | 0 | 0 | 0.194 | 0% | 0 | 0 | 0 | 0 | 6% |
| text | `regex-replace@pcre2` | 0.067 | 0 | 0.533 | 14.7 | 0% | 0 | 0 | 0 | 0.067 | 0% |
| text | `regex-ip@pcre2` | 0 | 0 | 0 | 0.2 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-compile` | 0.002 | 0 | 0 | 0.026 | 1% | 0 | 0 | 0 | 0.001 | 0% |
| text | `regex-compile@pcre2` | 0.002 | 0 | 0 | 0.026 | 1% | 0 | 0 | 0 | 0.003 | 1% |
| text | `unicode-lower` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.167 | 0% |
| text | `unicode-fold` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.208 | 2% |
| text | `text-find` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-replace` | 0.005 | 0 | 0.041 | 1.3 | 0% | 0 | 0 | 0 | 0 | 2% |
| text | `encoding-decode-windows-1252` | 0 | 0 | 0 | 21.3 | 0% | 0 | 0 | 0 | 0.042 | 0% |
| text | `text-find-byte` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `regex-captures` | 0 | 0 | 0 | 0.194 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-nfc` | 0 | 0 | 0 | 0.04 | 0% | 0 | 0 | 0 | 0.08 | 0% |
| text | `encoding-decode-shift-jis` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.042 | 0% |
| text | `regex-ip` | 0 | 0 | 0 | 0.2 | 0% | 0 | 0 | 0 | 0 | 2% |
| text | `encoding-utf16-to-utf8` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 3% |
| text | `unicode-nfd` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.091 | 2% |
| text | `encoding-utf16-from-utf8` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 5% |
| text | `locale-integer-de` | 0.083 | 0 | 0.194 | 2.81 | 1% | 0 | 0 | 0 | 0 | 0% |
| text | `unicode-graphemes` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 2% |
| text | `regex-variants` | 0 | 0 | 0 | 7.62 | 0% | 0 | 0 | 0 | 0.077 | 0% |
| text | `locale-decimal-de` | 0.111 | 0 | 0.222 | 2.85 | 1% | 0 | 0 | 0 | 0.074 | 0% |
| text | `unicode-words` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.25 | 2% |
| text | `regex-level` | 0 | 0 | 0 | 0.059 | 0% | 0 | 0 | 0 | 0.006 | 2% |
| text | `regex-replace` | 0.067 | 0 | 0.533 | 14.7 | 0% | 0.2 | 0.2 | 6.73 | 814 | 12% |
| text | `text-parse-i64` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.01 | 0% |
| text | `text-parse-f64` | 0 | 0 | 0 | 0.031 | 0% | 0 | 0 | 0 | 0.031 | 0% |
| text | `text-format-i64` | 0.041 | 0 | 0.122 | 4.09 | 0% | 0 | 0 | 0 | 0 | 0% |
| text | `text-format-f64` | 0.111 | 0 | 0.5 | 28.6 | 0% | 0 | 0 | 0 | 0 | 1% |
| text | `regex-variants@pcre2` | 0 | 0 | 0 | 7.62 | 0% | 0 | 0 | 0 | 0 | 1% |
| wire | `hex-decode` | 0 | 0 | 0 | 0.056 | 1% | 0 | 0 | 0 | 28.3 | 7% |
| wire | `xml-dom` | 0 | 0 | 0 | 0.011 | 0% | 0.011 | 0.011 | 6.99 | 201 | 56% |
| wire | `hex-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-read` | 0 | 0 | 0 | 0 | 0% | 0.01 | 0.01 | 0.021 | 0.763 | 5% |
| wire | `base64-decode` | 0 | 0 | 0 | 0.067 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `xml-write` | 0 | 0 | 0 | 0.01 | 0% | 0 | 0 | 7.01 | 226 | 41% |
| wire | `url-parse` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.019 | 0% |
| wire | `msgpack-write` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0.003 | 0.023 | 1% |
| wire | `csv-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| wire | `json-read` | 0 | 0 | 0 | 0 | 0% | 0.003 | 0.003 | 3.98 | 127 | 38% |
| wire | `toml-read` | 0 | 0 | 0 | 0.007 | 1% | 0 | 0 | 0.046 | 1.16 | 0% |
| wire | `url-resolve` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0.014 | 0% |
| wire | `csv-write` | 0 | 0 | 0 | 0.007 | 0% | 0 | 0 | 0 | 0.869 | 0% |
| wire | `url-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `url-decode` | 0 | 0 | 0 | 0.011 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `json-write` | 0 | 0 | 0 | 0.005 | 0% | 0.005 | 0.005 | 4 | 154 | 55% |
| wire | `date-parse-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.014 | 1% |
| wire | `msgpack-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 83 | 150 | 48% |
| wire | `date-format-rfc3339` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `base64-encode` | 0 | 0 | 0 | 0.004 | 0% | 0 | 0 | 0 | 0.008 | 0% |
| wire | `toml-write` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.004 | 0% |
| wire | `cbor-read` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| wire | `cbor-write` | 0 | 0 | 0 | 0.001 | 0% | 0 | 0 | 0.029 | 0.876 | 0% |
