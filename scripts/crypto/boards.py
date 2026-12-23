#!/usr/bin/env python3
"""Exact cycle counts of the cryptography on the boards, over secrets.

    python3 scripts/crypto/boards.py build --refine REFINE --output NEW_DIRECTORY
        [--board BOARD ...] [--sets N] [--seed SEED] [--hazard3-level LEVEL]
    python3 scripts/crypto/boards.py remote --bundle BUNDLE --output NEW_DIRECTORY
        [--board BOARD ...] [--repeat N] [-- board options]
    python3 scripts/crypto/boards.py run --bundle BUNDLE --board BOARD --output NEW_DIRECTORY
        [--repeat N] [board options]
    python3 scripts/crypto/boards.py judge --results DIRECTORY [--summary FILE]

`build`, without the rig, compiles one RAM image of each operation for
each set of eight secrets at every port's target and level, at speed:
X25519 from the base point (`x25519`), Ed25519 signing (`sign`),
ChaCha20-Poly1305 and AES-256-GCM sealing (`seal_chacha`, `seal_gcm`),
both openings refused (`open_chacha`, `open_gcm`), and the control
(`control`), a ChaCha20-Poly1305 seal behind one branch on a key bit.
The program, scripts/crypto/boards/loop.ldn, masks every maskable
interrupt and counts each trial's operation alone on the port's core
counter: DWT CYCCNT on the RP2350's M33 and the STM32H753's M7, mcycle
on Hazard3 and the ESP32-C5, mpccr on the ESP32-C3, CCOUNT on the
Xtensa chips, and on the RP2040, whose M0+ has no cycle counter,
SysTick at the processor's clock with the microsecond timer of the same
crystal to count its wraps.  The first set's first two secrets are all
zeros and all ones; every other secret is drawn from SEED, and the
bundle records each.

`remote` copies the bundle and the board tools to the rig host and runs
`run` there for each port in turn, as environments/boards/timing.py
remote does; `run` holds the rig lock and loads each image REPEAT times,
three by default, through the SRAM helper's timing plan, which starts the
counter, stops the program where its entry returns and reads its status
and counts.  `judge` requires, for every port and operation, the same
count for every secret and every load, the same count at each trial
position, or no secret effect a permutation test within positions can
find, and the control's secret bit found by that same test.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import random
import re
import shlex
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
BOARDS_DIR = ROOT / 'environments/boards'
sys.path.insert(0, str(BOARDS_DIR))
import bundle  # noqa: E402
import common  # noqa: E402
from common import Failed, require  # noqa: E402
#  environments/boards/timing.py by its path: scripts/crypto/timing.py
#  shares its module name.
_spec = importlib.util.spec_from_file_location('board_timing', BOARDS_DIR / 'timing.py')
board_timing = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(board_timing)

FORMAT = 'landin-crypto-board-timing-1'
HERE = ROOT / 'scripts/crypto/boards'
OPERATIONS = ('x25519', 'sign', 'seal_chacha', 'seal_gcm', 'open_chacha', 'open_gcm', 'control')
TRIALS = 8
#  Signing takes four trials an image, and on the RP2040 two, so that a load,
#  with its uncounted first operation, stays within the helper's 120 seconds
#  at the RP chips' 12 MHz; the sets multiply to keep the secrets' number.
TRIALS_OF = dict(sign=4)
BOARD_TRIALS_OF = dict(rp2040=dict(sign=2))


def trials_of(board, operation):
    return BOARD_TRIALS_OF.get(board, {}).get(operation, TRIALS_OF.get(operation, TRIALS))
SECRET = 80
WORDS = ['counts_%d' % i for i in range(4)]
STATUS = 'measured_status'
OPTIMIZE = 'speed'
SEED = 'r29.120-boards'
REPEAT = 3


def secrets(operation, index, seed, board=None):
    """Set INDEX's eight secrets of SECRET bytes for OPERATION: the key or
    scalar first, then the plaintext or ciphertext, then the tag."""
    rng = random.Random('%s/%s/%d' % (seed, operation, index))
    rows = [bytearray(rng.randbytes(SECRET)) for _ in range(trials_of(board, operation))]
    if operation == 'control':
        for trial, row in enumerate(rows):
            # The secret branch: the first key bit alternates, set where the
            # other set has it clear so each trial position holds both, and
            # the work behind it adds the second key byte, never zero.
            row[0] = (row[0] & 0xfe) | ((trial + index) & 1)
            row[1] |= 1
    elif index == 0:
        rows[0][:64] = bytes(64)
        rows[1][:64] = bytes([0xff] * 64)
    return [bytes(row) for row in rows]


NONCE = bytes([7, 0, 0, 0, 0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47])
AAD = bytes([0x50, 0x51, 0x52, 0x53, 0xc0, 0xc1, 0xc2, 0xc3, 0xc4, 0xc5, 0xc6, 0xc7, 0xc8])
MESSAGE = b'Landin timing 12'
BASE = bytes([9]) + bytes(31)


def host_library(refine, work):
    """scripts/crypto/timed.ldn, the same routines, built for this host."""
    import ctypes
    assembly, library = work / 'timed.s', work / 'libtimed.so'
    subprocess.run([str(refine), 'compile', '--library=' + str(ROOT), '--optimize=speed',
                    '--emit=asm', str(ROOT / 'scripts/crypto/timed.ldn'), '-o', str(assembly)],
                   check=True)
    subprocess.run([os.environ.get('CC', 'cc'), '-shared', str(assembly), '-o', str(library)],
                   check=True)
    return ctypes.CDLL(str(library))


def outputs(library, operation, row):
    """The bytes an image's `record` folds for one trial's secret row."""
    import ctypes
    if operation in ('open_chacha', 'open_gcm'):
        return b''
    if operation == 'x25519':
        out = ctypes.create_string_buffer(32)
        require(library.timed_x25519(row[:32], BASE, out) == 0, 'host x25519 refused')
        return out.raw
    if operation == 'sign':
        out = ctypes.create_string_buffer(64)
        library.timed_ed_sign(row[:32], MESSAGE, len(MESSAGE), out)
        return out.raw
    out, tag = ctypes.create_string_buffer(32), ctypes.create_string_buffer(16)
    algorithm = 32 if operation == 'seal_gcm' else 0
    require(library.timed_aead(algorithm, 0, row[:32], NONCE, AAD, len(AAD), row[32:64], 32,
                               out, tag) == 0, 'host seal refused')
    return out.raw + tag.raw


def expected(library, operation, rows):
    """The image's `check`: FNV-1a over the uncounted first operation's
    outputs and then every trial's, in order."""
    check = 0x811c9dc5
    for row in [rows[0]] + list(rows):
        for byte in outputs(library, operation, row):
            check = ((check ^ byte) * 0x01000193) & 0xffffffff
    return check


