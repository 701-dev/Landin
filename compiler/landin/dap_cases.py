"""Compare the two installed and direct debug adapters on Linux x86-64 and arm64."""
import argparse
from contextlib import contextmanager, redirect_stdout
import difflib
import json
import os
import platform
from pathlib import Path
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile

from files_cases import ROOT, PLATFORM

sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'compiler/tests/dap'))
import build_identity  # noqa: E402
import lane_refine  # noqa: E402
import session  # noqa: E402

if sys.flags.optimize:
    raise RuntimeError('the DAP comparisons require Python assertions')


def build(refine, pairs, out):
    """Reuse the independent driver's platform archive and build identity."""
    obj = out / 'debugger.o'
    subprocess.run(['cc', '-O2', '-c', PLATFORM / 'landin_debugger.c', '-o', obj], check=True)
    shutil.copyfile(pairs / 'libhostfiles.a', out / 'libhostfiles.a')
    subprocess.run(['ar', 'rcs', out / 'libhostfiles.a', obj], check=True)
    identity = out / 'digest.ldn'
    identity.write_text(f'source_digest: []u8 = "{build_identity.source_digest(ROOT)}"\n')
    exe = out / 'refine-dap'
    subprocess.run([*lane_refine.command(refine, 'compile'), '--root=.', '--library=.', '--link=libc', '-L', out,
                    *sorted(Path('compiler/landin/dap').glob('*.ldn')), identity, '-o', exe],
                   cwd=ROOT, timeout=900, check=True)
    return exe


@contextmanager
def remote_lldb(program, log):
    """Use the port selected by the listener. Never connect to probe it."""
    read, write = os.pipe()
    with log.open('wb') as output:
        server = subprocess.Popen(['lldb-server', 'gdbserver', '--pipe', str(write),
                                   '127.0.0.1:0', '--', program], pass_fds=(write,),
                                  stdout=output, stderr=output, start_new_session=True)
        os.close(write)
        try:
            assert select.select([read], [], [], 15)[0], log
            port = os.read(read, 80).strip(b'\0\n').decode()
            assert port.isdigit(), log
            yield '127.0.0.1:' + port
            assert server.wait(timeout=15) == 0, log
        finally:
            os.close(read)
            if server.poll() is None:
                os.killpg(server.pid, signal.SIGKILL)
                server.wait()


def transcript(path):
    """Keep ordered messages and check sequence numbers on each side.

    LLDB includes its process id in thread ids and exit notices. Its
    optional statistics contain timers, memory sizes and internal pointers.
    """
    sent, received = [], []
    pid = None
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if 'sent' in row:
            msg = row['sent']
            args = msg.get('arguments', {})
            if 'remote' in args:
                args['remote'] = '<stub>'
            if 'threadId' in args and args['threadId'] > 1:
                assert args['threadId'] == pid
                args['threadId'] = '<thread>'
            sent.append(msg)
            continue
        msg = row['received']
        assert msg.pop('seq') == len(received) + 1, msg
        if 'statistics' in msg:
            msg['statistics'] = sorted(msg['statistics'])
        body = msg.get('body') or {}
        if 'systemProcessId' in body:
            pid = body['systemProcessId']
        for thread in body.get('threads', []):
            if thread['id'] == pid:
                thread['id'] = '<thread>'
        for key in ('threadId', 'systemProcessId'):
            if body.get(key, 0) > 1:
                assert body[key] == pid
                body[key] = '<thread>'
        if body.get('category') == 'console':
            body['output'] = re.sub(r'Process \d+ exited', 'Process PID exited', body['output'])
        received.append(msg)
    # A running/stopped event and the reply to its command can race.
    # Preserve order within each stream, and the complete request mapping.
    return (sent, [m for m in received if m['type'] == 'response'],
            [m for m in received if m['type'] != 'response'])


def same(label, a, b):
    if a != b:
        def lines(value):
            return json.dumps(value, sort_keys=True, indent=1).splitlines(keepends=True)
        raise AssertionError(label + '\n' + ''.join(difflib.unified_diff(
            lines(a), lines(b), 'Ada', 'Landin'))[:4000])


