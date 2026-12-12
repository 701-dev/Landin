"""The bounded QEMU remote-protocol oracle; no guest instructions are changed."""
import json
import os
from pathlib import Path
import select
import socket
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'cortex-m'))
import speed  # noqa: E402

#  One corpus program's base guest time limit, grown by the runner's measured
#  speed factor (D5254) as Cortex-M's SESSION_LIMIT is.
GUEST_LIMIT = 20


def guest_limit(base=GUEST_LIMIT):
    """BASE seconds grown by the runner's measured speed factor (D5254),
    at most speed.MAX_FACTOR, or BASE where none was measured."""
    return round(base * speed.factor(), 1)


def configuration(chip, memory_profile='chip'):
    """Keep real chip maps separate from explicitly virtual SIM memory."""
    if chip not in ('esp32', 'esp32s3') or memory_profile not in ('chip', 'sim'):
        raise ValueError('unknown Xtensa CPU or memory profile')
    simulated = memory_profile == 'sim'
    # The pinned SIM board sizes config->sysram from -m; both exact CPU
    # configurations place it at 0x60000000. This is virtual memory only:
    # https://github.com/espressif/qemu/blob/40edccac415693c5130f91c01d84176ae6008566/hw/xtensa/sim.c
    iram, dram = ((0x60000000, 0x61000000) if simulated else
                  (0x40080000, 0x3ffb0000) if chip == 'esp32' else
                  (0x40378000, 0x3fca8000))
    return {
        'memory_profile': memory_profile,
        'evidence_scope': 'EMULATOR_ONLY' if simulated else 'CHIP_MEMORY_MAP',
        'machine': 'sim' if simulated else chip,
        'cpu': chip, 'cpu_level': 'xtensa-' + chip,
        'qemu_arguments': ['-M', 'sim', '-cpu', chip, '-m', '64M'] if simulated else ['-M', chip],
        'regions': {'IRAM': {'origin': iram, 'bytes': 16 * 1024 * 1024 if simulated else 128 * 1024},
                    'DRAM': {'origin': dram, 'bytes': 48 * 1024 * 1024 if simulated else 128 * 1024}},
        'stack_bytes': 8 * 1024 * 1024 if simulated else 16 * 1024,
        'startup': 'generic loader selects the ELF entry on reset' if simulated else 'chip ELF loader',
        **({'virtual_ram': {'origin': 0x60000000, 'bytes': 64 * 1024 * 1024}}
           if simulated else {})}


class Remote:
    def __init__(self, connection):
        self.socket = connection
        self.transcript = []
        self.clock = None
        self.looks = 0

    def byte(self):
        result = self.socket.recv(1)
        if not result:
            raise RuntimeError('QEMU closed its remote-protocol connection')
        return result

    def command(self, text):
        payload = text.encode('ascii')
        packet = b'$' + payload + b'#' + ('%02x' % (sum(payload) & 255)).encode()
        self.socket.sendall(packet)
        return self.reply(text)

    def reply(self, text):
        while True:
            first = self.byte()
            if first == b'+':
                continue
            if first != b'$':
                raise RuntimeError('unexpected remote reply: ' + repr(first))
            data = bytearray()
            while (one := self.byte()) != b'#':
                data += one
            checksum = self.byte() + self.byte()
            if int(checksum, 16) != sum(data) & 255:
                raise RuntimeError('remote reply checksum mismatch')
            self.socket.sendall(b'+')
            reply = data.decode('ascii')
            self.transcript.append([text, reply])
            #  The stub can send console output before the stop packet.
            if reply.startswith('O') and reply != 'OK':
                continue
            return reply

    def memory(self, address, length):
        reply = self.command('m%x,%x' % (address, length))
        if reply.startswith('E') or len(reply) != length * 2:
            raise RuntimeError('remote memory read failed: ' + reply)
        return bytes.fromhex(reply)

    def word(self, address):
        return int.from_bytes(self.memory(address, 4), 'little')


class NotStarted(RuntimeError):
    """The guest executed nothing before the oracle's limit: its registers,
    the PC included, are those it was given at reset."""


#  How many times a guest that never started is started again before the
#  run is failed as one that cannot start.
STARTS = 2


#  A guest's time is the wall time since it was continued less the time the
#  host kept QEMU waiting to run: the most any one of its threads spent
#  runnable but not running, from Linux's /proc/PID/task/TID/schedstat.  A
#  20-second wall guard failed a guest that needs 11 CPU seconds alone and
#  16 beside 64 or 128 busy threads on 32 hardware threads, since it then
#  took 32 and 70 wall seconds; its time on this clock stays at
#  its CPU time.  A guest waiting for an interrupt that never comes uses
#  no CPU but is not kept waiting, so it is still bounded.  On a host
#  without schedstat the clock is the wall clock, and the observation says
#  which it was.
CLOCK_POLL = 0.25


