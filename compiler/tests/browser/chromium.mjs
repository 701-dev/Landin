import {spawn} from 'node:child_process';
import {randomUUID} from 'node:crypto';
import {mkdtemp, readFile, rm} from 'node:fs/promises';
import {createServer} from 'node:http';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {buffer} from 'node:stream/consumers';

const root = new URL('../../../', import.meta.url);
const scripts = [
    'compiler/tests/browser/program.mjs', 'runtime/browser/host.mjs', 'runtime/browser/worker.mjs',
];

const page = `<!doctype html><script type="module">
let result;
try {
    const {execute} = await import('./compiler/tests/browser/program.mjs');
    const getBytes = async name => new Uint8Array(await (await fetch(name)).arrayBuffer());
    const [bytes, input, options] = await Promise.all([
        getBytes('module'), getBytes('input'), fetch('options').then(r => r.json()),
    ]);
    result = await execute(bytes, input, options);
} catch (error) {
    result = {status: 125, stdout: new Blob(), stderr: new Blob([String(error) + '\\n'])};
}
await fetch('result', {
    method: 'POST',
    headers: {'X-Status': String(result.status), 'X-Stdout-Size': String(result.stdout.size)},
    body: new Blob([result.stdout, result.stderr]),
});
</script>`;

export async function chromium(bytes, input, options) {
    const prefix = '/' + randomUUID() + '/';
    const routes = new Map([
        ['', ['text/html', page]], ['module', ['application/wasm', bytes]],
        ['input', ['application/octet-stream', input]],
        ['options', ['application/json', JSON.stringify(options)]],
    ]);
    for (const name of scripts)
        routes.set(name, ['text/javascript', await readFile(new URL(name, root))]);
    const profile = await mkdtemp(join(tmpdir(), 'landin-chromium-'));
    const {promise, resolve, reject} = Promise.withResolvers();
    const server = createServer((req, res) => {
        res.setHeader('Cross-Origin-Opener-Policy', 'same-origin');
        res.setHeader('Cross-Origin-Embedder-Policy', 'require-corp');
        res.setHeader('Cross-Origin-Resource-Policy', 'same-origin');
        if (req.method === 'POST' && req.url === prefix + 'result') {
            buffer(req).then(payload => {
                const size = Number(req.headers['x-stdout-size']);
                const status = Number(req.headers['x-status']);
                if (!Number.isSafeInteger(size) || size < 0 || size > payload.length ||
                    !Number.isInteger(status)) throw Error('invalid Chromium result');
                res.writeHead(204).end();
                resolve({status, stdout: payload.subarray(0, size), stderr: payload.subarray(size)});
            }).catch(reject);
            return;
        }
        const route = req.url.startsWith(prefix) && routes.get(req.url.slice(prefix.length));
        if (req.method !== 'GET' || !route) return res.writeHead(404).end();
        res.writeHead(200, {'Content-Type': route[0]}).end(route[1]);
    });
    let child, exited, timeout;
    try {
        await new Promise((ok, fail) => {
            server.once('error', fail);
            server.listen(0, '127.0.0.1', ok);
        });
        const url = 'http://127.0.0.1:' + server.address().port + prefix;
        child = spawn(process.env.CHROMIUM || 'chromium', [
            '--headless', '--disable-gpu', '--disable-dev-shm-usage',
            '--no-first-run', '--user-data-dir=' + profile, url,
        ], {stdio: ['ignore', 'ignore', 'pipe']});
        let diagnostic = '';
        child.stderr.setEncoding('utf8').on('data', data => {
            diagnostic = (diagnostic + data).slice(-4096);
        });
        child.once('error', reject);
        exited = new Promise(ok => child.once('close', (code, signal) => {
            ok();
            reject(Error('Chromium exited (' + (signal || code) + '): ' + diagnostic));
        }));
        timeout = setTimeout(() => reject(Error('Chromium timed out after ' +
            options.timeoutMs + ' ms: ' + diagnostic)), options.timeoutMs);
        return await promise;
    } finally {
        clearTimeout(timeout);
        if (child) {
            child.kill('SIGTERM');
            const kill = setTimeout(() => child.kill('SIGKILL'), 1000);
            await exited;
            clearTimeout(kill);
        }
        server.closeAllConnections();
        server.close();
        await rm(profile, {recursive: true, force: true, maxRetries: 5, retryDelay: 100});
    }
}