def cli(argv):
    cases = [('--help',), ('-h',), ('--complete', '--'), ('--complete', '--', '--h'),
             ('--complete', '--', 'x'), ('--complete', '--', '', ''), ('bad',)]
    if len(argv) == 1:
        cases.append(('--describe',))
    results = []
    for args in cases:
        p = subprocess.run([*argv, *args], input=b'', capture_output=True, timeout=15)
        results.append((args, p.returncode, p.stdout.decode(), p.stderr.decode()))
    for data in (b'', b'Bad\r\n\r\n', b'Content-Length: 4\r\n\r\n{}',
                 b'Content-Length: 1\r\n\r\n{'):
        p = subprocess.run(argv, input=data, capture_output=True, timeout=15)
        results.append((data.decode(), p.returncode, p.stdout.decode(), p.stderr.decode()))
    fd = os.open('.', os.O_RDONLY)
    try:
        p = subprocess.run(argv, stdin=fd, capture_output=True, timeout=15)
        results.append(('read', p.returncode, p.stdout.decode(), p.stderr.decode()))
    finally:
        os.close(fd)
    with open('/dev/full', 'wb') as stream:
        msg = b'{"seq":1,"type":"request","command":"initialize"}'
        data = b'Content-Length: %d\r\n\r\n' % len(msg) + msg
        p = subprocess.run(argv, input=data, stdout=stream, stderr=subprocess.PIPE, timeout=15)
        results.append(('write', p.returncode, p.stderr.decode()))
    return results


def additional(argv, program, path):
    adapter = session.Adapter(argv, path, limit=15)
    try:
        adapter.require('initialize', adapterID='landin')
        for command, args in [
                ('configurationDone', {}), ('launch', {}), ('attach', dict(program=str(program))),
                ('attach', dict(program=str(program), remote='bad address')),
                ('launch', dict(program=str(program), debugger='unknown')),
                ('launch', dict(program=str(program) + '.missing')),
                ('launch', dict(program=str(program), debuggerPath='/no/such/debugger'))]:
            assert not adapter.request(command, **args)['success']
        adapter.require('launch', program=str(program), stopOnEntry=True)
        adapter.event('initialized')
        assert not adapter.request('cancel', requestId=1)['success']
        adapter.require('setExceptionBreakpoints')
        adapter.require('setBreakpoints', source=dict(path='bad\0path'), breakpoints=[])
        adapter.require('setFunctionBreakpoints', breakpoints=[dict(name='add')])
        adapter.require('setFunctionBreakpoints', breakpoints=[])
        adapter.require('configurationDone')
        adapter.event('stopped')
        assert adapter.require('evaluate', expression='2 + 3')['result'] == '5'
        assert not adapter.request('variables', variablesReference=123)['success']
        assert not adapter.request('exceptionInfo')['success']
        assert adapter.require('stackTrace', startFrame=100000)['stackFrames'] == []
        # An editor abandoning the session must release the debugger too.
        children = session.descendants(adapter.process.pid)
        assert children
        adapter.process.stdin.close()
        assert adapter.process.wait(timeout=15) == 0
        assert not any(Path(f'/proc/{pid}').exists() for pid in children), children
    finally:
        adapter.close()


def unresolved(argv, program, work):
    """A valid table from a different build cannot name the panic."""
    image = work / 'mismatch'
    shutil.copyfile(program, image)
    image.chmod(0o755)
    table = json.loads(Path(str(program) + '.sources.json').read_text())
    table['build_id'] = '0' * 64
    Path(str(image) + '.sources.json').write_text(json.dumps(table))
    adapter = session.Adapter(argv, work / 'mismatch.dap.jsonl', limit=15)
    try:
        adapter.require('initialize', adapterID='landin')
        adapter.require('launch', program=str(image))
        adapter.event('initialized')
        adapter.require('setFunctionBreakpoints', breakpoints=[dict(name='panic_handler')])
        adapter.require('configurationDone')
        stop = adapter.event('stopped')['body']
        assert stop['reason'] == 'exception' and 'was written with build' in stop['description'], stop
        info = adapter.require('exceptionInfo', threadId=stop['threadId'])
        assert info['exceptionId'] == 'panic' and info['description'] == stop['description']
        adapter.require('disconnect')
        assert adapter.process.wait(timeout=15) == 0
    finally:
        adapter.close()


PEER = str(Path(__file__).with_name('dap_peer.py').resolve())


def signalled(argv, program, work):
    adapter = session.Adapter(argv, work / 'signal.dap.jsonl', limit=10)
    try:
        adapter.require('initialize', adapterID='landin')
        adapter.require('launch', program=str(program), debuggerPath=PEER)
        adapter.event('initialized')
        adapter.require('configurationDone')
        assert adapter.event('output')['body']['output'] == 'first\n'
        assert adapter.event('output')['body']['output'] == 'unframed output\n'
        assert adapter.event('stopped')['body']['reason'] == 'exception'
        assert adapter.require('exceptionInfo', threadId=1)['exceptionId'] == 'SIGFPE'
        adapter.require('continue', threadId=1)
        assert adapter.event('exited')['body']['exitCode'] == 136
        adapter.event('terminated')
        adapter.require('disconnect')
        assert adapter.process.wait(timeout=10) == 0
    finally:
        adapter.close()