def secrets_source(rows, check):
    lines = ['--  Generated by scripts/crypto/boards.py: one trial a row.',
             'expected: u32 = %#010x' % check,
             'trials: usize = %d' % len(rows),
             'secrets: [%d][%d]u8 = [' % (len(rows), SECRET)]
    for i, row in enumerate(rows):
        lines.append('    [%s]%s' % (', '.join(str(b) for b in row), ',' if i < len(rows) - 1 else ''))
    lines.append(']')
    return '\n'.join(lines) + '\n'


def counter_files(board):
    if board == 'rp2040':
        return [str(HERE / 'rp2040.ldn')]
    return [str(ROOT / board_timing.COUNTERS / (board + '.ldn')), str(HERE / 'plain.ldn')]


def configuration(board, hazard3_level):
    target, level = board_timing.BOARDS[board]
    if board == 'rp2350_hazard3' and hazard3_level:
        level = hazard3_level
    return target, level


def compile_command(refine, board, operation, secrets_file, emit, output, hazard3_level=None):
    target, level = configuration(board, hazard3_level)
    return [str(refine), 'compile', '--library=' + str(ROOT), '--root=' + str(ROOT / 'devices'),
            '--root=' + str(ROOT / 'devices/generated'), str(HERE / 'loop.ldn'),
            str(HERE / (operation + '.ldn')), str(secrets_file), *counter_files(board),
            '--target=' + target, *(['--level=' + level] if level else []),
            '--firmware-entry=start', '--firmware-layout=ram', '--optimize=' + OPTIMIZE,
            '--emit=' + emit, '-o', str(output)]


