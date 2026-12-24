"""Compare the three Worker paths with the native scene in headless Chromium."""
import http.server
import os
from pathlib import Path
import subprocess
import tempfile
import threading


class Capture(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        super().end_headers()

    def do_POST(self):
        self.server.result = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(204)
        self.end_headers()
        self.server.done.set()


with tempfile.TemporaryDirectory() as profile, http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), Capture) as server:
    server.done = threading.Event()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/graphics.html?test"
    browser = subprocess.Popen([
        os.environ.get("CHROMIUM", "chromium"), "--headless", "--no-first-run", "--enable-unsafe-webgpu",
        "--enable-features=Vulkan", "--use-vulkan=swiftshader", "--disable-vulkan-surface",
        "--enable-unsafe-swiftshader", "--use-angle=swiftshader",
        "--user-data-dir=" + profile, url])
    try:
        if not server.done.wait(45):
            raise SystemExit("Chromium graphics timeout")
        reference = Path("reference").read_bytes()
        if directory := os.environ.get("LANDIN_CAPTURE_DIR"):
            output = Path(directory)
            output.mkdir(parents=True, exist_ok=True)
            (output / "headless.rgba").write_bytes(reference)
            (output / "providers.rgba").write_bytes(server.result)
        expected = reference * 3
        if len(server.result) != len(expected):
            raise SystemExit(f"unexpected graphics result: {server.result[:500]!r}")
        for offset, (got, want) in enumerate(zip(server.result, expected)):
            if got != want:
                raise SystemExit(f"graphics byte {offset}: expected {want}, got {got}")
        print("WebGPU, WebGL 2 and software captures match headless before and after loss")
    finally:
        browser.terminate()
        browser.wait()
        server.shutdown()
