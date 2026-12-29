"""Execute scalar witnesses from the final verified proof projection."""
from collections import Counter

import scalar_cases


# Source-level answers apply to the unoptimized profile and every rewrite.
# A string is the trapping expression's source span, as in scalar_cases.
CASES = {
    # The proved-safe discarded sum may disappear. Its operand call must
    # still increment the global observed by main.
    "execute-demand-effect": ("""mut counter: u32 = 0
public main: () -> (code: i32) =
    _ = u64(tick()) + 1
    code = i32(counter)
end main
tick: () -> (n: u32) =
    inc counter
    n = counter
end tick
""", 1),
    # Unlike the widened sum, this unused add can overflow. The call
    # can also exercise the trap origin after inlining.
    "execute-demand-trap": ("""public main: () -> (code: i32) =
    check_sum(4294967295, 1)
    code = 7
end main
check_sum: (a: u32, b: u32) -> none =
    _ = a + b
end check_sum
""", "a + b"),
}


def probes():
    for name, (source, _) in CASES.items():
        yield name, source


def coverage(name, width, profile, rows):
    if name not in CASES:
        return Counter()

    source, expected = CASES[name]
    key = f"proof-{name}-{width}-{profile}"
    # Tags 10–20 are report metadata. Leave projection rows intact so
    # the evaluator still rejects shapes and instructions it cannot run.
    unit = "\n".join(" ".join(map(str, row)) for row in rows
                     if not 10 <= row[0] <= 20)
    try:
        actual = scalar_cases.execute(unit, width, source.encode())
    except (ValueError, KeyError) as error:
        raise ValueError(f"{key}: cannot execute final scalar projection: {error}") from error
    if actual != expected:
        raise ValueError(f"{key}: final IR returned {actual!r}, expected {expected!r}")
    trapped = isinstance(actual, str)
    return Counter(executions=1, returns=int(not trapped), traps=int(trapped))
