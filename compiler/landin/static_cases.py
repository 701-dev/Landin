"""Compare the hosted data writers with Ada routine text held fixed."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import re
import subprocess

from abi_cases import FIXTURES, TARGETS

TRIPLES = dict(zip(TARGETS, (
    "x86_64-linux-gnu", "x86_64-freebsd", "x86_64-windows-gnu",
    "aarch64-linux-gnu", "aarch64-freebsd", "arm64-apple-macos11",
    "aarch64-windows-gnu"), strict=True))


def cases():
    for fixture in (
            "runtime/static-image-runs", "runtime/recursive-module-images-are-laid-out-and-distinct",
            "runtime/r640-packed-static", "runtime/variant-module-case-image-is-distinct",
            "runtime/module-array-initializers-copy-images", "abi/r440-native-link-namespace",
            "abi/link-symbol-exports", "runtime/r640-static-hole",
            "runtime/r490-generic-atom-arrays", "runtime/r490-generic-distinct-float-images",
            "runtime/r490-distinct-generic-pointer-images", "runtime/generic-evidence-indirect",
            "runtime/any-converts-to-parents", "runtime/generic-composed-evidence",
            "runtime/r640-packed-evidence"):
        path, = (FIXTURES / fixture).glob("*.ldn")
        yield path.parent.name, path.read_text(), {}
    yield "atoms", """unused: atom
padding: type = u32
first: atom
second: atom
choice: type = first | second
value: choice = second
alias: choice = value
items: [3]choice = [first, second, first]
public main: () -> (r: i32) =
  _ = value
    _ = alias
  _ = items
  r = 0
end main
""", {}
    yield "pointer-run", """handler: type = () -> (r: i32)
f: () -> (r: i32) = 2 end f
entries: [258]handler = [of f]
public main: () -> (r: i32) = entries[5]() end main
""", {}
    yield "inside", """record: type = struct
    slot: u8
    values: [3]u16
    bytes: [4]u8
end record
data: [257]record = [of record(slot: 1, values: [of 45], bytes: [of 0])]
public main: () -> (r: i32) =
    _ = data
    r = 0
end main
""", {}
    yield "empty", """a: []u32 = []
mut b: [0]u64 = zeroed
public main: () -> (r: i32) =
    _ = a
    _ = b
    r = 0
end main
""", {}
    yield "ref-record", """arr: [9]u32 = [of 5]
record: type = struct
    view: []u32
    title: cstring
end record
objects: [2]record = [of record(view: arr[2..<4], title: "hey")]
public main: () -> (r: i32) =
    _ = objects
    r = 0
end main
""", {}
    yield "storage", """mut large: [1024]u64 = zeroed
mut n: i32 = 0
mut same: u32
mut absent: [19]u8 = [of 0]
mut explicit: [3]i32 = [0, 0, 0]
fixed_zero: [4]u32 = zeroed
flag: bool = true and true
value: i64 = -3 * 7
bits: u128 = 0x123456789abcdef0fedcba9876543210
public main: () -> (r: i32) =
    _ = large
    _ = n
    _ = same
    _ = absent
    _ = explicit
    _ = fixed_zero
    _ = flag
    _ = value
    _ = bits
    r = 0
end main
""", {}
    yield "references", """handler: type = extern(c) () -> (r: i32)
extern(c) link(symbol: "peer_call") peer: () -> (r: i32)
call_peer: handler = peer
data: [5]u32 = [1, 2, 3, 4, 5]
window: []u32 = data[2..<4]
message: cstring = "hey"
wide: utf16 = "😀"
copy: utf8 = "hey"
public main: () -> (r: i32) =
    _ = message
    _ = wide
    _ = copy
    _ = window
    r = call_peer()
end main
""", {}
    yield "private", """extern(c) link(symbol: ".L_first") peer: () -> (r: i32)
link(symbol: ".Lanswer") answer: i32 = 1
text: cstring = "abc"
public main: () -> (r: i32) =
    _ = text
    r = answer + peer()
end main
""", {}
    yield "quoted", """link(symbol: "$amount") amount: u16 = 3
link(symbol: "$other") special: u8 = 9
public main: () -> (r: i32) =
    _ = amount
    _ = special
    r = 0
end main
""", {}
    yield "tls", """link(thread) mut counter: u64
link(thread) mut buffer: [17]u8
public main: () -> (r: i32) =
    _ = counter
    _ = buffer
    r = 0
end main
""", {}
    yield "modules", """import bag/one
import bag/two
token: u32 = 5
public main: () -> (r: i32) =
    _ = token
    r = one.read() + two.read()
