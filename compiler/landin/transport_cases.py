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
relay: (x: token) -> (y: token) = foreign(x) end relay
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
