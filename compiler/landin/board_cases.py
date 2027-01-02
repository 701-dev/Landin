"""Compare two offline build.py --mode=both trees from the same checkout.

Use the same library path for both compilers. Source paths are part of
the build reports. No probe, guest or board is involved.
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'environments/boards'))
import build  # noqa: E402
import bundle  # noqa: E402


def compare(ada, landin):
    failures = []
    compared = 0
    for board in build.BOARDS:
        for mode in build.MODES.get(board, ('boot', 'ram')):
            pair = [bundle.validate(root / board / mode, board=board, mode=mode)
                    for root in (ada, landin)]
            left, right = pair
            for key in ('metadata', 'symbols'):
                if left[key] != right[key]:
                    failures.append(f'{board}/{mode} {key}')
            for name in sorted(left['files'].keys() | right['files'].keys()):
                # Tool logs name the input ELF in the command and heading.
                logs = ('disassembly', 'disassembly_log', 'attributes')
                if name in logs and all(name in x['files'] for x in pair):
                    a, b = (bundle.artifact(x, name).read_bytes().replace(
                        bytes(bundle.artifact(x, 'elf')), b'ELF') for x in pair)
                    if a == b:
                        continue
                if left['files'].get(name) != right['files'].get(name):
                    failures.append(f'{board}/{mode} {name}')
            compared += 1
    if failures:
        raise SystemExit('board differences:\n' + '\n'.join(failures))
    print(f'{compared} paired board bundles matched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ada', type=Path)
    parser.add_argument('landin', type=Path)
    args = parser.parse_args()
    compare(args.ada, args.landin)
