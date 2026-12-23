# A clipped tile in a window

Move the pointer to slide a tile across the edge. Press to brighten it,
scroll to offset it and type to change its colour. The background follows
focus. Resize the window or move between screens to change the backing
image. The example reserves 16 MiB for pixels. Above 4,194,304 pixels
it skips frames until the image fits again.

Run from the checkout root with `refine` on PATH. The headless build
needs a C compiler and no window or GPU library. On macOS the script
also builds the AppKit demo and compares both loop modes. Add
`--browser` to test both modes in headless Firefox with Python 3.

```sh
./examples/window/test.sh --browser
```

[The portable scene](scene/scene.ldn) consumes [events](../../docs/library.md#corewindow)
and draws into a supplied slice. [The bridge](bridge/bridge.ldn) owns
one scene and image. Each call accepts four signed 32-bit words. A
nonzero event kind delivers input and returns one on success. A zero
kind draws and returns the pixel address, valid until the next draw.
Zero as a result means failure. The first call to the Wasm entry returns
the address of its four-word input buffer.

## AppKit

```sh
refine compile --library=. --root=. --emit=asm examples/window/native/main.ldn -o scene.s
clang -fobjc-arc -framework AppKit -framework QuartzCore -Iruntime/window \
    runtime/window/appkit.m examples/window/native/demo.m scene.s -o tile
./tile
```

Install [LandinView](../../runtime/window/appkit.h) in your own NSWindow.
The view's `window` gives you the native handle. The example intercepts
an application-defined event in the window's `sendEvent:`. Set `input`
and `draw` before attaching the view. A step drains pending events,
calls your painter once and copies its bytes into the layer. Call
`step` from your loop or schedule it in the main queue from `wake`.
Call `requestRedraw` from another thread to enqueue a redraw on the
main queue. AppKit supplies hardware key codes and commits through
`insertText:`.

## Browser

```sh
mkdir -p web
refine compile --library=. --root=. --target=wasm32 examples/window/browser/main.ldn -o web/scene.wasm
cp examples/window/browser/index.html runtime/window/canvas.mjs web/
python3 -m http.server --bind 127.0.0.1 --directory web
```

Open `http://127.0.0.1:8000/`. Pass a focusable canvas with
an explicit CSS size to [adopt](../../runtime/window/canvas.mjs).
Attach additional DOM listeners to the returned `canvas`. Focus moves
to the provider's editable `editor` textarea for native keyboard input.
Listen there for key and composition events. The provider sends browser
key codes separately from committed text, including AltGr and Option
characters. Closing the provider removes the textarea. A wheel line counts as 16 points and a page as the canvas height.

The default animation frame callback runs `step`. With `automatic: false`,
use `wake` to schedule your own step. The painter returns a
`Uint8ClampedArray` of exactly four bytes per backing pixel or null to
skip the frame. Transfer `port` to a Worker and post a message to request
a redraw. Call `close()` to detach the provider.

## Worker graphics

Run `./examples/window/test.sh --graphics` with Python 3 and Chromium
on PATH. The test uses SwiftShader and a temporary loopback server.
It forces WebGPU, WebGL 2 and Canvas 2D in turn. Each receives the
same [input replay](replay.txt), including the change from 40 × 30
to 96 × 64. The test compares every displayed byte with the native
scene, destroys the WebGPU device, loses the WebGL context and
simulates a Canvas 2D loss event. Each replacement must repaint the
last frame before receiving further input. The test also denies the
APIs in order to check automatic selection.

To try the interactive [Worker page](browser/graphics.html), serve
the following directory with the [browser target's isolation
headers](../../docs/refine.md#browser-webassembly) and open
`graphics.html` on localhost or HTTPS.

```sh
mkdir -p web
refine compile --library=. --root=. --target=wasm32-browser examples/window/browser/main.ldn -o web/worker.wasm
cp examples/window/browser/graphics.html runtime/window/canvas.mjs runtime/browser/*.mjs runtime/browser/window.wgsl web/
```

Await [connect](../../runtime/browser/graphics.mjs) with the module
bytes and canvas. It tries WebGPU, WebGL 2 and software in order.
Pass `{path: 'webgl2'}`, `{path: 'webgpu'}` or `{path: 'software'}`
to require one. The optional `onReady` callback receives the provider
on setup and replacement. Call `compute()` to borrow the current
WebGPU device. It throws `NotSupportedError` on the other paths and
during recovery.

Pass a batch of four-word events to `frame(events)` and await it
before sending another. The Worker runs the Landin scene and transfers
a snapshot of its opaque RGBA8 pixels. The GPU paths draw a textured
quad at pixel size. All three copy to the caller's 2D canvas.
An invalid extent or a frame beyond the GPU's size limit returns false
and discards the saved frame. Send a smaller resize to resume drawing. Await
`close()` to release the provider and stop the Worker.
