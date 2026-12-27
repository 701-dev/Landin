"""Run from the root of a source archive. Only --refine needs a prior build."""
import argparse
import hashlib
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import lane_refine  # noqa: E402

host = {'x86_64': 'x86_64', 'aarch64': 'arm64'}.get(platform.machine())
if not host:
    raise SystemExit('the trial needs Linux amd64 or arm64')

trial = Path('compiler/trial')
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('output', type=Path)
lane_refine.argument(parser, required=False, help='compare with a native compiler')
args = parser.parse_args()
if args.refine and host != 'x86_64':
    raise SystemExit('--refine compares both targets from Linux amd64')
out = args.output.resolve()
out.mkdir()
python = [sys.executable, '-I', '-B']


def run(command, data=b'', status=0, expected=None):
    print('+', *command, 'input', len(data), 'bytes', flush=True)
    job = subprocess.run(command, input=data, stdout=subprocess.PIPE, timeout=30)
    print('status', job.returncode, 'output', len(job.stdout), flush=True)
    if job.returncode != status or (expected is not None and job.stdout != expected):
        raise SystemExit(f'unexpected result for {command}: {job.stdout[:120]!r}')
    return job.stdout


def build(name, arch):
    source = trial / name
    target = out / f'{name}-{arch}'
    script = target.with_suffix('.py')
    script.write_bytes(run(python + [trial / 'translate.py', source, arch]))
    commands = [python + [script]]
    if args.refine:
        machine = 'x86-64' if arch == 'x86_64' else arch
        run([args.refine, 'compile', '--library=.', '--root=.', '--link=libc',
             '--target=linux-' + machine, source, '-o', target])
        commands.append(([target] if arch == 'x86_64' else ['qemu-aarch64', target]))
    return commands


def link(name, assembly, arch):
    cross = arch != host
    gcc = ['aarch64-linux-gnu-gcc'] if cross else ['gcc']
    source = out / (name + '.s')
    source.write_bytes(assembly)
    binary = out / name
    run(gcc + ['-s', '-Wl,-z,noexecstack', source, '-o', binary])
    return ['qemu-aarch64', binary] if cross else [binary]


# The translator should identify an unsupported Landin statement before
# executing any generated code.
with tempfile.TemporaryDirectory() as directory:
    example = Path(directory) / 'main.ldn'
    example.write_text('public main: () -> (code: i32) =\n'
                       '    for n in usize(0)..<1 do\n        code = i32(n)\n'
                       '    end for\nend main\n')
    refusal = subprocess.run(python + [trial / 'translate.py', directory, 'x86_64'],
                             capture_output=True, text=True)
    print(refusal.stderr, end='')
    if refusal.returncode != 1 or f'{example}:2:5: unsupported for' not in refusal.stderr:
        raise SystemExit('missing translation diagnostic')

    for declaration in ('view: type = struct', 'len: usize = 0',
                        'sys: () -> none =', 'array: () -> none =',
                        'main: (usize: i32) -> none ='):
        example.write_text(declaration + '\n')
        refusal = subprocess.run(python + [trial / 'translate.py', directory, 'x86_64'],
                                 capture_output=True, text=True)
        if refusal.returncode != 1 or 'bootstrap' not in refusal.stderr or refusal.stdout:
            raise SystemExit(f'missing runtime name guard for {declaration}')

for arch in ('x86_64', 'arm64'):
    for front in build('front', arch):
        for file in sorted(trial.glob('*/*.ldn')) + [
                Path('core/text/locations/index.ldn'),
                Path('compiler/tests/fixtures/runtime/core-text-byte-positions/main.ldn')]:
            print('parse', file)
            run(front, file.read_bytes(), expected=b'')
        for bad, where in [(b'call(1,]', b'1:8'), (b'-- c\r\nf: (x u8)', b'2:7'),
                           (b'foo(\r\n', b'2:1'), (b'\r\xff', b'2:1'),
                           (b'"unfinished', b'1:1'), (b'foo(1,,2)', b'1:7')]:
            run(front, bad, 1, where + b'\n')
        for oversized in (b'\n' * 4096, b'(' * 129, b'x' * 65537):
            run(front, oversized, 2, b'')
    for probe in build('probe', arch):
        run(probe, status=42, expected=b'AB')

    seeds = build('seed', arch)
    if arch != host and not args.refine:
        continue

    # No native comparison output enters the bootstrap.
    source = 'compiler.stream' if arch == 'x86_64' else 'arm64.stream'
    stream = (trial / source).read_bytes()
    prefix = arch + '-'
    assembly = run(seeds[0], stream)
    for reference in seeds[1:]:
        run(reference, stream, expected=assembly)
    first = link(prefix + 'first', assembly, arch)
    rebuilt = link(prefix + 'rebuilt', run(first, stream, expected=assembly), arch)
    if Path(first[-1]).read_bytes() != Path(rebuilt[-1]).read_bytes():
        raise SystemExit('native rebuild changed bytes')
    for compiler in [*seeds, first, rebuilt]:
        for invalid in (b'@', b'"unterminated', b'?', b'?a', b':', b'>', b'!'):
            if not run(compiler, invalid, 1).endswith(b'syntax error\n'):
                raise SystemExit('missing syntax diagnostic')
        program = run(compiler, b'r?yY-:Y"yes"+')
        if compiler == seeds[0]:
            golden = program
        elif program != golden:
            raise SystemExit('program assembly changed')
    program = link(prefix + 'answer', golden, arch)
    run(program, b'y', 0, b'yes')
    run(program, b'n', 1, b'')

for artifact in sorted(out.iterdir()):
    print(artifact.name, artifact.stat().st_size, hashlib.sha256(artifact.read_bytes()).hexdigest())
