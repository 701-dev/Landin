"""Compare complete installations and rehearse fallback in a private prefix on Linux or macOS."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import uuid

import driver_cases
from installed_cases import (BIN, HERE, LIB, ROOT, SPLITS, TOOLS, compare, digest, host_target,
                             lane_refine, package, relocate, require, verify)
import emit_manifest


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')


def inventory(root):
    return {str(p.relative_to(root)): digest(p) for p in sorted(root.rglob('*')) if p.is_file()}


def baselines(out):
    """Freeze the measurement inputs independently of either compiler."""
    measure = ROOT / 'compiler/tests/measure'
    for name in ('baselines', 'noise'):
        shutil.copytree(measure / name, out / name)
    for path in measure.glob('*.json'):
        shutil.copyfile(path, out / path.name)
    shutil.copytree(ROOT / 'compiler/tests/records', out / 'records')
    for name in ('scaling.py', 'scaling.sh', 'scaling_exec.c', 'image_bounds.py',
                 'measure.py', 'measure_count.py'):
        shutil.copyfile(ROOT / 'scripts' / name, out / name)
    write(out / 'sha256.json', inventory(out))


def select(out, prefix):
    """Replace one directory link. No individual tool can stay behind."""
    link = out / 'current'
    stage = out / 'next'
    stage.symlink_to(prefix.relative_to(out), target_is_directory=True)
    stage.replace(link)
    return link / BIN


def check_selection(out, prefix):
    # macOS spells its temporary directory through /var -> /private/var.
    # Resolve only the common parent, keeping the expected installation fixed.
    prefix = out.resolve(strict=True) / prefix.relative_to(out)
    exe = out / 'current' / BIN
    require(exe.resolve(strict=True) == prefix / BIN, exe)
    manifest = json.loads((prefix.parent / 'installation.json').read_text())
    names = {str(BIN), *(str(TOOLS / f'refine-{name}') for name in SPLITS)}
    require(manifest['executables'].keys() == names, prefix)
    for name, expected in manifest['executables'].items():
        require(digest(out / 'current' / name) == expected, name)
    require(verify(exe, prefix) == manifest['version'], prefix)


def changed_hashes(refine, build, out):
    """Force collisions in the name, value and branch tables in a private source copy."""
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        tree = Path(tmp)
        sources = tree / 'compiler/landin'
        shutil.copytree(HERE, sources, ignore=shutil.ignore_patterns('__pycache__'))
        edits = {
            'driver/front.ldn': ('index: heads[0..<8193]', 'index: heads[0..<2]'),
            'optimization/numbering.ldn': ('k: usize = usize(key)', 'k: usize = usize(key) % 1'),
            'aarch64/branches.ldn': ('usize(text[i])) % 4096', 'usize(text[i])) % 1'),
            # Keep the probing range intact. Only the initial slot changes.
            'thumb/branches.ldn': ('usize(name[i])) % limit', 'usize(name[i])) % 1'),
            'rvcompact/flow.ldn': ('usize(text[i])) % 4096', 'usize(text[i])) % 1'),
            'xtmachine/compact.ldn': ('hash % u64(lenof labels)', 'hash % 1'),
            'xtplace/parse.ldn': ('usize(s[i])) % size', 'usize(s[i])) % 1'),
        }
        for name, (old, new) in edits.items():
            path = sources / name
            text = path.read_text()
            require(text.count(old) == 1, name)
            path.write_text(text.replace(old, new))
        driver = out / 'refine'
        subprocess.run([refine, 'compile', '--root=.', f'--library={ROOT}', '--link=libc',
                        '-L', build, 'compiler/landin/native_driver/main.ldn',
                        build / 'identity.ldn', '-o', driver], cwd=tree, check=True, timeout=900)
        require(digest(driver) != digest(build / BIN), 'unchanged collision-control executable')
        write(out / 'control.json', dict(edits=edits, sha256=digest(driver)))
        return driver


def requests(targets):
    """Exercise all reported levels, all nine pass settings, and each source debug format."""
    levels = {t['name']: t for t in targets if t['emission']}
    require(levels.keys() == set(emit_manifest.TARGETS), levels.keys())
    simple = driver_cases.source('runtime/add-exits-with-its-sum')
    for name, target in levels.items():
        for level in target['levels'].split(', '):
            base = ['compile', f'--library={ROOT}', '--target=' + name, '--level=' + level]
            if not name.startswith('wasm32'):
                base += ['--emit=asm']
            base += ['main.ldn', '-o', 'product']
            for opt, spec in emit_manifest.PROFILES:
                yield f'{name}/{level}/{opt}-{spec}', [
                    *base, '--optimize=' + opt, '--specialize=' + spec], simple
            if target['debug'] != 'none':
                yield f'{name}/{level}/debug', [*base, '--debug=' + target['debug']], simple

    # Exercise the supported firmware path as well as a request without
    # an entry. Use a larger import graph to stress the collision control.
    # Multiple targets in one routine exercise the Thumb probe sequence.
    firmware = b"""mut count: u32 = 1
