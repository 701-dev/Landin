"""Compare report publication with Ada on real disposable Linux files."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from files_cases import PLATFORM, ROOT, require
from stage_reports_cases import HERE, MAIN, MODES, compile_probe, reference

sys.path.insert(0, str(ROOT / 'scripts'))
import lane_refine

OUTPUTS = {'out.s': b'product\n', 'out.s.sources.json': b'map\n',
           'build': b'build\n', 'stack': b'stack\n', 'stage': b'stage\n'}
ALL = set(OUTPUTS)
STAGE = {'stage'}


def build(refine, out):
    # The driver and the trial program call the same platform primitives.
    # Refuse the nth preparation, staged write or transaction step in both.
    def cc(*args):
        subprocess.run(['cc', '-O2', '-c', *args], cwd=out, check=True)

    names = ('landin_publication_open', 'landin_publication_step',
             'landin_publication_stage_write_reason')
    hooks = [HERE / 'link_probe/inject.c', HERE / 'report_publication_probe/write.c']
    for hook in hooks:
        cc(hook, '-DADA', '-o', 'ada_' + hook.stem + '.o')
    oracle = reference(out, '-largs', *(out / ('ada_' + h.stem + '.o') for h in hooks),
                       '-llandin', *('-Wl,--wrap=' + name for name in names))
    sources = [PLATFORM / f'landin_{name}.c' for name in
               ('file_identity', 'format_replace', 'executable', 'publication', 'tool_process')]
    cc(*sources, *(f'-D{name}=real_{name}' for name in names))
    cc(*hooks)
    subprocess.run(['ar', 'rcs', 'libhostfiles.a',
                    *(s.stem + '.o' for s in [*hooks, *sources])], cwd=out, check=True)
    return oracle, [compile_probe(refine, out, 'report_publication', mode) for mode in MODES]


def snapshot(path):
    if not path.exists():
        return None
    info = path.stat()
    return info.st_ino, info.st_mode, path.read_bytes() if path.is_file() else None


def compare(oracle, programs, out):
    def case(mode, changed, status, *, fault='', alias=None, target='main.ldn',
             missing=False, unreadable=False, trial_only=False):
        published = {}
        for exe in (programs if trial_only else [oracle, *programs]):
            with tempfile.TemporaryDirectory(dir=out) as name:
                work = Path(name)
                label = (exe.name, mode, fault, alias, target, missing, unreadable)
                source = work / 'main.ldn'
                if unreadable:
                    source.mkdir()
                elif not missing:
                    source.write_bytes(MAIN if mode != 'f' else MAIN.replace(b'= 0', b'= x'))
                for n in OUTPUTS:
                    if n != alias and not (mode == 'm' and n == 'stage'):
                        (work / n).write_bytes(b'old ' + n.encode())
                        (work / n).chmod(0o640)
                if alias:
                    os.link(work / target, work / alias)
                original = snapshot(source)
                before = {n: snapshot(work / n) for n in OUTPUTS}
                args = ['--emit=asm', '--link=libc', '-o', 'out.s', '--build-report=build']
                if mode != 'n':
                    args.append('--stage-report=' + ('./main.ldn' if mode == 'a' else 'stage'))
                if mode == 'c':
                    args = ['--build-report=build', '--stage-report=stage']
                elif mode != 'o':
                    args.extend(['--panic-map', '--stack-report=stack'])
                if mode in ('e', 'r'):
                    args.extend(['--target=linux-x86-64', '--debug=lines'])
                if mode == 'r':
                    args.append('--root=.')
                cmd = [oracle, *args, 'main.ldn'] if exe == oracle else [exe]
                r = subprocess.run(cmd, input=mode.encode(), env=os.environ | {'PROBE_FAULT': fault},
                                   cwd=work, capture_output=True, timeout=15)
                require(r.returncode == status and not r.stderr, (label, r))
                if fault:
                    require(b'injected refusal' in r.stdout, (label, r))
                if mode == 'm':
                    require(not source.exists() and snapshot(work / 'stage') == original, label)
                else:
                    require(snapshot(source) == original, (label, 'input changed'))
                published[exe] = set()
                for n in OUTPUTS:
                    after = snapshot(work / n)
                    if after != before[n]:
                        published[exe].add(n)
                    if n in changed:
                        require(after and after != before[n] and after[2], (label, n, r))
                        if exe != oracle:
                            require(after[2] == OUTPUTS[n], (label, n, after))
                    elif mode != 'm' or n != 'stage':
                        require(after == before[n], (label, n, after, before[n], r))
                debris = list(work.glob('.refine-publication-*'))
                if fault.startswith('f4.'):
                    recovery, = debris
                    prior, = (recovery / 'recovery').glob('.previous-*')
                    require(snapshot(prior) in before.values(), (label, prior))
                else:
                    require(not debris, (label, debris, r))

        return published

    success = case('x', ALL, 0)
    case('n', ALL - STAGE, 0)
    case('o', {'out.s', 'build', 'stage'}, 0)
    case('c', {'build', 'stage'}, 0)
    case('f', STAGE, 1)
    case('e', STAGE, 1)
    case('r', set(), 1)
    case('e', set(), 2, alias='stage')
    case('x', STAGE, 1, missing=True)
    case('x', STAGE, 1, unreadable=True)
    case('a', set(), 2, missing=True)
    case('a', set(), 2, unreadable=True)
    for name in sorted(ALL - {'out.s'}):
        case('x', set(), 2, alias=name)
    for name in sorted(ALL - STAGE):
        case('x', set(), 2, alias='stage', target=name)
    case('x', set(), 2, alias='build', target='stack')
    print('21 paired output, failed build and alias cases passed', flush=True)
    for phase in ('f5', 'write', 'f0', 'f1', 'f2'):
        for index in range(2, 6):
            result = case('x', STAGE if index < 5 else set(), 1, fault=f'{phase}.{index}')
            if phase == 'f2' and index == 5:
                rollback = result
    for index in range(1, 6):
        case('x', ALL, 1, fault=f'f4.{index}')
    print('25 paired preparation, write, transaction and cleanup refusals passed', flush=True)
    # After the successful read, move the object under the requested
    # report name. Its old spelling can no longer reveal the collision.
    case('m', set(), 1, trial_only=True)
    for mode in 'bdsp':
        case(mode, set(), 0, trial_only=True)
    print('read identity and four suppression controls passed', flush=True)
    return success, rollback


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as name:
        out = Path(name)
        oracle, programs = build(args.refine, out)
        compare(oracle, programs, out)


if __name__ == '__main__':
    main()
