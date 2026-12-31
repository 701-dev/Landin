"""Compare module and project tests with Ada, including the runner boundary."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

from driver_cases import stage_library, ROOT, lane_refine
from project_cases import copy_project, snapshot


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data)


def setup(work):
    copy_project(work / 'three')
    write(work / 'geometry/geometry.ldn', '''area: (x: u64) -> (n: u64) =
    n = x * x
end area
''')
    write(work / 'geometry/z_test.ldn', '''import core/test
nope: atom
test_error: (inout each: test.case) -> none ! nope =
    _ = each
    fail nope
end test_error
''')
    write(work / 'geometry/a_test.ldn', '''import core/test
test_square: (inout each: test.case) -> none =
    test.equal_u64(each, area(2), 4)
end test_square
test_area: (inout each: test.case) -> none =
    test.equal_u64(each, area(2), 5)
    test.failure(each, "another failure")
end test_area
''')
    write(work / 'geometry/refine-test-harness.ldn', '-- keep me\n')
    write(work / 'geometry/refine-test-harness-2.ldn', '-- keep me too\n')
    write(work / 'empty/main.ldn', '-- no tests\n')
    write(work / 'helpers/a_test.ldn', 'helper: () -> none =\nend helper\n')
    write(work / 'shape/a_test.ldn', 'test_bad: () -> none =\nend test_bad\n')
    write(work / 'broken/a_test.ldn', 'test_bad: () -> none =\nend other\n')
    write(work / 'both/a_test.ldn', (work / 'broken/a_test.ldn').read_text())
    write(work / 'both/z_test.ldn', (work / 'shape/a_test.ldn').read_text())
    good = '''import core/test
test_ok: (inout each: test.case) -> none =
    test.check(each, true, "ok")
end test_ok
'''
    write(work / 'plain/only_test.ldn', good)
    for folder in ('unreadable', 'restricted/m'):
        write(work / folder / 'a_test.ldn', good)
        write(work / folder / 'b_test.ldn', good.replace('test_ok', 'test_two'))
    write(work / 'restricted/landin.package', 'package demo/restricted\nkind library\n')
    write(work / 'imported/help.ldn', 'public one: u64 = 1\n')
    write(work / 'imported/broken_test.ldn', 'not a declaration\n')
    write(work / 'uses/only_test.ldn', 'import imported\n' + good.replace(
        'test.check(each, true', 'test.check(each, imported.one == 1'))
    write(work / 'p/root_test.ldn', good)
    write(work / 'mode/mode/only_test.ldn', good.replace(
        'test_ok:', 'option checked: bool = false\nfixed if checked then\n'
        'enabled: bool = true\nelse\nenabled: bool = false\nend if\ntest_ok:').replace(
        'test.check(each, true', 'test.check(each, enabled'))
    write(work / 'mode/landin.package',
          'package demo/mode\nkind library\nprofile enabled\noption checked true\nend enabled\n')
    write(work / 'p/landin.package', '''package demo/sample
kind library
profile cross
    target linux-arm64
    runner ./runner arm one two
end cross
''')
    write(work / 'p/z/only_test.ldn', good)
    write(work / 'p/a/sub/only_test.ldn', good.replace('test_ok', 'test_first'))
    write(work / 'p/core/test/local_test.ldn', good.replace('test_ok', 'test_local'))
    write(work / 'p/inner/landin.package', 'package demo/inner\nkind library\n')
    write(work / 'p/inner/hidden_test.ldn', good)
    write(work / 'none/landin.package', 'package demo/none\nkind library\n')
    write(work / 'invalid/landin.package', 'package demo/invalid\nkind unknown\n')
    write(work / 'three/app/greet/extra_test.ldn', 'import demo/deep/inner\n' + good)
    (work / 'alias').symlink_to('three/app/greet')
    write(work / 'args', 'test\n--filter=square\ngeometry\n')
    write(work / 'runner', f'#!{sys.executable}\n' + r'''
import json, os, signal, stat, sys
from pathlib import Path
image = Path(sys.argv[-1])
assert sys.argv[-1] == "./tests"
base = Path.cwd()
assert base.parent == Path(os.environ["TMPDIR"]) and base.name.startswith("refine-test-")
assert stat.S_IMODE(base.stat().st_mode) == 0o700 and image.is_file()
assert not (base / "entry").exists()
with open(os.environ["RECORD"], "a") as out:
    print(json.dumps(sys.argv[1:]), file=out)
mode = sys.argv[1]
if mode == "cancel":
    os.kill(os.getppid(), signal.SIGINT)
    signal.pause()
if mode in ("unexpected", "verbose"):
    print("@landin-test run 0\nfrom a test\n@landin-test done 0\n@landin-test end")
    sys.exit(int(mode == "unexpected"))
if mode == "stop":
    print("before\n@landin-test run 0\ntext @landin-test done 7", flush=True)
    sys.exit(7)
if mode == "report":
    print("@landin-test run 0\npartial@landin-test bogus@landin-test fail 999 2 3 broken")
    print("@landin-test done 0\n@landin-test end")
    sys.exit(1)
if mode == "firmware":
    print("from board", end="")
    sys.exit(int(sys.argv[2]))
if mode == "arm":
    os.execlp("qemu-aarch64", "qemu-aarch64", image)
os.execl(image, image)
''')
    (work / 'runner').chmod(0o700)
    (work / 'p/runner').symlink_to('../runner')


def cases():
    yield 'order', '.', 0, ['--list', 'geometry']
    yield 'filters', '.', 0, ['--list', '--filter=area', '--filter=err', 'geometry']
    yield 'source', '.', 0, ['--list', './geometry/geometry.ldn']
    yield 'root', '.', 0, ['--list', '--root=demo/lib=geometry', 'demo/lib']
    yield 'unreadable-root', '.', 1, ['--list', '--root=invalid=nope', 'plain']
    yield 'unmatched', '.', 2, ['--filter=none', 'geometry', 'plain']
    yield 'empty-list', '.', 2, ['--list', '--filter=none', 'geometry']
    yield 'some', '.', 0, ['--filter=square', 'plain', 'geometry']
    yield 'failed', '.', 1, ['geometry']
    yield 'imports', '.', 0, ['--root=.', 'uses']
    yield 'verbose', '.', 0, ['-v', '--runner=./runner verbose', 'plain']
    yield 'unexpected', '.', 1, ['--runner=./runner unexpected', 'plain']
    yield 'no-dir', '.', 1, ['plain']
    yield 'response', '.', 0, ['@args']
    yield 'library', '.', 0, ['core/fault']
    yield 'library-file', '.', 2, ['core/fault/absent.ldn']
    yield 'absent', '.', 2, ['missing']
    yield 'no-operand', '.', 2, []
    yield 'multiple', '.', 2, ['--list', 'plain', 'absent', 'helpers']
    yield 'multi-json', '.', 2, ['--diagnostics=json', 'helpers', 'absent', 'shape']
    yield 'mixed-json', '.', 2, ['--diagnostics=json', 'absent', 'broken', 'shape', 'broken']
    yield 'mixed', '.', 2, ['absent', 'broken', 'plain']
    yield 'empty', '.', 2, ['empty']
    yield 'no-declarations', '.', 2, ['helpers']
    yield 'no-profile', '.', 2, ['--profile=no', 'plain']
    for style in ('human', 'short', 'json'):
        yield 'shape-' + style, '.', 1, ['--diagnostics=' + style, 'shape']
        yield 'syntax-' + style, '.', 1, ['--diagnostics=' + style, '--list', 'broken']
    yield 'both', '.', 1, ['--list', '--diagnostics=json', 'both']
    yield 'compile-error', '.', 1, ['broken']
    yield 'runner', '.', 0, ['--runner=./runner  native   a b', 'plain']
    missing = ['--runner=no-such-test-runner', 'plain']
    yield 'missing-runner', '.', 1, missing
    yield 'runner-discovery', '.', 2, [*missing, 'absent']
    yield 'runner-compile', '.', 1, [*missing, 'broken']
    yield 'runner-json', '.', 2, ['--diagnostics=json', *missing, 'broken', 'absent']
    yield 'unreadable', '.', 1, ['unreadable'], 'unreadable/b_test.ldn'
    yield 'unreadable-mixed', '.', 2, ['absent', 'unreadable', 'plain'], 'unreadable/b_test.ldn'
    yield 'unreadable-json', '.', 2, ['--diagnostics=json', 'broken', 'unreadable', 'absent'], 'unreadable/b_test.ldn'
    yield 'unreadable-import', '.', 1, ['--root=.', 'uses'], 'imported/help.ldn'
    yield 'unreadable-project', 'restricted', 1, [], 'restricted/m/b_test.ldn'
    yield 'parents', 'p/a/sub', 2, ['--list', '../..']
    yield 'stop', '.', 1, ['--runner=./runner stop', 'geometry']
    yield 'report', '.', 1, ['--runner=./runner report', 'plain']
    yield 'cancel', '.', 130, ['--runner=./runner cancel', 'plain', 'geometry']
    yield 'cross', '.', 0, ['--target=linux-arm64', 'plain']
    yield 'cross-run', '.', 0, ['--target=linux-arm64', '--runner=./runner arm', 'plain']
    for rc in (0, 3):
        yield 'firmware-' + str(rc), '.', int(rc != 0), [
            '--target=cortex-m0', '--runner=./runner firmware ' + str(rc), 'plain']
    yield 'walk', 'p', 0, ['--list']
    yield 'project-cancel', 'p', 130, ['--runner=./runner cancel', 'a/sub', 'z']
    yield 'project-unmatched', 'p', 2, ['--filter=none']
    yield 'project', 'p', 0, []
    yield 'dot', 'p', 0, ['--list', './core/test']
    yield 'profile', 'p', 0, ['--profile=cross', 'a/sub']
    yield 'override', 'p', 0, ['--profile=cross', '--runner=./runner native',
                               '--target=linux-x86-64', 'z']
    yield 'option', 'mode', 0, ['--profile=enabled']
    yield 'option-override', 'mode', 1, ['--profile=enabled', '--option=checked=false']
    yield 'bad-profile', 'p', 2, ['--profile=unknown']
    yield 'no-tests', 'none', 2, []
    yield 'bad-project', 'invalid', 1, ['--list']
    yield 'dependency', 'three/util', 0, []
    yield 'phantom', 'three/app', 1, ['--root=.', 'greet']
    yield 'alias', 'three/app', 1, ['../../alias']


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
    work = out / 'work'
    work.mkdir()
    setup(work)
    tmp = out / 'tmp space'
    tmp.mkdir()
    initial = snapshot(work)
    failures = []
    for side, source in [('ada', args.refine), ('landin', args.driver)]:
        shutil.copy2(source, out / 'bin' / side)
    for name, cwd, status, words, *inaccessible in cases():
        answers = []
        for side in ('ada', 'landin'):
            folder = out / name / side
            folder.mkdir(parents=True)
            record = folder / 'runner'
            env = dict(os.environ, TMPDIR=str(tmp), RECORD=str(record))
            if name == 'no-dir':
                env['TMPDIR'] = str(work / 'args')
            cmd = [out / 'bin' / side]
            if name != 'response':
                cmd.append('test')
            # Leave one readable declaration for discovery. The loader
            # must still report the inaccessible source during compilation.
            denied = work / inaccessible[0] if inaccessible else None
            if denied:
                mode = denied.stat().st_mode
                denied.chmod(0)
            try:
                result = subprocess.run([*cmd, *words], cwd=work / cwd, env=env,
                                        capture_output=True, timeout=90)
            finally:
                if denied:
                    denied.chmod(mode)
            if denied:
                assert b'L0003' in result.stderr, (name, side, result)
            (folder / 'stdout').write_bytes(result.stdout)
            (folder / 'stderr').write_bytes(result.stderr)
            (folder / 'status').write_text(str(result.returncode) + '\n')
            assert not list(tmp.iterdir()), (name, side, 'leaked temporary files')
            assert snapshot(work) == initial, (name, side, 'changed source tree')
            calls = record.read_text() if record.exists() else ''
            if '--runner=no-such-test-runner' not in words and (
                    any(w.startswith('--runner=') for w in words) or name == 'profile'):
                assert calls, (name, side, result)
            answers.append((result.returncode, result.stdout, result.stderr, calls))
        if answers[0] != answers[1] or answers[0][0] != status:
            print(name, 'expected', status, *[str(a)[:900] for a in answers], sep='\n')
            failures.append(name)
    print(len(list(cases())), 'pairs, differences:', failures)
    return int(bool(failures))


if __name__ == '__main__':
    sys.exit(main())