start: () -> none =
    if count == 0 then
        count = 3
    elsif count == 1 then
        count = 7
    else
        count += 1
    end if
end start
"""
    for level in levels['cortex-m0']['levels'].split(', '):
        for opt, spec in emit_manifest.PROFILES:
            yield f'firmware/{level}/{opt}-{spec}', [
                'compile', f'--library={ROOT}', '--target=cortex-m0', '--level=' + level,
                '--emit=asm', '--firmware-entry=start', '--optimize=' + opt,
                '--specialize=' + spec, 'main.ldn', '-o', 'product'
            ], firmware
    for name in ('linux-x86-64', 'linux-arm64'):
        for opt in ('none', 'size', 'speed'):
            yield f'binary-trees/{name}/{opt}', [
                'compile', f'--library={ROOT}', '--target=' + name, '--emit=asm',
                '--optimize=' + opt, '--specialize=auto', 'main.ldn', '-o', 'product'
            ], driver_cases.source('runtime/benchmark-game-binary-trees')


def capture(folder, label, exe, args, data):
    # Reuse the spelling of cwd and output, even during rollback. Debug
    # paths, the source map and any extra output all participate.
    work = folder / 'work'
    try:
        status = driver_cases.run(exe, work, 'matrix', args, data)
    finally:
        work.rename(folder / label)
    return dict(status=status, files=inventory(folder / label))


def matrix(out, reference, candidate, collisions):
    catalogue = subprocess.check_output([reference, 'targets', '--json'])
    (out / 'targets.json').write_bytes(catalogue)
    require(catalogue == subprocess.check_output([candidate, 'targets', '--json']), 'target lists')
    failures = []
    changes = []
    results = {}
    for key, args, data in requests(json.loads(catalogue)['targets']):
        folder = out / key
        folder.mkdir(parents=True)
        write(folder / 'arguments.json', args)
        pair = {}
        for label, exe in [('ada', reference), ('landin', candidate), ('collisions', collisions)]:
            pair[label] = capture(folder, label, exe, args, data)
        results[key] = pair
        require(pair['ada']['status'] == 0 and 'product' in pair['ada']['files'],
                (key, (folder / 'ada/stderr').read_text()))
        if pair['ada'] != pair['landin']:
            failures.append(key)
        if pair['landin'] != pair['collisions']:
            changes.append(key)
    write(out / 'results.json', results)
    write(out / 'differences.json', failures)
    write(out / 'collision-changes.json', changes)
    print(f'{len(results)} target requests, {len(failures)} differences from Ada, '
          f'{len(changes)} changes under forced collisions', flush=True)
    return failures, changes


def check_collisions(changes):
    require(not changes, f'forced collisions changed {len(changes)} results: {changes}')
    print('Forced collisions preserved all results.', flush=True)


def host_manifest(out):
    """Recheck the retained files before comparing host-independent requests."""
    ada = json.loads((out / 'ada/installation.json').read_text())['version']
    landin = json.loads((out / 'landin/installation.json').read_text())
    catalogue = json.loads((out / 'matrix/targets.json').read_text())
    results = json.loads((out / 'matrix/results.json').read_text())
    cases = {key: (args, data) for key, args, data in requests(catalogue['targets'])}
    require(cases.keys() == results.keys(), cases.keys() ^ results.keys())
    comparable = {}
    replay = {}
    changes = []
    for key, (args, data) in cases.items():
        folder = out / 'matrix' / key
        saved = json.loads((folder / 'arguments.json').read_text())
        # Only the absolute checkout root can change between the hosts.
        require(len(saved) == len(args) and all(
            a == b or (a == f'--library={ROOT}' and b.startswith('--library=/'))
            for a, b in zip(args, saved)), folder)
        pair = results[key]
        require(pair.keys() == {'ada', 'landin', 'collisions'}, key)
        require(pair['ada']['status'] == 0 and 'product' in pair['ada']['files'], key)
        for label, record in pair.items():
            path = folder / label
            require((path / 'main.ldn').read_bytes() == data, path)
            require(record['files'] == inventory(path), path)
            require(int((path / 'status').read_text()) == record['status'], path)
        if pair['landin'] != pair['collisions']:
            changes.append(key)
        if pair['ada'] != pair['landin']:
            replay[key] = pair['ada']
            require(inventory(folder / 'rebuilt') == pair['ada']['files'], folder)
        # Source debugging records the absolute working directory.
        if not key.endswith('/debug'):
            comparable[key] = pair
    check_collisions(changes)
    require(changes == json.loads((out / 'matrix/collision-changes.json').read_text()), out)
    require(list(replay) == json.loads((out / 'matrix/differences.json').read_text()), out)
    if replay:
        require(replay == json.loads((out / 'rollback/repeated.json').read_text()), out)
    for key in ('source_digest', 'mode', 'host_triplet'):
        require(landin['version'][key] == ada[key], key)
    control = json.loads((out / 'collision-control/control.json').read_text())
    identity = (ada['source_digest'], landin['landin_sources'], ada['mode'], catalogue,
                control['edits'])
    return ada['host_triplet'], identity, comparable


def compare_hosts(first, second):
    """Check both implementations across native hosts, including the collision control."""
    left, inputs, a = host_manifest(first)
    right, other, b = host_manifest(second)
    require(left != right, 'need distinct native compiler hosts')
    require(inputs == other, 'compiler inputs, mode or target catalogue differ')
    differences = [key for key in a if a[key] != b[key]]
    require(not differences, differences)
    print(f'{len(a)} non-debug requests agree across {left} and {right}, including refusals')


def rebuild(refine, out):
    """Build the same inputs in a never-used object directory, including every split."""
    mode = refine.parents[1].name
    tag = 'rollback-' + uuid.uuid4().hex
    build = ROOT / 'compiler/ada/build' / tag / mode
    require(not build.parent.exists(), build.parent)
    env = os.environ | dict(LANDIN_BUILD_MODE=mode, LANDIN_BUILD_TAG=tag, LANDIN_LINK='dynamic')
    for key in ('LANDIN_BUILD_VARIANT', 'LANDIN_BUILD_REUSE', 'LANDIN_BUILD_INCREMENTAL'):
        env.pop(key, None)
    with (out / 'build.log').open('wb') as log:
        subprocess.run([ROOT / 'scripts/build.sh', '--compiler-only', '-q'], cwd=ROOT, env=env,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    prefix = relocate(refine, build, out, 'ada')
    shutil.rmtree(build)
    build.parent.rmdir()
    return prefix


def repeat(folder, rebuilt, reference):
    args = json.loads((folder / 'arguments.json').read_text())
    source = (folder / 'ada/main.ldn').read_bytes()
    actual = capture(folder, 'rebuilt', rebuilt, args, source)
    require(actual == reference, (folder, actual))
    return actual


def native(exe, out):
    """Run each installation through the same independent oracles."""
    out.mkdir()
    # The fixture tree names the checkout as its library root. A second
    # physical copy adds L0016, even if its contents are identical.
    fixture = out / 'fixture-prefix'
    (fixture / BIN.parent).mkdir(parents=True)
    (fixture / LIB.parent).mkdir()
    (fixture / LIB).symlink_to(ROOT, target_is_directory=True)
    shutil.copy2(exe, fixture / BIN)
    require(digest(exe) == digest(fixture / BIN), exe)
    fixtures = ['positive/binding-inferred', 'negative/r491-match-extra-paren',
                'negative/inout-field-beside-a-view-of-its-binding',
                'runtime/add-exits-with-its-sum', 'abi/link-symbol-exports', 'abi/r670-noreturn']
    if host_target() == 'darwin-arm64':
        fixtures.extend(['abi/darwin-stack-composite-slots', 'abi/darwin-varargs-stack-slots'])
        debugger = 'lldb'
        session = [sys.executable, ROOT / 'compiler/tests/dap/session.py',
                   '--refine', exe, '--debugger=lldb', '--output', out / 'debugging']
    else:
        fixtures.append('abi/auxiliary-from-c')
        home = os.environ.get('LANDIN_GNAT_HOME') or Path(shutil.which('gnat')).parents[1]
        debugger = 'gdb'
        session = [sys.executable, ROOT / 'compiler/tests/debugging/check.py',
                   '--refine', exe, '--toolchain', home, '--output', out / 'debugging',
                   '--workload=switch']
    commands = {'fixtures': [ROOT / 'scripts/fixture-compiler.sh', fixture / BIN,
                             *('--fixture=' + name for name in fixtures)],
                debugger: session}
    results = {}
    for name, cmd in commands.items():
        with (out / (name + '.log')).open('wb') as log:
            results[name] = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT).returncode
        print(out.name, name, results[name], flush=True)
    write(out / 'status.json', results)
    return results


def darwin_commands(refine, driver, out):
    """The matrix names every target explicitly. Also link and run with the host default."""
    source = out / 'main.ldn'
    source.write_bytes(driver_cases.source('runtime/add-exits-with-its-sum'))
    for exe in (refine, driver):
        run = subprocess.run([exe, 'run', source], cwd=out, capture_output=True, timeout=60)
        require((run.returncode, run.stdout, run.stderr) == (42, b'', b''), run)
    for name in SPLITS:
        ada, landin = [subprocess.run([exe, name, '--help'], cwd=out, capture_output=True,
                                      timeout=60) for exe in (refine, driver)]
        require(ada.returncode == landin.returncode == 0 and ada.stdout
                and ada.stdout == landin.stdout and ada.stderr == landin.stderr, (ada, landin))
    print('Darwin native run and split command help passed', flush=True)


def installed_checks(refine, prefix, out):
    out.mkdir()
    if host_target() == 'linux-x86-64':
        compare(refine, prefix, out)
    else:
        # The debugger transcript uses an x86-64 QEMU remote.
        import server_cases
        if host_target() == 'darwin-arm64':
            darwin_commands(refine, prefix / BIN, out)
        print('FILTERED arm64 installed tools: language server', flush=True)
        require(server_cases.compare(refine, prefix / BIN, prefix / LIB) == 0, 'language server')


def run(refine, out):
    out.mkdir()
    baselines(out / 'performance')
    for part in ('ada', 'landin', 'rollback', 'matrix'):
        (out / part).mkdir()
    ada = relocate(refine, refine.parents[1], out / 'ada', 'ada')
    select(out, ada)
    check_selection(out, ada)
    landin = package(refine, out / 'landin')
    collisions = changed_hashes(refine, out / 'landin/build', out / 'collision-control')
    return exercise(refine, out, ada, landin, collisions)


def exercise(refine, out, ada, landin, collisions):
    candidate = select(out, landin)
    try:
        check_selection(out, landin)
        failures, changes = matrix(out / 'matrix', ada / BIN, candidate, collisions)
        replay = sorted(set(failures) | set(changes))
        expected = native(ada / BIN, out / 'native-ada')
        observed = native(candidate, out / 'native-landin')
        require(not any(expected.values()), 'Ada failed a native check')
        installed = False
        try:
            installed_checks(refine, landin, out / 'installed')
            installed = True
        except (AssertionError, SystemExit) as problem:
            print('Installed comparison failed:', problem, flush=True)
    finally:
        select(out, ada)
        check_selection(out, ada)
    if replay or expected != observed or not installed:
        print('Restored the Ada installation. Rebuilding from clean.', flush=True)
        clean = rebuild(refine, out / 'rollback')
        rebuilt = select(out, clean)
        check_selection(out, clean)
        results = json.loads((out / 'matrix/results.json').read_text())
        repeated = {key: repeat(out / 'matrix' / key, rebuilt, results[key]['ada'])
                    for key in replay}
        write(out / 'rollback/repeated.json', repeated)
        require(native(rebuilt, out / 'native-rebuilt') == expected, 'rebuilt native checks')
        if not installed:
            installed_checks(refine, clean, out / 'rollback/installed')
        check_collisions(changes)
        print(f'{len(repeated)} restored results matched Ada. Candidate rejected.', flush=True)
        return 1
    print('Target and installed comparisons passed. Ada remains selected.')
    return 0


def main():
    if sys.argv[1:2] == ['compare-hosts']:
        parser = argparse.ArgumentParser(description=compare_hosts.__doc__)
        parser.add_argument('first', type=Path)
        parser.add_argument('second', type=Path)
        args = parser.parse_args(sys.argv[2:])
        compare_hosts(args.first, args.second)
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error('the comparisons require Python assertions')
    if host_target() not in ('linux-x86-64', 'linux-arm64', 'darwin-arm64'):
        parser.error('requires a native Linux x86-64, Linux arm64 or Darwin arm64 build')
    return run(args.refine.resolve(), args.out.resolve())


if __name__ == '__main__':
    sys.exit(main())
