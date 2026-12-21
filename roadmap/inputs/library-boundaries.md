# Library boundaries for applications, devices and the compiler

R33.10 compares the callers below with the [library reference](../../docs/library.md)
at `339fbf9fdf98`. The [site generator](../../docs/site/library.py)'s
`collect` found 5,588 public declaration entries across 106 modules, counting
conditional forms. To repeat the inventory from the repository root, run

```sh
PYTHONPATH=docs/site python3 - <<'PY'
from pathlib import Path
import library
modules, _ = library.collect(Path.cwd())
for name, items in modules.items():
    print(name, len(items), *(item.name for item in items))
PY
```

The tables cover the other 48 items, including the driver and editor plans
at `27428c33ac5d` and the graphics plan at `050df84c1fe1`. Each row gives
the implementation owner, one concrete workload and a check independent
of the proposed implementation. Module names for gaps indicate placement.
The roadmap owns scope and exit criteria.

## Three callers before adding facilities

These are linked ELF section totals in bytes from GNU `size` in its default
format. Read each across. The parser fixture includes its static test inputs
and several arenas. The firmware runs on an emulated micro:bit with a
synthetic UART, a 256-byte receive ring and four queued 64-byte lines.
These figures exclude runtime growth and do not establish peak RAM.

| Caller | Target | text | data | bss | What ran |
|---|---|---:|---:|---:|---|
| [HTTP framing](../../compiler/tests/fixtures/runtime/http-stream/main.ldn) | Linux x86-64 | 53,395 | 56 | 65,672 | Memory-backed short reads and framing errors |
| [Recovering parser](../../compiler/tests/fixtures/runtime/derived-parser/main.ldn) | Linux x86-64 | 53,036 | 416 | 174,740 | Nested input, ordered diagnostics and allocation failure |
| [Serial server](../../compiler/tests/counterpart/firmware/app/main.ldn) | Cortex-M0 | 19,796 | 0 | 5,248 | Second request arrives while the first waits |

Reproduce in the pinned shell with the debug compiler. The start commit
`4e0b65612dc8` changed only roadmap status and pointers from the base.
Use a fresh output directory and set `TOOLS` to the installed Cortex-M tools.

```sh
./scripts/dev-build.sh
r=compiler/ada/build/$LANDIN_BUILD_TAG/debug/bin/refine
./scripts/dev-test.sh --fixture=runtime/http-stream --fixture=runtime/derived-parser
out=$(mktemp -d)
for name in http-stream derived-parser; do
    "$r" compile --root=. --library=. --target=linux-x86-64 \
        --optimize=size --specialize=auto --debug=none \
        compiler/tests/fixtures/runtime/$name/main.ldn -o "$out/$name"
done
python3 environments/cortex-m/counterpart.py --tools "$TOOLS" --refine "$r" \
    --output "$out/fw" --profile size-auto --scenario two-in-flight
size "$out/http-stream" "$out/derived-parser" \
    "$out/fw/counterpart/size-auto/two-in-flight/core.elf"
```

## How to read the budgets

These are proposed test inputs. A budget limits caller-provided working
storage for one instance, excluding input, final output and fixed tables
unless listed. Counts bound queues or data shapes. Record actual peaks,
stack, static tables, provider allocations and external library or driver
memory separately. Test one unit short and report refusal, backpressure
or partial progress. Check products and sums before allocating. Save a
runnable case for R34 whenever a copy or awkward call dominates.

* **All** means shared Landin code on hosted, Wasm and firmware targets
  where the chosen data fit. Scale the example down for small devices.
* **Host** means native Linux (x86-64, arm64, RV64), FreeBSD and Windows
  (x86-64, arm64), and macOS arm64. Optional packages need the named
  dependency for the target. An unused package adds no link requirement.
* **Device** covers Cortex-M, RV32 and Xtensa with a supplied controller.
  Replay the same contract with a fake on the host. A hardware result
  covers only the tested board and controller.

## Protocols, services and persistence

`core/net` supplies sockets and resolution. `hosted/http` frames HTTP/1.1
over an existing reader and writer. Keep connection lifetime with the
caller. Reuse `core/time`, `core/sha2`, `core/hkdf`, `core/gcm` and
`core/curve25519` below the stream interface. `core/io.synchronize` can
serve a disk provider. The store must define its own commit boundary.

