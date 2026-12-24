# Firmware against C

Measured 2026-12-24 on f9666acc770d by `scripts/firmware_c.py run`.  Landin at `size/auto`, C at `-Os -ffunction-sections -fdata-sections -std=gnu11 -DNDEBUG -g -nostdlib -Wl,--gc-sections`.  Flash is loadable bytes and instructions are QEMU -icount counts from reset to the stop, each less its own side's empty image.  Every image's status and output digest were checked.  "Of it C library" is what the C image's link map places from newlib and libgcc; the pinned toolchain's newlib has no nano variant.

Startup on Cortex-M0 (`armv6-m`, microbit): landin 572 bytes, 160 instructions; c 180 bytes, 34 instructions.
Startup on RV32 (`rv32imac`, sifive_e): landin 636 bytes, 236 instructions; c 160 bytes, 46 instructions.

## Cortex-M0 (`armv6-m`, microbit)

| Tier | Workload | Reference | Landin flash | C flash | of it C library | Flash ratio | Landin instructions | C instructions | Instruction ratio |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| T2 | `x25519` | Monocypher 4.0.2 `crypto_x25519` | 4,948 | 8,416 | 224 | 0.59 | 47,782,100 | 10,527,354 | 4.54 |
| T2 | `ed25519-sign` | Monocypher 4.0.2 `crypto_ed25519_key_pair` + `_sign` | 12,328 | 14,132 | 428 | 0.87 | 173,924,609 | 8,685,206 | 20.02 |
| T2 | `ed25519-verify` | Monocypher 4.0.2 `crypto_ed25519_check` | 12,840 | 14,404 | 428 | 0.89 | 505,470,538 | 16,648,837 | 30.36 |
| T2 | `chacha-poly` | Monocypher 4.0.2 IETF AEAD | 6,740 | 3,372 | 260 | 2.00 | 267,296 | 45,267 | 5.91 |
| T2 | `sha256` | BearSSL 0.6 `br_sha256` | 3,908 | 2,212 | 324 | 1.77 | 328,450 | 100,528 | 3.27 |
| T2 | `aes-gcm` | BearSSL 0.6 `aes_ct` + `ghash_ctmul32` | 7,419 | 4,864 | 324 | 1.52 | 2,266,940 | 126,572 | 17.91 |
| T1 | `inflate` | miniz 3.0.2 `tinfl` | 16,180 | 5,720 | 624 | 2.83 | 1,034,157 | 152,266 | 6.79 |
| T1 | `inflate` | uzlib 2.9.5 | 16,180 | 3,336 | 424 | 4.85 | 1,034,157 | 311,879 | 3.32 |
| T5 | `qoi-decode` | `qoi.h` ffb2d2cb74a1 | 4,398 | 2,368 | 424 | 1.86 | 280,917 | 43,729 | 6.42 |
| T3 | `json-validate` | cJSON 1.7.18 parse (builds the tree) | 8,755 | 40,372 (over 32 KiB) | 36,780 | 0.22 | 471,715 | 190,812 | 2.47 |
| T3 | `json-read` | cJSON 1.7.18 parse and lookup | 11,440 | 40,740 (over 32 KiB) | 36,916 | 0.28 | 240,576 | 101,995 | 2.36 |
| T3 | `protobuf-relay` | nanopb 0.4.9.1 tag-level decode and encode | 5,647 | 2,492 | 224 | 2.27 | 282,168 | 92,926 | 3.04 |

## RV32 (`rv32imac`, sifive_e)

| Tier | Workload | Reference | Landin flash | C flash | of it C library | Flash ratio | Landin instructions | C instructions | Instruction ratio |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| T2 | `x25519` | Monocypher 4.0.2 `crypto_x25519` | 6,216 | 8,244 | 404 | 0.75 | 33,029,826 | 2,224,791 | 14.85 |
| T2 | `ed25519-sign` | Monocypher 4.0.2 `crypto_ed25519_key_pair` + `_sign` | 16,072 | 14,560 | 444 | 1.10 | 121,151,253 | 2,063,220 | 58.72 |
| T2 | `ed25519-verify` | Monocypher 4.0.2 `crypto_ed25519_check` | 16,944 | 14,600 | 444 | 1.16 | 350,159,230 | 3,408,281 | 102.74 |
| T2 | `chacha-poly` | Monocypher 4.0.2 IETF AEAD | 8,228 | 3,744 | 236 | 2.20 | 167,448 | 29,275 | 5.72 |
| T2 | `sha256` | BearSSL 0.6 `br_sha256` | 4,468 | 2,660 | 404 | 1.68 | 196,444 | 79,505 | 2.47 |
| T2 | `aes-gcm` | BearSSL 0.6 `aes_ct` + `ghash_ctmul32` | 8,705 | 6,072 | 404 | 1.43 | 1,604,840 | 92,851 | 17.28 |
| T1 | `inflate` | miniz 3.0.2 `tinfl` | 16,237 | 5,728 | 404 | 2.83 | 660,588 | 117,763 | 5.61 |
| T1 | `inflate` | uzlib 2.9.5 | 16,237 | 3,508 | 168 | 4.63 | 660,588 | 331,252 | 1.99 |
| T5 | `qoi-decode` | `qoi.h` ffb2d2cb74a1 | 4,494 | 2,336 | 168 | 1.92 | 130,814 | 33,241 | 3.94 |
| T3 | `json-validate` | cJSON 1.7.18 parse (builds the tree) | 8,165 | 43,064 (over 32 KiB) | 38,711 | 0.19 | 275,211 | 145,547 | 1.89 |
| T3 | `json-read` | cJSON 1.7.18 parse and lookup | 11,736 | 43,624 (over 32 KiB) | 38,997 | 0.27 | 140,972 | 78,236 | 1.80 |
| T3 | `protobuf-relay` | nanopb 0.4.9.1 tag-level decode and encode | 6,949 | 2,724 | 276 | 2.55 | 282,972 | 84,387 | 3.35 |
