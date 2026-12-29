"""Compare the post-demand decisions and final verified IR against Ada."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io

import local_cases
import proof_behavior


# Opcode positions in Landin.IR.Opcode.
STORE = 4
STORAGE_ADDRESS = 5
SLICE_ADDRESS = 7
CONVERSION = 9
LOAD_INDIRECT = 14
DIVIDE = 39
ADD = 42
SUBTRACT = 43
SHIFT_LEFT = 46
CALL = 66

# Prefix loops have distinct initialization blocks. Their counted slots
# consume the routine-wide D2817 pairing budget before the final loop.
PADDING_LOOPS = 64


def probes():
    yield from proof_behavior.probes()
    # Only the eight-byte elements bound the length tightly enough
    # for the addition, including in the inlined copies.
    yield "generic-length", """count: (t: type, s: []t) -> (n: usize) =
    _ = s[0]
    n = lenof s + 1
end count
public f: (a: []u8, b: []u64) -> (r: usize) =
    r = count(a) +% count(b)
end f
"""
    # Both products reach the second sweep. A folded datum still
    # differs from an equal literal when the lane read is replaced.
    yield "revisit-datum", """limit: u32 = 8
public f: (a: [4]u32, n: u32) -> (r: u32) =
    b: [4]u32 = a +% a
    x: usize = 1
    r = b[x + 1] +% ((n * limit) +% (n * 8))
end f
"""
    yield "signed-quotient", """public f: (a: i32) -> (r: i8) =
    r = 0
    if a >= -257 then
        if a < 256 then r = i8(a / 2) end if
    end if
end f
"""
    yield "large-product", """public f: (a: u64) -> (r: u64) =
    r = a * a
end f
"""
    # Ada Proved_Checks: a passed checked subtraction bounds an index.
    yield "length-subtract-0", """public f: (s: []u8) -> (r: u8) =
    r = s[lenof s - 1]
end f
"""
    yield "length-subtract-1", """public f: (s: []u8) -> (r: u8) =
    mut x: usize = 0
    unchecked begin x = lenof s - 1 end unchecked
    r = s[x]
end f
"""
    yield "waived-index", """public f: (inout v: [8]u8, i: usize) -> (r: u8) =
    unchecked begin v[i] = 1 end unchecked
    r = v[i]
end f
"""
    for joined in (False, True):
        body = ("mut y: usize = 0 if x > 0 then y = 1 end if r = x - 1 + y"
                if joined else "r = 0 if x > 0 then r = x - 1 end if")
        yield f"join-{int(joined)}", f"""public f: (x: usize) -> (r: usize) =
    {body}
end f
"""
    # D2491: only the length of the indexed slice bounds the descent.
    for length in ("s", "t"):
        yield f"descending-{length}", f"""public f: (s: []u8, t: []u8) -> (r: usize) =
    r = 0
    mut at: usize = lenof {length}
    while at > 0 do
        dec at
        r +%= usize(s[at])
    end while
end f
"""
    # D2817: the conditional count's increment is safe if paired with
    # the loop counter. The padded form has the same final loop.
    for count in (0, PADDING_LOOPS):
        prefix = "".join(
            f"    mut p{i}: usize = 0\n    while p{i} < n do inc p{i} end while\n"
            for i in range(count)
        )
        yield f"pairing-{count}", f"""public f: (s: []u8, n: usize) -> (r: usize) =
{prefix}    mut index: usize = 0
    for at in usize(0)..<lenof s do
        if s[at] > 3 then inc index end if
    end for
    r = index
end f
"""
    # Ada Ranged_Checks: the width itself is one past the proof edge.
    for relation, name in (("<", "below"), ("<=", "at")):
        yield f"shift-{name}", f"""public f: (x: u32, n: u32) -> (r: u32) =
    r = 0
    if n {relation} 32 then r = x << n end if
end f
"""
    # This mask fits on either target. Its wider neighbor still needs a check.
    for mask in ("ff", "1ff"):
        yield f"convert-{mask}", f"""public f: (x: usize) -> (r: u8) =
    r = u8(x & 0x{mask})
end f
"""
    # Ada Values_Nothing_Reads: demand sees the proved flag before
    # deciding whether an unused sum can be dropped.
    for name, expr in (("wide", "u64(a) + u64(b)"), ("word", "a + b")):
        yield f"demand-{name}", f"""public f: (a: u32, b: u32) -> (r: u32) =
    r = a
    _ = {expr}
