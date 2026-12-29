"""Compare verified IR after conditional selection and hoisting against Ada.

The response is status, optional inline decisions, marker 21 and Origins,
then marker 22 after hoisting and 23 after layout.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib

import local_cases


# Positions in Landin.IR.Opcode.
NUMBER = 0
LOAD = 3
STORE = 4
STORE_INDIRECT = 15
READ_DATUM = 16
WRITE_DATUM = 17
MULTIPLY = 38
DIVIDE = 39
WRAPPING_MULTIPLY = 41
ADD = 42
CALL = 66
CHOOSE = 75
JUMP = 76
BRANCH = 77


def probes():
    # Reuse a known inline-origin probe from the preceding pipeline.
    yield "inline-origins", dict(local_cases.probes())["late-limit"]
    # The small selection and trap probes also have direct Ada pass coverage.
    yield "minimum", """public f: (a: i32, b: i32) -> (r: i32) =
    if a < b then r = a else r = b end if
end f
"""
    yield "checked-update", """public f: (a: f64, b: f64, initial: u32) -> (r: u32) =
    mut n: u32 = initial
    if a >= b then inc n end if
    r = n
end f
"""
    yield "conflicting-update", """public f: (c: bool, n: u32) -> (r: u32) =
    mut k: u32 = n
    if c then inc k else k = 0 end if
    r = k
end f
"""
    yield "speculative-add", """public f: (a: u32, b: u32, c: bool) -> (r: u32) =
    r = 0
    if c then r = a + b end if
end f
"""
    yield "speculative-divide", """public f: (n: u32, d: u32) -> (r: u32) =
    r = 0
    if d > 1 then r = n / d end if
end f
"""
    yield "pointer-store", """public f: (p: ptr mut u32, c: bool) -> none =
    if c then p.val = 1 end if
end f
"""
    yield "conditional-call", """extern(c) other: () -> none
public f: (c: bool) -> none =
    if c then other() end if
end f
"""
    for mode, factor, op in (("wrapping", "k", "*%"), ("trapping", "k", "*"),
                             ("varying", "i", "*%"), ("pressure", "k", "*%")):
        bound = "n" if mode == "pressure" else "8"
        yield f"loop-{mode}", f"""public f: (n: u32, k: u32) -> (r: u32) =
    r = 0
    mut i: u32 = 0
    while i < {bound} do
        r = r +% ({factor} {op} 3)
        i = i +% 1
    end while
end f
"""
    yield "conflicting-memory", """mut cell: u32 = 3
public f: (n: u32) -> (r: u32) =
    r = 0
    mut i: u32 = 0
    while i < n do
        r = r +% (cell *% 3)
        cell = i
        i = i +% 1
    end while
end f
"""
    for called in (False, True):
        header = "extern(c) other: () -> none\n" if called else ""
        call = "        other()\n" if called else ""
        yield ("float-call" if called else "float-loop"), header + f"""public f: (n: u32, x: f64) -> (r: f64) =
    mut a: f64 = x
    mut i: u32 = 0
    while i < n do
        a = a * 2.0
{call}        i = i +% 1
    end while
    r = a
end f
"""
    yield "nested", """public f: (n: u32, m: u32, x: f64) -> (r: f64) =
    r = x
    mut i: u32 = 0
    while i < n do
        mut j: u32 = 0
        while j < m do
            r = r * 2.0
            j = j +% 1
        end while
        i = i +% 1
    end while
end f
"""
    yield "datum-base", """t: [4]u32 = [1, 2, 3, 4]
public f: (n: u32) -> (r: u32) =
    r = n
    for i in usize(0)..<4 do r = r +% t[i] end for
end f
"""
    yield "slice-field", """public f: (s: []u32) -> (r: usize) =
    r = 0
    mut i: usize = 0
    while i < 10 do
        r = r +% lenof s
        i = i +% 1
    end while
