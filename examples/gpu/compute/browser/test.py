"""Exercise the compute example in Chromium with SwiftShader."""
import http.server
import os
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
    url = f"http://127.0.0.1:{server.server_port}/index.html?test"
    browser = subprocess.Popen([
        os.environ.get("CHROMIUM", "chromium"), "--headless", "--no-first-run", "--enable-unsafe-webgpu",
        "--enable-features=Vulkan", "--use-vulkan=swiftshader", "--disable-vulkan-surface",
        "--enable-unsafe-swiftshader", "--use-angle=swiftshader",
        "--user-data-dir=" + profile, url])
    try:
        if not server.done.wait(45):
            raise SystemExit("Chromium compute timeout")
        print(server.result.decode())
        if not server.result.endswith(b"\nPASS"):
            raise SystemExit(1)
    finally:
        browser.terminate()
        browser.wait()
        server.shutdown()
