"""Manual Pico H slot 0 test. Only --erase-last-8k permits a RAM load."""
import argparse
from pathlib import Path
import struct
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import board
import common
import rig
from common import require

BASE = 0x10000000
TEST = BASE + 0x1fe000

# W25Q16JV AC characteristics (tSE 400 ms, tPP 3 ms maximum).
# Two preparation erases and twelve block writes (one sector and
# at most sixteen pages each) take at most 6.176 s of flash busy time.
# Allow another 23.824 s for ROM calls, transfers and verification,
# over three times the entire six-second observed run window.
SETTLE_SECONDS = 30


def resident(elf):
    data = elf.read_bytes()
    segments = []
    for kind, offset, _, address, size, *_ in common._elf32_tables(data)[1]:
        if kind == 1 and size:
            require(BASE <= address and address + size <= TEST,
                    'resident segment outside permitted flash')
            segments.append((address, data[offset:offset + size]))
    require(segments and segments[0][0] == BASE, 'missing resident boot stage')
    return segments


def compare(probe, segments, stage):
    for i, (address, data) in enumerate(segments):
        actual = probe.read_bytes('%s-%d' % (stage, i), address, (len(data) + 3) & ~3)
        require(actual[:len(data)] == data, 'resident flash differs from fixed.elf')


def expected_bank(generation, selector):
    # The first cut leaves bank 1 current. Retrying puts the new selector
    # in bank 1 and leaves the previous selector in bank 0.
    header = bytes([generation, 1, 3, 0, 0, 3, 0, 0])
    image = header + bytes(255 - n for n in header) + b'\xff' * 240
    image += bytes([selector]) + bytes(255)
    for revision in (1, 2):
        value = bytes([revision])
        body = struct.pack('<HHH', 613, 1, 600) + b'a' + value * 600
        body += struct.pack('<HH', 1, 1) + b'b' + value
        image += body.ljust(768, b'\0')
    return image.ljust(4096, b'\xff')


def check(args, run, result):
    image, fixed = Path('flash.elf'), Path('fixed.elf')
    require(common.RIG_STATE == common.SYSTEM_STATE, 'use the shared rig state')
    require(common.sha(image) == args.image_sha256, 'unexpected RAM image')
    result.update(image_sha256=args.image_sha256, fixed_sha256=common.sha(fixed))
    common.validate_ram_image(image, 'rp2040')
    address = common.elf_symbols(image)['flash_result']
    segments = resident(fixed)
    result['resident_end'] = max(a + len(b) for a, b in segments)
    args.ram_loader = common.RIG_STATE / 'bin/landin-ram-run'
    args.probe_rs = 'probe-rs'
    args.probe = common.udp_slot('10.42.0.50', 0)
    common.verify_ram_helper(args)
    layout = rig.load_rig()
    rig.probehive_files(layout, common.RIG_STATE / 'probehive')
    with common.rig_lock('Pico H slot 0 manual flash recovery'):
        result['probe'] = rig.verify(layout)['arty']
        cascade = common.cascade_root()
        common.off_cascade(layout['arty_serial'], cascade)
        hub = common.on_cascade('.3.3', cascade)
        require(common.usb_identity(Path('/sys/bus/usb/devices') / hub) == common.CASCADE_HUB,
                'Pico H hub absent')
        result['hub'] = hub
        probe = board.probe(run, args)
        compare(probe, segments, 'before')
        if not args.erase_last_8k:
            return
        with common.uninterrupted():
            try:
                result['load'] = common.ram_load(run, args, 'rp2040', image)
            finally:
                # The core may already be running when the helper, its
                # report or the USB check fails. Keep the rig exclusively
                # through that ambiguity, including deferred cancellation.
                time.sleep(SETTLE_SECONDS)
        words = probe.read_words('counters', address, 10)
        result['counters'] = words
        require(words == [42, 7, 7, 4, 4, 35, 6, 6, 36, 2],
                'unexpected recovery or erase counts: %s' % words)
        actual = probe.read_bytes('sectors', TEST, 8192)
        (run.out / 'sectors.bin').write_bytes(actual)
        require(actual == expected_bank(2, 1) + expected_bank(3, 2),
                'raw flash differs from the two expected snapshots')
        compare(probe, segments, 'after')
        args.pace.before('flash readback completion')


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--erase-last-8k', action='store_true')
    parser.add_argument('--image-sha256', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir()
    run = common.Run(args.output)
    args.pace = run.pace = common.Pace()
    result = dict(status='failed', destructive=args.erase_last_8k)
    try:
        check(args, run, result)
        result['status'] = 'passed'
    except (common.Failed, OSError) as error:
        common.fail(result, error)
        print(error, file=sys.stderr)
    finally:
        common.retain_kernel_usb(args.pace, result)
        result['commands'] = run.commands
        common.write_result(args.output / 'result.json', result, run)
    return int(result['status'] != 'passed')


if __name__ == '__main__':
    sys.exit(common.tool_main(main))
