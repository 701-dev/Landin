"""Compare the first pass in isolation, including its calling convention."""
from collections import Counter
import json
from pathlib import Path

import layout_cases


def cases():
    fixture = Path("compiler/tests/fixtures/runtime/distinct-scalar-transport/main.ldn")
    yield "mixed-transport", fixture.read_text()
    yield "link-barrier", """token: type = distinct i32
link(symbol: "kept") keep: (x: token) -> (y: token) = x end keep
relay: (x: token) -> (y: token) = keep(x) end relay
public main: () -> (code: i32) = i32(relay(token(42))) end main
"""
    yield "foreign-barrier", """token: type = distinct i32
extern(c) foreign: (x: token) -> (y: token)
extern(c) echo: (x: token) -> (y: token) = x end echo
relay: (x: token) -> (y: token) = foreign(echo(x)) end relay
public main: () -> (code: i32) = i32(relay(token(42))) end main
"""
    yield "addressed-home", """token: type = distinct i32
read: (p: ptr token) -> (v: i32) = i32(p.val) end read
relay: (x: token) -> (y: token) = token(read(addr x)) end relay
public main: () -> (code: i32) = i32(relay(token(42))) end main
"""


def witnesses():
    return {
        "move": ("""token: type = distinct i32
step: (x: token, delta: i32) -> (y: token) = token(i32(x) + delta) end step
public main: () -> (code: i32) =
    code = i32(step(step(token(39), 1), 2))
end main
""", 42),
        "boolean": ("""flag: type = distinct bool
invert: (x: flag) -> (y: flag) = flag(not bool(x)) end invert
public main: () -> (code: i32) =
    code = 1
    if bool(invert(flag(false))) then code = 42 end if
end main
""", 42),
    }


REASONS = ("moved", "erased", "external", "C", "address or sink", "fallible", "local")


def reports(data, expected, path):
    lines = iter(data.splitlines(keepends=True))
    if int(next(lines)) != 0:
        raise ValueError(f"{path}: refused a valid unit")
    rows = []
    counts = Counter()
    for index, objective in enumerate(layout_cases.OBJECTIVES):
        for recording in (True, False):
            if next(lines) != f" 6 {2 * index + int(not recording)}\n".encode():
                raise ValueError(f"{path}: missing {objective} projection")
            first = next(lines)
            last = 0
            while first.startswith(b" 8 "):
                _, slot, reason, scalar, piece = map(int, first.split())
                if (not recording or slot <= last or not 0 <= reason < len(REASONS)
                        or bool(reason) == bool(scalar) or (piece and not scalar)):
                    raise ValueError(f"{path}: invalid decision {first}")
                last = slot
                counts[REASONS[reason]] += 1
                counts["pieces"] += bool(piece)
                counts["retained homes"] += bool(scalar and not piece)
                rows.append(dict(objective=objective, slot=slot, reason=REASONS[reason],
                                 scalar=scalar, piece=piece))
                first = next(lines)
            for n, wanted in enumerate(expected[index].splitlines(keepends=True), 1):
                actual = first if n == 1 else next(lines, None)
                if actual != wanted:
                    raise ValueError(f"{path}: {objective} recording={recording}, "
                                     f"Ada line {n}: {wanted!r} != {actual!r}")
    if next(lines, None) is not None:
        raise ValueError(f"{path}: extra output")
    counts["speed differences"] = int(expected[1] != expected[2])
    return json.dumps(rows, sort_keys=True, indent=2) + "\n", counts, expected


