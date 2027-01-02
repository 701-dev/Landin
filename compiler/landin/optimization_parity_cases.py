"""Compare complete optimized assembly and run the paired Linux x86-64 programs."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

import driver_cases
import measure

ROOT = driver_cases.ROOT
TARGET = 'linux-x86-64'

# A separate projection of the same nested slice needs the bootstrap's
# overlap test. The update has a loop-carried dependency when the
# destination starts one element above the source.
OVERLAP = """view: type = struct
    data: []mut u32
end view

public update: (v: view, src: []u32) -> none =
    for i in usize(0)..<lenof v.data do
        v.data[i] = v.data[i] +% src[i]
    end for
end update

public main: () -> (code: i32) =
    mut words: [17]u32 = [of u32(1)]
    v: view = (data: words[1..<17])
    update(v, words[0..<16])
    code = 1
    for i in usize(0)..<17 do
        return when words[i] <> u32(i + 1)
    end for
    code = 0
end main
"""

# The switch is compiled only. Neither external call may inherit dirty YMM lanes.
UPPER = """public switch: (inout a: [8]f32, b: [8]f32, x: f64, next: usize) -> (n: usize) =
    a = a + b
    n = usize(x)
    compiler.stack_switch(addr n, next)
end switch
"""


def compare(ada, landin, folder, name, args, oracle=None, patterns=()):
    images = []
    for compiler in (ada, landin):
        out = folder / 'program'
        command = [compiler, 'compile', f'--library={ROOT}', f'--target={TARGET}',
                   *args, '-o', out]
        subprocess.run([*command, '--emit=asm'], cwd=folder, check=True)
        assembly = out.read_bytes()
        for pattern in patterns:
            if not re.search(pattern, assembly):
                raise AssertionError(f'{name}: missing {pattern!r} in {compiler}')
        out.unlink()
        image = None
        if oracle:
            subprocess.run(command, cwd=folder, check=True)
            oracle(out)
            image = out.read_bytes()
            out.unlink()
        images.append((assembly, image))
    if images[0] != images[1]:
        raise AssertionError(f'{name}: different assembly or executable')
    print(name, 'matched', flush=True)


def check(ada, landin, folder):
    src = folder / 'main.ldn'
    src.write_text(OVERLAP)
    compare(ada, landin, folder, 'overlap',
            ['--level=x86-64-v1', '--optimize=speed', '--specialize=auto', src],
            lambda exe: subprocess.run([exe], check=True),
            # Both reads need a guard, including the projected destination.
            [rb'subq \$1, (%\w+)\n\tcmpq \$15, \1\n\tjb ',
             rb'subq \$1, (%\w+)\n\tcmpq \$15, \1\n\tjae '])
    src.write_text(UPPER)
    compare(ada, landin, folder, 'upper lanes',
            ['--level=x86-64-v3', '--optimize=size', src],
            patterns=[rb'%ymm', rb'vzeroupper\n\tcall .*decode', rb'vzeroupper\n\tcall .*stack_switch'])
    # Exercise register sums and fused multiply-add even on a host that
    # cannot execute AVX2. The executable checks below use the base level.
    for fixture, pattern in (('optimize-narrow', rb'vaddss '),
                             ('dense-multiply-fused', rb'vfmadd231sd ')):
        base = driver_cases.FIXTURES / 'runtime' / fixture
        meta = driver_cases.fixture_meta.read(base)
        compare(ada, landin, folder, fixture,
                ['--level=x86-64-v3', '--optimize=speed', '--specialize=auto',
                 *meta.library_arguments(base), *meta.source_arguments(base)],
                patterns=[pattern])
    for fixture, opt, spec in (
            ('counted-loops-on-lanes', 'speed', 'auto'),
            ('distinct-equality-over-atoms-and-pointers', 'none', 'off'),
            ('field-conformance', 'speed', 'auto'),
            ('field-conformance', 'speed', 'all'),
            ('benchmark-game-n-body', 'size', 'auto'),
            ('benchmark-game-spectral-norm', 'speed', 'auto'),
            ('measure-library-wire', 'size', 'auto'),
            ('measure-library-text', 'speed', 'auto')):
        base = driver_cases.FIXTURES / 'runtime' / fixture
        meta = driver_cases.fixture_meta.read(base)
        compare(ada, landin, folder, f'{fixture} {opt}/{spec}',
                ['--level=x86-64-v1', f'--optimize={opt}', f'--specialize={spec}',
                 *meta.library_arguments(base), *meta.source_arguments(base)],
                lambda exe: measure.oracle(exe, meta, base, []))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ada', type=Path)
    parser.add_argument('landin', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        check(args.ada.resolve(), args.landin.resolve(), Path(work))
