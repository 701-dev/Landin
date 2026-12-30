"""Compare complete stage JSON with the Ada driver on a deterministic clock."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from files_cases import ROOT, require

sys.path.insert(0, str(ROOT / 'scripts'))
import lane_refine

HERE = ROOT / 'compiler/landin'
MAIN = b'main: () -> (code: i32) = code = 0 end main\n'
MODES = ('none', 'size', 'speed')


def reference(out, *linker):
    directory = out / 'reference'
    subprocess.run(['gprbuild', '-p', '-P', HERE / 'reference.gpr',
                    'stage_reports_reference.adb', *linker], cwd=ROOT, check=True,
                   env=os.environ | {'REFERENCE_OUTPUT': str(directory)})
    return directory / 'stage_reports_reference'


def compile_probe(refine, out, name, mode):
    exe = out / (name + '-' + mode)
    subprocess.run([*lane_refine.command(refine, 'compile'), '--root=.', '--library=.',
                    '--link=libc', '--optimize=' + mode, '-L', out,
                    f'compiler/landin/{name}_probe', '-o', exe],
                   cwd=ROOT, check=True, timeout=300)
    return exe


def half(value):
    return value.to_bytes(2, 'big')


def frame(value):
    return half(len(value)) + value


def request(sources, declarations, items, depth, batches, capacity=8192):
    data = half(capacity) + half(len(sources))
    for index, (path, logical, content, nodes) in enumerate(sources, 1):
        data += half(index) + frame(path) + frame(logical) + frame(content) + half(nodes)
    data += half(declarations) + half(items) + half(depth) + half(len(batches))
    for batch in batches:
        data += half(len(batch)) + b''.join(map(half, batch))
    return data


def run(exe, data, status=0):
    result = subprocess.run([exe], input=data, capture_output=True, timeout=10)
    require(result.returncode == status and not result.stderr, (exe.name, result))
    return result.stdout


def compare(oracle, programs, out):
    # The counts are supplied at the same seam as in the driver. The
    # expected report, including every sample, comes from Driver.Execute.
    main = (b'main.ldn', b'', MAIN, 9)
    unusual = (b'd/q"\\\t\x0f\xc3\xa9\xff.ldn', b'', MAIN, 9)
    root = (b'main.ldn', b'', b'import a/b\nmain: () -> (code: i32) = code = b.x end main\n', 13)
    lib = (b'a/b/lib.ldn', b'a/b', b'public x: i32 = 3\n', 4)
    bad = (b'main.ldn', b'', MAIN.replace(b'= 0', b'= x'), 9)
    broken = (b'main.ldn', b'', MAIN.split(b' end')[0], 9)
    entry = (b'main.ldn', b'', b'public ' + MAIN, 9)
    asm = ['--link=libc', '--emit=asm', '-o', 'out.s']
    cases = [
        ('missing', [], [], 0, 0, 1, [], 1),
        ('parse', [], [broken], 0, 0, 2, [[1]], 1),
        ('resolution', [], [bad], 2, 0, 4, [[1]], 1),
        ('import', ['--root=.'], [root, lib], 3, 2, 6, [[1], [2]], 0),
        ('name', [], [unusual], 2, 1, 6, [[1]], 0),
        ('assembly', asm, [main], 2, 1, 7, [[1]], 0),
        ('arm64', [*asm, '--target=linux-arm64'], [main], 2, 1, 7, [[1]], 0),
        ('executable', ['--emit=exe', '--link=libc', '-o', 'out'], [entry], 2, 1, 8, [[1]], 0),
        ('early', ['--target=cortex-m0', '--debug=full', '--emit=asm'], [], 0, 0, 0, [], 1),
    ]
    for name, options, sources, decls, items, depth, batches, status in cases:
        work = out / name
        work.mkdir()
        for path, _, content, _ in sources:
            f = work / os.fsdecode(path)
            f.parent.mkdir(exist_ok=True, parents=True)
            f.write_bytes(content)
        first = sources[0][0] if sources else b'absent.ldn'
        r = subprocess.run([oracle, '--stage-report=stage', *options, first],
                           cwd=work, capture_output=True, timeout=30)
        require(r.returncode == status and (work / 'stage').exists(), (name, r))
        expected = (work / 'stage').read_bytes()
        data = request(sources, decls, items, depth, batches, len(expected))
        for exe in programs:
            actual = run(exe, data)
            require(actual == expected, (name, exe.name, expected, actual))
            require(not run(exe, half(len(expected) - 1) + data[2:], 1), 'partial result')
            require(not run(exe, half(0) + data[2:]), 'disabled observer')
        print(name, len(expected), 'bytes matched Ada at none, size and speed', flush=True)

    # Unequal totals reveal a misplaced id. The second source has no
    # callbacks, as can happen when an earlier source fails.
    for exe in programs:
        data = request([root, lib], 0, 0, 2, [[1], [1]])
        report = json.loads(run(exe, data))
        require([[step['processor_us'] for step in s['steps']] for s in report['sources']]
                == [[20, 20], [0, 0]], report)
        require(report['stages'][1]['processor_us'] == 90, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as name:
        out = Path(name)
        oracle = reference(out)
        programs = [compile_probe(args.refine, out, 'stage_reports', mode) for mode in MODES]
        compare(oracle, programs, out)


if __name__ == '__main__':
    main()
