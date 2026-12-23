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

DEVICES = {
    'rp2040': (0, ''),
    'rp2350_hazard3': (1, 'rp2350(0x40020000, 0x400f8000)'),
    'stm32h753': (2, 'stm32h753(0x58024400, 0x48021400, 0x48021000)'),
    'esp32': (3, 'esp32(0x3ff00000, 0x3ff03000, 0x3ff01000, 0x3ff02000)'),
    'esp32s3': (4, 'esp32s3(0x600c0000, 0x6003b000, 0x6003a000, 0x6003c000)'),
    'esp32c3': (4, 'esp32c3(0x600c0000, 0x6003b000, 0x6003a000, 0x6003c000)'),
    'esp32c5': (5, 'esp32c5(0x60096000, 0x60089000, 0x60088000, 0x6008a000, 0x6008b000)'),
}


def build(refine, output, board):
    target, level = timing.BOARDS[board]
    arch = {'cortex-m0': 'cortex_m', 'rv32': 'riscv', 'xtensa': 'xtensa'}[target]
    kind, call = DEVICES[board]
    work = output / board
    work.mkdir()
    source = work / 'select.ldn'
    source.write_text(('import platform/%s/crypto\n' % arch if call else '') +
                      'import core/cryptoport\n'
                      f'chip: u32 = {kind}\nsha_path: u32 = {1 + (kind > 0)}\n'
                      f'aes_path: u32 = {1 + (kind > 1)}\n'
                      'device: () -> (p: cryptoport.provider) =\n    p = ' +
                      ('crypto.' + call if call else 'cryptoport.portable') + '\nend device\n')
    elf = work / 'vectors.elf'
    subprocess.run([refine, 'compile', '--library=' + str(ROOT), '--root=devices',
                    '--root=devices/generated', '--target=' + target,
                    *(['--level=' + level] if level else []), '--firmware-entry=start',
                    '--firmware-layout=ram', '--optimize=speed', '--emit=exe',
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
    parser.add_argument('--refine', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--board', choices=DEVICES, action='append')
    args = parser.parse_args()
    bundle.check_output(args.output.resolve(), ROOT)
    args.output.mkdir(parents=True)
    manifest = dict(format=timing.FORMAT, source_identity=bundle.source_identity(ROOT)['sha256'],
                    compiler=dict(sha256=bundle.sha(args.refine), name='refine'),
                    boards={b: build(args.refine, args.output, b) for b in args.board or DEVICES})
    (args.output / 'timing.json').write_text(json.dumps(manifest, indent=2) + '\n')
