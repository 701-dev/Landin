"""Compare the local decisions before proofs and the verified packed unit."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io

import bit_cases
import lowering_cases
import slot_cases


def probes():
    yield "constants", """first: u32 = 17
second: u32 = first + 2
yes: bool = true
mut changing: u32 = 3
public f: (a: u32) -> (r: u32) =
    if yes then
        r = (second * 2) + changing
    else
        r = a / changing
    end if
end f
"""
    yield "checked", """public f: (a: u32) -> (r: u32) =
    x: u32 = 4294967295
    mut z: u32 = x + 1
    z = a / (x - x)
    z = 2
    r = z
end f
"""
    yield "wrapping", """public f: (a: u64) -> (r: u32) =
    x: u32 = 4294967295
    unchecked begin
        r = u32(a & 4294967295) + (x * x)
    end unchecked
end f
"""
    yield "signed", """public f: (a: i32) -> (r: i32) =
    x: i32 = -77
    r = (x / 3) + (x % 3) + (x >> 2) + (a >> 32)
end f
"""
    yield "repeat", """public f: (a: u32) -> (r: u32) =
    x: u32 = 3 * a
    y: u32 = a * 3
    r = (x + y) | (x + y)
end f
"""
    yield "observed", """extern(c) other: () -> none
public f: (a: u32) -> (r: u32) =
    mut x: u32 = 1
    x = a
    other()
    x = 7
    r = x
end f
"""
    yield "merge", """public f: (a: u32, yes: bool) -> (r: u32) =
    x: u32 = 17
    mut y: u32 = a
    if yes then
        y = x
    else
        y = a + x
    end if
    r = y + x
end f
"""
    yield "through", """public f: (inout a: u32, x: u32) -> (r: u32) =
    a = x
    r = a
end f
"""
    yield "through-call", """extern(c) other: () -> none
public f: (inout a: u32, x: u32) -> (r: u32) =
    a = x
    other()
    r = a
end f
"""
    yield "rotation", """public f: (a: u32) -> (r: u32) =
    r = (a >> 19) ^ (a << 13)
end f
"""
    yield "lane-index", """public f: (a: [4]u32) -> (r: u32) =
    b: [4]u32 = a +% a
    x: usize = 1
    r = b[x + 1]
end f
"""
    for bits in (32, 64):
        half = bits // 2
        mask = 2**half - 1
        for wrong in (False, True):
            yield f"product-{bits}-{int(wrong)}", f"""public f: (x: u{bits}, y: u{bits}) -> (r: u{bits}) =
    xl := x & {mask}
    yl := y & {mask}
    xh := x >> {half}
    yh := y >> {half}
    t := xh * yl + ((xl * yl) >> {half})
    w := (t & {mask}) + xl * {'xh' if wrong else 'yh'}
    r = (t >> {half}) + (xh * yh + (w >> {half}))
end f
"""


def requests(host, frame):
    for name, text in probes():
        for profile in range(4):
            for bits in (64, 32):
                tag = 65456 - 2 * profile - int(bits == 32)
                yield name, bits, profile, False, tag.to_bytes(2, "big") + frame(host(text))
    for name, bits, profile, negative, data in slot_cases.requests(host, frame):
        if profile == 4:
            continue
        profile = min(profile, 4)
        tag = 65456 - 2 * profile - int(bits == 32)
        yield name, bits, profile, negative, tag.to_bytes(2, "big") + data[2:]


def compare(reference, programs, output, host, frame, run):
    def check(request):
        name, width, profile, negative, data = request
        key = f"local-{name}-{width}-{profile}"
        (output / f"{key}.in").write_bytes(data)
        expected = run([reference], output / f"{key}.ada", data)
        status, *lines = expected.splitlines()
        if bool(int(status)) != negative or (negative and len(lines) != int(status)):
            raise ValueError(f"{key}: unexpected Ada status {status}")
        counts = Counter(refused=1) if negative else Counter(verified=1)
        if not negative:
            rows = [list(map(int, row.split())) for row in lines]
            counts.update(choices=sum(r[0] == 19 for r in rows))
        for label, command in programs.items():
            path = output / f"{key}.{label}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from Ada")
        return counts, expected

    cases = list(requests(host, frame))
    if len({r[:3] for r in cases}) != len(cases):
        raise ValueError("duplicate local comparison")
    digest = hashlib.sha256()
    totals = Counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for counts, response in pool.map(check, cases):
            totals.update(counts)
            digest.update(response)
    print("local", len(cases), "requests", totals, digest.hexdigest(), flush=True)
