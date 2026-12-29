"""Run a single source through the private optimizer and print its verified IR."""
import argparse
from pathlib import Path
import resource
import subprocess
import sys

PROFILES = ("none", "size", "speed", "speed-off", "speed-all", "speed-debug")
PASSES = ("input", "transport", "specialize", "inline", "vector-slots", "simplify",
          "if-conversion", "hoist", "loop-vectors", "step-vectors", "in-place", "layout")
COPIES = ("copied", "no-body", "callee-shape", "assembly", "weight", "recursive",
          "arguments", "failure-shape", "crossing", "budget")
INSTANCES = ("disabled", "no-entry", "unproven", "exposed", "sole-instance",
             "all-eligible", "profitable", "growth")
LOOPS = ("vectorized", "header", "schedule", "counter", "slot-dependence",
         "operation", "lane-or-step", "lane-use", "streams", "dependence")
STEPS = ("vectorized", "body", "copy-budget", "packing")
TRANSPORT = ("moved", "evidence", "external", "C", "address-or-sink", "fallible", "local")


def request(profile, bits, notes, body):
    return (65408 - 4 * PROFILES.index(profile) + int(bits == 32)
            - 2 * int(not notes)).to_bytes(2, "big") + body


def records(data):
    return [list(map(int, line.split())) for line in data.splitlines()]


def projection(data, decisions=False):
    """Retain the original bytes, including whitespace, on both output paths."""
    return b"".join(line for line in data.splitlines(keepends=True)
                    if ((tag := int(line.split()[0])) <= 30 or tag == 36)
                    and (decisions or tag not in (10, 15)))


def symbol(row):
    module = bytes(row[7:7 + row[6]])
    name = bytes(row[8 + row[6]:])
    # The job distinguishes instances of a template and anonymous wrappers.
    if not name and not row[2]:
        return f"<generated>/{row[1]}"
    return f"{module.decode()}/{name.decode() or '<anonymous>'}#{row[2]}"


