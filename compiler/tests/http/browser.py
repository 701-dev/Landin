"""Run with the compiled browser.ldn peer and a Firefox executable."""
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading

PAGE = b"""<!doctype html><script>
const ws = new WebSocket("ws://" + location.host + "/socket");
let received = false;
ws.onmessage = e => received = e.data === "hello";
ws.onopen = () => ws.send("a".repeat(32768));
ws.onclose = e => {
  if (!received || !e.wasClean) return;
  const source = new EventSource("/events");
  const events = [];
  source.onmessage = e => {
    events.push(e.lastEventId, e.data);
    if (events.length === 4) {
      source.close();
      if (JSON.stringify(events) === JSON.stringify(["41","first","42","next\\nline"]))
        fetch("/pass");
    }
  };
};
</script>"""
done = threading.Event()
results = []


class Request(socketserver.BaseRequestHandler):
    def handle(self):
        conn = self.request
        conn.settimeout(12)
        # Peek only to route the test page. Landin reads the whole request.
        prefix = conn.recv(32, socket.MSG_PEEK)
        if not prefix:
            return
        path = prefix.split()[1]
        if path in (b"/socket", b"/events"):
            conn.setblocking(True)
            result = subprocess.run([sys.argv[1]], stdin=conn, stdout=conn, timeout=15)
            results.append((path, result.returncode))
            print(results[-1], flush=True)
            return
        page = PAGE if path == b"/" else b""
        with conn.makefile("rb") as request:
            while request.readline() not in (b"\r\n", b""):
                pass
        conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nConnection: close\r\n\r\n" + page)
        if path == b"/pass":
            done.set()


with tempfile.TemporaryDirectory() as profile, socketserver.ThreadingTCPServer(
    ("127.0.0.1", 0), Request
) as server:
    threading.Thread(target=server.serve_forever, daemon=True).start()
    browser = subprocess.Popen([sys.argv[2], "-headless", "-no-remote", "-profile", profile,
                                f"http://127.0.0.1:{server.server_address[1]}/"])
    try:
        if not done.wait(25):
            raise SystemExit("browser exchange timed out")
    finally:
        browser.terminate()
        browser.wait(timeout=10)
        server.shutdown()
if sorted(results) != [(b"/events", 0), (b"/events", 0), (b"/socket", 0)]:
    raise SystemExit(f"unexpected peer exits: {results}")
print("Firefox WebSocket and EventSource passed")
