"""Measure the Linux C peers and readers retained by compare.py --emission-only."""
import argparse
from pathlib import Path
import re
import resource
from statistics import median
import subprocess
from time import perf_counter_ns

from emission_cases import unpack
from pipeline import records


def measure(label, runs):
    times = {key: [] for key in runs}
    order = list(runs)
    # One warm-up for each binary. Rotate the first runner on each pass.
    for i in range(14):
        for key in order:
            command, data, status, expected = runs[key]
            start = perf_counter_ns()
            result = subprocess.run(command, input=data, stdout=subprocess.PIPE, timeout=30)
            elapsed = perf_counter_ns() - start
            if result.returncode != status or result.stdout != expected:
                raise ValueError(f"{command}: unexpected result")
            if i:
                times[key].append(elapsed)
        order.append(order.pop(0))
    for key, values in times.items():
        print(label, key, "median ms", round(median(values) / 1e6, 3), "samples ns", *values)


def baseline(directory, arm, reference):
    # The comparison has already matched both emitters' reported frame
    # layouts. Check the reporting-off text again before using that stack
    # depth for the two uninstrumented builds.
    stats = unpack((directory / "notes-ada").read_bytes(), True, False)[2]
    (routine,) = records(stats)
    _, _, stack, frame, spills, spill_bytes, saves, shared = routine
    if shared:
        raise ValueError(f"{directory}: expected a single independent entry")
    peers, readers = {}, {}
    dumps = set()
    for mode in ("plain", "notes"):
        data = (directory / (mode + ".in")).read_bytes()
        for emitter in ("ada", "landin"):
            name = mode + "-" + emitter
            dumps.add((directory / (name + ".dump")).read_bytes())
            cmd = ["qemu-aarch64"] if arm else []
            peers[name] = cmd + [directory / (name + ".exe")], None, 42, b""
            reader = reference if emitter == "ada" else directory.parent / "x86_64"
            reply = name if emitter == "ada" else mode + "-x86_64"
            readers[name] = [reader], data, 0, (directory / reply).read_bytes()
    if len(dumps) != 1:
        raise ValueError(f"{directory}: objects differ")
    size = sum(int(n, 16) for n in re.findall(
        rb"^\s*\d+\s+\S+\s+([0-9a-f]+)\s+\S+\s+TEXT$", dumps.pop(), re.M))
    if not size:
        raise ValueError(f"{directory}: missing text")
    print(directory.name, "text", size, "stack", stack, "frame", frame,
          "spills", spills, "spill bytes", spill_bytes, "saved bytes", saves)
    measure("peer", peers)
    measure("reader", readers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_STACK, (512 << 20, resource.getrlimit(resource.RLIMIT_STACK)[1]))
    for level in ("x86-64-v3", "armv8-a"):
        for profile in ("size", "speed"):
            path = args.output.resolve() / f"emit-linux-{level}-{profile}-peer"
            baseline(path, level == "armv8-a", args.reference.resolve())
