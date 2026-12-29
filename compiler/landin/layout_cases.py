"""Audit layout reports against both projections of each verified routine."""
from collections import Counter
import json
import signal

import scalar_cases

OBJECTIVES = ("none", "size", "speed")
ROTATION = ("no rotation", "test at foot", "entry or no branch",
            "entry reaches body", "no unique exit", "member before head",
            "no jumping step")
THREAD = ("unchanged", "bypass forwarding block", "keep coincident edges")


def routines(projection):
    result = []
    for line in projection.splitlines():
        tag, *fields = map(int, line.split())
        if tag == 1:
            blocks = []
            result.append((fields, blocks))
        elif tag == 3:
            blocks.append((fields, []))
        elif tag == 4:
            blocks[fields[0] - 1][1].append(fields[1:])
    return result


def audit(before, after, notes, objective, counts):
    # Prove correspondence of both paths of every retained terminator,
    # including cycles. Threading can drop only a jump with no operands.
    targets = [row[0] for row in notes]
    if (len(before) != len(targets) or
            sorted(filter(bool, targets)) != list(range(1, len(after) + 1)) or
            (targets and targets[0] != 1)):
        raise ValueError("invalid layout permutation")
    for old, (site, code) in enumerate(before, 1):
        dest, thread, rotation, pull = notes[old - 1]
        if objective == "none" and notes[old - 1] != [old, 0, 0, 0]:
            raise ValueError("layout ran with optimization disabled")
        counts["blocks"] += 1
        counts["threaded"] += thread == 1
        counts["rotated"] += rotation == 1
        counts["pulled"] += pull
        if not dest:
            if len(code) != 1 or code[0][0] != 76:
                raise ValueError("dropped computation")
            counts["removed"] += 1
            continue
        new_site, new_code = after[dest - 1]
        if site != new_site or [v[0] for v in code] != [v[0] for v in new_code]:
            raise ValueError("changed block origin or operations")
        for left, right in zip(code, new_code):
            if left[-3:] != right[-3:]:
                raise ValueError("changed instruction origin")
        end, new_end = code[-1], new_code[-1]
        edges = {76: 1, 77: 2}.get(end[0], 0)
        changed = False
        for edge in range(3, 3 + edges):
            b = end[edge]
            changed |= targets[b - 1] != new_end[edge]
            # Follow even retained forwarding blocks. A different branch
            # can still need that block to keep its successors distinct.
            seen = set()
            while targets[b - 1] != new_end[edge]:
                via = before[b - 1][1]
                if b in seen or len(via) != 1 or via[0][0] != 76:
                    raise ValueError("changed control flow")
                seen.add(b)
                b = via[0][3]
        if changed != (thread == 1) or (thread == 2 and edges != 2):
            raise ValueError("incorrect threading report")


def reports(data, expected, path):
    expected = list(expected)
    lines = iter(data.splitlines(keepends=True))
    if int(next(lines)) != 0:
        raise ValueError(f"{path}: refused a valid unit")
    counts = Counter()
    names = []
    for index in (1, 2):
        fields = iter(expected[index].splitlines(keepends=True))
        qualified = []
        for line in fields:
            if not line.startswith(b" 9 "):
                break
            _, length, *word = map(int, line.split())
            if length != len(word):
                raise ValueError(f"{path}: incomplete Ada symbol")
            qualified.append(bytes(word).decode())
        if index == 2 and qualified != names:
            raise ValueError(f"{path}: unstable Ada symbols")
        names = qualified
        expected[index] = line + b"".join(fields)
    before = routines(expected[0])
    if len(names) != len(before):
        raise ValueError(f"{path}: missing Ada symbols")
    rows = []
    symbols = {}
    for index, objective in enumerate(OBJECTIVES):
        after = routines(expected[index])
        if len(before) != len(after):
            raise ValueError("changed item count")
        for recording in (True, False):
            if next(lines) != f" 6 {2 * index + int(not recording)}\n".encode():
                raise ValueError(f"{path}: missing {objective} projection")
            if recording:
                for i, ((item, old), (now, new)) in enumerate(zip(before, after), 1):
                    tag, ident, size, prefix, *text = map(int, next(lines).split())
                    module = bytes(text[:prefix]).decode().replace("/", ".") or "main"
                    length, *word = text[prefix:]
                    if (tag, ident, size, length, now) != (7, i, len(old), len(word), item):
                        raise ValueError(f"{path}: layout changed a symbol")
                    name = module + "." + bytes(word).decode() if word else ""
                    if name != names[i - 1]:
                        raise ValueError(f"{path}: item {i}: {name} != {names[i - 1]}")
                    name = name or f"<generated {i}>"
                    if symbols.setdefault(i, name) != name:
                        raise ValueError(f"{path}: missing or unstable name for item {i}")
                    notes = []
                    for block in range(1, size + 1):
                        tag, dest, thread, rotation, pull = map(int, next(lines).split())
                        if tag != 8:
                            raise ValueError(f"{path}: missing block decision")
                        notes.append([dest, thread, rotation, pull])
                        rows.append(dict(symbol=name, item=i, block=block, pass_name="layout",
                                         objective=objective, blocks=size, destination=dest,
                                         threading=THREAD[thread], preheader=bool(pull),
                                         rotation=("disabled" if not index else "too few blocks"
                                                   if len(new) < 3 else ROTATION[rotation]),
                                         minimum_blocks=3, retained_blocks=len(new)))
                    audit(old, new, notes, objective, counts)
            for n, wanted in enumerate(expected[index].splitlines(keepends=True), 1):
                if next(lines, None) != wanted:
                    raise ValueError(f"{path}: {objective} notes={recording}, Ada line {n}")
    if next(lines, None) is not None:
        raise ValueError(f"{path}: extra output")
    rows.sort(key=lambda row: (row["symbol"], row["item"], row["block"],
                               OBJECTIVES.index(row["objective"])))
    return json.dumps(rows, sort_keys=True, indent=2) + "\n", counts, expected