def linker_script(board, derived):
    """The script BOARD's images link with: the STM32H753's in its tightly
    coupled memories, as the board timing runs place it (D2227); where code
    runs from instruction SRAM, refine's derived script with the read-only
    data, the last of the text segment, ended on a whole word, since the
    warm load refuses a segment there that is not whole words."""
    if board in board_timing.TIMING_REGIONS:
        return board_timing.timing_script(derived, **board_timing.TIMING_REGIONS[board])
    pattern = re.compile(r'^(  \.rodata : \{ [^}]*?)( \})', re.M)
    require(len(pattern.findall(derived)) == 1, 'the derived script has no one-line .rodata')
    return pattern.sub(r'\1 . = ALIGN(4);\2', derived)


def build(args):
    output = args.output.resolve()
    bundle.check_output(output, ROOT)
    output.mkdir(parents=True)
    run = common.Run(output)
    common.warn_stale_refine(args)
    refine = args.refine.resolve()
    manifest = dict(format=FORMAT, seed=args.seed, sets=args.sets, optimize=OPTIMIZE,
                    compiler=dict(sha256=bundle.sha(refine), name=refine.name),
                    sources={p.name: bundle.sha(p) for p in sorted(HERE.glob('*.ldn'))}, boards={})
    host = output / 'work' / 'host'
    host.mkdir(parents=True)
    library = host_library(refine, host)
    for board in args.board or board_timing.BOARDS:
        target, level = configuration(board, args.hazard3_level)
        work = output / 'work' / board
        work.mkdir(parents=True)
        script = []
        images = []
        for operation in OPERATIONS:
            sets = args.sets * TRIALS // trials_of(board, operation)
            for index in range(sets):
                rows = secrets(operation, index, args.seed, board)
                source = work / ('secrets-%s-%d.ldn' % (operation, index))
                check = expected(library, operation, rows)
                source.write_text(secrets_source(rows, check))
                if not script and (board in board_timing.TIMING_REGIONS
                                   or board in board_timing.INSTRUCTION_RAM):
                    derived = work / 'derived.ld'
                    run.command('linker-script-' + board, compile_command(
                        refine, board, operation, source, 'linker-script', derived, args.hazard3_level),
                        timeout=300)
                    placed = output / 'scripts' / (board + '.ld')
                    placed.parent.mkdir(parents=True, exist_ok=True)
                    placed.write_text(linker_script(board, derived.read_text()))
                    script = ['--linker-script=' + str(placed)]
                stem = '%s-%d' % (operation, index)
                elf = work / (stem + '.elf')
                run.command('compile-%s-%s' % (board, stem), [
                    *compile_command(refine, board, operation, source, 'exe', elf, args.hazard3_level), *script],
                    timeout=600)
                common.validate_ram_image(elf, board)
                why = board_timing.refused(board, elf)
                require(why is None, '%s %s: %s' % (board, stem, why))
                digest = board_timing.loaded_digest(elf)
                kept = output / 'images' / board / (stem + '.elf')
                kept.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(elf, kept)
                images.append(dict(operation=operation, set=index, digest=digest,
                                   elf=kept.relative_to(output).as_posix(),
                                   elf_sha256=bundle.sha(kept),
                                   placement=board_timing.placement(board, elf),
                                   secrets=[row.hex() for row in rows], expected=check))
        manifest['boards'][board] = dict(target=target, level=level, images=images)
        print('%s: %d images' % (board, len(images)), flush=True)
    (output / 'commands.json').write_text(json.dumps(run.commands, indent=1) + '\n')
    (output / 'boards.json').write_text(json.dumps(manifest, indent=1) + '\n')
    shutil.rmtree(output / 'work')
    print('bundle: %s' % output)
    return 0


