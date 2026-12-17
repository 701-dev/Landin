"""Run with wasmtime 51.0.0. See ../wasm-design.md."""
import ctypes as c
import json
import subprocess
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter as clock

import wasmtime as w
from wasmtime import _ffi as api

# Each participant calls park N times, keeping a Wasm frame live across it.
N = 10000
fibres = w.wat2wasm(f"""
(module
 (import "h" "park" (func $park))
 (func $step (param i32) (result i32)
   call $park local.get 0 i32.const 1 i32.sub)
 (func (export "run") (local $n i32)
   i32.const {N} local.set $n
   loop $again
     local.get $n call $step local.tee $n br_if $again
   end))
""")
# Alternating turns. Recheck after wake or value mismatch. Fail on timeout.
threads = w.wat2wasm(f"""
(module
 (import "h" "memory" (memory 1 1 shared))
 (func (export "run") (param $me i32) (local $n i32)
   i32.const {N} local.set $n
   loop $again
     block $ready
       loop $wait
         i32.const 0 i32.atomic.load local.get $me i32.eq br_if $ready
         i32.const 0 local.get $me i32.const 1 i32.xor i64.const 2000000000
         memory.atomic.wait32 i32.const 2 i32.eq if unreachable end
         br $wait
       end
     end
     i32.const 0 local.get $me i32.const 1 i32.xor i32.atomic.store
     i32.const 0 i32.const 1 memory.atomic.notify drop
     local.get $n i32.const 1 i32.sub local.tee $n br_if $again
   end))
""")


def checked(error):
    if error:
        raise w.WasmtimeError._from_ptr(error)


@api.wasmtime_func_async_callback_t
def park(env, caller, args, nargs, results, nresults, trap, continuation):
    continuation.contents.callback = poll
    continuation.contents.env = env
    waiting.add(env)


waiting = set()


@api.wasmtime_func_async_continuation_callback_t
def poll(env):
    if env in waiting:
        waiting.remove(env)
        return False
    return True


def fibre(engine, module, index):
    linker = w.Linker(engine)
    store = w.Store(engine)
    signature = w.FuncType([], [])
    checked(api.wasmtime_linker_define_async_func(
        linker.ptr(), b'h', 1, b'park', 4, signature.ptr(), park, index,
        c.CFUNCTYPE(None, c.c_void_p)()))
    trap = c.POINTER(api.wasm_trap_t)()
    error = c.POINTER(api.wasmtime_error_t)()
    raw = api.wasmtime_instance_t()
    future = api.wasmtime_linker_instantiate_async(
        linker.ptr(), store._context(), module.ptr(), c.byref(raw),
        c.byref(trap), c.byref(error))
    assert api.wasmtime_call_future_poll(future)
    api.wasmtime_call_future_delete(future)
    checked(error)
    assert not trap
    run = w.Instance._from_raw(raw).exports(store)['run']
    future = api.wasmtime_func_call_async(
        store._context(), c.byref(run._func), None, 0, None, 0,
        c.byref(trap), c.byref(error))
    for _ in range(N):
        assert not api.wasmtime_call_future_poll(future)
        yield
    assert api.wasmtime_call_future_poll(future)
    api.wasmtime_call_future_delete(future)
    checked(error)
    assert not trap
    yield


def native():
    config = w.Config()
    config.wasm_threads = config.shared_memory = True
    engine = w.Engine(config)
    fm, tm = (w.Module(engine, b) for b in (fibres, threads))
    for _ in range(6):
        pair = [fibre(engine, fm, i) for i in (1, 2)]
        start = clock()
        for _ in range(N + 1):
            for task in pair:
                next(task)
        switch = (clock() - start) * 1e6 / (2 * N)
        mem = w.SharedMemory(engine, w.MemoryType(w.Limits(1, 1), shared=True))
        started = []
        barrier = threading.Barrier(3, action=lambda: started.append(clock()))
        done = []

        def worker(i):
            store = w.Store(engine)
            linker = w.Linker(engine)
            ext = api.wasmtime_extern_t(api.WASMTIME_EXTERN_SHAREDMEMORY,
                                        api.wasmtime_extern_union(sharedmemory=mem.ptr()))
            checked(api.wasmtime_linker_define(linker.ptr(), store._context(),
                                               b'h', 1, b'memory', 6, c.byref(ext)))
            run = linker.instantiate(store, tm).exports(store)['run']
            barrier.wait(timeout=5)
            run(store, i)
            done.append(i)

        workers = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
        start = clock()
        for t in workers:
            t.start()
        barrier.wait(timeout=5)
        go = started[0]
        for t in workers:
            t.join()
        assert sorted(done) == [0, 1] and mem.data_ptr()[0] == 0
        print(switch, (go-start)*1e3, (clock()-go)*1e6/(2*N))


def browser(binary):
    page = (f"<script>const iterations={N}, binaries={[list(fibres), list(threads)]};"
            + Path(__file__).with_name("browser.js").read_text() + "</script>")
    result = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Cross-Origin-Opener-Policy", "same-origin")
            self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
            self.end_headers()
            self.wfile.write(page.encode())

        def do_POST(self):
            result.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
            self.send_response(204)
            self.end_headers()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile, ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        server.timeout = 1
        with subprocess.Popen([binary, '--headless', '--user-data-dir=' + profile,
                               f'http://127.0.0.1:{server.server_port}/']) as process:
            try:
                deadline = clock() + 30
                while not result and process.poll() is None and clock() < deadline:
                    server.handle_request()
            finally:
                process.terminate()
                process.wait()
    assert result and isinstance(result[0], list), result
    for row in result[0]:
        print(*row)


if __name__ == '__main__':
    if not __debug__:
        sys.exit("Run without -O to check every poll")
    native()
    browser(sys.argv[1])