def pe_header(argv, work):
    """WSL 1 can read the PE but lacks statx. Reproduce that on Linux."""
    launcher = work / 'without-statx'
    subprocess.run(['cc', '-x', 'c', '-', '-o', launcher], check=True, text=True, input=r"""
#include <errno.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <unistd.h>

int main(int argc, char **argv) {
    struct sock_filter rules[] = {
        BPF_STMT(BPF_LD | BPF_W | BPF_ABS, offsetof(struct seccomp_data, nr)),
        BPF_JUMP(BPF_JMP | BPF_JEQ | BPF_K, SYS_statx, 0, 1),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ERRNO | ENOSYS),
        BPF_STMT(BPF_RET | BPF_K, SECCOMP_RET_ALLOW),
    };
    struct sock_fprog filter = {sizeof rules / sizeof rules[0], rules};
    if (prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) ||
        prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, &filter))
        return 1;
    execv(argv[1], argv + 1);
    return 2;
}
""")
    program = work / 'program.exe'
    program.write_bytes(b'MZ' + bytes(62))
    # No PowerShell on this search path. The launch must reach the LLDB
    # relay and answer immediately, even after a failed program lookup.
    adapter = session.Adapter(['env', 'PATH=', launcher, *argv], work / 'pe.dap.jsonl', limit=10)
    try:
        adapter.require('initialize', adapterID='landin')
        for path, expected in [('missing.exe', 'cannot read the program'),
                               (program.name, "cannot start LLDB's adapter")]:
            answer = adapter.request('launch', cwd=str(work), program=path, debuggerPath='lldb-dap.exe')
            assert not answer['success'] and answer['message'].startswith(expected), answer
    finally:
        adapter.close()


def relay(argv, work):
    # A Mach-O header selects LLDB even on Linux.
    program = work / 'image'
    program.write_bytes(b'\xcf\xfa\xed\xfe')
    launch = dict(program=str(program), debuggerPath=PEER)
    adapter = session.Adapter(argv, work / 'relay.dap.jsonl', limit=10)
    try:
        adapter.require('initialize', adapterID='landin')
        assert not adapter.request('launch', refuse=True, **launch)['success']
        adapter.require('launch', **launch)
        reverse = adapter.receive()
        assert reverse['type'] == 'request' and reverse['command'] == 'runInTerminal'
        adapter.seq += 1
        response = dict(seq=adapter.seq, type='response', command='runInTerminal',
                        request_seq=reverse['seq'], success=True, body=dict(processId=42))
        adapter.transcript.write(json.dumps({'sent': response}) + '\n')
        data = json.dumps(response).encode()
        adapter.process.stdin.write(b'Content-Length: %d\r\n\r\n' % len(data) + data)
        adapter.process.stdin.flush()
        assert adapter.receive()['body'] == {'threadId': 1, 'reason': 'step'}
        assert adapter.receive()['body']['output'] == 'queued'
        assert not adapter.request('cancel', requestId=7)['success']
        adapter.event('terminated')
        adapter.require('disconnect')
        assert adapter.process.wait(timeout=10) == 0
    finally:
        adapter.close()


def cancellation(argv, work, debugger):
    adapter = session.Adapter(argv, work / f'cancel-{debugger}.dap.jsonl', limit=15)
    children = []
    try:
        adapter.require('initialize', adapterID='landin')
        adapter.send('launch', program=str(work / 'spin'), debugger=debugger)
        adapter.event('initialized')
        adapter.require('configurationDone')
        while not any(m.get('body', {}).get('category') == 'stdout' for m in adapter.seen):
            adapter.receive()
        threads = adapter.require('threads')['threads']
        thread = threads[0]['id']
        adapter.require('pause', threadId=thread)
        stop = adapter.event('stopped')['body']
        assert stop['threadId'] == thread, stop
        adapter.require('continue', threadId=thread)
        if debugger == 'lldb':
            assert adapter.event('continued')['body']['threadId'] == thread
        descendants = session.descendants(adapter.process.pid)
        assert any(Path(f'/proc/{pid}/comm').read_text().strip() == 'spin' for pid in descendants)
        for pid in descendants:
            children.append(os.pidfd_open(pid))
        assert len(children) >= len(argv) + 1
        adapter.process.terminate()
        status = adapter.process.wait(timeout=15)
        assert status == (-signal.SIGTERM if len(argv) == 1 else 143), status
        for fd in children:
            assert select.select([fd], [], [], 10)[0], 'descendant survived cancellation'
    finally:
        for fd in children:
            if not select.select([fd], [], [], 0)[0]:
                signal.pidfd_send_signal(fd, signal.SIGKILL)
            os.close(fd)
        adapter.close()


