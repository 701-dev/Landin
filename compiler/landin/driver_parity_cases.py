"""Focused paired checks for driver publication, diagnostics and large routines."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from driver_cases import CONSTANT, FIXTURES


def compare(ada, landin):
    def pair(name, args, expected=0, diagnostic=b'', product=None):
        results = []
        for exe in (ada, landin):
            with tempfile.TemporaryDirectory() as work:
                source = FIXTURES / name / ('program.ldn' if name.startswith('negative/') else 'main.ldn')
                result = subprocess.run([exe, *args, source], cwd=work, capture_output=True, timeout=180)
                if result.returncode != expected or diagnostic not in result.stderr:
                    raise AssertionError((name, args, exe, result.returncode, result.stderr))
                data = None
                if product:
                    data = (Path(work) / product).read_bytes()
                    if not data:
                        raise AssertionError((exe, name, product))
                if product == 'program.s':
                    child = subprocess.run([Path(work) / 'program'], cwd=work, timeout=10)
                    if child.returncode != 42:
                        raise AssertionError((exe, name, child.returncode))
                results.append((result.stdout, result.stderr, data))
        if results[0] != results[1]:
            raise AssertionError((name, args, [r[:2] for r in results]))
        print('matched', name, *args, flush=True)
        return results[0][2]

    keep = ['compile', '--keep-asm', '--emit=exe', '-o', 'program']
    retained = pair(CONSTANT, keep, product='program.s')
    assembly = pair(CONSTANT, ['compile', '--emit=asm', '-o', 'out.s'], product='out.s')
    if retained != assembly:
        raise AssertionError('retained assembly differs from standalone emission')
    pair(CONSTANT, [*keep, '--dry-run'])
    pair(CONSTANT, ['compile', '--keep-asm', '--emit=asm'], 2, b'L0002')
    pair(CONSTANT, [*keep, '--keep-asm'], 2, b'L0002')
    pair(CONSTANT, [*keep, '--target=wasm32'], 1, b'L0500')
    for name in ('check-refuses-a-static-c-import', 'link-static-linker-directory'):
        pair('end-to-end/' + name, ['check', '--target=linux-x86-64'], 1, b'L0500')
    pair('positive/fixed-conditional-nested-inactive', ['check', '--target=linux-arm64'],
         1, b'this name is not a compiler-owned fixed value')
    pair('negative/description-esp-image-missing', ['check', '--target=cortex-m0'],
         1, b'L0515]: this description is for an esp-rv32imc')
    for target, level in (('cortex-m0', 'armv6-m'), ('rv32', 'rv32imc'),
                          ('xtensa', 'xtensa-esp32'), ('xtensa', 'xtensa-esp32s3')):
        pair('runtime/r450-review-backend-large-routine',
             ['compile', '--target=' + target, '--level=' + level, '--optimize=none',
              '--specialize=off', '--emit=asm', '-o', 'out.s'], product='out.s')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ada', type=Path)
    parser.add_argument('landin', type=Path)
    args = parser.parse_args()
    compare(args.ada.resolve(), args.landin.resolve())
