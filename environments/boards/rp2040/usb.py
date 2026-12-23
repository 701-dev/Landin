"""Check the Pico RAM console twice across a guarded power cycle on rigpi."""
import hashlib
import os
from pathlib import Path
import select
import sys
import time
import tty
from types import SimpleNamespace

import board
from board import common, require


def exchange(device):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        for node in device.glob('*:1.0/tty/ttyACM*'):
            path = Path('/dev') / node.name
            if os.access(path, os.R_OK | os.W_OK):
                descriptors = (device / 'descriptors').read_bytes()
                require(len(descriptors) == 85 and descriptors[8:12] == bytes.fromhex('feca0140')
                        and descriptors[18:22] == bytes([9, 2, 67, 0]), 'unexpected USB device')
                number = int((device / 'devnum').read_text())
                print(number, path, descriptors.hex(), flush=True)
                with path.open('r+b', buffering=0) as port:
                    tty.setraw(port)
                    for n in (1, 63, 64, 65, 256):
                        sent = bytes(range(n))
                        require(port.write(sent) == n, 'short write')
                        received = bytearray()
                        while len(received) < n:
                            require(select.select([port], [], [], 3)[0], 'echo timeout')
                            data = port.read(n - len(received))
                            require(data, 'disconnected during echo')
                            received.extend(data)
                        require(received == sent, 'echo differs')
                        print('echo', n, hashlib.sha256(received).hexdigest(), flush=True)
                return number
        time.sleep(0.1)
    raise common.Failed('no accessible CDC ACM port at ' + str(device))


def main(elf, output):
    common.handle_cancellation()
    args = SimpleNamespace(ram_loader=common.RIG_STATE / 'bin/landin-ram-run',
                           probe=common.udp_slot('10.42.0.50', 0), hub='.3.3', port=1,
                           guard_serial='210319B3E738', cascade=None, hub_seconds=60,
                           off_seconds=1)
    common.verify_ram_helper(args)
    common.validate_ram_image(elf, 'rp2040')
    output.mkdir()
    with common.rig_lock('Pico USB console'):
        common.place_hubs(args, 'hub')
        device = Path('/sys/bus/usb/devices') / (args.hub + '.1')
        args.pace = common.Pace()
        numbers = []
        for attempt in ('attach', 'reconnect'):
            directory = output / attempt
            directory.mkdir()
            run = common.Run(directory)
            run.pace = args.pace
            common.off_cascade(args.guard_serial, args.cascade)
            require(not device.exists(), 'expected the quiet resident Pico image')
            try:
                common.ram_load(run, args, 'rp2040', elf)
                numbers.append(exchange(device))
            finally:
                board.power_cycle(common.InGroup(run), args)
                time.sleep(1)
                args.pace.before('Pico console recovery')
                require(not device.exists(), 'console still attached after power cycle')
        require(numbers[0] != numbers[1], 'no new USB address')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
