async function sample(fibres, threads, n) {
    const now = () => performance.now();
    const start = now();
    let count = 0, wake;
    function launch(id) {
        const park = new WebAssembly.Suspending(() => {
            if (count++ % 2 !== id) throw Error("wrong turn");
            if (wake) wake();
            if (count === 2*n) return Promise.resolve();
            return new Promise(resolve => { wake = resolve; });
        });
        const instance = new WebAssembly.Instance(fibres, {h: {park}});
        return WebAssembly.promising(instance.exports.run)();
    }
    await Promise.all([launch(0), launch(1)]);
    if (count !== 2*n) throw Error("lost suspension");
    const us = (now()-start)*1000/count;
    const memory = new WebAssembly.Memory({initial:1, maximum:1, shared:true});
    const url = URL.createObjectURL(new Blob([`
        onmessage = ({data: {threads, memory, id}}) => {
            const {run} = new WebAssembly.Instance(threads, {h: {memory}}).exports;
            onmessage = () => { run(id); postMessage("done"); };
            postMessage("ready");
        };
    `], {type:"text/javascript"}));
    const begin = now();
    const workers = [new Worker(url), new Worker(url)];
    function receive(msg) {
        return Promise.all(workers.map(w => new Promise((resolve, reject) => {
            w.onerror = e => reject(Error(e.message));
            w.onmessage = e => e.data === msg ? resolve() : reject(Error(msg));
        })));
    }
    const ready = receive("ready");
    workers.forEach((w,id) => w.postMessage({threads, memory, id}));
    await ready;
    const end = receive("done");
    const go = now();
    workers.forEach(w => w.postMessage("go"));
    await end;
    const elapsed = now()-go;
    if (Atomics.load(new Int32Array(memory.buffer),0)) throw Error("turn");
    workers.forEach(w => w.terminate());
    URL.revokeObjectURL(url);
    return [us, go-begin, elapsed*1000/count];
}

async function measure() {
    if (!crossOriginIsolated) throw Error("isolation");
    const modules = binaries.map(b => new WebAssembly.Module(new Uint8Array(b)));
    const rows = [];
    for (let i=0; i<6; i++) rows.push(await sample(...modules, iterations));
    return rows;
}
measure().catch(String).then(result => fetch("/", {method:"POST", body:JSON.stringify(result)}));