def controls(reader, host, frame):
    """Interpose at the verified boundary of the translated reader."""
    import io
    from types import SimpleNamespace
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("expected translated comparison reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt, ir = ns["optimization"], ns["lowering"]

    def zero(cls, **fields):
        return cls(*([0] * len(cls._fields)))._replace(**fields)

    def refuses(reason, fn, *args):
        try:
            fn(*args)
        except ns["Failure"] as error:
            if error.args != (reason,):
                raise
        else:
            raise ValueError(f"expected {reason}")

    # Block two is dead, including its assembly operand. Keep the next
    # assembly run, renumber both branch targets and restart ids per item.
    code = [zero(ir.instruction, inside=b, op=op, **fields) for b, op, fields in [
        (1, 1, {}), (1, 77, dict(payload=3, extra=4, count=1)),
        (2, 68, dict(assembly_count=1)), (2, 78, {}),
        (3, 68, dict(assembly_count=1, extra=1)), (3, 76, dict(payload=4)),
        (4, 0, {}), (4, 0, {}), (4, 78, dict(start=1, count=1)),
        (1, 0, {}), (1, 78, dict(start=2, count=1))]]
    items = [zero(ir.item, values=9, blocks=4),
             zero(ir.item, values=2, blocks=1, block_base=4, value_base=9)]
    blocks = [zero(ir.block, start=start, count=count)
              for start, count in [(1, 2), (3, 2), (5, 2), (7, 3), (1, 2)]]
    keep = [1] * 11
    keep[6] = 0
    additions = [opt.addition(9, zero(ir.instruction, op=0), 0, 0),
                 opt.addition(9, zero(ir.instruction, op=42, count=2), 8, 10),
                 opt.addition(11, zero(ir.instruction, op=33, count=1), 1, 0)]

    def unit():
        return SimpleNamespace(items=items.copy(), blocks=blocks.copy(),
                               values=code + [None] * 3, operands=[1, 11, 3, 0, 0, 0],
                               used=[2, 0, 5, 11, 3] + [0] * 20 + [2],
                               assembly_parts=[17, 42])

    nodes, ids = [zero(opt.node)] * 4, [99] * 11
    for part in ("nodes", "ids", "values", "operands"):
        t = unit()
        if part in ("values", "operands"):
            setattr(t, part, getattr(t, part)[:-1])
        before = repr(t)
        refuses(ns["syntax"].no_room, opt.rewrite, t, keep, additions,
                nodes[:-1] if part == "nodes" else nodes, ids[:-1] if part == "ids" else ids)
        if repr(t) != before:
            raise ValueError(f"short {part} damaged input")
    for bad in ([], additions[::-1], [additions[0]._replace(before=3)],
                [additions[0]._replace(before=12)], [additions[1]._replace(left=7)]):
        refuses(opt.invalid_rewrite, opt.rewrite, unit(), keep, bad, nodes, ids)
    t = unit()
    opt.rewrite(t, keep, additions, nodes, ids)
    if (t.used[2:5] != [4, 11, 6] or t.used[25] != 1 or t.assembly_parts[0] != 42
            or t.operands != [1, 5, 6, 7, 1, 2] or t.items[1].value_base != 8
            or t.items[1].block_base != 3 or t.blocks[2].start != 5
            or t.values[1].payload != 2 or t.values[1].extra != 3
            or t.values[2].extra != 0 or t.values[3].payload != 3):
        raise ValueError("incorrect compaction with insertion")

    original = opt.distinct_scalars
    checked = False

    def inspect(w, old, dest, speed, work, notes):
        nonlocal checked
        if checked:
            return original(w, old, dest, speed, work, notes)
        checked = True
        short = ns["syntax"].no_room
        for key in work._fields:
            refuses(short, original, w, old, dest, speed, work._replace(**{key: []}), notes)
        for key in ("carriers", "slots", "values", "operands", "used", "blocks", "items"):
            refuses(short, original, w, old, dest._replace(**{key: []}), speed, work, notes)
        refuses(short, original, w, old, dest, speed, work, ns["view"](notes, 0, len(notes) - 1))
        result = original(w, old, dest, speed, work, notes)
        check = ns["verifier"].check
        marks, queue = [0] * old.used[2], [0] * old.used[2]
        if not check(w, old, marks, queue) or not check(w, dest, marks, queue):
            raise ValueError("retry damaged either unit")
        routine = dest.items[0]
        start = routine.slot_base + 1
        home = dest.slots[start]
        scalar = routine.slot_base + home.carrier - 1
        if not home.piece or not routine.result_home:
            raise ValueError("missing transport")
        for table, index, changed in (
                (dest.items, 0, routine._replace(result_home=0)),
                (dest.items, 0, routine._replace(faults=1)),
                (dest.slots, start, home._replace(carrier=routine.slots + 1)),
                (dest.slots, start, home._replace(piece=routine.result)),
                (dest.slots, scalar, dest.slots[scalar]._replace(kind=20)),
                (dest.carriers, home.shape, 0)):
            saved = table[index]
            table[index] = changed
            if check(w, dest, marks, queue):
                raise ValueError(f"accepted malformed transport at {index}")
            table[index] = saved
        # Insert a zero and add it to the returned scalar. Check the
        # rebuilt unit, including the later caller, with the real verifier.
        leave = routine.value_base + routine.values
        end = dest.values[leave - 1]
        value = dest.operands[end.start]
        literal = zero(ir.instruction, op=0, kind=13, source=end.source,
                       first=end.first, limit=end.limit)
        dest.operands[end.start] = routine.values + 2
        opt.rewrite(dest, [1] * dest.used[3], [
            opt.addition(leave, literal, 0, 0),
            opt.addition(leave, literal._replace(op=42, count=2), value, routine.values + 1)
        ], work.nodes, work.ids)
        if not check(w, dest, marks, queue):
            raise ValueError("insertion broke verified unit")
        return result

    opt.distinct_scalars = inspect
    data = (65512).to_bytes(2, "big") + frame(host(witnesses()["move"][0]))
    stream = io.BytesIO(data)
    ns.update(getchar=lambda: next(iter(stream.read(1)), -1), putchar=lambda n: n)
    if ns["batch"]() or not checked:
        raise ValueError("missing rewrite controls")
    print(f"{reader.name}: insertion, unreachable assembly, 16 short buffers, "
          "five invalid rewrites and six malformed transports", flush=True)