| Item | Missing operation and owner | Caller and targets | Budget | Independent check |
|---|---|---|---|---|
| R33.20 | Shared X.509 DER, path, purpose and name checks with supplied clock and roots. Hosted trust adapters | Service certificate verifier, All with explicit roots, Host for system roots | 4 certificates of 8 KiB each, 64 KiB scratch | NIST PKITS paths and OpenSSL name checks |
| R33.30 | Shared TLS 1.3 record and handshake streams with caller entropy and negotiation | Client and server, All with transport | Two 18 KiB record buffers and 128 KiB handshake arena per connection | OpenSSL and GnuTLS peers |
| R33.40 | Hosted HTTPS origin verification and reuse over both blocking and event providers | Fetch and serve a page, Host | 8 KiB headers and 4 KiB body chunks beyond TLS | curl and nginx |
| R33.50 | Shared HTTP/2 frames, HPACK and stream windows with hosted ALPN integration | Two concurrent downloads, Host | 4 streams at 16 KiB, two 4 KiB dynamic tables | h2spec and nghttp2 |
| R33.60 | Hosted route selection and streaming multipart sinks | Upload handler, Host | 32 routes, 8 KiB headers and 4 KiB chunks with 80 bytes of boundary carry | RFC 7578 cases and curl uploads |
| R33.70 | Hosted WebSocket upgrade, fragmented frames and SSE resume | Browser dashboard server, Host | 8 queued 2 KiB events per reader and 4 KiB frame scratch | Browser WebSocket and EventSource |
| R33.80 | Shared DEFLATE, zlib and gzip streaming codecs | Log compressor, All | 32 KiB history, 128 KiB scratch, 1 MiB output ceiling | zlib cross-read |
| R33.90 | Shared ordered block writes, flush, transactions and recovery with hosted file adapter | Restartable settings store, All, disk on Host | 4 cached 4 KiB blocks and 8 journal blocks on media | Replay acknowledged commits in a separate dictionary at each cut |
| R33.100 | Shared SQL statements, bound values, borrowed rows and transactions with optional SQLite C adapter | Inventory update, Host | 2 statements, 16 parameters each, 8 KiB row copy | SQLite shell on a separate database |
| R33.110 | Optional hosted PostgreSQL protocol over verified TLS | Cancellable inventory query, Host | 32 KiB receive and 8 KiB send beyond TLS | PostgreSQL server and psql |
| R33.115 | Optional hosted ODBC manager adapter, runtime data source, capabilities and SQLSTATE | Same inventory client on two drivers, Host | 16 bound fields and 16 KiB variable data per row | Compare PostgreSQL and SQLite native clients with ODBC results |
| R33.116 | Optional hosted CouchDB document CRUD, revision conflicts and Mango bookmarks over HTTP and JSON | Offline notes synchronizer, Host | 16 documents per page capped at 64 KiB total plus 4 KiB bookmark | Direct curl requests against CouchDB |
| R33.117 | Optional hosted MongoDB C driver and BSON views, CRUD and batched cursors | Event reader direct and through `mongos`, Host | One borrowed batch of 32 documents and 64 KiB retained copies | mongosh on standalone and sharded collections |
| R33.290 | Hosted typed HTTP/2 RPC, deadlines, cancellation and static or DNS discovery | Order service, Host | 8 calls at 16 KiB and 16 endpoints | Independent gRPC peer for compatible framing and authoritative DNS logs |
| R33.300 | Shared trace context and bounded metrics over `core/log`, hosted exporter | Trace one distributed order, Host | 128 spans, 64 label sets and 16 buckets per set | OpenTelemetry Collector output and request log |
| R33.310 | Shared Zstandard and LZ4 streams and ZIP directory reader and writer | Backup unpacker, All | 1 MiB window, 256 entries and 16 MiB expanded total | zstd, lz4, Info-ZIP |

Both document clients keep their own document semantics outside SQL.
Release driver cursors on early exit. Copy values that must survive the
next fetch. Leave MongoDB transport, TLS and server selection to the driver.

## Formats, text and numerical work

`core/data` supplies events, `core/csv` supplies rows and `core/bits`
handles byte order. `strings/unicode` already segments graphemes.
`core/io` detects terminals and queries their size. `core/line` configures
serial lines. Interactive editing needs terminal modes and restoration too.

