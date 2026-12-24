// The supervisor owns Worker lifetimes and shared allocations. All Wasm
// entries, even the application's main, execute on dedicated Workers.
const node = typeof process !== 'undefined' && !!process.versions?.node;
const WorkerClass = node ? (await import('node:worker_threads')).Worker : globalThis.Worker;
// In Node the .mjs suffix selects modules. Inheriting a CLI caller's
// --input-type can prevent a file Worker from loading at all.
const workerOptions = node ? {execArgv: []} : {type: 'module'};
const pageSize = 65536;
const workerURL = new URL('./worker.mjs', import.meta.url);

function minimumPages(module) {
    const sections = WebAssembly.Module.customSections(module, 'landin.pages');
    if (sections.length !== 1 || sections[0].byteLength !== 4)
        throw Error('expected one four-byte landin.pages section');
    return new DataView(sections[0]).getUint32(0, true);
}

function collect(chunks) {
    const bytes = new Uint8Array(chunks.reduce((sum, chunk) => sum + chunk.length, 0));
    let offset = 0;
    for (const chunk of chunks) {
        bytes.set(chunk, offset);
        offset += chunk.length;
    }
    return bytes;
}

export async function run(bytes, {
    input = new Uint8Array(), timeoutMs, maxWorkers = Infinity,
    admitWorker = () => true, onStdout, onStderr, graphics,
} = {}) {
    if (!WorkerClass) throw Error('wasm32-browser requires Workers');
    if (!node && !globalThis.crossOriginIsolated)
        throw Error('wasm32-browser requires cross-origin isolation (COOP and COEP)');
    if (typeof SharedArrayBuffer !== 'function' || typeof Atomics !== 'object')
        throw Error('wasm32-browser requires SharedArrayBuffer and Atomics');
    function copyInput(bytes) {
        if (!(bytes instanceof Uint8Array) || bytes.length > 0xffffffff)
            throw TypeError('expected a Uint8Array of at most 4294967295 input bytes');
        const copy = new Uint8Array(new SharedArrayBuffer(bytes.length));
        copy.set(bytes);
        return copy;
    }

    // Snapshot immediate input before the first await. Pending input can
    // depend on output from the running program. A rejected read becomes
    // an ordinary I/O error, even if it rejects during compilation.
    let stdin = input instanceof Uint8Array ? copyInput(input) : null;
    const pending = stdin ? null : Promise.resolve(input).then(copyInput, () => false)
        .catch(() => false);
    const module = await WebAssembly.compile(bytes);
    const memory = new WebAssembly.Memory({
        initial: minimumPages(module), maximum: 65536, shared: true,
    });
    // All Workers draw bytes from one cursor.
    const inputState = new Uint32Array(new SharedArrayBuffer(4));
    const epoch = performance.timeOrigin + performance.now();
    const records = new Map();
    const freeTLS = [];
    const output = [];
    let nextId = 1, children = 0, closed = false, timeout;
    const available = pending?.then(checked(bytes => {
        stdin = bytes;
        for (const record of records.values()) {
            if (record.worker && !record.stopping)
                record.worker.postMessage({kind: 'stdin', bytes});
        }
    })) ?? Promise.resolve();

    // A Worker ceases all Wasm access before reporting terminal transfer.
    // Wait for Node's termination acknowledgement before releasing its TLS.
    function terminate(record) {
        if (!record.stopping) record.stopping = Promise.resolve(record.worker.terminate());
        return record.stopping;
    }

    function allocateTLS(size) {
        if (freeTLS.length) {
            return {base: freeTLS.pop(), recycled: true};
        }
        const pages = Math.ceil(size / pageSize);
        try {
            return {base: memory.grow(pages) * pageSize, recycled: false};
        } catch (error) {
            if (error instanceof RangeError) return null;
            throw error;
        }
    }

    const {promise, resolve, reject} = Promise.withResolvers();
    function fail(error) {
        closed = true;
        reject(error);
    }
    function checked(action) {
        return (...args) => {
            if (closed) return;
            try { action(...args); } catch (error) { fail(error); }
        };
    }
    function reply(record, value) {
        if (!closed && !record.stopping)
            record.worker.postMessage({kind: 'reply', value});
    }

    function spawn(id, prepared, parent) {
        let worker;
        try {
            worker = new WorkerClass(workerURL, workerOptions);
        } catch (error) {
            if (!parent) throw error;
            reply(parent, 0);
            return;
        }
        const record = {id, worker, prepared, parent};
        records.set(id, record);
        if (parent) children++;
        const message = checked(data => handle(record, data));
        if (node) {
            worker.on('message', message);
            worker.on('error', checked(fail));
            worker.on('messageerror', checked(fail));
            worker.on('exit', checked(code => {
                if (!record.stopping) fail(Error('unexpected Worker exit ' + code));
            }));
        } else {
            worker.onmessage = event => message(event.data);
            worker.onerror = checked(event => fail(Error(event.message || 'Worker failed')));
            worker.onmessageerror = checked(() => fail(Error('invalid Worker message')));
        }
        const surface = id === 0 ? graphics : undefined;
        worker.postMessage({kind: 'boot', module, memory, stdin, inputState, epoch, surface},
                           surface ? [surface] : []);
    }

    function ready(record, size) {
        if (record.parent) {
            const allocation = allocateTLS(size);
            if (!allocation) {
                terminate(record).then(checked(() => {
                    children--;
                    records.delete(record.id);
                    reply(record.parent, 0);
                }), fail);
                return;
            }
            record.tls = allocation;
            reply(record.parent, record.id);
            record.parent = null;
        }
        record.worker.postMessage({
            kind: 'launch', prepared: record.prepared, tls: record.tls,
        });
    }

    function completed(record, status) {
        if (record.id === 0) {
            const result = {status, output: collect(output)};
            closed = true;
            resolve(result);
            return;
        }
        terminate(record).then(checked(() => {
            freeTLS.push(record.tls.base);
            children--;
            // Retain only the join result if the thread won the race
            // with join. Release the Worker and its instance now.
            records.set(record.id, {done: true});
            if (record.joiner) {
                records.delete(record.id);
                reply(record.joiner, 0);
            }
        }), fail);
    }

    function handle(record, data) {
        if (record.stopping) return;
        switch (data.kind) {
            case 'ready': return ready(record, data.tlsSize);
            case 'done': return completed(record, data.status);
            case 'fatal': return fail(Error(data.message));
            case 'input':
                available.then(checked(() => reply(record, 0)));
                return;
            case 'write':
                if (data.handle === 2) onStderr?.(data.bytes);
                else {
                    output.push(data.bytes);
                    onStdout?.(data.bytes.slice());
                }
                return;
            case 'start':
                if (!data.prepared || children >= maxWorkers || nextId > 0xffffffff ||
                    !admitWorker()) return reply(record, 0);
                return spawn(nextId++, data.prepared, record);
            case 'join': {
                const child = records.get(data.id);
                if (!data.id || !child || child === record || child.joiner)
                    return reply(record, -1);
                if (child.done) {
                    records.delete(data.id);
                    return reply(record, 0);
                }
                child.joiner = record;
                return;
            }
            default: throw Error('unknown Worker message ' + data.kind);
        }
    }

    try {
        if (timeoutMs !== undefined) timeout = setTimeout(() => {
            fail(Error('wasm32-browser timed out after ' + timeoutMs + ' ms'));
        }, timeoutMs);
        spawn(0, null, null);
        return await promise;
    } finally {
        closed = true;
        clearTimeout(timeout);
        await Promise.all([...records.values()].filter(r => r.worker).map(terminate));
        records.clear();
    }
}