def waits(pid):
    """{TID: nanoseconds runnable but not running} for PID's threads, or None."""
    try:
        tasks = list(Path('/proc/%d/task' % pid).iterdir())
    except OSError:
        return None
    found = {}
    for task in tasks:
        try:
            found[task.name] = int((task / 'schedstat').read_text().split()[1])
        except (OSError, IndexError, ValueError):
            continue
    return found or None


class GuestClock:
    """The time PROCESS's guest has had since `start`, on the clock above."""

    def __init__(self, process):
        self.process = process
        self.start = time.monotonic()
        self.base = waits(process.pid)
        self.kind = 'wall less run-queue wait' if self.base is not None else 'wall'
        self.waited = 0.0

    def seconds(self):
        now = waits(self.process.pid) if self.base is not None else None
        if now is not None:
            self.waited = max([self.waited] + [(delay - self.base.get(tid, 0)) / 1e9
                                               for tid, delay in now.items()])
        return self.wall() - self.waited

    def wall(self):
        return time.monotonic() - self.start


#  However the host schedules it, a guest is interrupted after this many
#  times its limit in wall time: past that the run says the host starved it.
STARVED = 10


class Starved(RuntimeError):
    """The host kept the guest from running for STARVED times its limit."""


#  How often, in wall seconds, a running guest is interrupted to see whether
#  it has reached one of the loops it parks in.  The loops are found by
#  their PC rather than by breakpoints: QEMU translates every instruction of
#  a page holding a breakpoint as a block of its own, so a breakpoint
#  sharing a page with libgcc's soft float ran runtime/special-beta's
#  arithmetic at a tenth of its speed, past the 20-second limit, where an
#  image a few hundred bytes shorter kept the helpers on the page before.
PARK_POLL = 0.05


def parking(symbols, names):
    """[(start, end)] of the named loops in SYMBOLS, each to the next symbol."""
    addresses = sorted(set(symbols.values()))
    found = []
    for name in names:
        start = symbols.get(name)
        if start is None:
            continue
        later = [address for address in addresses if address > start]
        found.append((start, later[0] if later else start + 1))
    return found


def parked_at(loops, pc):
    """The start of the loop in LOOPS that holds PC, or None."""
    return next((start for start, end in loops if start <= pc < end), None)


def stopped_after(remote, process, timeout, loops=()):
    """Continue the guest and wait for its stop on the guest clock.

    The guest stops at a breakpoint or a trap, or is interrupted where its
    PC is in one of LOOPS, which it parks in; then the reply is `S05` as a
    breakpoint's would be.  TimeoutError when the guest's own time reaches
    TIMEOUT, Starved when the wall time reaches STARVED times it first."""
    clock = GuestClock(process)
    remote.clock = clock
    payload = b'c'
    while True:
        remote.socket.sendall(b'$c#%02x' % (sum(payload) & 255))
        look = time.monotonic() + PARK_POLL
        while True:
            wait = CLOCK_POLL if not loops else max(0.0, min(CLOCK_POLL, look - time.monotonic()))
            ready, _, _ = select.select([remote.socket], [], [], wait)
            if ready:
                #  QEMU acknowledges `c` at once and stops later: an
                #  acknowledgement is consumed here, so the wait stays on the
                #  guest clock.  A stop packet arrives whole; reading it is
                #  bounded by the connection's own timeout, as every reply is.
                if remote.socket.recv(1, socket.MSG_PEEK) == b'+':
                    remote.socket.recv(1)
                    continue
                return remote.reply('c')
            if clock.seconds() >= timeout:
                raise TimeoutError('guest time')
            if clock.wall() >= STARVED * timeout:
                raise Starved('guest time')
            if loops and time.monotonic() >= look:
                break
        #  The looks are counted, not kept in the transcript: one every
        #  PARK_POLL seconds would make it most of the observation.
        kept = len(remote.transcript)
        remote.socket.sendall(b'\x03')
        reply = remote.reply('interrupt to look for a parked guest')
        if reply.startswith(('S05', 'T05')):
            #  The guest stopped by itself as it was interrupted.
            return reply
        pc = int.from_bytes(bytes.fromhex(remote.command('g'))[:4], 'little')
        del remote.transcript[kept:]
        remote.looks += 1
        if parked_at(loops, pc) is not None:
            return 'S05'


#  The bytes of the remote protocol's `g` packet that hold the PC and the
#  64 physical address registers, ar0-ar63, which come first in both pinned
#  core-esp32{,s3}/gdb-config.inc.c maps; the special registers after them
#  are not judged.
CORE_REGISTER_BYTES = 65 * 4


