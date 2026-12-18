import {run} from '../../../runtime/browser/host.mjs';

// Keep bytes written before a terminal trap for the fixture's panic oracle.
export async function execute(bytes, input, {failStarts = 0, ...options}) {
    const stdout = [], stderr = [];
    let status;
    try {
        ({status} = await run(bytes, {
            ...options, input, onStdout: data => stdout.push(data),
            onStderr: data => stderr.push(data),
            admitWorker: () => failStarts-- <= 0,
        }));
    } catch (error) {
        status = 125;
        stderr.push(new TextEncoder().encode(String(error) + '\n'));
    }
    return {status, stdout: new Blob(stdout), stderr: new Blob(stderr)};
}
