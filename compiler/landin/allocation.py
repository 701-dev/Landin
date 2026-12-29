"""Inspect a private hosted allocation plan for a single source file."""
import argparse
from pathlib import Path
import resource
import subprocess
import sys

import pipeline

SYSTEMS = ("linux", "freebsd", "windows")
LEVELS = ("x86-64-v1", "x86-64-v2", "x86-64-v3", "x86-64-v4", "x86-64-v3-crypto")
ARM_SYSTEMS = ("linux", "freebsd", "darwin", "windows")
ARM_LEVELS = ("armv8-a", "armv8.1-a", "armv8-a+crypto", "armv8-a+crypto+sha3")
PROFILES = ("none", "size", "speed", "speed-debug")
REGISTERS = ("-", "rbx", "r12", "r13", "r14", "r15", "rsi", "rdi", "r8", "r9", "r10", "r11")
RULES = (
    "no-result", "immediate", "constant-pool", "flags", "unoptimized-home",
    "address-required", "unused-local", "too-few-references", "no-free-interval",
    "sse-call-crossing", "weighted-interval", "incoming-register",
    "share-stored-value", "open-at-store", "read-in-place", "rewrite-chain",
    "zero-extended-parameter", "narrow-in-place", "overwrite-slot", "compute-before-store",
    "inherit-left", "stored-into", "last-slot-read", "free-gp", "free-sse",
    "evicted", "shorter-interval", "fold-load", "float-memory-operand",
    "forward-to-next", "register-pressure", "abi-address", "live-across-call",
    "sse-ineligible", "pinned-alias", "aggregate-home", "c-boundary", "sse-disabled",
    "failure-slot", "assembly", "indexed-product", "integer-conversion", "take-vector",
    "deferred-store", "free-v", "dead-result", "vector-call", "save-threshold",
    "saved-across-call",
)


def supported(system, level):
    if level in ARM_LEVELS:
        return system in ARM_SYSTEMS and (system == "linux" or level in ARM_LEVELS[:2])
    return system in SYSTEMS and level in LEVELS


def request(system, level, profile, report, body, crowded=False):
    if not supported(system, level):
        raise ValueError(f"{level} unavailable on {system}")
    if level in ARM_LEVELS:
        systems, levels, top = ARM_SYSTEMS, ARM_LEVELS, 65243
    else:
        systems, levels, top = SYSTEMS, LEVELS, 65363
    index = (systems.index(system) * len(levels) + levels.index(level)) * len(PROFILES)
    index += PROFILES.index(profile)
    if report:
        index += len(systems) * len(levels) * len(PROFILES)
    return (top - index - 248 * crowded).to_bytes(2, "big") + body


def projection(data):
    return b"".join(line for line in data.splitlines(keepends=True)
                    if int(line.split()[0]) not in (31, 48, 49))


def location(row, arm=False):
    _, kind, width, reg, home, *_, offset = row
    if arm and kind == 0 and offset:
        return f"frame([x29, #-{offset}])"
    if kind == 0:
        return "absent"
    if kind == 1:
        if arm:
            return f"home#{home}([x29, #-{offset}])"
        return f"home#{home}(-{offset}(%rbp))"
    if arm:
        if kind == 2:
            return f"x{reg - 1}"
        return f"v{reg - 65}"
    if kind == 2:
        return "%" + REGISTERS[reg]
    return ("%ymm" if width == 32 else "%xmm") + str(reg - 4 if reg < 20 else reg - 19)


def notes(data):
    rows = pipeline.records(data)
    symbols = {r[1]: pipeline.symbol(r) for r in rows if r[0] == 31}
    events = []
    for i, row in enumerate(rows):
        if row[0] == 45:
            item, slots, values = row[1:4]
            arm = len(row) == 9 + 18 + 96
            key = symbols[item]
            seen = [0, 0]
        elif row[0] in (46, 47):
            tag, first, last, rule = rows[i + 1]
            if tag != row[0] + 2:
                raise ValueError("missing allocation decision")
            index = row[0] - 46
            seen[index] += 1
            span = f"{first}..{last}" if first <= last else "empty"
            what = ("slot", "value")[index]
            text = (f"{key} {what}={seen[index]} location={location(row, arm)} "
                    f"live={span} rule={RULES[rule]}")
            events.append((key, item, index, seen[index], text))
            if seen[0] > slots or seen[1] > values:
                raise ValueError("extra allocation decision")
    for *_, text in sorted(events):
        yield text


def main():
    from compare import host, frame
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reader", type=Path, help="compiled Linux x86-64 comparison reader")
    parser.add_argument("source", type=Path)
    parser.add_argument("--system", choices=ARM_SYSTEMS, default="linux")
    parser.add_argument("--level", choices=LEVELS + ARM_LEVELS, default=LEVELS[2])
    parser.add_argument("--profile", choices=PROFILES, default="speed")
    parser.add_argument("--notes", action="store_true", help="explain every slot and value on stderr")
    args = parser.parse_args()
    if not supported(args.system, args.level):
        parser.error(f"{args.level} unavailable on {args.system}, try --level armv8-a")
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if soft != resource.RLIM_INFINITY and soft < 512 << 20:
        resource.setrlimit(resource.RLIMIT_STACK, (512 << 20, hard))
    body = frame(host(args.source.read_bytes().decode()))
    data = request(args.system, args.level, args.profile, args.notes, body)
    result = subprocess.run([args.reader.resolve()], input=data, stdout=subprocess.PIPE)
    if result.returncode or pipeline.records(result.stdout)[:2] != [[0], [27]]:
        sys.stderr.buffer.write(result.stdout)
        sys.exit(f"{args.source}: no verified allocation plan (reader status {result.returncode})")
    if any(row[0] == 51 for row in pipeline.records(result.stdout)):
        sys.exit(f"{args.source}: frame or call exceeds the hosted address limit")
    if args.notes:
        for line in notes(result.stdout):
            print(line, file=sys.stderr)
    sys.stdout.buffer.write(projection(result.stdout))


if __name__ == "__main__":
    main()