def read_bundle(directory):
    directory = Path(directory).resolve()
    manifest = json.loads((directory / 'boards.json').read_text())
    require(manifest.get('format') == FORMAT, 'not a %s bundle: %s' % (FORMAT, directory))
    for board in manifest['boards'].values():
        for image in board['images']:
            path = directory / image['elf']
            require(path.resolve().is_relative_to(directory) and path.is_file()
                    and bundle.sha(path) == image['elf_sha256']
                    and board_timing.loaded_digest(path) == image['digest'],
                    '%s does not match its digests' % path)
    return manifest


def time_load(run, args, board, image, elf, attempt):
    """One load of ELF through the helper's timing plan: its status and
    the four count symbols."""
    stem = '%s-%d-%d' % (image['operation'], image['set'], attempt)
    plan, output = run.out / (stem + '-plan.json'), run.out / (stem + '.json')
    common.write_json(plan, dict(format_version=1, board=board, mode='time', probe=args.probe,
                                 elf=str(elf.resolve()), status=STATUS, seconds=args.seconds,
                                 words=[dict(symbol=name, count=4) for name in WORDS]))
    args.pace.before('timing load')
    try:
        common.probe_command(run, 'time-' + stem, [args.ram_loader, '--plan', plan,
                                                   '--output', output], timeout=60 + args.seconds)
    except Failed as error:
        said = json.loads(output.read_text()).get('error') if output.is_file() else None
        raise Failed('%s: %s' % (stem, said or error)) from error
    report = json.loads(output.read_text())
    require(report.get('format_version') == 1 and report.get('status') == 'passed'
            and report.get('mode') == 'time' and report.get('flash_written') is False
            and report.get('board') == board and report.get('elf_sha256') == image['elf_sha256']
            and report.get('helper_source_sha256') == common.helper_source_hash(),
            '%s: the helper did not return matching timing evidence' % stem)
    args.pace.before('timing load completion')
    args.pace.after('timing load')
    timed = report['timing']
    require(timed['status'] == 0, '%s: the program returned %d, not 0' % (stem, timed['status']))
    words = [w for name in WORDS for w in timed['words'][name]]
    return dict(words=words, clock=board_timing.decode_clock(board, timed['clock']),
                counter=timed['counter'], unit=timed['unit'],
                host_seconds=round(timed['host_seconds'], 6))


def run_board(args):
    board = args.board
    manifest = read_bundle(args.bundle)
    require(board in manifest['boards'], 'the bundle has no %s images' % board)
    images = manifest['boards'][board]['images']
    args.output = args.output.resolve()
    args.output.mkdir(parents=True)
    args.probe = args.probe or board_timing.PROBES[board]
    args.mode = 'ram'
    args.pace = common.Pace(args.spacing, args.quiet)
    require(args.ram_loader, 'no SRAM helper: name one with --ram-loader')
    common.verify_ram_helper(args)
    pico = board in ('rp2350', 'rp2350_hazard3')
    if pico:
        require(args.hub and args.port and args.power_only,
                'the Pico 2 runs from the rig only on its power-only cable: name --hub, --port and'
                ' --power-only as rig.json does', common.NeedsSetup)
        common.place_hubs(args, 'hub')
    run = common.Run(args.output)
    run.pace = args.pace
    result = dict(format=FORMAT, status='failed', board=board, probe=args.probe,
                  level=manifest['boards'][board]['level'],
                  repeat=args.repeat, compiler=manifest['compiler'], seed=manifest['seed'], images=[])
    began = time.monotonic()
    lock = common.rig_lock('crypto boards.py %s' % board)
    try:
        lock.acquire()
        if pico:
            import pico2
            pico2.refuse_bootsel(common.InGroup(run, args.hub_group), args, False)
            board_timing.require_architecture(run, args, board)
        for image in images:
            if pico:
                import pico2
                pico2.refuse_bootsel(common.InGroup(run, args.hub_group), args, False)
            elf = Path(args.bundle).resolve() / image['elf']
            loads = [time_load(run, args, board, image, elf, attempt)
                     for attempt in range(1, args.repeat + 1)]
            require(all(one['clock'] == loads[0]['clock'] for one in loads),
                    '%s: the clock changed between loads' % image['elf'])
            result['images'].append(dict(
                operation=image['operation'], set=image['set'], digest=image['digest'],
                placement=image['placement'], secrets=image['secrets'],
                counter=loads[0]['counter'], unit=loads[0]['unit'], clock=loads[0]['clock'],
                loads=[one['words'] for one in loads],
                host_seconds=[one['host_seconds'] for one in loads]))
            print('%s %s set %d: %s' % (board, image['operation'], image['set'], cycles(
                board, loads[0]['words'], len(image['secrets']))), flush=True)
        result['status'] = 'passed'
    except (Failed, OSError, subprocess.TimeoutExpired) as error:
        common.fail(result, error)
    finally:
        common.retain_kernel_usb(args.pace, result)
        lock.release()
        result['seconds'] = round(time.monotonic() - began, 3)
        result['commands'] = run.commands
        common.write_result(args.output / 'result.json', result, run)
    print('crypto timing %s: %s%s' % (board, result['status'], '' if result['status'] == 'passed'
                                       else ': ' + result['failure']))
    return 0 if result['status'] == 'passed' else 1