def notes(data, profile, bits=64):
    """Sort by symbol, then pass and source site, preserving ties."""
    rows = records(data)
    symbols = {r[1]: symbol(r) for r in rows if r[0] == 31}
    events = []
    sizes = {}
    allowance = None

    def add(item, stage, site, choice, reason, metric, limit):
        events.append((symbols[item], stage, tuple(site), choice, reason, metric, limit))

    for r in rows:
        tag = r[0]
        if tag == 32:
            _, item, stage, *size = r
            if stage:
                before = sizes[item]
                delta = tuple(y - x for x, y in zip(before, size))
                reason = "boundary"
                if (stage == 2 and profile in ("none", "speed-off") or
                        profile == "none" and 3 <= stage <= 11 or
                        stage in (7, 8, 9) and not profile.startswith("speed")):
                    reason = "profile-disabled"
                elif stage in (3, 7, 8, 9) and bits == 32:
                    reason = "freestanding"
                add(item, stage, (), "verified", reason, f"delta(slots,blocks,values)={delta}", "-")
            sizes[item] = size
        elif tag == 33:
            _, item, slot, why, scalar, piece = r
            add(item, 1, (slot,), "move" if scalar else "keep", TRANSPORT[why],
                f"scalar={scalar} piece={piece}", "-")
        elif tag == 15:
            _, item, _, _, action, why, calls, depth, represented, benefit, growth, direct, *_ = r
            add(item, 2, (), "specialize" if action else "share", INSTANCES[why],
                f"benefit={benefit} growth={growth} entries={calls} depth={depth} bytes={represented} direct={direct}",
                f"growth<={benefit if profile.startswith('speed') else benefit // 4}" if why in (6, 7) else "-")
        elif tag == 34:
            allowance = r[1]
        elif tag == 10:
            _, item, callee, why, weight, depth, within, *site = r
            add(item, 3, site, "keep" if why else "inline", COPIES[why],
                f"callee={symbols[callee]} within={symbols.get(within, '-')} weight={weight} depth={depth}",
                allowance if why in (0, 4, 9) else "-")
        elif tag == 35:
            _, item, head, stage, why, choice, metric, cap, *site = r
            if stage == 4:
                add(item, stage, site, "vector" if choice else "scalar",
                    "vector-slot" if choice else "ordinary-slot",
                    f"slot={head} address={metric} vector={choice}", "-")
            elif stage == 6:
                add(item, stage, site, "select" if choice else "branch",
                    ("diamond", "shape", "arm-or-update", "recurrence", "arm-cost", "update-count")[why],
                    f"block={head} join={choice} {'cost' if why == 4 else 'updates'}={metric}", cap)
            elif stage == 7:
                add(item, stage, site, "keep" if why else "hoist",
                    ("invariant", "live-budget", "across-call")[why],
                    f"value={head} held={metric}" if why else
                    f"value={head} slot={choice} preheader={metric}", cap if why else "-")
            elif stage == 10:
                add(item, stage, site, "substitute", "stable-source",
                    f"slot={head} kind={choice} inline={metric}", "-")
            else:
                add(item, stage, site, "vectorize" if choice else "scalar",
                    (LOOPS if stage == 8 else STEPS)[why],
                    f"header={head} lanes={choice} {'blocks' if stage == 8 else 'copies'}={metric}", cap)
        elif tag == 30:
            _, item, slot, home = r
            add(item, 10, (slot,), "address" if home else "keep",
                "zero-home" if home else "no-home", f"home={home}", "-")
        elif tag == 38:
            _, item, value, op, keep, alias, width, loose, revisit = r
            reason = ("alias" if alias != value else "unused" if not keep else
                      "within-width" if width else "unchecked")
            add(item, 5, (value,), "retain" if keep else "drop", reason,
                f"opcode={op} leader={alias} loose={loose} revisit={revisit}", "-")
        elif tag == 36:
            _, item, slot = r
            add(item, 11, (slot,), "omit-home", "unused-scalar", f"slot={slot} uses=0", "-")
        elif tag == 37:
            _, item, block, dest, threaded, rotation, pulled = r
            add(item, 11, (block,), "place" if dest else "remove",
                "reachable" if dest else "unreachable",
                f"destination={dest} threaded={threaded} rotation={rotation} pulled={pulled}", "-")
    for name, stage, site, choice, why, metric, limit in sorted(events, key=lambda e: e[:3]):
        where = "/".join(map(str, site)) or "routine"
        yield (f"{name} pass={PASSES[stage]} site={where} decision={choice} "
               f"reason={why} {metric} limit={limit}")


def main():
    from compare import host, frame
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reader", type=Path, help="compiled Linux x86-64 comparison reader")
    parser.add_argument("source", type=Path)
    parser.add_argument("--profile", choices=PROFILES, default="speed")
    parser.add_argument("--bits", choices=(32, 64), type=int, default=64)
    parser.add_argument("--notes", action="store_true", help="write the pass report to stderr")
    args = parser.parse_args()
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if soft != resource.RLIM_INFINITY and soft < 512 << 20:
        resource.setrlimit(resource.RLIMIT_STACK, (512 << 20, hard))
    body = frame(host(args.source.read_bytes().decode()))
    data = request(args.profile, args.bits, args.notes, body)
    result = subprocess.run([args.reader.resolve()], input=data, stdout=subprocess.PIPE)
    if result.returncode:
        reason = {2: "invalid input or rewrite", 3: "reader self-check failed",
                  4: "reader capacity exceeded"}.get(result.returncode, "reader failed")
        sys.exit(f"{args.source}: {reason} (status {result.returncode})")
    output = result.stdout
    if not output.splitlines() or records(output)[0] != [0]:
        sys.stderr.buffer.write(output)
        return 2
    if args.notes:
        for line in notes(output, args.profile, args.bits):
            print(line, file=sys.stderr)
    sys.stdout.buffer.write(projection(output))


if __name__ == "__main__":
    sys.exit(main())