end f
"""
    yield "demand-home", """public f: (a: u32) -> (r: u32) =
    saved: u64 = u64(a) + 1
    r = a
end f
"""
    for field in ("usize", "state"):
        atoms = "free: atom used: atom state: type = free | used\n" if field == "state" else ""
        yield f"demand-field-{field}", atoms + f"""holder: type = struct value: {field} end holder
public f: (inout h: holder) -> (r: usize) =
    r = 1
    _ = h.value
end f
"""


def requests(host, frame):
    """Yield the same five fields as local_cases.requests, for valid units."""
    for name, width, profile, negative, data in local_cases.requests(host, frame):
        if not negative:
            tag = 65446 - 2 * profile - int(width == 32)
            yield name, width, profile, False, tag.to_bytes(2, "big") + data[2:]
    for name, source in probes():
        body = frame(host(source))
        for profile in range(5):
            for width in (64, 32):
                tag = 65446 - 2 * profile - int(width == 32)
                yield name, width, profile, False, tag.to_bytes(2, "big") + body


def coverage(name, width, profile, rows):
    """Check Ada's trace before using it as the byte-comparison oracle."""
    key = f"proof-{name}-{width}-{profile}"

    def require(ok, detail):
        if not ok:
            raise ValueError(f"{key}: {detail}")

    code = [row for row in rows if row[0] == 4]
    require(code, "missing final code")
    if profile == 0:
        require(not any(row[0] in (17, 18, 19) for row in rows),
                "optimization disabled but decisions were emitted")
        return Counter()

    first = {}
    repeats = []
    decisions = []
    slots = []
    routine = None
    instructions = 0
    for row in rows:
        kind = row[0]
        if kind == 17:
            require(routine is None or instructions, f"empty trace for routine {routine}")
            instructions = 0
            require(len(row) == 4 and row[3] in (0, 1), f"bad routine row {row}")
            routine = row[1]
            if routine in first:
                repeats.append(routine)
            else:
                require(not repeats, "new routine after revisit began")
                first[routine] = row[3]
        elif kind == 18:
            require(routine is not None and len(row) == 5, f"bad slot row {row}")
            if not repeats:
                slots.append(row)
        elif kind == 19:
            require(routine is not None and len(row) >= 9
                    and all(row[i] in (0, 1) for i in (4, 5, 7, 8)),
                    f"bad instruction row {row}")
            instructions += 1
            if not repeats:
                decisions.append(row)

    require(decisions and instructions, "missing routine decisions")
    require(repeats == [item for item, revisit in first.items() if revisit],
            "revisit headers disagree with first-pass requests")

    def expect(op, expected, *, ordered=False):
        actual = [(row[5], row[7], row[8]) for row in decisions if row[6] == op]
        matches = actual == expected if ordered else Counter(actual) == Counter(expected)
        require(matches, f"opcode {op} (keep, unchecked, within_width) "
                         f"expected {Counter(expected)}, got {Counter(actual)}")

    checked = (1, 0, 0)
    proved = (1, 1, 0)
    if name == "generic-length":
        copies = 2 if profile == 4 and width == 64 else 1
        expect(ADD, [checked, proved] * copies, ordered=True)
    elif name == "revisit-datum":
        require(bool(repeats) == (width == 64), "expected lane rewrite")
        require(sum(row[2] == 38 for row in code) == 2, "lost datum truth")
    elif name == "signed-quotient":
        expect(CONVERSION, [proved])
    elif name == "large-product":
        expect(38, [checked])
    elif name.startswith("length-subtract-"):
        waived = name.endswith("-1")
        expect(SUBTRACT, [proved if waived else checked])
        expect(SLICE_ADDRESS, [checked if waived else proved])
    elif name == "waived-index":
        expect(STORAGE_ADDRESS, [proved, checked], ordered=True)
    elif name.startswith("join-"):
        expect(SUBTRACT, [proved if name == "join-0" else checked])
    elif name.startswith("descending-"):
        expect(SUBTRACT, [proved])
        expect(SLICE_ADDRESS, [proved if name == "descending-s" else checked])
    elif name.startswith("pairing-"):
        count = int(name.removeprefix("pairing-"))
        expect(ADD, [proved] * (count + 1) + [checked if count else proved])
        expect(SLICE_ADDRESS, [proved])
    elif name.startswith("shift-"):
        expect(SHIFT_LEFT, [(1, 0, int(name == "shift-below"))])
    elif name.startswith("convert-"):
        expect(CONVERSION, [proved if name == "convert-ff" else checked])
    elif name == "demand-wide":
        expect(ADD, [(0, 1, 0)])
        require(not any(row[2] == ADD for row in code), "dead sum survived compaction")
    elif name == "demand-word":
        expect(ADD, [checked])
        require(any(row[2] == ADD for row in code), "dead result lost its trap")
    elif name == "demand-home":
        expect(ADD, [proved if profile == 3 else (0, 1, 0)])
        require(any(row[3] for row in slots) == (profile == 3),
                "unexpected debugger watch flags")
    elif name.startswith("demand-field-"):
        expect(LOAD_INDIRECT, [checked if name.endswith("-state") else (0, 0, 0)])
    elif name == "checked":
        expect(ADD, [checked])
        expect(DIVIDE, [checked])
        sites = [(row[2], row[4], row[-2:]) for row in code if row[2] in (ADD, DIVIDE)]
        require(sites == [(ADD, 0, [74, 79]), (DIVIDE, 0, [88, 98])],
                "lost or moved a trap")
    elif name == "observed" and profile == 3:
        stores_and_calls = [row[2] for row in code if row[2] in (STORE, CALL)]
        require(stores_and_calls == [STORE, CALL, STORE, STORE],
                "lost a debugger-visible store across the call")
    elif name == "lane-index":
        require(bool(repeats) == (width == 64), "missing indexed-read revisit control")
    elif name.startswith("late-"):
        require(any(row[0] == 11 for row in rows) == (width == 64),
                "missing inline origin control")

    return Counter(decisions=sum(row[0] == 19 for row in rows),
                   dropped=sum(row[0] == 19 and not row[5] for row in rows),
                   revisits=len(repeats))


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, width, profile, _, data = request
        key = f"proof-{name}-{width}-{profile}"
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        status, *lines = expected.splitlines()
        if int(status) != 0:
            raise ValueError(f"{key}: unexpected Ada status {status}")
        rows = [list(map(int, row.split())) for row in lines]
        counts = coverage(name, width, profile, rows)
        counts.update(proof_behavior.coverage(name, width, profile, rows))
        counts["verified"] += 1
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from Ada")
        return counts, expected

    cases = list(requests(host, frame))
    if len({request[:3] for request in cases}) != len(cases):
        raise ValueError("duplicate proof comparison")
    digest = hashlib.sha256()
    totals = Counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for counts, response in pool.map(check, cases):
            totals.update(counts)
            digest.update(response)
    print("proof", len(cases), "requests", totals, digest.hexdigest(), flush=True)