def controls(reader):
    """Probe shapes normally made by earlier passes, including a preheader."""
    from types import SimpleNamespace
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("expected translated comparison reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt, ir = ns["optimization"], ns["lowering"]

    def zero(cls, **fields):
        return cls(*([0] * len(cls._fields)))._replace(**fields)

    def exercise(edges, expected, effects=None, pull=False):
        code, blocks = [], []
        for b, dest in enumerate(edges, 1):
            start = len(code) + 1
            if effects and b in effects:
                code.append(zero(ir.instruction, inside=b, op=effects[b]))
            code.append(zero(ir.instruction, inside=b, op=(78, ir.jump, ir.branch)[len(dest)],
                             payload=dest[0] if dest else 0, extra=dest[1] if len(dest) == 2 else 0))
            blocks.append(zero(ir.block, start=start, count=len(code) + 1 - start, first=b))
        n = len(blocks)
        item = zero(ir.item, blocks=n, values=len(code))
        t = SimpleNamespace(items=[item], blocks=blocks, values=code, used=[1, 0, n, len(code)])
        work = opt.layout_work([zero(opt.node)] * n, [zero(opt.placement)] * n,
                               [zero(ir.block)] * n)
        notes = [zero(opt.decision)] * n
        for index in range(4):
            args = [*work, notes]
            args[index] = args[index][:-1]
            try:
                opt.layout(t, True, pull, opt.layout_work(*args[:3]), args[3])
            except ns["Failure"] as error:
                if error.args != (ns["syntax"].no_room,):
                    raise
            else:
                raise ValueError("accepted short layout workspace")
        opt.layout(t, True, pull, work, notes)
        if [b.first for b in t.blocks[:t.used[2]]] != expected:
            raise ValueError(f"unexpected layout for {edges}")
        return notes

    exercise([(2,), (3,), (2,)], [1, 2])
    same = exercise([(2, 3), (4,), (4,), ()], [1, 2, 3, 4])
    if same[0].threaded != 2:
        raise ValueError("lost coincident edge decision")
    # Block 2 jumps past a call in 3 to preheader 4. Rotation moves
    # the loop test past 6, enabling the hosted speed-only pull.
    edges = [(2, 3), (4,), (), (5,), (6, 7), (5,), ()]
    for op in (13, 66, 67, 68):
        effects = {3: op, 4: 0, 6: 0}
        exercise(edges, [1, 2, 3, 4, 6, 5, 7], {**effects, 2: 0})
        moved = exercise(edges, [1, 2, 4, 3, 6, 5, 7], {**effects, 2: 0}, True)
        if moved[3].pulled != 1 or moved[4].rotation != 1:
            raise ValueError("missing preheader or rotation decision")
    exercise(edges, [1, 2, 3, 4, 6, 5, 7], {2: 0, 3: 0, 4: 0, 6: 0}, True)
    print(f"{reader.name}: cycle, coincident edges, four short workspaces, "
          "four call effects and non-call control", flush=True)


def witnesses():
    cases = {"execute-" + name: (text, want) for name, text, want in scalar_cases.cases()}
    for bound in (3, 4):
        text = f"""public main: () -> (code: i32) =
    mut i: i32 = 0
    code = 0
    while i < {bound} do
        inc i
        code += 12 / (4 - i)
    end while
end main
"""
        # The binary origin ends at its right operand, before the closing parenthesis.
        cases[f"rotate-{bound}"] = (text, 22 if bound == 3 else "12 / (4 - i")
    return cases


def behaviour(refine, key, width, units, counts, source, want):
    # The projections have already matched with reporting on and off.
    # Run one copy and compare with Ada's full machine-code pipeline.
    expected = want[width == 32] if isinstance(want, tuple) else want
    for objective, unit in zip(OBJECTIVES, units, strict=True):
        path = key.with_name(f"{key.name}-{objective}.ldn")
        path.write_text(source)
        value = scalar_cases.execute(unit, width, source.encode())
        status = scalar_cases.native(refine, path, width, objective)
        trap = isinstance(expected, str)
        if value != expected or status != (-signal.SIGILL if trap else expected):
            raise ValueError(f"{path}: IR {value!r}, machine {status}, expected {expected!r}")
        if trap and width == 64:
            start = source.index(expected)
            line = source.count("\n", 0, start) + 1
            column = start - source.rfind("\n", 0, start)
            if not path.with_suffix(".stderr").read_text().startswith(
                    f"{path.name}:{line}:{column}: trap: "):
                raise ValueError(f"{path}: wrong machine trap site")
        counts["traps" if trap else "returns"] += 1
