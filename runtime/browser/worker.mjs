// One instance per Worker. Only landin.switch selects another Wasm stack.
// Waiting for I/O, a timer, admission or a join returns to the event loop.
const port = typeof process !== 'undefined' && process.versions?.node
    ? (await import('node:worker_threads')).parentPort : globalThis;
const send = (message, transfer = []) => port.postMessage(message, transfer);
let launch, reply, supply, stopped = false;

function fatal(error) {
    if (stopped) return;
    stopped = true;
    send({kind: 'fatal', message: error?.stack || String(error)});
}

function request(message) {
    if (reply) throw Error('overlapping requests on one Wasm Worker');
    return new Promise(resolve => {
        reply = resolve;
        send(message);
    });
}

function boot({module, memory, stdin, inputState, epoch, surface}) {
    supply = bytes => { stdin = bytes; };
    const waiting = new Map();
    const dispatch = new MessageChannel();
    let exports, enter, main, finishing = false;
    function done(status) {
        stopped = true;
        send({kind: 'done', status});
    }

    dispatch.port1.onmessage = ({data: destination}) => {
        if (stopped) return;
        try {
            const parked = waiting.get(destination);
            if (parked) {
                waiting.delete(destination);
                exports.sp.value = parked.sp;
                exports.limit.value = parked.limit;
                parked.resume();
            } else {
                // enter installs the prepared context's SP and limit. Its
                // entry must leave through a terminal switch.
                Promise.resolve(enter(destination)).then(
                    () => fatal(Error('prepared stack entry returned')), fatal);
            }
        } catch (error) { fatal(error); }
    };

    // A provider can discard a parked stack without resuming it. The
    // next preparation owns the whole checked slice, including any old
    // SP below its new entry record. Keep the exclusive end in JS number
    // arithmetic so a slice ending at 4 GiB does not wrap.
    function prepare(base, length) {
        const low = base >>> 0;
        const end = low + (length >>> 0);
        for (const sp of waiting.keys()) {
            if (low <= sp && sp < end) waiting.delete(sp);
        }
    }

    function switchStack(from, to) {
        from >>>= 0;
        to >>>= 0;
        if (finishing) {
            finishing = false;
            if (to === 0) done(0);
            else dispatch.port2.postMessage(to);
            // No resolver is retained. The dead continuation can never run
            // against memory subsequently recycled for another task.
            return new Promise(() => {});
        }
        if (!to || waiting.has(from) || from !== (exports.sp.value >>> 0))
            throw Error('invalid Wasm stack switch');
        return new Promise(resume => {
            waiting.set(from, {sp: from, limit: exports.limit.value, resume});
            dispatch.port2.postMessage(to);
        });
    }

    // Wasm offsets and counts arrive as signed i32. Test the unsigned sum
    // in JS number arithmetic before constructing a view. Fetch the current
    // memory buffer on every call, including after any suspension.
    function range(offset, length) {
        offset >>>= 0;
        length >>>= 0;
        const buffer = memory.buffer;
        if (offset + length > buffer.byteLength) return null;
        return new Uint8Array(buffer, offset, length);
    }

    function tryRead(handle, offset, length) {
        const dest = range(offset, length);
        if (handle !== 0 || !dest) return -1;
        if (!dest.length) return 0;
        if (stdin === null) return -2;
        if (stdin === false) return -1;
        for (;;) {
            const start = Atomics.load(inputState, 0);
            const end = Math.min(start + dest.length, stdin.length);
            if (Atomics.compareExchange(inputState, 0, start, end) === start) {
                dest.set(stdin.subarray(start, end));
                return end - start;
            }
        }
    }

    async function read(handle, offset, length) {
        if (handle !== 0 || !range(offset, length)) return -1;
        if (!(length >>> 0)) return 0;
        await request({kind: 'input'});
        return tryRead(handle, offset, length);
    }

    function write(handle, offset, length) {
        const source = range(offset, length);
        if ((handle !== 1 && handle !== 2) || !source) return -1;
        const bytes = source.slice();
        send({kind: 'write', handle, bytes}, [bytes.buffer]);
        return length >>> 0;
    }

    function now(offset) {
        const dest = range(offset, 8);
        if (!dest || offset % 8) return -1;
        const elapsed = (performance.timeOrigin - epoch) + performance.now();
        const ns = Math.floor(Math.max(0, elapsed) * 1e6);
        new DataView(dest.buffer, dest.byteOffset, 8).setBigUint64(0, BigInt(ns), true);
        return 0;
    }

    async function delay(ms) {
        // Both hosts limit an individual timer to a signed 32-bit count.
        let remaining = ms >>> 0;
        do {
            const part = Math.min(remaining, 0x7fffffff);
            await new Promise(resolve => setTimeout(resolve, part));
            remaining -= part;
        } while (remaining);
        return 0;
    }

    const asyncImports = {
        switch: switchStack, read, delay,
        start: prepared => request({kind: 'start', prepared: prepared >>> 0}),
        join: id => request({kind: 'join', id: id >>> 0}),
    };
    const landin = {
        memory, prepare, write, now, try_read: tryRead,
        finish() { finishing = true; return 0; },
    };
    let usesJSPI = false;
    for (const {module: namespace, name} of WebAssembly.Module.imports(module)) {
        if (namespace !== 'landin' || !Object.hasOwn(asyncImports, name)) continue;
        if (typeof WebAssembly.Suspending !== 'function' ||
            typeof WebAssembly.promising !== 'function')
            throw Error('landin.' + name + ' requires WebAssembly.Suspending and WebAssembly.promising');
        usesJSPI = true;
        landin[name] = new WebAssembly.Suspending(asyncImports[name]);
    }
    const instance = new WebAssembly.Instance(module, {landin});
    exports = instance.exports;
    enter = usesJSPI ? WebAssembly.promising(exports.enter) : exports.enter;
    main = usesJSPI ? WebAssembly.promising(exports.landin_main) : exports.landin_main;
    launch = ({prepared, tls}) => {
        if (prepared === null) {
            exports.init();
            if (surface) serve(surface, main, memory).then(done, fatal);
            else Promise.resolve(main()).then(done, fatal);
        } else {
            if (tls.recycled)
                new Uint8Array(memory.buffer, tls.base, exports.tls_size.value >>> 0).fill(0);
            exports.tls.value = tls.base;
            dispatch.port2.postMessage(prepared);
        }
    };
    send({kind: 'ready', tlsSize: exports.tls_size.value >>> 0});
}

