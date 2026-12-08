"""The runner's speed under the lanes' QEMU, and the program limit it gives.

A corpus program has `backend.SESSION_LIMIT`, 20 seconds, from its stack's
paint to its result loop.  On a slow hosted runner every program of a lane
runs 1.35 to 2.4 times its usual time (D5254), so one that takes
15 s on an ordinary runner fails at 20, and a retry on the same runner
fails again.  So before its lanes, `run.py` times a fixed loop here under
the lanes' own QEMU, assembled by the pinned GCC and independent of refine,
at the lanes' worker count, and the limit grows by FACTOR, that time over
REFERENCE_SECONDS, an ordinary runner's, never below 1 and at most
MAX_FACTOR.  On an ordinary runner nothing changes, and a program that
really got slower still fails there; on a slow one each program is judged
by its share of an ordinary runner's time.  Every corpus job's summary
names the factor, and each program's `ran.json` its time, its limit and
the factor.

    python3 environments/cortex-m/speed.py --tools DIR [--output DIR]

times the loop and prints the factor, as run.py does before its lanes.
"""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from setup import ARM, DEFAULT, QEMU_ARM

#  The factor run.py measured, which backend.session_limit reads.  Unset,
#  as in a lane's own tests, it is 1.
ENVIRONMENT = 'LANDIN_CORTEX_SPEED'
#  The slowest runner seen ran a lane 2.4 times its usual time (D5254);
#  a program still running past this many of its 20 s is not the runner.
MAX_FACTOR = 2.5
#  The loop's time on an ordinary `ubuntu-24.04` runner, four copies at
#  once, as `cortex-m-corpus` runs four programs.  Probe run 48145831402
#  (2026-12-08) timed it on twelve hosted runners, three times each: each
#  runner within 3% of itself, 0.44 to 0.63 s on ten of them, and 0.78
#  and 0.96 s on the other two, the slow runners the gate met.  At 0.65 the
#  ten keep their 20 s and the slow two get 24 and 29.5.
REFERENCE_SECONDS = 0.65
REFERENCE_RUNS = 'probe run 48145831402: 0.44 to 0.63 s on ten runners, 0.78 and 0.96 on two'
ROUNDS = 3
ITERATIONS = 150000

#  The M7's machine, the lane slow runners failed on, at Thumb-2: a call
#  per step over a 512-byte window, loads, stores, arithmetic, branches and
#  a return, the mix compiled code runs; semihosting's SYS_EXIT ends QEMU
#  when it is done.
LOOP = """\
    .syntax unified
    .thumb
    .section .vectors, "a"
    .word 0x20010000
    .word reset + 1
    .text
    .thumb_func
    .global reset
reset:
    ldr r0, =%d
    movs r3, #1
1:  ldr r1, =0x20000100
    movs r4, #0
2:  bl step
    adds r1, r1, #4
    adds r4, r4, #1
    cmp r4, #128
    bne 2b
    subs r0, r0, #1
    bne 1b
    movs r0, #0x18
    ldr r1, =0x20026
    bkpt 0xab
    b .
    .thumb_func
step:
    ldr r2, [r1]
    adds r2, r2, r0
    eors r2, r2, r3
    lsls r3, r2, #3
    str r2, [r1, #512]
    ldr r3, [r1, #512]
    bx lr
""" % ITERATIONS


def factor_of(seconds, reference=REFERENCE_SECONDS):
    """The limit's factor for a loop that took SECONDS: never below 1,
    since a fast runner keeps the 20 s, and at most MAX_FACTOR."""
    return round(max(1.0, min(MAX_FACTOR, seconds / reference)), 3)


def factor(environ=None):
    """The factor run.py measured for this job, 1 where it measured none."""
    environ = os.environ if environ is None else environ
    try:
        value = float(environ.get(ENVIRONMENT, '1') or '1')
    except ValueError:
        return 1.0
    return max(1.0, min(MAX_FACTOR, value))


def assemble(tools, where):
    """The loop's image, assembled by the pinned GCC into WHERE."""
    source = where / 'speed-loop.S'
    source.write_text(LOOP)
    elf = where / 'speed-loop.elf'
    subprocess.run([str(tools / ARM / 'bin/arm-eabi-gcc'), '-mcpu=cortex-m7', '-mthumb',
                    '-nostdlib', '-nostartfiles', '-Wl,-e,reset', '-Wl,-Ttext=0x400',
                    '-Wl,--section-start=.vectors=0', '-o', str(elf), str(source)],
                   check=True, capture_output=True, text=True, timeout=60)
    return elf


def once(tools, elf):
    """One run of the loop under the lanes' QEMU, in seconds."""
    argv = [str(tools / QEMU_ARM / 'bin/qemu-system-arm'), '-M', 'mps2-an500',
            '-accel', 'tcg,thread=single', '-display', 'none', '-monitor', 'none',
            '-serial', 'none', '-semihosting-config', 'enable=on,target=native',
            '-kernel', str(elf)]
    started = time.monotonic()
    done = subprocess.run(argv, capture_output=True, text=True, timeout=120)
    seconds = time.monotonic() - started
    if done.returncode != 0:
        raise RuntimeError('the speed loop exited %d under %s: %s'
                           % (done.returncode, argv[0], (done.stderr or done.stdout).strip()))
    return seconds


def measure(tools, workers, where=None):
    """{seconds, factor, ...}: the loop's median time over ROUNDS rounds of
    WORKERS copies at once, and the factor it gives."""
    with tempfile.TemporaryDirectory() as scratch:
        elf = assemble(tools, Path(where or scratch))
        samples = []
        with concurrent.futures.ThreadPoolExecutor(workers) as pool:
            for _ in range(ROUNDS):
                samples += list(pool.map(lambda _: once(tools, elf), range(workers)))
    seconds = statistics.median(samples)
    return {'seconds': round(seconds, 3), 'samples': [round(s, 3) for s in samples],
            'workers': workers, 'reference_seconds': REFERENCE_SECONDS,
            'reference': REFERENCE_RUNS, 'factor': factor_of(seconds),
            'max_factor': MAX_FACTOR}


def describe(measured, limit):
    """The line run.py prints and a job's summary carries."""
    return ('runner speed: the loop took %.2f s against an ordinary runner\'s %.2f s, at %d'
            ' at once, so a corpus program has %g s (factor %g, at most %g)'
            % (measured['seconds'], measured['reference_seconds'], measured['workers'],
               round(limit * measured['factor'], 1), measured['factor'], MAX_FACTOR))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--tools', type=Path, default=DEFAULT)
    parser.add_argument('--workers', type=int, default=int(os.environ.get('LANDIN_CORTEX_JOBS', '1')))
    parser.add_argument('--output', type=Path, help='write speed.json here')
    args = parser.parse_args()
    measured = measure(args.tools, args.workers)
    from backend import SESSION_LIMIT
    print(describe(measured, SESSION_LIMIT))
    if args.output:
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / 'speed.json').write_text(json.dumps(measured, indent=1) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