def sessions(argv, refine, program, work):
    results = {}
    for debugger in ('gdb', 'lldb'):
        results[debugger] = session.run_session(argv, program, session.SOURCE, work,
                                               debugger, debugger=debugger, limit=20)
    with remote_lldb(program, work / 'server.log') as remote:
        results['lldb-remote'] = session.run_session(argv, program, session.SOURCE, work,
                                                    'lldb-remote', debugger='lldb',
                                                    remote=remote, limit=20)
    # The shared runner owns QEMU and its short, private Unix socket.
    machine = platform.machine()
    target = session.HOST_TARGETS[('Linux', machine)]
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, session.__file__, '--refine', argv[0] if len(argv) > 1 else refine,
                        *(['--adapter', argv[0]] if len(argv) == 1 else []), '--program', program,
                        '--debugger=gdb', f'--qemu=qemu-{machine}', '--output', tmp],
                       check=True, stdout=subprocess.PIPE, timeout=90)
        shutil.copyfile(Path(tmp) / f'{target}-gdb.dap.jsonl', work / 'gdb-remote.dap.jsonl')
        results['gdb-remote'] = json.loads((Path(tmp) / 'result.json').read_text())
    results['faults'] = session.run_faults(argv, refine, work, 'fault')
    additional(argv, program, work / 'additional.dap.jsonl')
    unresolved(argv, program, work)
    signalled(argv, program, work)
    pe_header(argv, work)
    relay(argv, work)
    for debugger in ('gdb', 'lldb'):
        cancellation(argv, work, debugger)
    return results


def compare(refine, pairs, exe, out, installed=None):
    # Both sides run at identical paths, even the marker in the launch args.
    prefix = out / 'installed prefix'
    tool = prefix / 'libexec/landin/refine-dap'
    driver = prefix / 'bin/refine'
    if installed:
        shutil.copytree(installed, prefix)
        independent = installed / 'bin/refine'
    else:
        independent = pairs / 'independent'
        for folder in (tool.parent, driver.parent, prefix / 'lib/landin'):
            folder.mkdir(parents=True)
        for root in ('core', 'hosted', 'platform', 'numeric', 'strings'):
            (prefix / 'lib/landin' / root).symlink_to(ROOT / root)
    program = out / 'program'
    subprocess.run([*lane_refine.command(refine, 'compile'), '--debug=full', '--panic-map', session.SOURCE,
                    '-o', program], check=True)
    for route, argv in [('direct', [tool]), ('installed', [driver, 'dap'])]:
        work = out / 'sessions'
        for side, binary, adapter in [('ada', refine, refine.parents[1] / 'libexec/landin/refine-dap'),
                                      ('landin', independent, exe)]:
            shutil.copy2(binary, driver)
            shutil.copy2(adapter, tool)
            work.mkdir()
            calls = cli(argv)
            with (work / 'checks.log').open('w') as log, redirect_stdout(log):
                checks = sessions(argv, refine, program, work)
            destination = out / f'{side}-{route}'
            work.rename(destination)
            if side == 'ada':
                expected, wanted, original = calls, checks, destination
            else:
                same(route + ' CLI', expected, calls)
                same(route + ' debugger checks', wanted, checks)
                paths = sorted(p.name for p in original.glob('*.dap.jsonl'))
                assert len(paths) == 14
                for path in paths:
                    same(f'{route} {path}', transcript(original / path), transcript(destination / path))
                print(f'{route}: {len(calls)} CLI/channel pairs and {len(paths)} transcript pairs passed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('--pairs', type=Path, required=True, help='driver_cases.py --build-only output')
    parser.add_argument('--adapter', type=Path, help='already built independent executable')
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    pairs = args.pairs.resolve()
    out = args.out.resolve()
    out.mkdir()
    exe = args.adapter or build(args.refine, pairs, out)
    compare(args.refine, pairs, exe, out)


if __name__ == '__main__':
    main()
