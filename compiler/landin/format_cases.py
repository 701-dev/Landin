"""Retain both drivers' source trees and streams after each editing operation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from driver_cases import stage_library, ROOT, fixture_meta, lane_refine


def snapshot(work):
    return {str(p.relative_to(work)): (p.lstat().st_mode, p.lstat().st_ino,
                                      os.readlink(p) if p.is_symlink() else
                                      p.read_bytes() if p.is_file() else None)
            for p in work.rglob('*')}


def exercise(pair, case):
    name, sources, commands = case
    root = pair.out / name
    results = []
    for side, exe in [('ada', pair.refine), ('landin', pair.driver)]:
        folder = root / side
        work = folder / 'sources'
        work.mkdir(parents=True)
        for path, data in sources.items():
            dest = work / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(data, tuple):
                op, other = data
                if op == 'link':
                    dest.hardlink_to(work / other)
                elif op == 'symlink':
                    dest.symlink_to(other)
                elif op == 'readonly':
                    dest.write_bytes(other)
                    dest.chmod(0o444)
            else:
                dest.write_bytes(data)
        prior = snapshot(work)
        answers = []
        for i, args in enumerate(commands):
            fault = name.split('-')[-1] if name in pair.inject else None
            cmd = [exe, *args]
            if fault == 'pin':
                # The fourth read of b is its pin after a syntax repair
                # made b's warning visible. Match only opens of this file.
                cmd = ['strace', '-o', folder / 'pin', '-e', 'trace=openat',
                       '--quiet=path-resolution', '-P', 'b.ldn', '-e', 'inject=openat:error=EIO:when=4', *cmd]
            elif fault:
                # The recovery copy and its parent sync first. Fail the
                # edited inode's sync once so restoration can still succeed.
                action = 'signal=SIGINT' if fault == 'cancel' else 'error=EIO'
                cmd = ['strace', '-o', folder / 'sync', '-e', 'trace=fsync',
                       '-e', f'inject=fsync:{action}:when=3', *cmd]
            run = subprocess.run(cmd, cwd=work, capture_output=True, timeout=120)
            after = snapshot(work)
            stable = {p: (mode, content) for p, (mode, _, content) in after.items()}
            for p, (_, inode, _) in prior.items():
                if p not in after or after[p][1] != inode:
                    raise AssertionError((name, side, p, 'replaced inode'))
            if ('--check' in args or '--stdout' in args or args == commands[i - 1] and i) and prior != after:
                raise AssertionError((name, side, args, 'unexpected edit'))
            if fault == 'pin':
                assert b'cannot fix b.ldn' in run.stderr and run.returncode == 1, (name, side, run.stderr)
                assert prior['b.ldn'] == after['b.ldn']
                assert (prior['a.ldn'] == after['a.ldn']) == ('--check' in args)
            if fault == 'fail':
                assert b'writing it failed' in run.stderr and prior['first.ldn'] == after['first.ldn'], (name, side, run.stderr)
                assert prior['second.ldn'] != after['second.ldn'], (name, side)
            if fault == 'cancel':
                assert run.returncode == 130 and prior['second.ldn'] == after['second.ldn'], (name, side, run.stderr)
            elif run.returncode not in (0, 1, 2):
                raise AssertionError((name, side, args, run.returncode, run.stderr[:500]))
            for stream in ('stdout', 'stderr'):
                (folder / f'{i}.{stream}').write_bytes(getattr(run, stream))
            (folder / f'{i}.json').write_text(json.dumps([args, run.returncode]))
            answers.append([run.returncode, run.stdout, run.stderr, stable])
            prior = after
        results.append(answers)
    for i, (a, b) in enumerate(zip(*results)):
        if a != b:
            print(name, i, [j for j in range(4) if a[j] != b[j]],
                  [p for p in a[3] if a[3][p] != b[3].get(p)][:5], flush=True)
            return False
    return True


def formats():
    paths = sorted(subprocess.check_output(['git', 'ls-files', '*.ldn'], cwd=ROOT, text=True).splitlines())
    print(len(paths), 'tracked sources', flush=True)
    for i in range(0, len(paths), 64):
        group = {p: (ROOT / p).read_bytes() for p in paths[i:i + 64]}
        yield f'group-{i}', group, [['fmt', '--check', '.'], ['fmt', '.'], ['fmt', '.']]
    pairs = re.findall(rb'^```landin\n(.*?)^```', (ROOT / 'docs/format.md').read_bytes(), re.M | re.S)
    assert pairs and len(pairs) % 2 == 0
    for i, source in enumerate(pairs[::2]):
        yield f'rule-{i}', {'main.ldn': source}, [['fmt', '--stdout', 'main.ldn'], ['fmt', 'main.ldn'], ['fmt', 'main.ldn']]


def repairs(library_root=ROOT):
    # These exercise additional exact edits without a pinned fixed file.
    extra = {
        'a-doubled-closing-bracket-is-a-guess',
        'a-later-refused-line-is-tried-as-the-earlier-are-mended',
        'a-nested-mistake-after-a-refused-statement-is-reported',
        'float-literal-without-fraction',
        'misclosed-end-skips-one-stray-word',
        'unchecked-region-end-name-mismatch',
        'unused-else-binding-beside-a-comment',
        'variant-part-end-name-mismatch',
    }
    for meta in fixture_meta.discover(['negative']):
        if not meta.get('fixed') and meta.name not in extra:
            continue
        files = {'src/' + str(p.relative_to(meta.directory)): p.read_bytes()
                 for p in meta.directory.rglob('*.ldn')}
        operands = meta.module_arguments('src')
        if meta.get('root', '').startswith('..'):
            operands[0] = '--root=' + str(ROOT)
        base = ['fix', '--library=' + str(library_root), *operands]
        yield meta.name, files, [base + ['--check'], base + ['--check', '--diagnostics=json'], base, base]


def special():
    source = b'public main:()->(code:i32)=code=42 end main\r\n'
    alias = {'a/main.ldn': source, 'a/b/back': ('symlink', '..'),
             'a/b/hard.ldn': ('link', 'a/main.ldn'), 'a/s.ldn': ('symlink', 'main.ldn'),
             'a/.ignored.ldn': source, 'a/.private/src.ldn': source, 'a/skip.txt': source}
    yield 'fmt-aliases', alias, [
        ['fmt', '--check', 'a', 'a/b', 'a/main.ldn'], ['fmt', 'a'], ['fmt', 'a']]
    yield 'fmt-selection', {'empty/other': source, 'file': source}, [
        ['fmt', 'empty', 'file'], ['fmt', 'file', 'file'], ['fmt', '--stdout', 'file'],
        ['fmt', '--check', 'missing.ldn'], ['fmt', 'missing.ldn']]
    yield 'fmt-literal', {'-x.ldn': source, 'fmt': source}, [
        ['fmt', '--check', '--', '-x.ldn', 'fmt'], ['fmt', '--', '-x.ldn', 'fmt']]
    yield 'fmt-response', {'args': b'fmt args alias', 'alias': ('link', 'args')}, [['@args']]
    yield 'fmt-malformed', {'a.ldn': b'main: ( -> none =\n', 'b.ldn': source,
                            'c.ldn': b'\xff\0\n', 'd.ldn': ('readonly', source)}, [
        ['fmt', '--check', '.'], ['fmt', '.'], ['fmt', '.']]
    yield 'fmt-report', {'a.ldn': source}, [
        ['fmt', '--diagnostics=json', '--check', 'a.ldn'],
        ['fmt', '--diagnostics=short', '--check', 'a.ldn'], ['fmt', '-v', '--stdout', 'a.ldn']]
    warning = b'public f: () -> (result: i32) =\n    mut x: i32 = 1\n    result = x\nend f\n'
    broken = warning.replace(b'end f', b'end g')
    for verb in ['fmt', 'fix']:
        yield verb + '-escaped', {}, [
            [verb, '--check', '--diagnostics=' + style, 'missing\nname.ldn']
            for style in ('human', 'short', 'json')]
    for i, data in enumerate([b'endpublic', b'v :!= 4 >> 1',
                              b'f: () -> none =\n    v :!= 4 >> 1\n    keep()\nend f\nnext: i32 = 1\n',
                              b'f: () -> none =\nendpublic\nnext: i32 = 1\n']):
        yield f'fix-damaged-{i}', {'main.ldn': data}, [
            ['fix', '--check', 'main.ldn'], ['fix', 'main.ldn']]
    for i, data in enumerate([
            b'fixed if true then\n    a: i32 = 0\nend\n',
            b'f: () -> none =\n    rows: for x in 1..2 do\n        return\n    end\nend f\n',
            b'f: () -> none =\n    match x\n        x: return\n    end bad\nend f\n']):
        yield f'fix-closer-{i}', {'main.ldn': data}, [
            ['fix', '--check', 'main.ldn'], ['fix', 'main.ldn']]
    yield 'fix-pin', {'a.ldn': b'public a: () -> none =\nend oops\n', 'b.ldn': warning}, [
        ['fix', '--check', 'a.ldn', 'b.ldn'], ['fix', 'a.ldn', 'b.ldn']]
    yield 'fix-literal', {'-x.ldn': broken}, [
        ['fix', '--check', '--', '-x.ldn'], ['fix', '--', '-x.ldn']]
    yield 'fix-passes', {'a.ldn': broken}, [
        ['fix', '--check', '--diagnostics=json', 'a.ldn'],
        ['fix', '--check', '--diagnostics=short', '-v', 'a.ldn'],
        ['fix', '--code=L0326', 'a.ldn'], ['fix', '--check', 'a.ldn'],
        ['fix', 'a.ldn'], ['fix', 'a.ldn']]
    yield 'fix-policy', {'a.ldn': warning}, [
        ['fix', '--allow=L0326', 'a.ldn'], ['fix', '--deny=L0326', '--check', 'a.ldn'],
        ['fix', '--diagnostics=json', '--check', 'a.ldn'],
        ['fix', '--code=L0326', '--code=L0326', 'a.ldn'], ['fix', 'a.ldn']]
    yield 'fix-alias', {'a.ldn': broken, 'b.ldn': ('link', 'a.ldn'),
                        'c.ldn': ('symlink', 'a.ldn')}, [
        ['fix', '--check', 'a.ldn', 'b.ldn'], ['fix', 'c.ldn'], ['fix', 'a.ldn']]
    yield 'fix-malformed', {'a.ldn': b'pubilc f: () -> none =\nend f\n\xff\n'}, [
        ['fix', '--check', 'a.ldn'], ['fix', 'a.ldn'], ['fix', 'a.ldn']]
    yield 'fix-usage', {'a.ldn': warning}, [
        ['fix'], ['fix', '--code=L0002', 'a.ldn'], ['fix', '--code=missing', 'a.ldn'],
        ['fix', '--stdout', 'a.ldn'], ['fix', '--check', 'missing.ldn']]
    for verb, data in [('fmt', source), ('fix', broken)]:
        other = data.replace(b' f:', b' second:').replace(b'end g', b'end other')
        group = {'first.ldn': data, 'second.ldn': other}
        args = [verb, 'first.ldn', 'second.ldn']
        for fault in ('fail', 'cancel'):
            yield verb + '-' + fault, group, [args]
        yield verb + '-readonly', {**group, 'first.ldn': ('readonly', data)}, [args]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('--installed', action='store_true')
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('--only', choices=['fmt', 'fix', 'special'])
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    args.driver = args.driver.resolve()
    cases = []
    if args.only in (None, 'fmt'):
        cases.extend(formats())
    if args.only in (None, 'fix'):
        cases.extend(repairs(args.driver.parents[1] / 'lib/landin' if args.installed else ROOT))
    args.out = args.out.resolve()
    args.out.mkdir(parents=True)
    args.inject = set()
    if args.only in (None, 'special'):
        # Give both executables one installation prefix for -v.
        (args.out / 'bin').mkdir()
        stage_library(args.out, args.driver, args.installed)
        args.refine = shutil.copy2(args.refine, args.out / 'bin/refine')
        args.driver = shutil.copy2(args.driver, args.out / 'bin/independent')
        for case in special():
            if case[0].endswith(('-cancel', '-fail', '-pin')):
                args.inject.add(case[0])
            cases.append(case)
    with ThreadPoolExecutor(int(os.environ.get('LANDIN_TEST_JOBS', '1'))) as pool:
        results = list(pool.map(lambda c: exercise(args, c), cases))
    print(sum(len(c[2]) for c in cases), 'command pairs in', len(results), 'groups,', results.count(False), 'different')
    if not results or not all(results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
