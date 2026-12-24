# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (ee0a0a4a), built from ee0a0a4aa0a23c47f5e739cf39a8358929df4449

Geometric means of positive primary ratios by part

| part | unknown |
|---|---:|
| corpora | 1.77× |

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| corpora | `inflate-x-ray@libdeflate` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 103,975 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 13,895 | 7.48 |
| corpora | `inflate-xml@libdeflate` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 11,012 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 1,526 | 7.22 |
| corpora | `inflate-dickens@libdeflate` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 57,996 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 8,197 | 7.08 |
| corpora | `inflate-x-ray@zlibng` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 103,975 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 18,256 | 5.70 |
| corpora | `inflate-dickens@zlibng` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 57,996 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 11,800 | 4.92 |
| corpora | `inflate-x-ray@miniz` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 103,975 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 21,608 | 4.81 |
| corpora | `inflate-xml@zlibng` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 11,012 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 2,410 | 4.57 |
| corpora | `inflate-x-ray` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 103,975 | zlib 1.3.2 inflate raw | 25,312 | 4.11 |
| corpora | `inflate-dickens@miniz` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 57,996 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 19,242 | 3.01 |
| corpora | `inflate-dickens` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 57,996 | zlib 1.3.2 inflate raw | 19,641 | 2.95 |
| corpora | `inflate-xml@miniz` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 11,012 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 3,967 | 2.78 |
| corpora | `inflate-xml` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 11,012 | zlib 1.3.2 inflate raw | 4,008 | 2.75 |
| corpora | `deflate-xml` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check the last round trip | 20,280 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 16,139 | 1.26 |
| corpora | `deflate-dickens` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check the last round trip | 83,951 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 75,517 | 1.11 |
| corpora | `deflate-dickens@miniz` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check the last round trip | 83,951 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 77,808 | 1.08 |
| corpora | `deflate-xml@miniz` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check the last round trip | 20,280 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 22,195 | 0.91 |
| corpora | `deflate-x-ray@miniz` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check the last round trip | 64,337 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 94,176 | 0.68 |
| corpora | `deflate-x-ray` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check the last round trip | 64,337 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 98,817 | 0.65 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| corpora | `inflate-x-ray@libdeflate` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| corpora | `inflate-xml@libdeflate` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0 | 1% |
| corpora | `inflate-dickens@libdeflate` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 2% |
| corpora | `inflate-x-ray@zlibng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 5.33 | 0% |
| corpora | `inflate-dickens@zlibng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.8 | 1% |
| corpora | `inflate-x-ray@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.667 | 2% |
| corpora | `inflate-xml@zlibng` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0.107 | 0% |
| corpora | `inflate-x-ray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-dickens@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.2 | 1% |
| corpora | `inflate-dickens` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml@miniz` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0.036 | 0 | 0 | 0% |
| corpora | `inflate-xml` | 0 | 0 | 0 | 0.036 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `deflate-xml` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 4 | 33 | 0% |
| corpora | `deflate-dickens` | 0 | 0 | 0 | 0.25 | 0% | 0 | 0 | 4 | 32.8 | 0% |
| corpora | `deflate-dickens@miniz` | 0 | 0 | 0 | 0.25 | 0% | 0 | 0 | 0.25 | 17.5 | 0% |
| corpora | `deflate-xml@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.067 | 4.67 | 0% |
| corpora | `deflate-x-ray@miniz` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.2 | 14.2 | 0% |
| corpora | `deflate-x-ray` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 4 | 33.2 | 0% |
