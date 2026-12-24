# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (ee0a0a4a), built from ee0a0a4aa0a23c47f5e739cf39a8358929df4449

Geometric means of positive primary ratios by part

| part | unknown |
|---|---:|
| compression | 2.22× |
| wire | — |

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| compression | `crc32` | CRC-32 over the 1 MiB server log | 2,082 | zlib crc32 | 144 | 14.43 |
| compression | `deflate-stored` | decode a 1 MiB server log in stored DEFLATE blocks of up to 65,535 bytes | 176 | zlib inflate raw | 63.6 | 2.76 |
| compression | `gzip-small` | decode one gzip member holding at least 256 bytes of whole server-log lines | 2.14 | zlib inflate gzip | 0.804 | 2.65 |
| compression | `deflate-decode` | decode the 1 MiB server log from raw fixed Huffman DEFLATE | 5,376 | zlib inflate raw | 2,443 | 2.20 |
| compression | `deflate-encode` | encode the 1 MiB server log to raw fixed Huffman DEFLATE, check the last round trip | 5,974 | zlib deflateInit2 level 1 Z_FIXED | 5,124 | 1.17 |
| compression | `adler32` | Adler-32 over the 1 MiB server log | 118 | zlib adler32 | 271 | 0.44 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| compression | `crc32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-stored` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| compression | `gzip-small` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-decode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `deflate-encode` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| compression | `adler32` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