end main
""", {f"root/bag/{module}/file.ldn": f"""token: i32 = {n}
public read: () -> (r: i32) = token end read
""" for n, module in enumerate(("one", "two"), 1)}


# At this stage the Ada driver emits without debug data or a panic plan.
# The static region ends at the target trailer (EOF on COFF).
START = re.compile(rb'^\t(?:\.section (?:\.[^,\n]*landin_(?:datum|evidence)_|'
                   rb'__TEXT,__const|__DATA_CONST,__const|\.data\.rel\.ro\.local,|'
                   rb'\.rdata,|\.drectve,)|\.data$)', re.M)
END = re.compile(rb'^\t(?:\.section \.note\.GNU-stack|\.subsections_via_symbols)', re.M)


def split(assembly):
    first = START.search(assembly)
    if not first:
        raise ValueError("no static sections")
    last = END.search(assembly, first.start())
    stop = last.start() if last else len(assembly)
    return assembly[:first.start()], assembly[first.start():stop], assembly[stop:]


def observe(target, text, base):
    obj = base.with_suffix(".o")
    # GNU as accepts explicitly named .L imports on ELF. LLVM treats
    # those names as temporaries even when they are externally supplied.
    if target.startswith(("linux-", "freebsd-")):
        command = ["aarch64-linux-gnu-as" if target.endswith("arm64") else "as"]
    else:
        command = ["clang-19", "--target=" + TRIPLES[target], "-c", "-x", "assembler", "-"]
    subprocess.run([*command, "-o", obj], input=text, check=True, timeout=30)
    # COFF timestamps and the dump's input pathname are not part of this comparison.
    result = subprocess.check_output(["llvm-objdump-19", "-h", "-s", "-t", "-r", obj],
                                     timeout=30).replace(bytes(obj), b"unit.o")
    base.with_suffix(".dump").write_bytes(result)
    if b"SYMBOL TABLE:" not in result or b"Contents of section" not in result:
        raise ValueError(f"{base}: incomplete object dump")
    return result


def data_relocations(dump):
    for block in dump.split(b"RELOCATION RECORDS FOR [")[1:]:
        section, _, rows = block.partition(b"]:")
        if (b"landin_datum_" in section or b"landin_evidence_" in section
                or section in (b"__data", b"__const")):
            yield from re.findall(rb"^[0-9a-f]+ +\S+ +(.+)$", rows, re.M)


def compare(reference, programs, output, host, frame, run):
    def check(request):
        target, case, source, files = request
        directory = output / f"{target}-{case}"
        directory.mkdir()
        tag = 64867 - TARGETS.index(target)
        body = frame(host(source, files))
        data = tag.to_bytes(2, "big") + body
        (directory / "request").write_bytes(data)
        expected = run([reference], directory / "ada", data)
        status, _, rest = expected.partition(b"\n")
        if int(status):
            raise ValueError(f"{directory}: Ada rejected the project")
        routines, _, assembly = rest.partition(b"\n\n")
        before, static, after = split(assembly)
        (directory / "expected.s").write_bytes(static)
        previous = None
        for label, command in programs.items():
            path = directory / label
            response = run(command, path, data)
            if previous is not None and response != previous:
                raise ValueError(f"{path}: different reader outputs")
            previous = response
            collision = (tag - 7).to_bytes(2, "big") + body
            if run(command, directory / (label + "-chain"), collision) != response:
                raise ValueError(f"{path}: hash chain changed output")
        manifest, _, actual = previous.partition(b"\n\n")
        (directory / "actual.s").write_bytes(actual)
        if actual != static:
            raise ValueError(f"{directory}: static assembly differs")
        left = observe(target, assembly, directory / "ada")
        right = observe(target, before + actual + after, directory / "landin")
        if left != right:
            raise ValueError(f"{directory}: object differs")
        undefined = {line.split()[-1] for line in left.splitlines()
                     if b"*UND*" in line or b"(sec  0)" in line}
        counts = Counter()
        if manifest.splitlines()[0] != b" 0":
            raise ValueError(f"{directory}: bad reader status")
        for expected_row, row in zip(routines.splitlines(), manifest.splitlines()[1:], strict=True):
            fields, name = row.split(b":", 1)
            index, foreign, visible, length = map(int, fields.split())
            if (index, foreign, visible) != tuple(map(int, expected_row.split())) or len(name) != length:
                raise ValueError(f"{directory}: bad symbol record")
            if foreign:
                if name.strip(b'"') not in undefined:
                    raise ValueError(f"{directory}: missing import {name}")
                counts["imports"] += 1
            else:
                defined = (b"\n" + name + b":\n" in before or
                           b"\t.set " + name + b", " in before)
                if (not defined or
                        (b"\t.globl " + name + b"\n" in before) != bool(visible)):
                    raise ValueError(f"{directory}: wrong routine symbol {name}")
                counts["routines"] += 1
        relocations = list(data_relocations(left))
        if case == "references" and (len(relocations) != 5 or
                                     not set(relocations) & {b"peer_call", b"_peer_call"} or
                                     b"data + 8\n" not in actual):
            raise ValueError(f"{directory}: missing address or addend")
        if case == "pointer-run" and len(relocations) != 258:
            raise ValueError(f"{directory}: missing repeated addresses")
        counts["data-relocations"] = len(relocations)
        counts["sections"] = static.count(b".section ") + static.count(b".pushsection ")
        counts["lines"] = static.count(b"\n")
        return counts, static

    total = Counter()
    digest = hashlib.sha256()
    requests = [(target, *case) for target in TARGETS for case in cases()]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for counts, static in pool.map(check, requests):
            total.update(counts)
            digest.update(static)
    print("hosted static data", len(requests), dict(total), digest.hexdigest())
