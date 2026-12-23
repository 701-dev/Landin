# Offscreen GPU trial

Use **wgpu-native through C** for the first native provider. The quad needs
one shared library (9,824,160 bytes here) beside the system Vulkan loader
and driver. The distribution includes matching C headers. It accepts
[external WGSL](native/quad.wgsl) directly, so the application needs
neither a shader build step nor a Rust toolchain. The trial found no
missing operation or packaging obstacle. The memory figure below includes
a software renderer and its compiler, and we have no smaller native memory
budget to meet here. Those results gave us no reason to add a parallel
direct Vulkan binding for this workload.

The tested target is Linux x86-64 with glibc and Vulkan. The bridge asks
for Vulkan explicitly. This result establishes no hardware acceleration,
window support, other OS or browser support. The Landin interface and fake
have no native graphics dependency. Keep the provider optional so a caller
can use `core/graphics` without shipping it.

## Device and ownership

The application opens a device and supplies it to the operations in
[api](api/api.ldn). The provider reports the features it exposes, which
can be narrower than the adapter's. Query `draw_limits` for RGBA8, texture
side and buffer bytes, `present_limits` for surfaces and frames in flight,
and `compute_limits` for dispatch and group count. The native trial offers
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
4. `release` drops both textures and the buffer, including after a failed
   wait. Loss retires the device. Close it and use a new device and slot
   to retry. The [fake](fake/main.ldn) checks the sequence of provider
   calls, including a refused release through another copy and cleanup
   after loss.

The bridge assumes the pinned native implementation completes adapter and
device requests inline. A failed map counts as loss. Only the fake injects
loss. The trial uses the native library's default error handling for shader
validation and allocation failures, which can terminate the process.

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