port.onmessage = ({data}) => {
    if (stopped) return;
    try {
        switch (data.kind) {
            case 'boot': boot(data); break;
            case 'stdin': supply(data.bytes); break;
            case 'launch': launch(data); break;
            case 'reply': {
                const resolve = reply;
                reply = null;
                resolve(data.value);
                break;
            }
            default: throw Error('unknown supervisor message ' + data.kind);
        }
    } catch (error) { fatal(error); }
};

// The window bridge's first entry returns its four-word event slot.
// Serialize batches even when an entry suspends. Never lend shared Wasm
// storage to the presenter, which can still be drawing during the next call.
async function serve(surface, main, memory) {
    const offset = (await main()) >>> 0;
    let width = 0, height = 0;
    async function dispatch(event) {
        new Int32Array(memory.buffer, offset, 4).set(event);
        return (await main()) >>> 0;
    }
    return new Promise((resolve, reject) => {
        let tail = Promise.resolve();
        surface.onmessage = ({data}) => {
            tail = tail.then(async () => {
                if (data === null) {
                    surface.close();
                    resolve(0);
                    return;
                }
                for (const event of data) {
                    const ok = await dispatch(event);
                    if (event[0] === 1) {
                        width = ok ? event[1] : 0;
                        height = ok ? event[2] : 0;
                    } else if (!ok) throw Error('invalid window input');
                }
                const address = width && height && await dispatch([0, 0, 0, 0]);
                if (!address) return surface.postMessage(null);
                const pixels = new Uint8ClampedArray(memory.buffer, address, width * height * 4).slice();
                surface.postMessage({width, height, pixels}, [pixels.buffer]);
            }).catch(reject);
        };
    });
}