end f
"""
    yield "home", """public f: (k: u32) -> (r: u32) =
    r = 0
    mut i: u32 = 0
    while i < 10 do
        c: u32 = k
        if i > 2 then r = r +% c end if
        i = i +% 1
    end while
end f
"""
    yield "element", """p: type = struct a: f64 b: f64 c: f64 end p
h: (x: f64) -> (r: f64) = r = x * x + 1.0 end h
public f: (inout s: [4]p, k: f64) -> none =
    first: usize = 0
    for i in first..<4 do
        for j in i + 1..<4 do
            d := s[i].a - s[j].a
            e := h(d)
            s[i].b -= e * s[j].c
            s[j].b += e * s[i].c
        end for
    end for
end f
"""
    # A calling early-exit arm beside a loop with a movable constant.
    # A pull depends on the exact lowered block order.
    yield "layout-across-call", """extern(c) other: () -> none
public f: (stop: bool, n: u32, x: f64) -> (r: f64) =
    r = x
    if stop then
        other()
        return
    end if
    mut i: u32 = 0
    while i < n do
        r = r * 2.0
        i = i +% 1
    end while
end f
"""


def requests(host, frame):
    """Use the proof profile order over Linux x86-64 and RV32."""
    for name, source in probes():
        body = frame(host(source))
        for profile in range(5):
            for width in (64, 32):
                tag = 65436 - 2 * profile - int(width == 32)
                yield name, width, profile, False, tag.to_bytes(2, "big") + body


def coverage(name, width, profile, rows):
    key = f"motion-{name}-{width}-{profile}"

    def require(ok, detail):
        if not ok:
            raise ValueError(f"{key}: {detail}")

    def marker(tag):
        matches = [i for i, row in enumerate(rows) if row == [tag]]
        require(len(matches) == 1, f"expected one marker {tag}")
        return matches[0]

    first, second = marker(21), marker(22)
    require(first < second, "motion projections out of order")
    require(all(row[0] == 10 for row in rows[:first]),
            "unexpected rows before selection")
    layout_start = marker(23)
    selected, hoisted = rows[first + 1:second], rows[second + 1:layout_start]
    placed = rows[layout_start + 1:]

    def project(section, kinds):
        return [row for row in section if row[0] in kinds]

    for section in (selected, hoisted, placed):
        require(all(row[0] in (1, 2, 3, 4, 5, 9, 11, 12, 13, 14, 20)
                    for row in section), "unexpected row in motion projection")
        require(all(project(section, (tag,)) for tag in (1, 3, 4, 9, 13, 14)),
                "incomplete Origins projection")

    before = project(selected, (4,))
    after = project(hoisted, (4,))
    ops = Counter(row[2] for row in before)
    enabled = profile != 0
    can_hoist = width == 64 and profile >= 2
    if not can_hoist:
        require(selected == hoisted, "hoisting changed excluded target or objective")

    if name == "inline-origins":
        for section in (selected, hoisted, placed):
            require(bool(project(section, (11,))) == (width == 64 and profile == 4),
                    "inline origin records disagree with the target and profile")

    if name in ("minimum", "checked-update"):
        require(ops[CHOOSE] == int(enabled) and ops[BRANCH] == int(not enabled),
                "conditional selection did not match the objective")
        if enabled and name == "checked-update":
            choose = next(row for row in before if row[2] == CHOOSE)
            add = next((row for row in before if row[2] == ADD), None)
            choice_id = before.index(choose) + 1
            require(add and add[4] == 0 and add[1] == choose[1]
                    and choice_id in add[-5:-3],
                    "checked addition must consume the chosen increment")
            alternatives = [before[ref - 1] for ref in choose[-5:-3]]
            require(all(row[2] == NUMBER for row in alternatives)
                    and sorted(row[5] for row in alternatives) == [0, 1],
                    "update must choose between zero and one")
    guarded = {
        "conflicting-update": ADD, "speculative-add": ADD,
        "speculative-divide": DIVIDE, "pointer-store": STORE_INDIRECT,
        "conditional-call": CALL,
    }
    if name in guarded:
        effect = [row for row in before if row[2] == guarded[name]]
        guard = next((row for row in before if row[2] == BRANCH), None)
        require(not ops[CHOOSE] and ops[BRANCH] == 1 and len(effect) == 1
                and effect[0][1] in guard[5:7], "guarded effect escaped its arm")
        if guarded[name] == ADD:
            require(effect[0][4] == 0, "guarded addition lost its check")

    def only(code, op):
        matches = [row for row in code if row[2] == op]
        require(len(matches) == 1, f"expected one opcode {op}, got {len(matches)}")
        return matches[0]

    def preheader_store(code, producer):
        value_id = code.index(producer) + 1
        block = producer[1]
        stores = [row for row in code if row[1] == block and row[2] == STORE
                  and row[-4] == value_id]
        require(len(stores) == 1 and any(row[1] == block and row[2] == JUMP
                                         for row in code),
                "hoisted producer is not saved before a preheader jump")
        return stores[0][5]

    if name.startswith("loop-") or name == "conflicting-memory":
        op = MULTIPLY if name == "loop-trapping" else WRAPPING_MULTIPLY
        old, new = only(before, op), only(after, op)
        require(old[1] != 1 and old[-3:] == new[-3:], "lost loop computation origin")
        if name == "loop-wrapping" and can_hoist:
            require(new[1] == 1, "invariant multiply did not reach entry preheader")
            slot = preheader_store(after, new)
            require(any(row[1] == old[1] and row[2] == LOAD and row[5] == slot
                        for row in after), "loop does not reload the hoisted value")
        else:
            require(new[1] == old[1], "variant or trapping multiply moved")
        if name == "loop-trapping":
            require(new[4] == 0, "loop multiply lost its check")
        if name == "conflicting-memory":
            read, write = only(after, READ_DATUM), only(after, WRITE_DATUM)
            require(read[1] == write[1] == new[1] and read[5] == write[5]
                    and after.index(read) < after.index(write),
                    "conflicting datum effects moved or changed order")

    if name in ("float-loop", "float-call", "nested", "layout-across-call"):
        old, new = only(before, MULTIPLY), only(after, MULTIPLY)
        constant, operand = before[old[-4] - 1], after[new[-4] - 1]
        moved = can_hoist and name != "float-call"
        require(constant[2] == NUMBER and old[1] == new[1]
                and old[-3:] == new[-3:], "missing float loop computation")
        require(operand[2] == (LOAD if moved else NUMBER),
                "float constant motion disagrees with call or target constraints")
        if moved:
            saved = only([row for row in after if row[2] == NUMBER
                          and row[3:7] == constant[3:7]
                          and row[-3:] == constant[-3:]], NUMBER)
            require(saved[1] != new[1] and preheader_store(after, saved) == operand[5],
                    "loop does not read the constant saved in its preheader")
            if name == "nested":
                require(saved[1] != 1 and ops[BRANCH] == 2,
                        "inner invariant did not stay inside the outer loop")
        if name in ("float-call", "layout-across-call"):
            only(after, CALL)

    counts = Counter(choices=ops[CHOOSE], changed=int(selected != hoisted))
    counts["layout_changes"] = int(placed != hoisted)
    return counts


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, width, profile, _, data = request
        key = f"motion-{name}-{width}-{profile}"
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        status, *lines = expected.splitlines()
        if int(status) != 0:
            raise ValueError(f"{key}: unexpected Ada status {status}")
        rows = [list(map(int, row.split())) for row in lines]
        counts = coverage(name, width, profile, rows)
        counts["verified"] += 1
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from Ada")
        return counts, expected

    cases = list(requests(host, frame))
    if len({request[:3] for request in cases}) != len(cases):
        raise ValueError("duplicate motion comparison")
    digest = hashlib.sha256()
    totals = Counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for counts, response in pool.map(check, cases):
            totals.update(counts)
            digest.update(response)
    print("motion", len(cases), "requests", totals, digest.hexdigest(), flush=True)
