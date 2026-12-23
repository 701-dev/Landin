"""Run both loop modes with a fresh Firefox profile and compare canvas readback."""
import http.server
from pathlib import Path
import subprocess
import sys
import tempfile
import time


class Capture(http.server.SimpleHTTPRequestHandler):
    def do_POST(self):
        self.server.captures = self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(204)
        self.end_headers()


expected = Path(sys.argv[1]).read_bytes()
with tempfile.TemporaryDirectory() as profile, http.server.HTTPServer(("127.0.0.1", 0), Capture) as server:
    server.timeout = 1
    server.captures = None
    url = f"http://127.0.0.1:{server.server_port}/?test"
    browser = subprocess.Popen(["firefox", "--headless", "--no-remote", "--profile", profile, url])
    try:
        deadline = time.monotonic() + 30
        while server.captures is None and time.monotonic() < deadline and browser.poll() is None:
            server.handle_request()
        if server.captures != expected * 2:
            raise SystemExit("missing or different browser captures")
        print("Canvas caller and animation frame captures match headless")
    finally:
        browser.terminate()
        browser.wait()
