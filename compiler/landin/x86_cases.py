"""Compare x86-64 assembly from the bootstrap and independent drivers."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

import whole_cases
from driver_cases import ROOT
import emit_manifest


TARGETS = ('linux-x86-64', 'freebsd-x86-64', 'windows-x86-64')

# Exercise each instruction choice in the profile that exposes it.
CASES = (
    ('any-provider-without-main', 'speed', 'off'),  # indirect calls after YMM writes
    ('generic-zero-nominal-array-signatures', 'speed', 'auto'),  # empty result copy
    ('written-type-scalar-families', 'speed', 'auto'),  # bool to float
    ('unchecked-marks-only-the-edges-it-removes', 'speed', 'auto'),  # both inputs copied
    ('from-c', 'size', 'auto'),  # conversion followed by division
)


def compare(ada, landin, out):
    for fixture, opt, spec in CASES:
        pair = []
        for label, exe in [('ada', ada), ('landin', landin)]:
            path = out / f'{fixture}-{label}.json'
            if emit_manifest.emit(exe, ROOT, path, targets=TARGETS,
                                  fixtures=['positive/' + fixture], profiles=[(opt, spec)],
                                  library=ROOT):
                raise SystemExit(f'{fixture}: {label} emission failed')
            pair.append(json.loads(path.read_text()))
        expected = {f'{fixture}|{target}|{mode}|optimize={opt}|specialize={spec}'
                    for target in TARGETS for mode in emit_manifest.MODES}
        if pair[0].keys() != expected or pair[0] != pair[1]:
            raise SystemExit(f'{fixture}: {pair}')

    catalogue = json.loads(subprocess.check_output([ada, 'targets', '--json']))
    count = 0
    for key, args, data in whole_cases.requests(catalogue['targets']):
        if not any('--target=' + target in args for target in TARGETS):
            continue
        folder = out / key
        folder.mkdir(parents=True)
        reference = whole_cases.capture(folder, 'ada', ada, args, data)
        candidate = whole_cases.capture(folder, 'landin', landin, args, data)
        if reference['status'] or 'product' not in reference['files'] or reference != candidate:
            raise SystemExit(f'{key}: {reference} != {candidate}')
        count += 1
    if not count:
        raise SystemExit('no x86-64 whole-driver requests')
    print(f'{len(CASES)} x86-64 regression fixtures and {count} whole-driver requests matched')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ada', type=Path)
    parser.add_argument('landin', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        compare(args.ada.resolve(), args.landin.resolve(), Path(work))
