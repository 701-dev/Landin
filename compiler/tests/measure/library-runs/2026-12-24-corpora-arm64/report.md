# The library's operations against their references

Written by `scripts/library_costs.py report`. A multiple is Landin's time for one operation over the reference's, on one core.

- unknown, Linux 6.17.0-1031-nvidia, core 9, 5 runs a side; refine dev (f9678d96), built from f9678d96f7d7f19508a54833945739bdeb5cefae

Geometric means of positive primary ratios by part

| part | unknown |
|---|---:|
| corpora | 1.76× |

| part | operation | stated size | Landin µs | reference | reference µs | × (unknown) |
|---|---|---|---:|---|---:|---:|
| corpora | `inflate-x-ray@libdeflate` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 104,209 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 13,791 | 7.56 |
| corpora | `inflate-xml@libdeflate` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 11,028 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 1,524 | 7.24 |
| corpora | `inflate-dickens@libdeflate` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 57,705 | libdeflate 1.25 libdeflate_deflate_decompress (dispatched) | 8,170 | 7.06 |
| corpora | `inflate-x-ray@zlibng` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 104,209 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 18,554 | 5.62 |
| corpora | `inflate-dickens@zlibng` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 57,705 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 11,950 | 4.83 |
| corpora | `inflate-x-ray@miniz` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 104,209 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 22,074 | 4.72 |
| corpora | `inflate-xml@zlibng` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 11,028 | zlib-ng 2.3.3 zng_inflate raw (dispatched) | 2,416 | 4.56 |
| corpora | `inflate-x-ray` | decode Silesia x-ray (8,474,240 bytes) from zlib's level-6 raw DEFLATE | 104,209 | zlib 1.3.2 inflate raw | 25,538 | 4.08 |
| corpora | `inflate-dickens@miniz` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 57,705 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 19,357 | 2.98 |
| corpora | `inflate-dickens` | decode Silesia dickens (10,192,446 bytes) from zlib's level-6 raw DEFLATE | 57,705 | zlib 1.3.2 inflate raw | 19,709 | 2.93 |
| corpora | `inflate-xml@miniz` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 11,028 | miniz 3.1.2 tinfl_decompress_mem_to_mem | 3,969 | 2.78 |
| corpora | `inflate-xml` | decode Silesia xml (5,345,280 bytes) from zlib's level-6 raw DEFLATE | 11,028 | zlib 1.3.2 inflate raw | 4,017 | 2.75 |
| corpora | `deflate-xml` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 19,945 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 16,145 | 1.24 |
| corpora | `deflate-dickens` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 84,339 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 75,765 | 1.11 |
| corpora | `deflate-dickens@miniz` | encode Silesia dickens (10,192,446 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 84,339 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 78,054 | 1.08 |
| corpora | `deflate-xml@miniz` | encode Silesia xml (5,345,280 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 19,945 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 22,253 | 0.90 |
| corpora | `deflate-x-ray@miniz` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 64,406 | miniz 3.1.2 tdefl_compress_mem_to_mem level 1 MZ_FIXED | 94,809 | 0.68 |
| corpora | `deflate-x-ray` | encode Silesia x-ray (8,474,240 bytes) to raw fixed Huffman DEFLATE, check that the last rep's output decodes to it | 64,406 | zlib 1.3.2 deflateInit2 level 1 Z_FIXED | 99,314 | 0.65 |

## What the system does a rep

On the first run: each operation's memory calls a rep, counted under strace in `OP R` less `OP 0`; its page faults a rep and the system's share of its processor time, from the timed runs' resource usage; Landin's and then the reference's.

| part | operation | mmap | munmap | mremap | faults | system | ref. mmap | ref. munmap | ref. brk | ref. faults | ref. system |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| corpora | `inflate-x-ray@libdeflate` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| corpora | `inflate-xml@libdeflate` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-dickens@libdeflate` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 2% |
| corpora | `inflate-x-ray@zlibng` | 0 | 0 | 0 | 0 | 0% | 0 | 0.333 | 0 | 0 | 0% |
| corpora | `inflate-dickens@zlibng` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 1% |
| corpora | `inflate-x-ray@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.667 | 0% |
| corpora | `inflate-xml@zlibng` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 3% |
| corpora | `inflate-x-ray` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 1% |
| corpora | `inflate-dickens@miniz` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 1% |
| corpora | `inflate-dickens` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0 | 0% |
| corpora | `inflate-xml` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0 | 0.037 | 1% |
| corpora | `deflate-xml` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 4 | 33 | 1% |
| corpora | `deflate-dickens` | 0 | 0 | 0 | 0 | 0% | 0 | 0.25 | 4 | 33 | 1% |
| corpora | `deflate-dickens@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.25 | 17.5 | 1% |
| corpora | `deflate-xml@miniz` | 0 | 0 | 0 | 0 | 0% | 0 | 0 | 0.062 | 4.38 | 0% |
| corpora | `deflate-x-ray@miniz` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 0.2 | 14.4 | 0% |
| corpora | `deflate-x-ray` | 0 | 0 | 0 | 0 | 1% | 0 | 0 | 4 | 33.2 | 0% |
