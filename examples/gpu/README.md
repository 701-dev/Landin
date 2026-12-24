# GPU examples

Use **wgpu-native through C** for the first native provider. The quad needs
one shared library (9,824,160 bytes here) beside the system Vulkan loader
and driver. The distribution includes matching C headers. It accepts
[external WGSL](native/quad.wgsl) directly, so the application needs
neither a shader build step nor a Rust toolchain. The trial found no
missing operation or packaging obstacle. The memory figure below includes
a software renderer and its compiler, and we have no smaller native memory
budget to meet here. Those results gave us no reason to add a parallel
direct Vulkan binding for this workload.

The original offscreen test selects Vulkan on Linux x86-64 with glibc.
The [surface test](#native-surfaces) also draws into native windows. The Landin interface and fake
have no native graphics dependency. Keep the provider optional so a caller
can use `core/graphics` without shipping it.

## Graphics and compute coverage

Run `examples/gpu/coverage.sh` from the repository root with `refine` on
PATH. Each target compiled all five probes. **Assembly** stops before the
native assembler and linker. **Module** means a Wasm binary. The probes
cover the clipped triangle, scaled glyphs and dirty strips in the
[`library-shared-*` fixtures](../../compiler/tests/fixtures/runtime),
the [fake device](fake/main.ldn) and the [vector dispatch planner](compute/browser/main.ldn).
They need no graphics SDK. Building the planner alone submits no work.

**Portable** means the first three programs returned 42 and the fake
returned zero. The execution columns include the individual provider
trials below. A blank claim (—) means untested here. Treat every unlisted
target and provider pairing as untested too. A missing driver or library
on one system says nothing about another installation.

| Target | Build | CPU or software provider run | Physical acceleration | Refusal or limit observed |
|---|---|---|---|---|
| Linux x86-64 | Assembly | Portable, headless tile, Vulkan quad, surface and compute, OpenGL surface (llvmpipe) | — | Missing Vulkan driver, exit 3 |
| Linux arm64 | Assembly | Portable under QEMU | — | — |
| Linux RV64 | Assembly | Portable under QEMU | — | — |
| Windows x86-64 | Assembly | Direct3D 12 surface on Microsoft Basic Render Driver | — | Vulkan unavailable, exit 3 |
| Windows arm64 | Assembly | — | — | — |
| FreeBSD x86-64 | Assembly | — | — | Xlib surface compiled, base sysroot lacked X11 and wgpu-native for linking |
| FreeBSD arm64 | Assembly | — | — | — |
| macOS arm64 | Assembly | Portable, AppKit tile | Apple M1 Pro, Metal surface, vector, product, resize and direct buffer fill | Private storage and foreign device refused |
| Browser Worker (`wasm32-browser`) | Module | SwiftShader WebGPU and WebGL 2 drawing, Canvas 2D fallback | — | WebGL 2 and Canvas 2D refuse compute |
| Freestanding (`wasm32`) | Module | Portable in Node, Canvas tile in Firefox, vector through a Chromium WebGPU host on SwiftShader | — | No built-in GPU access |
| WASI (`wasm32-wasi`) | Module | Portable in Node | — | No built-in GPU access |
| Cortex-M | Assembly | Cortex-M0 RGB565 and mono under emulation, RP2040 CPU transfer | RP2040 DMA assists UART transfers only (no GPU) | — |
| RV32 | Assembly | RV32IMAC RGB565 and mono under emulation | — | — |
| Xtensa | Assembly | ESP32 RGB565 and mono under emulation | — | — |

Freestanding Wasm and WASI require a supplied host interface for **any**
GPU access. The portable modules imported nothing on freestanding Wasm
and only `proc_exit` on WASI. The [browser compute host](compute/browser/index.html)
reads commands from exported memory and supplies the device itself.

### What the runs check

* The gate's `wasm` job runs the compilation probes, `examples/gpu/run.sh`
  without native libraries, `examples/window/test.sh --graphics` and
  `examples/gpu/compute/run.sh --browser`. Set `CHROMIUM` to choose a
  browser executable locally. Chrome Headless Shell 159.0.8154.112
  reported Google SwiftShader for compute. The [Worker replay](../window/README.md#worker-graphics)
  compares every channel after forcing each provider and again after loss.
  Denying both GPU APIs selects software and preserves the first frame.
  The `wasm-browser` artifact includes `headless.rgba` (40×30 then 96×64,
  29,376 bytes, SHA-256 `2e62e7af8ef4686d2d6955517342cc9f0ce184f05c948c3f458b8fc8287410f8`)
  and `providers.rgba` (the same pair three times in WebGPU, WebGL 2,
  Canvas order). Set `LANDIN_CAPTURE_DIR=frames` to retain both in
  the `frames` directory under the directory where you ran the script.
* The [quad](#reproduce) gives process RSS and elapsed time. The
  [surfaces](#native-surfaces) report adapter names and pixel tolerances.
  The [vector](#windowless-compute) and [product and resize](#matrix-products-and-image-resizing)
  tables separate transfers from execution and give the error bounds.
  Only the Apple runs establish GPU acceleration. The direct
  [Metal peer](#direct-metal-buffer-exchange) on macOS 26.6.2 (25G83)
  took 0.42 s from launch to exit with 13,238,272 bytes peak RSS in one
  run. The first Darwin debug host shard links it and runs it when a
  device exists. Exit 77 reports no device and counts as build only.
* The [display measurements](../../docs/library.md#coredisplay) separate
  RAM, stack, flash and transferred bytes. The [RP2040 record](../../environments/boards/rp2040/ram-record.json)
  covers the same eight grayscale bytes sent by CPU and DMA over UART.
  This measures transfer assistance only. The Linux compiler, portable
  programs and all six emulated display images built without GPU libraries.

## Device and ownership

The application opens a device and supplies it to the operations in
[api](api/api.ldn). The provider reports the features it exposes, which
can be narrower than the adapter's. Query `draw_limits` for RGBA8, texture
side and buffer bytes, `present_limits` for surfaces and frames in flight,
and `compute_limits` for dispatch and group count. The offscreen trial offers
only the fixed drawing profile below. The fake independently advertises
seven compute groups and no presentation.

Give each device one zeroed job slot and serialize access. Copies share
the slot. The caller owns the job's resources as a group and keeps the
device and slot alive through release.

1. `acquire` checks the profile before allocating a 2×2 source texture,
   a 4×4 render target and a 1,024-byte staging buffer. On `unsupported`
   or `limit` the caller can take its software path.
2. `upload` copies 16 tightly packed RGBA8 bytes. The caller may reuse the
   input immediately. `submit` draws a four-vertex triangle strip and
   copies the target into the buffer with a 256-byte row pitch.
3. While pending, release, upload and read return `busy`. `wait` blocks
   until the map completes. `read` copies four unpadded rows into 64 caller
   bytes. The [native test](native/main.ldn) compares every channel with
   the source texel at half the destination coordinates, including RGB
   under zero alpha.
4. After a successful `acquire`, call `release` once the job completes or
   reports `lost`. This drops both textures and the buffer. If allocation
   itself fails, `acquire` returns `lost` after cleaning up partial resources.
   Skip `release` in that case. Loss retires the device. Close it and use a
   new device and slot to retry.

The bridge assumes the pinned native implementation completes adapter and
device requests inline. It treats device errors, missing handles, a failed
map or an unavailable mapped range as loss. The [fake](fake/main.ldn)
injects failures at allocation, upload, submission, completion and readback
and checks the order of calls, including release through another copy.

## Reproduce

From the repository root with `refine` on PATH, run `examples/gpu/run.sh`
for the fake alone. For both tests, install GCC, Python 3, a Vulkan loader
and a driver. Extract the Linux x86-64 wheel for Python package
`wgpu==0.28.1` (SHA-256
`1ec39c34d0f13a6687a4c4ba3f6fbba07f791cb6746ed6bfad0b118ff2f7d0f3`).
It supplies wgpu-native 27.0.2.0. No Python bindings run in the test.
The runner enters `examples/gpu/native/` before launching the executable,
which opens `quad.wgsl` relative to its working directory.

```sh
python3 -m zipfile -e wgpu-0.28.1-py3-none-manylinux_2_28_x86_64.whl /tmp/quad-deps
examples/gpu/run.sh /tmp/quad-deps/wgpu/resources
```

For the software run, set `VK_DRIVER_FILES` to Mesa's
`lvp_icd.x86_64.json` and put the directory containing `libvulkan.so.1`
on `LD_LIBRARY_PATH` if outside the loader search path.

With Mesa 26.1.8 llvmpipe (LLVM 21.1.8, 256 bits) and Vulkan loader
1.4.341.0, all five fresh processes matched. Median launch through exit
was **122.8 ms** (121.0–126.7 ms), including device creation, shader
compilation, readback and cleanup. Median peak process RSS was **62,724
KiB** (62,408–62,996 KiB). The runner disables Mesa's disk shader cache
and leaves the OS page cache alone. RSS includes shared mappings and
driver memory visible to the process. It does not measure video memory.

## Native surfaces

[The Landin frame](surface/main.ldn) draws the [window tile](../window/scene/scene.ldn)
centred to sample its 4×4 texture, then draws it at (4, 10) for the
software reference. The corners are transparent. Coloured cells blend
at alpha 128 over opaque RGB (18, 26, 42). The [shader](surface/tile.wgsl)
skips the twelve columns and six rows outside the top left. A scissor
ends the draw at (20, 26). After the first presentation the window grows
from 160×96 to 209×128 and the same texture receives the pressed tile.

The [bridge](native/bridge.c) draws each frame twice with one pipeline,
once into the surface and once into a readable image of the same format.
It checks presentation status and compares every offscreen pixel after
removing row padding and accounting for BGRA order. RGB may differ by
one byte level for rounding. Alpha must match exactly. This checks the
render pass up to presentation. It does not sample the desktop compositor.

Use the platform wheel for `wgpu==0.28.1` as above. With `refine` on PATH,
run from the checkout root. Linux needs X11 headers, a display (Xvfb works)
and a Vulkan driver or EGL. macOS uses AppKit and a Metal layer. The runner
links the wheel library under the name its loader expects.

```sh
examples/gpu/surface/run.sh /path/to/wgpu/resources
examples/gpu/surface/run.sh /path/to/wgpu/resources gles
```

The second command selects the GL backend on Linux. For a missing-driver
test set `VK_DRIVER_FILES=/nonexistent.json` on the first command. Expect
exit 3 with a provider diagnostic. The bridge checks for adapters before
creating a surface because the native library can abort at that step
without a driver.

For Windows x86-64, emit the same frame on Linux. Copy `frame.s`,
`native/bridge.c`, `surface/window.c`, `surface/tile.wgsl` and the Windows
wheel's headers and DLL into one directory. Build there with LLVM-MinGW
and run on an interactive Windows desktop. An SSH service window station
cannot host the swap chain. Use the DLL's embedded import name.

```sh
refine compile --library=. --root=. --target=windows-x86-64 --emit=asm examples/gpu/surface/main.ldn -o frame.s
```

```bat
copy wgpu_native-release.dll wgpu_native.dll
clang -Wall -Werror -I. bridge.c window.c frame.s wgpu_native.dll -luser32 -o tile.exe
tile.exe
tile.exe vulkan
```

### Results

Both sizes matched exactly on each successful path with external WGSL
(`tile.wgsl`) and wgpu-native 27.0.2.0.

| System | Reported API | Adapter | Execution |
|---|---|---|---|
| macOS arm64 | Metal | Apple M1 Pro | GPU |
| Linux x86-64, Xvfb | Vulkan | llvmpipe (LLVM 21.1.8, 256 bits) | software |
| Linux x86-64, Xvfb | OpenGL | llvmpipe (LLVM 21.1.8, 256 bits) | software |
| Windows 11 x86-64 | Direct3D 12 | Microsoft Basic Render Driver | software |

Windows Vulkan and Linux with a missing Vulkan driver returned exit 3.
The FreeBSD x86-64 cross build compiled the Xlib adapter and frame but
could not link against the base sysroot, which lacks X11 and wgpu-native.

## Windowless compute

The [Landin module](compute/compute.ldn) describes a one-dimensional
dispatch with a single storage binding. It needs no surface or window.
Call `compute.cpu` directly for CPU execution. For device execution, open
one device and keep its queue, buffers and pipelines together. The
[native runner](compute/native/run.c) requests Metal on macOS and Vulkan
on Linux. The [browser provider](compute/browser/compute.mjs) takes a
device from the caller. The examples report the selected adapter, which
can be software. A failed operation ends the run. Neither provider retries
on a different device or invokes the CPU implementation for you.

The [trial](compute/trial/trial.ldn) uses the same Landin code in native
assembly and WebAssembly. Word zero holds the sum, initially zero. The
remaining words hold the vector. Both [WGSL kernels](compute/vector.wgsl)
use 64 lanes and guard the final group against the bound array length.
The first replaces each unsigned word with `3*x + 1`. The second adds the
results into the sum. Arithmetic wraps modulo 2³².

1. Supply the device's maximum X group count, the smaller of its X width
   and invocation limits, and the available storage words including the
   sum. The pipeline entry indexes the host's pipeline table from one.
   Match its width to the external kernel.
2. Call `dispatch` with the vector count. A zero entry refuses the request
   before submission. A valid entry with zero groups skips the kernel,
   leaving only the sum to transfer.
3. Issue `upload`, `wait`, both dispatches, `wait` and `read` in order.
   Each command occupies two words, entry and group count. The two
   submissions share the same allocation. Queue order makes the transform
   visible to the reduction. Keep that allocation for further calls until
   you need a host copy. Readback waits for the staging map before copying.
   Release the buffer after use. The trial serializes calls and reserves
   room for 131 elements.

Run from the root with `refine` on PATH. The native command uses the
platform wheel and driver described above. The browser command needs
Python 3 and Chromium on PATH and explicitly selects SwiftShader.

```sh
examples/gpu/compute/run.sh /path/to/wgpu/resources
examples/gpu/compute/run.sh --browser
```

All three runs matched the CPU for every element and for sums 0, 4,
6,304, 6,500 and 26,069 at lengths 0, 1, 64, 65 and 131. Each rejected
65 elements with a one-group limit, a 63-lane limit or just 65 storage
words. The browser also refused one group above the device limit.

These are single observations for 131 elements in milliseconds. Upload
includes flushing queued writes. Execution includes encoding, submission
and waiting for both dispatches. Readback includes the staging copy and
map. These host intervals exclude pipeline setup and CPU comparison.
They measure queue latency as well as device work.

| Adapter | Upload | Execute | Read |
|---|---:|---:|---:|
| Apple M1 Pro, Metal | 1.723 | 1.827 | 1.339 |
| llvmpipe, Vulkan (software) | 0.034 | 0.317 | 0.054 |
| Chromium SwiftShader, WebGPU (software) | 0.120 | 2.280 | 0.185 |

## Matrix products and image resizing

Keep using the CPU for a single small job. To try the optional native
kernels, run this from the repository root with the same platform wheel
and `refine` on PATH as for windowless compute.

```sh
examples/gpu/compute/run.sh --ops /path/to/wgpu/resources
```

The [Landin planner](compute/ops/ops.ldn) checks the layout, storage
capacity and group limits before the [native provider](compute/ops/native/ops.c)
submits work. To use it with your own data, link the same sources as
[run.sh](compute/run.sh), replacing the trial's `run.c` with your caller.
Make [ops.wgsl](compute/ops/ops.wgsl) available in the working directory.
Call `gpu_execute(data, count, 0, NULL)` and check for a return value of
one before reading the result. A failure leaves recovery to the caller.
The provider opens Metal on macOS or Vulkan on Linux for each call.

Supply exactly `count` little-endian 32-bit words. Start with eight
unsigned words in the order below. Append each array in row-major order,
including padding after the last row. Initialize the whole buffer before
upload. The output follows the inputs and only its active cells change.

| Operation | Header | Arrays in order |
|---|---|---|
| Product | `1, M, N, K, 0, a, b, c` | M rows of a words, K rows of b words, M rows of c words |
| Resize | `2, H, W, w, h, a, 0, c` | h rows of a pixels, H rows of c pixels |

Dimensions and strides are at most 32,767. Each stride must cover its
active row. Dimensions are positive except that K may be zero, giving a
zero matrix. The device must support the whole binding, 64 lanes and
enough X groups for one lane per output cell.

* Multiply M × K by K × N. Store IEEE binary32 bits in each word. Each
  lane accumulates a dot product in binary32 in increasing K order.
  Each operand, product and partial sum must be a normal binary32
  number or zero. A device may flush subnormal inputs to zero even
  when their product would be normal. The caller checks this range.
  Contraction and rounding can change the low bits.
* Resize w × h to W × H, top row first, one RGBA8 pixel per word.
  As in `core/pixels.resize`, sample the source pixel containing the
  mapped output centre. Ties go right and down. Copy all four bytes
  without blending or colour conversion.

### Measurements

On Metal (Apple M1 Pro) and Vulkan (software llvmpipe), the first and
last results agreed byte for byte, including untouched inputs and padding.
The trial checks every product cell against a binary64 dot product.
The absolute tolerance is (K + 1) × 2⁻²³ times the sum of absolute products.
The largest observed error was below 0.00001252. A separate binary64 coordinate
calculation matched every pixel. Cases include a zero inner dimension,
a 2 × 2 to 1 × 1 tie, a one-pixel source, odd reductions and enlargement.
A separate single call multiplies the smallest positive normal binary32
number (2⁻¹²⁶) by 2¹²⁶ and requires exactly one. The planner refuses
malformed headers, a short binding and an excessive group count.

Single observations in milliseconds on the M1 Pro follow. Setup includes
opening the device, building the pipeline and allocating buffers. Total
runs from setup through the first readback of the entire binding, excluding
teardown and verification. Driver caches may persist across calls.
Resident is the mean of ten more submissions with one final wait, using
the same buffers without transfers. CPU times cover one optimized C
loop (`clang -O3`, row updates for multiplication), excluding allocation.
These figures compare the trial implementations, without a tuned BLAS.

| Work | CPU | Setup | Upload | First dispatch | Read | Total | Resident |
|---|---:|---:|---:|---:|---:|---:|---:|
| 3 × 7 by 7 × 5 | 0.001 | 36.046 | 1.777 | 2.348 | 1.593 | 41.764 | 0.246 |
| 257 × 255 by 255 × 259 | 3.055 | 1.531 | 1.719 | 3.146 | 1.651 | 8.047 | 1.076 |
| 11 × 7 to 5 × 3 | <0.001 | 1.293 | 1.548 | 1.617 | 1.542 | 6.000 | 0.212 |
| 1279 × 719 to 1921 × 1081 | 1.991 | 1.384 | 3.643 | 1.642 | 2.605 | 9.274 | 0.712 |

The CPU won every single call and both small resident comparisons.
With data already resident, the larger product and resize each took
about a third of the CPU time per dispatch. On llvmpipe even the larger
resident product took 7.678 ms against 2.165 ms on its host CPU.

## Direct Metal buffer exchange

On Apple silicon, run `./examples/gpu/metal/run.sh` from the repository root
with `refine` and Apple clang on PATH. The optional [Metal binding](metal/metal.ldn)
uses a blit encoder to fill a byte range of an existing Metal buffer.
It links Foundation and Metal directly. Neither the portable API nor
`./examples/gpu/run.sh` without arguments needs these frameworks or wgpu-native.

1. Give `acquire` the address of a zeroed `metal.slot` and the addresses of
   a live `MTLCommandQueue` and `MTLBuffer` in this process. Keep the queue
   alive through release. Use the same slot by address throughout, never
   copy it or edit its fields, and serialize all access. The two objects
   must have the same Metal device. A mismatch returns `wrong_device`.
   Only shared storage is supported. Private storage returns `unsupported`.
2. On `ok` the slot owns one additional buffer reference. The importer can
   drop its original reference. Refusal transfers nothing. Finish prior
   work on the buffer before handing it over.
3. Call `fill` with a byte offset, byte count and byte value. The range
   must be nonempty, in bounds and aligned to four bytes at both ends.
   The call waits for completion. On `ok` the peer can read the bytes
   immediately. On `failed` discard the result and release the slot.
4. `borrow` exports the same buffer address without a retain. Finish using
   it before `release`, which clears the slot and drops its reference.
   A second release or fill on an empty slot returns `invalid_state`.
   Borrowing from an empty slot returns zero.

The [native peer](metal/peer.m) on an Apple M1 Pro dropped its reference
before the fill. It read back 56 bytes of value 165 and four unchanged
bytes on each side, then checked that its weak reference cleared.
The [trial](metal/trial/main.ldn) also refused a second acquisition, an
out-of-bounds fill, use after release and a second release. It tested
private storage on the GPU and used a queue double to supply a different
device identity on this single-GPU machine.
