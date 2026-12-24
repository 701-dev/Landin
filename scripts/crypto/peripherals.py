"""Build physical provider checks for environments/boards/timing.py remote."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'environments/boards'))
import timing
import bundle
import common
sys.path.append(str(ROOT / 'scripts'))
import lane_refine  # noqa: E402

DEVICES = ('rp2040', 'rp2350_hazard3', 'stm32h753', 'esp32', 'esp32s3', 'esp32c3', 'esp32c5')


def build(refine, output, board):
    target, level = timing.BOARDS[board]
    work = output / board
    work.mkdir()
    source = ROOT / 'scripts/crypto/peripherals/devices' / (board + '.ldn')
    elf = work / 'vectors.elf'
    subprocess.run([refine, 'compile', '--library=' + str(ROOT), '--root=devices',
                    '--root=devices/generated', '--target=' + target,
                    *(['--level=' + level] if level else []), '--firmware-entry=start',
                    '--firmware-layout=ram', '--optimize=speed', '--specialize=off', '--emit=exe',
                    ROOT / timing.ENTRY, ROOT / timing.COUNTERS / (board + '.ldn'),
                    ROOT / 'scripts/crypto/peripherals/residual.ldn',
                    ROOT / 'scripts/crypto/peripherals/vectors.ldn', source, '-o', elf], check=True)
    common.validate_ram_image(elf, board)
    image = dict(digest=timing.loaded_digest(elf), elf_sha256=bundle.sha(elf),
                 elf=elf.relative_to(output).as_posix(), workload='peripherals',
                 fixture='scripts/crypto/peripherals', status=0, profiles=['speed-off'],
                 placement=timing.placement(board, elf))
    print(board, image['digest'], flush=True)
    return dict(target=target, level=level, images=[image], limits=[])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    lane_refine.argument(parser)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--board', choices=(*DEVICES, 'rp2350'), action='append')
    args = parser.parse_args()
    bundle.check_output(args.output.resolve(), ROOT)
    args.output.mkdir(parents=True)
    manifest = dict(format=timing.FORMAT, source_identity=bundle.source_identity(ROOT)['sha256'],
                    compiler=dict(sha256=bundle.sha(args.refine), name='refine'),
                    boards={b: build(args.refine, args.output, b) for b in args.board or DEVICES})
    (args.output / 'timing.json').write_text(json.dumps(manifest, indent=2) + '\n')
