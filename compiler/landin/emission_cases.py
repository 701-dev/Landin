"""Exercise both hosted selectors after verified optimization and allocation."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import re
import subprocess

import allocation
from allocation_cases import pressure
from debug_cases import session
from pipeline import records
from routine_cases import ARM_PEERS, PEERS, cases as routines, execute
from static_cases import observe


ADVANCE = """public extern(c) advance: (a: u64, b: u64) -> (r: u64) =
    r = (a +% b) *% 3
end advance
"""
PEER = """#include <stdint.h>
#ifdef WIN64
__attribute__((ms_abi))
#endif
extern uint64_t advance(uint64_t, uint64_t);
int main(void) {
    uint64_t expected = 0, actual = 0;
    for (unsigned i = 0; i < 1000000; ++i) {
        expected = (expected + i) * 3;
        actual = advance(actual, i);
    }
    return actual == expected ? 42 : 1;
}
"""


def live_arguments():
    # Keep the call at speed. Immediate constants alone would not have
    # to survive the computation of the subsequent arguments on arm64.
    callee = pressure("u64", "+%").replace(" = r = ", ' =\n    assembler.block("nop")\n    r = ')
    args = ", ".join(f"base +% {i}" for i in range(1, 21))
    return ("mut base: u64 = 0\n" + callee + "public main: () -> (r: i32) =\n"
            f"    r = i32(pressure({args}))\nend main\n")


def evictions():
    # Later loads have shorter lifetimes than the outer left operands.
    expr = "base * base"
    for _ in range(18):
        expr = f"base + ({expr})"
    return ("mut base: f64 = 1.0\npublic main: () -> (r: i32) =\n"
            f"    r = i32({expr})\nend main\n")


def cases():
    for arm in (False, True):
        levels = allocation.ARM_LEVELS if arm else allocation.LEVELS
        systems = allocation.ARM_SYSTEMS if arm else allocation.SYSTEMS
        default = levels[0 if arm else 2]
        sources = {name: src for level, name, src, _ in routines(arm) if level == default}
        # Run the rest of the reference corpus in both optimized profiles
        # on Linux, including the two architectures' native C peer fixtures.
        for level, name, source, status in routines(arm):
            if name == "vector" or (arm and name == "targets-atomic"):
                continue
            for profile in ("size", "speed"):
                yield "linux", level, profile, name, source, False, status
        for system in systems:
            if system != "linux":
                for name in (ARM_PEERS if arm else PEERS):
                    for profile in ("size", "speed"):
                        yield system, default, profile, name, sources[name], False, None
            for level in levels:
                if not allocation.supported(system, level):
                    continue
                for profile in ("size", "speed"):
                    yield system, level, profile, "peer", ADVANCE, False, 42
                    yield system, level, profile, "vector", sources["vector"], False, 42
                    if arm:
                        yield system, level, profile, "atomic", sources["targets-atomic"], False, 42
                    if level == default:
                        yield system, level, profile, "live", live_arguments(), True, 210
                        if system == "linux" and not arm:
                            yield system, level, profile, "evict", evictions(), True, 19


def request(system, level, profile, debug, report, body, crowded=False):
    if level in allocation.ARM_LEVELS:
        index = 15 + 4 * allocation.ARM_SYSTEMS.index(system) + allocation.ARM_LEVELS.index(level)
    else:
        index = 5 * allocation.SYSTEMS.index(system) + allocation.LEVELS.index(level)
    tag = 64801 - 8 * index - 4 * report - 2 * debug - int(profile == "speed") - 248 * crowded
    return tag.to_bytes(2, "big") + body


def unpack(reply, report, landin):
    prefix, _, assembly = reply.partition(b"\n\n")
    lines = prefix.splitlines()
    if not assembly or lines.pop(0) != b" 0":
        raise ValueError("no assembly")
    # Row 52 ends each routine's allocation report. The following
    # manifest uses item numbers, which can themselves be row tags.
    end = 0
    if report:
        if landin:
            while lines[end].startswith(b" 31 "):
                while not lines[end].startswith(b" 52 "):
                    end += 1
                end += 1
        else:
            while lines[end].startswith(b" 52 ") and len(lines[end].split()) == 8:
                end += 1
        if not end:
            raise ValueError("empty placement report")
    return [line.split()[:3] for line in lines[end:]], assembly, b"\n".join(lines[:end])


def placement(directory, expected, report, name, profile):
    rows = records(report)
    frames = {r[1]: r for r in rows if r[0] == 45}
    stats = []
    for tag, item, stack, shared in (r for r in rows if r[0] == 52):
        f = frames[item]
        if shared:
            stats.append([tag, item, 0, 0, 0, 0, 0, shared])
        else:
            stats.append([tag, item, stack, f[8], f[4], f[5], f[7], 0])
    if stats != records(expected) or len(stats) != len(frames):
        raise ValueError(f"{directory}: stack, frame, spill or save totals differ: {stats}")
    notes = list(allocation.notes(report))
    if len(notes) != sum(r[2] + r[3] for r in frames.values()):
        raise ValueError(f"{directory}: incomplete placement decisions")
    (directory / "placement.txt").write_text("\n".join(notes) + "\n")
    rules = Counter(allocation.RULES[r[3]] for r in rows if r[0] == 49)
    if name == "generic-evidence-indirect" and profile == "size" and "-x86-64-" in directory.name:
        if not any(r[7] for r in stats):
            raise ValueError(f"{directory}: expected a shared generic body")
    if name == "evict" and profile == "speed":
        if not rules["evicted"] or rules["evicted"] != rules["shorter-interval"]:
            raise ValueError(f"{directory}: expected paired SSE evictions and replacements")
    offset = None
    if name == "live":
        if not all(r[6] for r in frames.values()) or not any(r[:2] == [47, 2] for r in rows):
            raise ValueError(f"{directory}: missing register allocation or saves")
        # In main, 20 triples of load, literal, add precede the call.
        # The twentieth sum must be a live spill, with its own frame offset.
        values = [i for i, r in enumerate(rows) if r[0] == 47]
        index = values[frames[2][3] + 59]
        loc, decision = rows[index:index + 2]
        if (loc[1:3] != [1, 8] or not loc[4] or not loc[-1] or decision[:3] != [49, 60, 61]
                or allocation.RULES[decision[3]] not in ("register-pressure", "live-across-call")):
            raise ValueError(f"{directory}: expected the final sum in a spill home")
        offset = loc[-1]
    return offset, Counter(stack=sum(r[2] for r in stats), spills=sum(r[4] for r in stats),
                           evictions=rules["evicted"], save_bytes=sum(r[6] for r in stats))


def peer(directory, system, arm, dump, stem):
    """Run the standalone C entry for every object format, under Linux."""
    obj = directory / (stem + ".o")
    command = ["aarch64-linux-gnu-gcc" if arm else "cc", "-O2", "-no-pie"]
    if system in ("windows", "darwin"):
        # This leaf has no calls or data references. Carry its exact code
        # bytes into an ELF text section, leaving the target ABI intact.
        section = b"__TEXT,__text" if system == "darwin" else b".text$landin_routine_1"
        if b"RELOCATION RECORDS FOR [" + section + b"]" in dump:
            raise ValueError(f"{directory}: peer requires relocation")
        text = dump.split(b"Contents of section " + section + b":\n")[1]
        data = bytearray()
        for line in text.splitlines():
            if not re.match(rb"^ [0-9a-f]+ ", line):
                break
            data.extend(bytes.fromhex(line.strip().split(None, 1)[1][:35].decode()))
        size = re.search(rb"^\s*\d+\s+" + re.escape(section.split(b",")[-1])
                         + rb"\s+([0-9a-f]+)\s", dump, re.M)
        if not data or len(data) != int(size[1], 16):
            raise ValueError(f"{directory}: incomplete text section")
        obj = directory / (stem + ".s")
        obj.write_text(".text\n.globl advance\nadvance:\n.byte " + ",".join(map(str, data))
                       + '\n.section .note.GNU-stack,""\n')
        if not arm:
            command.append("-DWIN64")
    source = directory / "peer.c"
    source.write_text(PEER)
    program = directory / (stem + ".exe")
    subprocess.run([*command, source, obj, "-o", program], check=True, timeout=30)
    cmd = ["qemu-aarch64", program] if arm else [program]
    if subprocess.run(cmd, timeout=30).returncode != 42:
        raise ValueError(f"{directory}: {stem} C peer failed")


def controls(output, arch):
    """Challenge the two optimized call shapes admitted by the verifier."""
    reader = output / (arch + ".py")
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError(f"{reader}: missing entry point")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    optimize = ns["optimization"].optimize
    tested = set()

    def challenge(w, old, t, options, work, report):
        optimize(w, old, t, options, work, report)

        def reject(label, table, i, replacement):
            original = table[i]
            try:
                table[i] = replacement
                scratch = work.simplify_work
                if ns["verifier"].check(w, t, scratch.seen, scratch.queue):
                    raise ValueError(f"{reader}: accepted {label}")
                tested.add(label)
            finally:
                table[i] = original

        for index in range(t.used[0]):
            r = t.items[index]
            for i in range(r.value_base, r.value_base + r.values):
                v = t.values[i]
                if v.op == 65:
                    k = r.value_base + t.operands[v.start] - 1
                    pair = t.values[k]
                    if pair.op != 18 or pair.mode != 2:
                        continue
                    for field, value in (("mode", 1), ("base", 1), ("root", r.slots + 1),
                                         ("root", 0), ("mode", 0), ("mode", 3)):
                        reject(f"pair {field}={value}", t.values, k, pair._replace(**{field: value}))
                    reject("wrong parent", t.values, i, v._replace(extra=0))
                elif v.op == 59 and t.values[i + 1].op == 76:
                    call, load, jump = t.values[i - 2], t.values[i - 1], t.values[i + 1]
                    reject("stale jump", t.values, i + 1, jump._replace(extra=1))
                    reject("status slot", t.values, i - 1, load._replace(payload=load.payload + 1))
                    reject("test input", t.operands, v.start, t.operands[v.start] - 2)
                    reject("missing status", t.values, i - 2, call._replace(extra=0))
                    reject("test payload", t.values, i, v._replace(payload=1))

    ns["optimization"].optimize = challenge
    for name in ("any-converts-to-parents", "generic-routine-inferred-errors"):
        directory = output / ("emit-linux-x86-64-v3-size-" + name)
        data = iter((directory / "plain.in").read_bytes())
        reply = bytearray()
        ns.update(getchar=lambda: next(data, -1), putchar=lambda n: reply.append(n) or n)
        if ns["main"]() or reply != (directory / "plain-x86_64").read_bytes():
            raise ValueError(f"{reader}: failed to restore {name}")
    if len(tested) != 12:
        raise ValueError(f"{reader}: incomplete call controls {sorted(tested)}")


def compare(reference, programs, output, host, frame, run):
    def check(task):
        system, level, profile, name, source, debug, status = task
        arm = level in allocation.ARM_LEVELS
        target = system + ("-arm64" if arm else "-x86-64")
        directory = output / f"emit-{system}-{level}-{profile}-{name}"
        (directory / "entry").mkdir(parents=True)
        (directory / "entry/main.ldn").write_text(source)
        body = frame(host(source))
        count = Counter()
        baseline = None
        for report in (False, True):
            data = request(system, level, profile, debug, report, body)
            mode = "notes" if report else "plain"
            (directory / (mode + ".in")).write_bytes(data)
            ada = run([reference], directory / (mode + "-ada"), data)
            manifest, expected, stats = unpack(ada, report, False)
            previous = None
            for label, command in programs.items():
                reply = run(command, directory / (mode + "-" + label), data)
                if previous is not None and reply != previous:
                    raise ValueError(f"{directory}: {label} differs from other readers")
                previous = reply
            if name in ("live", "evict", "generic-evidence-indirect", "any-converts-to-parents"):
                crowded = request(system, level, profile, debug, report, body, crowded=True)
                if run(programs["x86_64"], directory / (mode + "-crowded"), crowded) != previous:
                    raise ValueError(f"{directory}: hash collisions changed {mode} output")
                count["collisions"] += 1
            actual, text, plan = unpack(previous, report, True)
            (directory / "expected.s").write_bytes(expected)
            (directory / "actual.s").write_bytes(text)
            if actual != manifest or text != expected:
                raise ValueError(f"{directory}: manifest or assembly differs")
            if name == "vector" and (b"add v" if arm else b"paddd ") not in text:
                raise ValueError(f"{directory}: expected packed addition")
            if name == "atomic" and (b"casal " if level == "armv8.1-a" else b"ldaxr ") not in text:
                raise ValueError(f"{directory}: wrong atomic selection")
            if report:
                if baseline != (actual, text):
                    raise ValueError(f"{directory}: reporting changed emission")
                offset, totals = placement(directory, stats, plan, name, profile)
                count.update(totals)
            baseline = actual, text
            # Keep each independently assembled object for the timing comparison.
            left = observe(target, expected, directory / (mode + "-ada"))
            right = observe(target, text, directory / (mode + "-landin"))
            if left != right:
                raise ValueError(f"{directory}: object differs")
            if name == "peer":
                for emitter in ("ada", "landin"):
                    peer(directory, system, arm, right if emitter == "landin" else left,
                         mode + "-" + emitter)
                    count["peers"] += 1
        if system == "linux" and name != "peer" and status is not None:
            (directory / "landin.o").hardlink_to(directory / "notes-landin.o")
            execute(directory, name, status, run, arm)
            count["executions"] += 1
            if name in (ARM_PEERS if arm else PEERS):
                count["abi"] += 1
            if name == "live":
                session(directory, arm, name, profile, offset)
                count["sessions"] += 1
        return count, text

    jobs = list(cases())
    digest = hashlib.sha256()
    total = Counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for count, unit in pool.map(check, jobs):
            total.update(count)
            digest.update(unit)
    for arch in ("x86_64", "arm64"):
        controls(output, arch)
    print(len(jobs), "optimized hosted units, reports off and on", dict(total), digest.hexdigest())
