"""Prepare native link comparisons on Linux, then run in the copied directory."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys


def prepare(refine, oracle, planner, out, platform):
    from toolchain_cases import Request, ROOT, compare
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / 'link_native.py')
    darwin = platform == 'darwin'
    target = 'darwin-arm64' if darwin else 'windows-x86-64'
    fixture = ROOT / 'compiler/tests/fixtures/runtime/constant-return-exits-with-its-code/main.ldn'
    subprocess.run([refine, 'compile', '--emit=asm', '--target=' + target, '--library=.',
                    *(['--debug=full'] if darwin else []), fixture, '-o', out / 'source.s'],
                   cwd=ROOT, check=True)
    for policy in (['darwin'] if darwin else ['mingw', 'microsoft']):
        r = Request(target, 'armv8-a' if darwin else 'x86-64-v3', assembly='source.s',
                    output='program' if darwin else 'program.exe', debug=darwin, obj=darwin,
                    driver='x86_64-pc-windows-msvc-clang' if policy == 'microsoft' else '',
                    libraries=() if darwin else ('synchronization', 'bcrypt', 'kernel32'))
        plans = compare({'ada': [oracle], 'landin': [planner]}, [r], out, policy)
        for tag, rows in plans.items():
            vectors = [[s.decode() for s in vector] for vector in rows[0]]
            (out / f'{policy}.{tag}.json').write_text(json.dumps(vectors))
        if darwin:
            # Patch the input to an absolute path on the execution host.
            (out / 'request').write_bytes(r.encode())


def execute(root, mingw, microsoft):
    root = root.resolve()
    for policy in (['darwin'] if sys.platform == 'darwin' else ['mingw', 'microsoft']):
        products = {}
        for tag in ('ada', 'landin'):
            plans = json.loads((root / f'{policy}.{tag}.json').read_text())
            drivers, _, _, images, _, assemble, link, bundle = plans
            product = root / images[0]
            log = root / f'{policy}.{tag}.log'

            def run(args, expected=0):
                result = subprocess.run(args, cwd=root, capture_output=True, timeout=90)
                with log.open('ab') as stream:
                    stream.write((str(args) + '\n').encode() + result.stdout + result.stderr)
                if result.returncode != expected:
                    raise ValueError((args, result.returncode, result.stdout, result.stderr))
                return result.stdout + result.stderr

            if policy == 'darwin':
                if tag == 'ada':
                    run([drivers[0], *assemble])
                    run([drivers[0], *link])
                    run(bundle)
                else:
                    request = (root / 'request').read_bytes()
                    source = str(root / 'source.s').encode()
                    request = request.replace(b'\x00\x08source.s', len(source).to_bytes(2, 'big') + source)
                    subprocess.run([root / 'probe'], cwd=root, input=request, check=True, timeout=90)
                uuid = run(['dwarfdump', '--uuid', product]).split()[1]
                if uuid != run(['dwarfdump', '--uuid', 'program.dSYM']).split()[1]:
                    raise ValueError('bundle does not belong to this executable')
                run(['dwarfdump', '--verify', 'program.dSYM'])
            else:
                driver = microsoft if policy == 'microsoft' else mingw
                steps = run([driver, '-###', *link]).lower()
                expected = b'link.exe' if policy == 'microsoft' else b'ld.lld'
                if expected not in steps:
                    raise ValueError(steps)
                run([driver, *link])
            if run([str(product)], 42):
                raise ValueError('unexpected runtime output')
            if policy == 'darwin':
                # The OSO record contains a timestamp and the object path,
                # including a fresh random stage. Compare code and DWARF,
                # and require each bundle to identify its own executable.
                content = [(root / 'program.o').read_bytes(),
                           run(['otool', '-tvV', product]),
                           run(['dwarfdump', '--debug-info', '--debug-line', 'program.dSYM'])]
                products[tag] = [sha256(data).hexdigest() for data in content]
            else:
                products[tag] = sha256(product.read_bytes()).hexdigest()
            product.rename(root / f'{policy}.{tag}.image')
            if policy == 'darwin':
                for suffix in ('.o', '.dSYM'):
                    (root / ('program' + suffix)).rename(root / (tag + suffix))
                if list(root.glob('.refine-publication-*')):
                    raise ValueError('staging leaked')
        print(policy, products, flush=True)
        if products['ada'] != products['landin']:
            raise ValueError('linked images differ')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', choices=['darwin', 'windows'])
    parser.add_argument('--mingw', default='x86_64-w64-mingw32-clang')
    parser.add_argument('--microsoft', default='clang')
    parser.add_argument('paths', nargs='*', type=Path)
    args = parser.parse_args()
    if args.prepare:
        prepare(*(p.resolve() for p in args.paths), args.prepare)
    else:
        execute(Path(__file__).parent, args.mingw, args.microsoft)