| Item | Missing operation and owner | Caller and targets | Budget | Independent check |
|---|---|---|---|---|
| R33.120 | Shared YAML subset to data events and Protobuf wire IO preserving unknown fields | Configuration importer and schema relay, All | Depth 32, 8 KiB scalar and 64 KiB retained unknown bytes | YAML Test Suite and protoc |
| R33.130 | Shared PNG read and write over compression and strided pixels | Screenshot round trip, All | Two 4 KiB rows beyond codec state | libpng |
| R33.140 | Shared PCM WAV streaming and resampling around `numeric/filter` | Tone player, All | Two stereo blocks of 256 f32 frames and 64 history frames | SoX impulse and tone output |
| R33.150 | Shared clipped path rasterization, layer composition, bounded recorded command lists and coverage-mask compositing | Headless icon renderer, All | 256 edges and two 64 by 64 RGBA8 tiles | Cairo captures, replay into full image and strips, guard pixels |
| R33.160 | Shared script tables and classes in `strings/unicode` and `strings/regex` | Script filter, All | 4 KiB input and 256 regex states, measure optional tables separately | Unicode Scripts.txt and upstream regex tests |
| R33.165 | Hosted line editor with grapheme and word motion, search, per-prompt history and supplied completion | R40.20 REPL, Host | 4 KiB line, 64 KiB history and 32 completions | PTY transcripts, terminal settings before and after interruption, plain pipe bytes |
| R33.170 | Extend `numeric/sparse` beyond dense products and incomplete factors to sparse products and direct Cholesky | Grid solver, All | 256 rows, 2,048 input and 8,192 factor entries, 64 KiB scratch | SuiteSparse residuals and fill |
| R33.180 | Extend `numeric/optimize` beyond bounds and linear programs to smooth nonlinear inequalities | Constrained fit, All | 16 variables, 8 constraints and 64 KiB workspace | Hock–Schittkowski solutions and stationarity |
| R33.190 | Weighted moments and unsorted quantiles in `numeric/statistics` alongside sorted `quantile` | Survey summary, All | 1,024 f64 scratch values and one moment accumulator | Python Fraction and independently sorted ranks |
| R33.200 | Signed byte import and export alongside `core/big` decimal and hex conversion | Exact data reader, All on both word widths | 513-byte signed buffer and 4,096 magnitude bits | Python int.from_bytes and to_bytes |
| R33.210 | Shared typed columns, validity masks, filters, joins and groups over CSV | Sales rollup, All | 1,024 rows, 4 fixed-width columns, 512 mask bytes and 4,096 output pairs | DuckDB tables with NULL and duplicate keys |
| R33.220 | Shared labelled plots over columns and raster paths | Sales histogram and trend, All | 256 bins, 32 labels and 640 by 480 RGBA8 output | Hand-tabulated bin edges and SVG reference scene |
| R33.230 | Optional hosted Python process adapter with schema, lengths and errors | Nullable series round trip, Host | Two 64 KiB chunks and 4 KiB schema, stage result until complete | Python struct with fixed byte vectors |
| R33.320 | Shared JPEG, BMP and QOI codecs, crop, resize and pixel conversion | Thumbnail generator, All | 16 rows of 1,024 RGBA8 pixels and 128 KiB codec scratch | libjpeg-turbo, Pillow and reference QOI decoder |
| R33.330 | Shared mixing and sample-clock MIDI scheduling | Sequencer, All | 8 stereo voices at 128 frames each and 64 events | Offline reference mix and MIDI tick ledger |
| R33.350 | Line breaks and locale collation beside Unicode normalization and segmentation | Label wrapper and name sorter, All | 256 scalar window and 8 KiB sort keys | Unicode LineBreakTest and ICU |

## Device providers

Keep framing and state machines in shared modules. A board supplies
interrupts, time and transfer completion. Use `core/cache` for ownership
transitions where necessary. A buffer stays with the controller until
completion, including during cancellation.

| Item | Missing operation and owner | Caller and targets | Budget | Independent check |
|---|---|---|---|---|
| R33.240 | Flash block adapter, erase scheduling and wear counts | Settings recovery, Device | 2 erase units of 4 KiB on reserved media, 256-byte staging page and 2 counters | Independent erase model and board readback after cuts |
| R33.250 | Ethernet link provider and shared IPv4 and UDP processing | Sensor sender, Device | 4 frame slots of 1,536 bytes, 2 sockets | Hosted UDP echo and packet capture |
| R33.260 | USB controller provider, enumeration and CDC serial | Serial console, Device | 64-byte control buffer and four 64-byte data packets | Host USB descriptor dump and reconnect transcript |
| R33.270 | CAN controller state, frame filters and bus-off recovery | Two-node logger, Device | 16 receive and 8 transmit frames, 4 filters | SocketCAN trace from peer |
| R33.280 | BLE controller events, discovery and GATT subscriptions | Temperature monitor, Device | 8 peers, 2 connections and 8 queued 247-byte notifications | BlueZ peer and controller trace |
| R33.360 | Shared ARP, DHCP leases and TCP over the link provider | Leased telemetry stream, Device | 8 neighbours, one lease, 2 streams with 2 KiB per direction each | dnsmasq leases and Linux TCP peer capture |

## Display and compute providers

Start from the same headless software scene. A presenter receives pixels
and returns events. A separate optional device accepts offscreen work.
Query draw, present and compute independently. Explicitly choose software
or refuse a missing operation. Keep shaders external and ordinary builds
free of GPU imports. Leave compilation of Landin kernels outside this trial.