def unstarted(initial, registers):
    """Whether REGISTERS, the `g` packet read once the limit interrupted the
    guest, holds the PC and address registers of INITIAL, the packet read
    before it was continued: nothing ran.  A guest that hangs has left its
    reset PC and set its stack, since the firmware entry sets up its window
    and stack before it reaches any loop of its own."""
    if not initial or not registers:
        return False
    before, after = bytes.fromhex(initial), bytes.fromhex(registers)
    return (len(before) >= CORE_REGISTER_BYTES
            and before[:CORE_REGISTER_BYTES] == after[:CORE_REGISTER_BYTES])


def observe(qemu, chip, elf, symbols, output, timeout=None, extra_breakpoint=None,
            memory_profile='chip', starts=STARTS):
    """Stop at wrapper completion or firmware failure; read independent cells.

    A guest that never started, on a host too loaded to schedule it before
    the limit, is started again, up to STARTS times in all, each start's
    evidence kept; one that started and did not stop is a guest timeout."""
    if timeout is None:
        timeout = guest_limit()
    for attempt in range(1, starts + 1):
        try:
            result = observe_once(qemu, chip, elf, symbols, output, timeout,
                                  extra_breakpoint, memory_profile)
        except NotStarted as error:
            for name in ('qemu.log', 'not-started.json'):
                if (output / name).exists():
                    (output / name).rename(output / name.replace('.', '-%d.' % attempt, 1))
            if attempt == starts:
                raise RuntimeError(
                    'the guest never started: %s, on each of %d starts; that is a host too'
                    ' loaded to run it, not a guest that hangs; inspect %s'
                    % (error, starts, ', '.join('not-started-%d.json' % one
                                                for one in range(1, starts + 1)))) from None
        else:
            result['starts'] = attempt
            return result


