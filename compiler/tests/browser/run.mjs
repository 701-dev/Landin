// node [--experimental-wasm-jspi] run.mjs node|chromium PROGRAM.wasm [TIMEOUT_MS]
// stdin, stdout and stderr are byte streams. Host failures have exit code 125.
import {readFile} from 'node:fs/promises';
import {buffer} from 'node:stream/consumers';
import {chromium} from './chromium.mjs';
import {execute} from './program.mjs';

function integer(value, name, minimum = 0) {
    const n = Number(value);
    if (!Number.isInteger(n) || n < minimum || n > 0x7fffffff)
        throw Error('invalid ' + name + ' ' + value);
    return n;
}

try {
    const [host, path, timeout = '30000', ...extra] = process.argv.slice(2);
    if (!['node', 'chromium'].includes(host) || !path || extra.length)
        throw Error('usage: run.mjs node|chromium PROGRAM.wasm [TIMEOUT_MS]');
    const options = {timeoutMs: integer(timeout, 'timeout', 1)};
    for (const [name, property] of [
        ['LANDIN_BROWSER_MAX_WORKERS', 'maxWorkers'],
        ['LANDIN_BROWSER_FAIL_STARTS', 'failStarts'],
        ['LANDIN_BROWSER_WAIT_FOR_OUTPUT', 'waitForOutput'],
    ]) {
        if (process.env[name] !== undefined) options[property] = integer(process.env[name], name);
    }
    const [bytes, input] = await Promise.all([readFile(path), buffer(process.stdin)]);
    const result = await (host === 'node' ? execute : chromium)(bytes, input, options);
    for (const [stream, data] of [[process.stdout, result.stdout], [process.stderr, result.stderr]])
        stream.write(data instanceof Blob ? Buffer.from(await data.arrayBuffer()) : data);
    process.exitCode = result.status & 255;
} catch (error) {
    process.stderr.write(String(error) + '\n');
    process.exitCode = 125;
}