def cycles(board, words, trials=None):
    """Each trial's exact cycle count from its two words: the core
    counter's difference, and on the RP2040 SysTick's 24-bit count down
    with the microsecond timer's difference, twelve cycles each at the
    12 MHz crystal a timing run selects, to count its wraps."""
    found = []
    for trial in range(len(words) // 2 if trials is None else trials):
        fine, coarse = words[2 * trial], words[2 * trial + 1]
        if board == 'rp2040':
            down = (-fine) % (1 << 24)
            wraps = round((12 * coarse - down) / (1 << 24))
            found.append(down + wraps * (1 << 24))
        else:
            found.append(fine)
    return found


# The judge's permutation test, declared before the evidence runs.
PERMUTATIONS = 2000
NOISE_P = 0.01
JUDGE_SEED = 'r29.120-boards-judge'


def secret_effect(found):
    """The permutation p-value of a difference between secrets in FOUND's
    counts: one group per secret, its loads the observations, each trial
    position its own stratum, so a position's warm state is no secret.
    The statistic is the between-secret over the within-secret sum of
    squares; permutations exchange counts among a position's secrets."""
    strata = []
    for position in range(len(found[0]['counts'][0])):
        groups = [[load[position] for load in one['counts']]
                  for one in found if position < len(one['counts'][0])]
        strata.append(groups)

    def statistic(strata):
        between = within = 0.0
        for groups in strata:
            values = [v for g in groups for v in g]
            mean = sum(values) / len(values)
            for g in groups:
                m = sum(g) / len(g)
                between += len(g) * (m - mean) ** 2
                within += sum((v - m) ** 2 for v in g)
        if within == 0:
            return float('inf') if between else 0.0
        return between / within

    observed = statistic(strata)
    draw = random.Random(JUDGE_SEED)
    reached = 0
    for _ in range(PERMUTATIONS):
        shuffled = []
        for groups in strata:
            values = [v for g in groups for v in g]
            draw.shuffle(values)
            at, regrouped = 0, []
            for g in groups:
                regrouped.append(values[at:at + len(g)])
                at += len(g)
            shuffled.append(regrouped)
        if statistic(shuffled) >= observed:
            reached += 1
    return (1 + reached) / (1 + PERMUTATIONS)


def verdict(found):
    """exact, positional, noise, or secret, with a line of detail."""
    every = [c for one in found for load in one['counts'] for c in load]
    if len(set(every)) == 1:
        return 'exact', '%d' % every[0]
    positions = len(found[0]['counts'][0])
    by_position = [sorted({load[p] for one in found for load in one['counts']})
                   for p in range(positions)]
    if all(len(values) == 1 for values in by_position):
        low = min(v[0] for v in by_position)
        return 'positional', '%d + %s by position' % (low, [v[0] - low for v in by_position])
    p = secret_effect(found)
    low = min(every)
    spread = max(every) - low
    return ('noise' if p >= NOISE_P else 'secret'), '%d + 0..%d, p = %.4f' % (low, spread, p)


def judge(args):
    """Every operation's counts on each port independent of its secrets,
    and the control's two values of its secret bit apart.  Counts are
    exact (one value), positional (one value at each trial position for
    every secret and load), or noise (the permutation test finds no secret
    effect at p >= NOISE_P); the control, whose secret bit differs between
    its two sets at every trial position, must be found to depend on it."""
    rows, problems = [], []
    found_results = sorted(Path(args.results).glob('*/result.json'))
    if not found_results:
        problems.append('no PORT/result.json under %s' % args.results)
    for path in found_results:
        result = json.loads(path.read_text())
        board = result['board']
        if result.get('status') != 'passed':
            problems.append('%s: %s' % (board, result.get('failure', result.get('status'))))
            continue
        by_operation = {}
        for image in result['images']:
            counts = [cycles(board, words, len(image['secrets'])) for words in image['loads']]
            by_operation.setdefault(image['operation'], []).append(dict(image=image, counts=counts))
        for operation in OPERATIONS:
            found = by_operation.get(operation)
            if not found:
                problems.append('%s ran no %s' % (board, operation))
                continue
            clock = found[0]['image']['clock']
            if operation == 'control':
                kind, detail = verdict(found)
                ok = kind == 'secret'
                if not ok:
                    problems.append('%s control not detected: %s' % (board, detail))
            else:
                kind, detail = verdict(found)
                ok = kind != 'secret'
                if not ok:
                    problems.append('%s %s depends on the secret: %s' % (board, operation, detail))
            rows.append(dict(board=board, level=result.get('level'), operation=operation,
                             secrets=sum(len(one['image']['secrets']) for one in found),
                             loads=len(found[0]['counts']), counter=found[0]['image']['counter'],
                             clock=clock, verdict=kind, passed=ok, detail=detail))
    for row in rows:
        print('%-15s %-12s %2d secrets x %d loads  %-10s %s' % (
            row['board'], row['operation'], row['secrets'], row['loads'],
            row['verdict'], row['detail']))
    if args.summary:
        args.summary.write_text(json.dumps(dict(rows=rows, problems=problems), indent=1) + '\n')
    for problem in problems:
        print('problem: ' + problem)
    print('judge: %s' % ('passed' if not problems else 'failed'))
    return 0 if not problems else 1


def remote(args, board_args):
    """Copy the bundle, the board tools and this one to the rig host, run
    each port there in turn, and retrieve every result."""
    import run as wrapper
    read_bundle(args.bundle)
    output = args.output.resolve()
    bundle.check_output(output, ROOT)
    output.mkdir(parents=True)
    stage = output / 'prepared'
    stage.mkdir()
    shutil.copytree(Path(args.bundle).resolve(), stage / 'bundle')
    bundle.snapshot(stage / 'source', ROOT)
    (stage / 'source/scripts/crypto').mkdir(parents=True)
    shutil.copyfile(Path(__file__).resolve(), stage / 'source/scripts/crypto/boards.py')
    ssh, scp = wrapper.remote_commands(args.host, args.identity)
    made = subprocess.run(ssh + ['umask 077; mktemp -d /tmp/landin-crypto.XXXXXXXX'],
                          capture_output=True, text=True)
    remote_dir = made.stdout.strip()
    require(made.returncode == 0 and re.fullmatch(r'/tmp/landin-crypto\.[A-Za-z0-9]+', remote_dir),
            'remote staging failed: %s' % made.stderr.strip())
    transfer = dict(host=args.host, directory=remote_dir, boards={})
    started = time.monotonic()
    try:
        require(wrapper.transport(scp + ['-r', str(stage), args.host + ':' + remote_dir + '/prepared'],
                                  output / 'copy.log') == 0, 'copy failed; see copy.log')
        tool = remote_dir + '/prepared/source/scripts/crypto/boards.py'
        for board in args.board or board_timing.BOARDS:
            command = ['python3', tool, 'run', '--board=' + board, '--bundle=' + remote_dir
                       + '/prepared/bundle', '--output=' + remote_dir + '/' + board,
                       '--repeat=%d' % args.repeat, '--seconds=%d' % args.seconds] + list(board_args)
            if board in ('rp2350', 'rp2350_hazard3'):
                place = json.loads((BOARDS_DIR / 'rig.json').read_text())['ports']['pico2']['location']
                command += ['--hub=' + place['hub'], '--port=%d' % place['port'], '--power-only']
            tick = time.monotonic()
            status = wrapper.transport(ssh + [shlex.join(command)], output / (board + '-run.log'),
                                       live=True)
            copied = wrapper.transport(scp + ['-r', args.host + ':' + remote_dir + '/' + board,
                                              str(output / board)], output / (board + '-retrieve.log'))
            transfer['boards'][board] = dict(exit_status=status, retrieval_status=copied,
                                             seconds=round(time.monotonic() - tick, 3))
    finally:
        transfer['seconds'] = round(time.monotonic() - started, 3)
        wrapper.transport(ssh + ['rm -rf -- ' + shlex.quote(remote_dir)], output / 'remote-cleanup.log')
        (output / 'transfer.json').write_text(json.dumps(transfer, indent=2) + '\n')
    failed = [b for b, one in transfer['boards'].items() if one['exit_status'] or one['retrieval_status']]
    print('crypto timing: %s; results %s' % ('failed: ' + ', '.join(failed) if failed else 'passed',
                                             output))
    return 1 if failed else 0


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    board_args = []
    if '--' in arguments:
        split = arguments.index('--')
        arguments, board_args = arguments[:split], arguments[split + 1:]
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest='command', required=True)
    made = commands.add_parser('build', help='compile every operation for each port, without the rig')
    common.refine_argument(made, required=True)
    made.add_argument('--output', type=Path, required=True, help='a new directory')
    made.add_argument('--board', choices=board_timing.BOARDS, action='append')
    made.add_argument('--hazard3-level', choices=('rv32imac', 'rv32imac_zbb_zbkb'),
                      help='CPU level for rp2350_hazard3 only (default: rv32imac)')
    made.add_argument('--sets', type=int, default=2, help='sets of eight secrets an operation')
    made.add_argument('--seed', default=SEED)
    timed = commands.add_parser('run', help="time one port's images, on the rig host")
    timed.add_argument('--bundle', type=Path, required=True)
    timed.add_argument('--board', choices=board_timing.BOARDS, required=True)
    timed.add_argument('--output', type=Path, required=True, help='a new directory')
    timed.add_argument('--repeat', type=int, default=REPEAT)
    timed.add_argument('--seconds', type=int, default=120, help='how long a program may take to stop')
    timed.add_argument('--ram-loader', type=Path, default=common.RIG_STATE / 'bin/landin-ram-run')
    timed.add_argument('--probe')
    timed.add_argument('--hub')
    timed.add_argument('--port', type=int)
    timed.add_argument('--power-only', action='store_true')
    timed.add_argument('--hub-group', default='dialout')
    common.cascade_argument(timed)
    common.pace_arguments(timed)
    wrapped = commands.add_parser('remote', help='run ports on the rig host from here')
    wrapped.add_argument('--bundle', type=Path, required=True)
    wrapped.add_argument('--output', type=Path, required=True, help='a new directory')
    wrapped.add_argument('--board', choices=board_timing.BOARDS, action='append')
    wrapped.add_argument('--repeat', type=int, default=REPEAT)
    wrapped.add_argument('--seconds', type=int, default=120)
    wrapped.add_argument('--host', default='jan@10.42.0.60')
    wrapped.add_argument('--identity', type=Path, default=Path('~/.ssh/landin-rig'))
    judged = commands.add_parser('judge', help='hold the counts to the exit evidence')
    judged.add_argument('--results', type=Path, required=True)
    judged.add_argument('--summary', type=Path)
    args = parser.parse_args(arguments)
    if args.command == 'build':
        return build(args)
    if args.command == 'run':
        return run_board(args)
    if args.command == 'remote':
        return remote(args, board_args)
    return judge(args)


if __name__ == '__main__':
    sys.exit(main())