| Item | Missing operation and owner | Caller and targets | Budget | Independent check |
|---|---|---|---|---|
| R33.340 | Optional window surface and input providers, with a provider-specific native seam and a step a platform loop can drive | Resizable image viewer, Host | Two 640 by 480 RGBA8 images and 64 events | Headless capture and recorded input at two densities |
| R33.341 | Shared precomputed glyph sets: scalar lookup and coverage drawing, no shaping, font selection or evicting cache | Plot labels, small displays and headless captures, All | 96 fixed 8 by 16 one-bit glyphs | Reference images at integer scales in RGBA8, RGB565 and one-bit, declared replacement glyph |
| R33.342 | Optional device contract and wgpu-native C trial with external WGSL | Offscreen textured quad, Linux x86-64 first | 256 by 256 RGBA8 texture, target and readback, 2 submissions | Software pixels and scripted fake device loss during release |
| R33.343 | Optional native surfaces and offscreen rendering | Scene viewer, Host with Vulkan on Linux, Metal on macOS and D3D12 on Windows | Two 640 by 480 RGBA8 targets and 1 MiB uploads | CPU scene captures across resize and texture update |
| R33.344 | Optional asynchronous `platform/browser` worker adapter for WebGPU, WebGL 2 and software | Browser viewer, wasm32-browser | Two 640 by 480 RGBA8 images and 2 pending frames | Forced browser paths, context loss and CPU capture |
| R33.345 | Shared dirty strips over caller-supplied rectangles and device transfer, fill or blend provider | Mono, gray and RGB565 panel, Device | One 320 by 8 RGB565 strip, 5,120 bytes, wait before reuse, or one whole 128 by 64 one-bit frame, 1,024 bytes | Reassemble against full software image and capture assisted and unassisted bus traffic |
| R33.346 | Optional compute dispatch, external kernels, synchronization and resident buffers | Vector transform and reduction, native GPU and browser WebGPU | Two 4,097-element f32 buffers and 65 partial sums for groups of 64 | Scalar CPU loop, empty and partial groups |
| R33.347 | Opt-in compute adapters over `numeric/dense` and image resize | Matrix product and thumbnail, native GPU and browser WebGPU | Three 129 by 129 f32 matrices or two 512 by 512 RGBA8 images plus row padding | BLAS and independent scalar resampling, time transfers separately |
| R33.348 | Optional platform binding for external texture sharing and completion | Native Vulkan peer, Linux x86-64 first | One shared 256 by 256 RGBA8 image and one completion object | Peer pattern readback and release counter |
| R33.349 | Provider coverage and dependency audit across all paths | Scene and compute harness, All | One capture pair per run within the corresponding row's budget | Inspect imports and link maps, retain physical adapter reports and captures |

For the trial, measure packaging, cold start and driver memory before
choosing a provider. Compare a direct binding on the same host if those
costs or missing features warrant it. Track Windows and FreeBSD Vulkan
and older GL or GLES trials separately. WebGL 2 must refuse compute.
WASI and freestanding Wasm require a supplied host for GPU calls and
must link without browser imports.

For each Host architecture, each Device family and each of the three Wasm
environments record compilation, software execution and physical results
separately. Mark untested and refused paths explicitly. Keep fake devices
and software comparisons deterministic in CI. Require device, driver, API,
shader path, capture, error tolerance, memory and timing for every hardware
claim. A software adapter run provides only software evidence.

## Compiler caller

The recovering parser uses `hosted/blocking`, `core/io`, `core/arena`,
`core/vec`, `core/text` and `core/diag`. Those cover file reads, node
storage, token buffers, byte searches and bounded or streaming notes.
Keep token kinds, source identities and syntax recovery in the frontend.
The [Ada source map](../../compiler/ada/src/source/landin-source.adb)
also resolves arbitrary offsets repeatedly, including in malformed bytes.

The missing shared operation is a byte line index. `text.lines` iterates
valid UTF-8, keeps a lone CR and drops the final empty line. For the
frontend, index zero and the offset after each LF, CRLF or lone CR.
Find the last start at or before a queried offset and return one-based
line and byte column. Accept EOF, reject offsets beyond it and provide
the line extent without the terminator. Keep the source borrowed.

R35.20 owns the first scanner and parser caller on Linux amd64 and arm64.
Add and test the index in `core/text` for All before using it there.
Budget one caller-supplied `usize` per line start and no second source
copy. For a 1 MiB file with 16,383 terminators that costs 128 KiB on
64-bit targets and 64 KiB on 32-bit targets. Test exhausted space too.
Compare every offset on short mixed-ending inputs with `Landin.Source`,
including both bytes of CRLF, empty input and trailing terminators.
R36.10 can then check real diagnostic locations across the Ada boundary.
