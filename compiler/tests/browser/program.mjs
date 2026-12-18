import {run} from '../../../runtime/browser/host.mjs';

// Keep bytes written before a terminal trap for the fixture's panic oracle.
export async function execute(bytes, input, {failStarts = 0, waitForOutput, ...options}) {
    const stdout = [], stderr = [];
    let status, publish;
    const source = waitForOutput ? new Promise(resolve => { publish = resolve; }) : input;
    try {
        ({status} = await run(bytes, {
            ...options, input: source,
            onStdout(data) {
                stdout.push(data);
                publish?.(input);
            },
            onStderr: data => stderr.push(data),
            admitWorker: () => failStarts-- <= 0,
        }));
    } catch (error) {
        status = 125;
        stderr.push(new TextEncoder().encode(String(error) + '\n'));
    }
    return {status, stdout: new Blob(stdout), stderr: new Blob(stderr)};
}
