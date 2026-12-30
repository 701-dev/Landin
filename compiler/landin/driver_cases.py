"""Build the independent driver and retain both sides of each native comparison."""
import argparse
import difflib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from files_cases import PLATFORM, ROOT
import stack_reports_cases as stack

sys.path.insert(0, str(ROOT / 'scripts'))
import lane_refine  # noqa: E402

HERE = Path(__file__).resolve().parent
FIXTURES = ROOT / 'compiler/tests/fixtures'
CONSTANT = 'runtime/constant-return-exits-with-its-code'


def build(refine, out):
    # Link only the platform primitives already used by the host probes.
    names = ('file_identity', 'format_replace', 'executable', 'publication',
             'tool_process', 'channel', 'resource_usage')
    objects = []
    for name in names:
        source = PLATFORM / f'landin_{name}.c'
        obj = out / (source.stem + '.o')
        subprocess.run(['cc', '-O2', '-c', source, '-o', obj], check=True)
        objects.append(obj)
    subprocess.run(['ar', 'rcs', out / 'libhostfiles.a', *objects], check=True)
    exe = out / 'independent'
    subprocess.run([*lane_refine.command(refine, 'compile'), '--root=.', '--library=.',
                    '--link=libc', '-L', out, 'compiler/landin/native_driver', '-o', exe],
                   cwd=ROOT, timeout=900, check=True)
    return exe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('out', type=Path)
    parser.add_argument('--driver', type=Path)
    parser.add_argument('--build-only', action='store_true')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir()
    driver = args.driver.resolve() if args.driver else build(args.refine, out)
    if not args.build_only:
        compare(args.refine, driver, out)


if __name__ == '__main__':
    main()
