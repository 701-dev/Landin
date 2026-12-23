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