def controls(reader, host, frame):
    """Run with short scratch, then check a fresh run without a report."""
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("not a translated reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt = ns["optimization"]
    original = opt.simplify
    data = (65442).to_bytes(2, "big") + frame(host(dict(probes())["join-0"]))

    def exercise(wrapper, status):
        opt.simplify = wrapper
        stream = io.BytesIO(data)
        ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
        if ns["main"]() != status:
            raise ValueError("unexpected simplifier control status")

    exhausted = []
    for field in opt.proof_work._fields:
        def short(w, t, dest, objective, debug, work, report):
            small = work._replace(proofs=work.proofs._replace(**{field: []}))
            try:
                original(w, t, dest, objective, debug, small, report)
            except ns["Failure"] as reason:
                if reason.args != (ns["syntax"].no_room,):
                    raise
                exhausted.append(field)
                raise
            raise ValueError(f"accepted short {field}")

        exercise(short, 4)
    if tuple(exhausted) != opt.proof_work._fields:
        raise ValueError("missed proof storage shortage")

    def retry(w, t, dest, objective, debug, work, report):
        empty = report._replace(notes=[], operands=[], used=[])
        result = original(w, t, dest, objective, debug, work, empty)
        unit = dest if result else t
        verify = ns["verifier"].check
        if not verify(w, unit, work.seen, work.queue):
            raise ValueError("invalid result without observations")
        # A width proof on an instruction other than a shift is invalid.
        before = unit.values[0]
        unit.values[0] = before._replace(within_width=True)
        if verify(w, unit, work.seen, work.queue):
            raise ValueError("accepted a width proof on a non-shift")
        unit.values[0] = before
        return result

    exercise(retry, 0)
    print("short proof work", len(exhausted), "invalid width rejected", flush=True)