def observe_once(qemu, chip, elf, symbols, output, timeout, extra_breakpoint,
                 memory_profile):
    """One start of `observe`'s guest; NotStarted when nothing ran."""
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    listener.listen(1)
    os.set_inheritable(listener.fileno(), True)
    port = listener.getsockname()[1]
    profile = configuration(chip, memory_profile)
    image_arguments = (['-device', 'loader,file=' + str(elf).replace(',', ',,') + ',cpu-num=0']
                       if memory_profile == 'sim' else ['-kernel', str(elf)])
    command = [str(qemu), *profile['qemu_arguments'], '-nographic', '-monitor', 'none',
               '-serial', 'none', *image_arguments, '-S',
               '-chardev', 'socket,id=gdb,fd=%d,server=on,wait=off,nodelay=on'
               % listener.fileno(), '-gdb', 'chardev:gdb']
    tick = time.monotonic()
    with (output / 'qemu.log').open('w') as log:
        # Keep the guest in the logged command's process group so parent
        # cancellation reaches it even if Python cannot run its finally.
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                   pass_fds=(listener.fileno(),))
        listener.close()
        connection = None
        remote = None
        initial = None
        continued = False
        try:
            connection = socket.create_connection(('127.0.0.1', port), timeout=timeout)
            # RSP sends a one-byte ACK immediately before the next request.
            # Neither should wait for the peer's delayed TCP acknowledgement.
            connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            connection.settimeout(timeout)
            remote = Remote(connection)
            remote.command('qSupported')
            startup = None
            initial = remote.command('g')
            if memory_profile == 'sim':
                # The generic loader selects e_entry on CPU reset; SIM's
                # -kernel loader loses that selection to its later reset.
                # Validate the actual starting PC before executing code.
                with elf.open('rb') as image:
                    header = image.read(28)
                if header[:6] != b'\x7fELF\x01\x01' or len(header) != 28:
                    raise RuntimeError('SIM startup requires a little-endian ELF32 image')
                entry = int.from_bytes(header[24:28], 'little')
                if entry != symbols['_landin_firmware_entry']:
                    raise RuntimeError('SIM ELF entry differs from the emitted firmware entry')
                initial_pc = int.from_bytes(bytes.fromhex(initial)[:4], 'little')
                if initial_pc != entry:
                    raise RuntimeError('the generic loader did not select the SIM ELF entry')
                startup = {'initial_pc': initial_pc, 'entry_pc': entry, 'selected_pc': initial_pc,
                           'method': 'generic ELF loader reset'}
            stop = symbols['_landin_firmware_stopped']
            completed = symbols.get('_landin_xtensa_fixture_stopped')
            #  Both stops are loops the guest parks in, found by its PC
            #  (PARK_POLL says why they are not breakpoints).
            loops = parking(symbols, ('_landin_firmware_stopped',
                                      '_landin_xtensa_fixture_stopped'))
            if extra_breakpoint is not None and remote.command(
                    'Z0,%x,3' % extra_breakpoint) != 'OK':
                raise RuntimeError('QEMU refused the negative-control breakpoint')
            bottom = symbols['_landin_firmware_stack_bottom']
            guard = bytes.fromhex('3cc35aa5') * 4
            if remote.command('M%x,%x:%s' % (bottom, len(guard), guard.hex())) != 'OK':
                raise RuntimeError('QEMU refused the stack guard write')
            continued = True
            stopped = stopped_after(remote, process, timeout, loops)
            if not stopped.startswith(('S05', 'T05')):
                raise RuntimeError('QEMU stopped unexpectedly: ' + stopped)
            # Both pinned core-esp32{,s3}/gdb-config.inc.c maps put the
            # 32-bit virtual PC at register 0, packet offset 0; see
            # https://github.com/espressif/qemu/tree/esp-develop-9.2.2-20260417/target/xtensa
            registers = bytes.fromhex(remote.command('g'))
            if len(registers) < 4:
                raise RuntimeError('QEMU returned no program counter')
            pc = int.from_bytes(registers[:4], 'little')
            #  A parked guest is somewhere in its loop; it stopped at the loop.
            parked = parked_at(loops, pc)
            pc = pc if parked is None else parked
            values = {name: remote.word(address) for name, address in symbols.items()
                      if name in ('_landin_firmware_trap_count',
                                  '_landin_firmware_trap_cause',
                                  '_landin_firmware_trap_pc',
                                  '_landin_xtensa_fixture_status')}
            guard_after = remote.memory(bottom, len(guard))
            if guard_after != guard:
                raise RuntimeError('the guest overwrote the lowest 16 bytes of its stack reservation')
            values['stack_guard'] = guard_after.hex()
            if values.get('_landin_firmware_trap_count'):
                values['trap_instruction'] = remote.memory(
                    values['_landin_firmware_trap_pc'], 3).hex()
            result = {'values': values, 'stop_pc': pc,
                      'configuration': profile,
                      'startup': startup,
                      'expected_stops': {'firmware': stop, 'completion': completed},
                      'remote': remote.transcript, 'qemu_command': command,
                      'elapsed_seconds': time.monotonic() - tick,
                      'guest_clock': {'kind': remote.clock.kind,
                                      'seconds': round(remote.clock.seconds(), 2),
                                      'wall_seconds': round(remote.clock.wall(), 2),
                                      'limit_seconds': timeout,
                                      'speed_factor': speed.factor(),
                                      'looks': remote.looks}}
            premature = (pc == stop and completed is not None
                         and not values['_landin_firmware_trap_count'])
            if premature or (pc != stop and (completed is None or pc != completed)):
                (output / 'unexpected-stop.json').write_text(
                    json.dumps(result, indent=2) + '\n')
                if premature:
                    raise RuntimeError('firmware stopped before fixture completion without a trap')
                raise RuntimeError('unexpected guest stop PC: ' + hex(pc))
            return result
        except (TimeoutError, Starved) as error:
            starved = isinstance(error, Starved)
            if remote is None:
                raise RuntimeError('QEMU did not accept the remote-protocol connection in %g'
                                   ' seconds; inspect qemu.log' % timeout) from None
            if not continued:
                (output / 'timeout-remote.json').write_text(
                    json.dumps(remote.transcript, indent=2) + '\n')
                raise RuntimeError('QEMU did not answer the remote protocol in %g seconds'
                                   ' before the guest was continued; inspect'
                                   ' timeout-remote.json and qemu.log' % timeout) from None
            try:
                connection.sendall(b'\x03')
                remote.reply('interrupt after timeout')
                registers = remote.command('g')
            except TimeoutError:
                (output / 'timeout-remote.json').write_text(
                    json.dumps(remote.transcript, indent=2) + '\n')
                raise RuntimeError('QEMU answered neither the guest\'s stop nor an interrupt'
                                   ' in %g seconds; inspect timeout-remote.json and qemu.log'
                                   % timeout) from None
            clock = remote.clock
            if not unstarted(initial, registers):
                (output / 'timeout-remote.json').write_text(
                    json.dumps(remote.transcript, indent=2) + '\n')
                if starved:
                    raise RuntimeError(
                        'the host starved the guest: it had %.1f of its %g seconds in %.0f'
                        ' wall seconds, the rest waiting to run; that is a host too loaded'
                        ' to judge it, not a guest that hangs; inspect timeout-remote.json'
                        % (clock.seconds(), timeout, clock.wall())) from None
                raise RuntimeError('guest timed out: it ran %g seconds without stopping;'
                                   ' inspect timeout-remote.json' % timeout) from None
            (output / 'not-started.json').write_text(
                json.dumps(remote.transcript, indent=2) + '\n')
            raise NotStarted('after %g seconds its PC is still its reset PC %#x and no'
                             ' address register has changed'
                             % (timeout if not starved else clock.wall(),
                                int.from_bytes(bytes.fromhex(initial)[:4], 'little')))
        finally:
            if connection is not None:
                connection.close()
            if process.poll() is None:
                process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
