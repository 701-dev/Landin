"""Replay the server transcripts and compare native channel failures on Linux."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'compiler/tests/server'))
sys.path.insert(0, str(ROOT / 'scripts'))
import lane_refine  # noqa: E402
import native_session as sessions  # noqa: E402


def channels(refine, driver):
    """Exercise the actual descriptors, including host errors distinct from EOF."""
    hello = sessions.framed('{"jsonrpc":"2.0","id":0,"method":"initialize","params":{}}')
    shutdown = sessions.framed('{"jsonrpc":"2.0","id":1,"method":"shutdown"}')
    leave = sessions.framed('{"jsonrpc":"2.0","method":"exit"}')
    malformed = b''.join(map(sessions.framed, ['', 'xxx', '{"a":]', '[]', '{} {}']))

    def document(source):
        item = dict(uri='untitled:test', version=1, text=source)
        notification = dict(jsonrpc='2.0', method='textDocument/didOpen',
                            params=dict(textDocument=item))
        return hello + sessions.framed(json.dumps(notification)) + shutdown + leave

    probes = [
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
    with open('/dev/full', 'wb') as full:
        directory = os.open('.', os.O_RDONLY | os.O_DIRECTORY)
        try:
            for name, payload, expected in probes:
                answers = []
                for exe in (refine, driver):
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


def compare(refine, driver):
    names, missing = sessions.inventory(sessions.HERE)
    failed = len(missing)
    for name in missing:
        print(name, 'FAIL missing session.lsp')

    def pair(name):
        # Each run gets its own workspace. The same transcript fixes every
        # response byte except the temporary path, as well as the exit code.
        return sessions.run(refine, name), sessions.run(driver, name)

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
