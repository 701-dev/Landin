"""Compare installed drivers against the same local projects and Git history."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from driver_cases import stage_library, ROOT, lane_refine

sys.path.insert(0, str(ROOT / 'scripts/tests'))
from test_cli_native import FETCHED, NativeCLI, copy_project  # noqa: E402


def snapshot(work):
    """Compare project files and cache trees byte for byte. Git can pack the
    same objects differently, so compare bare repositories by their refs."""
    result = {}
    for folder, dirs, files in os.walk(work):
        base = Path(folder)
        if base.suffix == '.git':
            dirs.clear()
            result[str(base.relative_to(work))] = subprocess.check_output(
                ['git', 'for-each-ref'], cwd=base).decode()
            continue
        for name in dirs + files:
            path = base / name
            content = (os.readlink(path) if path.is_symlink() else
                       hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None)
            result[str(path.relative_to(work))] = [path.lstat().st_mode, content]
    return result


def exercise(folder, exe, seed, env, manifest):
    work = folder / 'work'
    work.mkdir(parents=True)
    copy_project(work / 'three')
    shutil.copytree(FETCHED, work / 'fetched')
    shutil.copytree(seed / 'app', work / 'app')
    shutil.copytree(seed / 'src/words', work / 'words', ignore=shutil.ignore_patterns('.git'))
    answers = {}
    products = {}

    def run(name, cwd, *args, status=0, product=None, inject=None):
        log = folder / name
        log.mkdir()
        here = work / cwd
        cmd = [here / product] if product else [exe, *args]
        if inject:
            cmd = ['strace', '-o', log / 'trace', '-e', 'trace=' + inject.split(':')[0],
                   '-e', 'inject=' + inject, *cmd]
        run_env = dict(env, LANDIN_CACHE=os.path.relpath(work / 'cache', here))
        before = snapshot(work) if inject or '--check' in args or name == 'failed-add' else None
        run = subprocess.run(cmd, cwd=here, env=run_env, capture_output=True, timeout=120)
        tree = snapshot(work)
        if before is not None:
            if '--check' in args:
                assert before == tree, (name, 'check wrote to the project')
            for path, entry in before.items():
                if path.endswith(('landin.lock', 'landin.package')) or '/vendor/' in path:
                    assert tree.get(path) == entry, (name, path, 'changed on failure')
        for key in ('stdout', 'stderr'):
            (log / key).write_bytes(getattr(run, key))
        (log / 'status').write_text(str(run.returncode) + '\n')
        (log / 'tree.json').write_text(json.dumps(tree, indent=2, sort_keys=True) + '\n')
        # Keep raw hashes for every snapshot. For the execution comparison
        # also keep the exact image and its global definitions by name and kind.
        if product:
            image = shutil.copy2(here / product, log / 'image')
            products[name] = hashlib.sha256(image.read_bytes()).hexdigest()
        for path, entry in tree.items():
            if '/.landin/build/' in path and os.access(work / path, os.X_OK) and (work / path).is_file():
                symbols = subprocess.check_output(['nm', '-g', '--defined-only', work / path])
                entry[1] = sorted(line.split(maxsplit=1)[1] for line in symbols.splitlines())
        answers[name] = (status, run.returncode, run.stdout, run.stderr, tree)

    default = '.landin/build/default/hello'
    big = '.landin/build/big/hello'
    # A mapped root supplies files but does not grant a dependency.
    probe = work / 'probe'
    (probe / 'cmd').mkdir(parents=True)
    package = probe / 'landin.package'
    header = 'package demo/probe\nkind program\n'
    program = header + 'program x cmd\n'
    package.write_text(program)
    source = probe / 'cmd/main.ldn'
    main = 'public main: () -> (code: i32) =\n    code = 0\nend main\n'
    source.write_text('import demo/deep/inner\n' + main)
    run('undeclared-root', 'probe', 'build', '--root=demo/deep=../three/deep', status=1)
    assert not (probe / '.landin/build/default/x').exists()
    source.write_text(main)
    run('hosted-layout', 'probe', 'build', '--firmware-layout=ram', status=2)
    run('backslash', 'probe', 'add', r'..\lib', status=2)
    run('short-commit', 'probe', 'add', 'example.com/demo/ver', 'bad', status=2)
    package.write_text(program + 'option loud true\noption other 1\n')
    run('unknown-options', 'probe', 'build', status=1)
    run('unknown-options-json', 'probe', 'build', '--diagnostics=json', status=1)
    source.write_text(NativeCLI.WORDS % 3)
    package.write_text(program)
    run('no-main', 'probe', 'build', status=1)
    source.write_text(main)
    for name, body in (
            ('kind', 'kind thing'),
            ('bad-program', 'kind program\nprogram con cmd'),
            ('duplicate-program', 'kind program\nprogram x cmd\nprogram X cmd'),
            ('profile', 'kind library\nprofile p\nprofile q\nend q\nend p'),
            ('settings', 'kind library\nprofile p\ntarget\nrunner\nlevel x y\nprogram x cmd\nend'),
            ('unclosed', 'kind library\nprofile p'),
            ('remote-name', 'kind library\nneeds example/a/b v1.0.0\nneeds x-.org/a/b v1.0.0\n'
                            'needs example.com/core/b v1.0.0\nneeds example.com/a/nul v1.0.0'),
            ('replacement', 'kind library\ninstead\ninstead example.com/a/b example.com/a/b v1.0.0'),
            ('profiles-limit', 'kind library\n' + ''.join(
                f'profile p{i}\nend p{i}\n' for i in range(66)))):
        package.write_text('package demo/probe\n' + body + '\n')
        run(name + '-manifest', 'probe', 'tree', status=1)
    package.write_text(header + 'program con cmd\n')
    run('multiple-short', 'probe', 'build', '--diagnostics=short', status=1)
    run('multiple-json', 'probe', 'build', '--diagnostics=json', status=1)
    # A failed advertisement in an empty cache must not create even its parents.
    package.write_text(program + 'needs example.com/demo/ver v1.5.0\n')
    run('missing-tag', 'probe', 'fetch', status=1)
    package.write_text(program + 'needs example.com/demo/none v1.0.0\n')
    run('missing-repository', 'probe', 'fetch', '--update', '-v', status=1)
    package.write_text(program)
    run('missing-add-tag', 'probe', 'add', 'example.com/demo/ver', 'v1.5.0', status=1)
    assert not (work / 'cache').exists()
    shutil.rmtree(probe)

    run('init', '.', 'init', 'me/hello', 'hello')
    run('collision', '.', 'init', 'me/other', 'hello', status=2)
    run('library', '.', 'init', '--kind=library', 'me/util', 'util')
    run('local', '.', 'add', '--project=hello', '../util')
    run('local-tree', 'hello', 'tree')
    run('starter', 'hello', 'build')
    run('starter-run', 'hello', product=default)
    run('explicit', 'three', 'check', '--root=demo/util=util/', '--root=demo/deep=deep',
        '--root=demo/app=app', 'app/cmd/hello')
    run('reserved', 'three', 'check', '--root=core/text=util', 'app/cmd/hello', status=2)
    run('empty', 'three', 'check', '--root=demo/util=', 'app/cmd/hello', status=2)
    run('check-library', 'three/util', 'build')
    run('dependencies', '.', 'tree', 'three/app')
    run('mapped', 'three/app', 'build')
    run('mapped-run', 'three/app', product=default, status=2)
    run('profile', 'three', 'build', '-v', '--profile=big', 'app')
    run('profile-run', 'three/app', product=big, status=42)
    run('override', 'three/app', 'build', '--profile=big', '--option=loud=false')
    run('override-run', 'three/app', product=big, status=2)
    run('unknown', 'three/app', 'build', '--profile=none', status=2)
    phantom = work / 'three/app/greet/extra.ldn'
    phantom.write_text('import demo/deep/inner\n')
    run('phantom', 'three/app', 'build', status=1)
    phantom.write_text('import demo/missing/other\n')
    run('unserved', 'three/app', 'build', status=1)
    phantom.write_text('import demo/util/missing\n')
    run('missing', 'three/app', 'build', status=1)
    phantom.unlink()
    nested = work / 'three/app/greet/landin.package'
    nested.write_text('package demo/separate\nkind library\n')
    run('nested', 'three/app', 'build', status=1)
    nested.unlink()
    deep = work / 'three/deep/landin.package'
    deep.write_text('package demo/deep\nkind library\nneeds ../util\n')
    run('cycle', 'three/app', 'tree')
    deep.write_text('package demo/deep\nkind library\nneeds ..\\up\n')
    run('invalid', 'three/app', 'build', status=1)
    run('json', 'three/app', 'build', '--diagnostics=json', status=1)
    run('short', 'three/app', 'build', '--diagnostics=short', status=1)
    run('vendored', 'fetched', 'build')
    run('vendored-run', 'fetched', product=default, status=21)
    run('verify', 'fetched', 'fetch', '--check', '--vendor')
    lock = work / 'fetched/landin.lock'
    original = lock.read_text()
    commit = next(line.split()[3] for line in original.splitlines() if line.startswith('fetched '))
    lock.write_text(original.replace(commit, 'c' * 40))
    run('same-tree-commit', 'fetched', 'fetch', '--check')
    run('same-tree-build', 'fetched', 'build')
    lock.write_text(original)
    marker = work / 'fetched/vendor/locked'
    marker.write_text(marker.read_text() + 'older lock\n')
    run('older-marker', 'fetched', 'fetch', '--check', '--vendor')
    run('older-marker-build', 'fetched', 'build')
    lock.write_text(original[original.index('lock 1\n'):])
    run('uncommented-lock', 'fetched', 'tree')
    run('noncanonical-lock', 'fetched', 'fetch', '--check', status=1)
    lock.write_text(original.split('sha256:')[0] + 'sha256:' + '0' * 64 + '\n')
    run('wrong-tree', 'fetched', 'build', status=1)
    lock.write_text(original + 'x y z a b c\n')
    run('malformed-lock', 'fetched', 'tree', status=1)
    run('malformed-lock-build', 'fetched', 'build', status=1)
    lock.write_text(original)
    shutil.rmtree(work / 'fetched/vendor')
    run('missing-commit', 'fetched', 'fetch', status=1)
    shutil.rmtree(work / 'cache')
    lock.write_bytes(b'lock 1\ninvalid\x01\n')
    run('bad-lock', 'fetched', 'fetch', '--check', status=1)
    run('lock-failure', 'app', 'fetch', status=2, inject='flock:error=EIO:when=1')
    run('cancel', 'app', 'fetch', status=130, inject='flock:signal=SIGINT:when=1')
    run('fresh', 'app', 'fetch')
    run('build', 'app', 'build')
    run('run', 'app', product=default, status=24)
    run('cached', 'app', 'fetch', '-v')
    run('rebuild', 'app', 'build')
    run('rerun', 'app', product=default, status=24)
    run('latest', 'hello', 'add', 'example.com/demo/greet')
    words = 'example.com/demo/words'
    run('pin', 'hello', 'add', words, 'v1.0.0')
    run('unchanged', 'hello', 'add', words, 'v1.0.0')
    run('remote-tree', 'hello', 'tree')
    run('failed-add', 'hello', 'add', words, 'v1.9.0', status=1)
    run('bad-path', 'hello', 'add', 'example.com/demo/odd', 'v1.0.0', status=1)
    run('update', 'app', 'fetch', '--update', '-v')
    run('updated', 'app', 'build')
    run('updated-run', 'app', product=default, status=27)
    run('vendor', 'app', 'fetch', '--vendor')
    app = work / 'app/landin.package'
    app.write_text(manifest.replace('words v1.0.0', 'words v2.0.0'))
    run('conflict', 'app', 'fetch', status=1)
    app.write_text(manifest + 'instead example.com/demo/words ../words\n')
    # Move the old vendor aside, install the new one, then fail lock publication.
    run('backup-failure', 'app', 'fetch', status=2, inject='rename:error=EIO:when=1')
    run('vendor-failure', 'app', 'fetch', status=2, inject='rename:error=EIO:when=2')
    run('rollback', 'app', 'fetch', status=2, inject='rename:error=EIO:when=3')
    run('instead', 'app', 'fetch')
    shutil.rmtree(work / 'cache')
    run('offline', 'app', 'build')
    run('offline-run', 'app', product=default, status=60)
    run('offline-check', 'app', 'fetch', '--check', '--vendor')
    (work / 'app/vendor/example.com/demo/greet/hi/hi.ldn').write_text('-- changed\n')
    run('changed', 'app', 'build', status=1)
    return answers, products


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('--installed', action='store_true')
    parser.add_argument('--driver', type=Path, required=True)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    (out / 'bin').mkdir()
    stage_library(out, args.driver, args.installed)
    fixture = NativeCLI()
    fixture.root = out / 'seed'
    fixture.root.mkdir()
    env, _, manifest = fixture.fetch_world()
    fixture.remote_package('odd', lambda tag: {
        'landin.package': 'package demo/odd\nkind library\n',
        'nul.txt': 'not portable\n'}, ['v1.0.0'])
    results = []
    for side, source in [('ada', args.refine), ('landin', args.driver)]:
        exe = shutil.copy2(source, out / 'bin' / side)
        results.append(exercise(out / side, exe, fixture.root, env, manifest))
    (ada, left), (landin, right) = results
    assert left.keys() == right.keys()
    different = [name for name in left if left[name] != right[name]]
    print(len(left), 'executions, binary differences:', different)
    if args.installed and different:
        # The starter has one known code-size difference. Pin that
        # exception to the affected symbol and keep the raw images.
        assert different == ['starter-run'], different

        def symbols(side):
            image = out / side / 'starter-run/image'
            rows = subprocess.check_output(['nm', '-S', image], text=True).splitlines()
            return sorted(tuple(row.split()[1:]) for row in rows if len(row.split()) == 4)

        original, independent = symbols('ada'), symbols('landin')
        original.remove(('000000000000010c', 't', 'misused'))
        independent.remove(('0000000000000100', 't', 'misused'))
        assert original == independent, 'another starter symbol differs'
    failures = 0
    for name, a in ada.items():
        b = landin[name]
        if a != b or a[1] != a[0]:
            failures += 1
            paths = [p for p in a[4].keys() | b[4].keys() if a[4].get(p) != b[4].get(p)]
            print(name, 'expected', a[0], 'got', a[1], b[1],
                  'stdout' if a[2] != b[2] else '', 'stderr' if a[3] != b[3] else '',
                  len(paths), 'tree differences', sorted(paths)[:2])
    print(len(ada), 'project command pairs,', failures, 'failed')
    if failures:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
