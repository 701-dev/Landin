"""Replay the server transcripts and compare native channel failures on Linux and macOS."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'compiler/tests/server'))
sys.path.insert(0, str(ROOT / 'scripts'))
import lane_refine  # noqa: E402
import native_session as sessions  # noqa: E402


def idle(exe, chunks):
    """Keep stdin open until each post-shutdown edit has been published."""
    output = b''
    with subprocess.Popen([exe, 'lsp', '--stdio'], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        try:
            for index, chunk in enumerate(chunks[:-1], 1):
                process.stdin.write(chunk)
                process.stdin.flush()
                deadline = time.monotonic() + sessions.SECONDS
                while output.count(b'"method":"textDocument/publishDiagnostics"') < index:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not select.select([process.stdout], [], [], remaining)[0]:
                        raise TimeoutError(f'{exe} did not publish edit {index} while idle')
                    part = os.read(process.stdout.fileno(), 65536)
                    if not part:
                        raise EOFError(f'{exe} exited before publication {index}')
                    output += part
            rest, errors = process.communicate(chunks[-1], timeout=sessions.SECONDS)
            return process.returncode, output + rest, errors
        finally:
            if process.poll() is None:
                process.kill()


def channels(refine, driver):
    """Exercise the actual descriptors, including host errors distinct from EOF."""
    hello = sessions.framed('{"jsonrpc":"2.0","id":0,"method":"initialize","params":{}}')
    shutdown = sessions.framed('{"jsonrpc":"2.0","id":1,"method":"shutdown"}')
    leave = sessions.framed('{"jsonrpc":"2.0","method":"exit"}')
    malformed = b''.join(map(sessions.framed, ['', 'xxx', '{"a":]', '[]', '{} {}']))

    def frame(method, params, **fields):
        return sessions.framed(json.dumps(dict(jsonrpc='2.0', method=method, params=params, **fields)))

    def opened(source, version=1, uri='untitled:test'):
        return frame('textDocument/didOpen', dict(textDocument=dict(uri=uri, version=version, text=source)))

    def document(source):
        return hello + opened(source) + shutdown + leave

    def request(number, value):
        return sessions.framed('{"jsonrpc":"2.0","id":%s,"method":"nope","params":{"a":%s}}'
                               % (number, value))

    numbers = ['9007199254740991', '-9007199254740991', '9007199254740992',
               '-9007199254740993', '123456789012345678901234567890', '1e400', '1.0', '-0']
    end = shutdown + leave
    uri = 'untitled:test'
    bad = 'x: u8 = y\n'
    change = frame('textDocument/didChange', dict(textDocument=dict(uri=uri, version=2),
                                                  contentChanges=[dict(text='x: u8 = z\n')]))
    start = dict(line=0, character=1)
    ranges = [{}, dict(range=dict(start=start)),
              dict(range=dict(start=start, end=dict(line=0, character=0)))]
    actions = b''.join(frame('textDocument/codeAction', dict(textDocument=dict(uri=uri), **params),
                             id=i) for i, params in enumerate(ranges, 2))
    root = 'file:///workspace'
    directory = root + '/app/'
    probes = [
        ('duplicate method and id', sessions.framed('{"jsonrpc":"2.0","id":1,"id":2,'
                                                    '"method":"a","method":"b"}') + hello + end, 0),
        ('duplicate decoded key', hello + sessions.framed(
            '{"jsonrpc":"2.0","id":2,"method":"nope","params":{"a":1,"\\u0061":2}}') + end, 0),
        ('number tokens', hello + b''.join(request(i, v) for i, v in enumerate(numbers, 2)) + end, 0),
        ('numeric ids', hello + b''.join(request(v, 0) for v in numbers) + end, 0),
        ('large version', hello + opened(bad, 2**53) + end, 0),
        ('depth boundary', hello + b''.join(sessions.framed('[' * n + ']' * n)
                                            for n in (64, 65, 128, 300, 5000)) + end, 0),
        ('many nodes', hello + request(2, '[' + '0,' * 140000 + '0]') + end, 0),
        ('invalid code action ranges', hello + opened(bad) + actions + end, 0),
        ('idle after shutdown', (hello + shutdown + opened(bad), change, leave), 0),
        ('untitled publication order', frame('initialize', dict(rootUri=root), id=0)
         + opened('x', uri=directory) + opened(bad, uri=directory + '../app/main.ldn') + end, 0),
        ('header tab', b'Content-Length:\t2\r\n\r\n{}', 1),
        ('unterminated long header', b'x' * 4097, 1),
        ('invalid charset', b'Content-Type: application/vscode-jsonrpc; charset=\xff\r\n' + hello, 1),
        ('opaque extension', b'Content-Type: application/vscode-jsonrpc; charset=utf-8; x=\xff\r\n'
         + hello + end, 0),
        ('large snapshot', document(' ' * 1_100_000), 0),
        ('shared return source', document('borrow: type = concept (t: type) '
                                          'get: (source: ptr t) -> (a, b: ptr t from missing) '
                                          'end borrow'), 0),
        ('valid return source', document('borrow: type = concept (t: type) '
                                         'get: (source: ptr t) -> (r: ptr t from source) end borrow '
                                         'read: (other: ptr i32) -> (r: ptr i32 from other) = '
                                         'r = other end read i32 is borrow (get: read)'), 0),
        ('eof', b'', 1),
        ('short header', b'Content-Length: ', 1),
        ('short body', b'Content-Length: 8\r\n\r\n{}', 1),
        ('header limit', b'x' * 4101, 1),
        ('missing colon', b'XXX\r\n\r\n', 1),
        ('missing length', b'X: y\r\n\r\n', 1),
        ('duplicate length', b'Content-Length: 0\r\nContent-Length: 0\r\n\r\n', 1),
        ('length overflow', b'Content-Length: 2147483648\r\n\r\n', 1),
        ('encoding', b'Content-Type: application/vscode-jsonrpc; charset=utf-16\r\n' + hello, 1),
        ('parse recovery', malformed + hello + shutdown + leave, 0),
        ('read refused', None, 71),
        ('write refused', hello, 71),
    ]
    failed = 0
    # Darwin has no /dev/full. A read-only descriptor also rejects writes.
    with (open(os.devnull, 'rb') if sys.platform == 'darwin' else open('/dev/full', 'wb')) as full:
        directory = os.open('.', os.O_RDONLY | os.O_DIRECTORY)
        try:
            for name, payload, expected in probes:
                answers = []
                for exe in (refine, driver):
                    if isinstance(payload, tuple):
                        answers.append(idle(exe, payload))
                        continue
                    reply = subprocess.run(
                        [exe, 'lsp', '--stdio'], input=payload,
                        stdin=directory if payload is None else None,
                        stdout=full if name == 'write refused' else subprocess.PIPE,
                        stderr=subprocess.PIPE, timeout=sessions.SECONDS)
                    answers.append((reply.returncode, reply.stdout, reply.stderr))
                ok = answers[0] == answers[1] and answers[0][0] == expected
                print(name, 'ok' if ok else f'FAIL {answers!r}')
                failed += not ok
        finally:
            os.close(directory)
    print(f'{len(probes)} channel pairs, {failed} failed')
    return failed


def compare(refine, driver, library=sessions.CHECKOUT):
    names, missing = sessions.inventory(sessions.HERE)
    failed = len(missing)
    for name in missing:
        print(name, 'FAIL missing session.lsp')

    def pair(name):
        # Each run gets its own workspace. The same transcript fixes every
        # response byte except the temporary path, as well as the exit code.
        return sessions.run(refine, name), sessions.run(driver, name, library)

    with ThreadPoolExecutor(max_workers=3) as pool:
        for name, (ada, port) in zip(names, pool.map(pair, names)):
            print(name, 'FAIL' if ada or port else 'ok', flush=True)
            if ada:
                print('Ada', ada)
            if port:
                print('Landin', port)
            failed += bool(ada or port)
    print(f'{len(names)} session pairs, {failed} failed')
    failed += channels(refine, driver)
    return 1 if failed or not names else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('--driver', required=True, type=Path)
    args = parser.parse_args()
    # Both servers must discover the checkout library at its real path.
    # Stage a private sibling build without changing the bootstrap bin.
    with tempfile.TemporaryDirectory(dir=ROOT / 'compiler/ada/build') as stage:
        driver = Path(stage) / 'release/bin/independent'
        driver.parent.mkdir(parents=True)
        shutil.copy2(args.driver, driver)
        return compare(Path(args.refine).resolve(), driver)


if __name__ == '__main__':
    sys.exit(main())
