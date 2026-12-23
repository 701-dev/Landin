# Native GPU examples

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
