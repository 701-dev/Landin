"""Compare complete x86-64 units, then link and run the Landin objects."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import re
import signal
import subprocess

from abi_cases import FIXTURES
from allocation import LEVELS, SYSTEMS
from allocation_cases import pressure
import lowering_cases
from placement_cases import cases as placement_cases
from static_cases import observe


PEERS = ("r440-native-banks", "r440-native-aggregates", "r440-native-scalars",
         "r440-native-varargs", "r440-native-nested-shape", "r440-native-callbacks",
         "r440-native-callback-array-fields", "r440-varargs-pointer-callback",
         "r490-distinct-c-roundtrip")


def cases():
    sources = {name: src for name, src, _ in lowering_cases.cases()}
    sources.update(placement_cases())
    # The same lanes use SSE2 or AVX according to the requested level.
    # Only Linux objects run here.
    vector = """public main: () -> (r: i32) =
    a: [4]u32 = [of u32(20)]
    b: [4]u32 = [of u32(22)]
    c: [4]u32 = a +% b
    r = i32(c[2])
end main
"""
    for level in LEVELS:
        yield level, "vector", vector, 42
        yield level, "shift", "public f: (a: u32, b: u32) -> (x: u32) = a << b end f", None
        yield level, "ops-callback", sources["ops-callback"], 42
        yield level, "ops-sqrt", sources["ops-sqrt"], 42
    level = LEVELS[2]
    for name, status in (("stack-switch-round-trip", 0), ("stack-switch-frames", 42),
                         ("stack-prepare-too-small-traps", -signal.SIGILL)):
        yield level, name, (FIXTURES / "runtime" / name / "main.ldn").read_text(), status
    for name in PEERS:
        yield level, name, (FIXTURES / "abi" / name / "program.ldn").read_text(), 42
    for name in ("ops-switch", "targets-atomic", "packed-fields", "lift-fma-vector",
                 "ops-register", "err-guard-try", "err-match", "generic-evidence-indirect",
                 "generic-composed-evidence", "variant-local-tag", "zeroed-aggregate-carrier-order",
                 "ranged-checks-at-their-edges", "ops-image", "wide-integers",
                 "r640-packed-enum-array", "generic-routine-inferred-errors",
                 "r480-generic-provider-entry", "generic-parameterized-evidence",
                 "generic-reference-carriers", "module-array-literal-infers-static-image"):
        yield level, name, sources[name], 42
    for name in ("inst-erased", "copy", "ops-local-index", "ops-module-index"):
        yield level, name, sources[name], None
    yield level, "any-converts-to-parents", sources["any-converts-to-parents"], 71
    yield level, "ops-slice", sources["ops-slice"], 22
    yield level, "assembly", r"""public main: () -> (code: i32) =
    (a, b) := assembler.block("movl {v}, %eax\nmovl {v}, %edx", in v: i32 at rcx = 21, out a: i32 at rax, out b: i32 at rdx)
    code = a + b
end main
""", 42
    yield level, "packed-map", """a: atom
b: atom
c: atom
d: atom
e: atom
mode: type = (a = 6 | b = 1 | c = 4 | d = 2 | e = 0)
image: type = layout(packed) struct
    mode: mode at 1..3
end image
public main: () -> (code: i32) =
    mut x: image = zeroed
    x.mode = c
    code = if x.mode == c then 42 else 1 end if
end main
""", 42
    yield level, "power", "public f: (a: i32) -> (r: i32) = a / 8 + a % 8 end f", None
    yield level, "spill", (pressure("u64", "+%") +
        "public main: () -> (r: i32) = r = i32(pressure(" +
        ", ".join(["2"] * 19 + ["4"]) + ")) end main"), 42
    yield level, "trap", """public main: () -> (r: i32) =
    a: i32 = 2147483647
    r = a + 1
end main
""", -signal.SIGILL
    yield level, "divide", "public f: (a: i32, b: i32) -> (x: i32) = a / b + a % b end f", None
    yield level, "negate", """public f: (a: [4]f64) -> (x: f64) =
    c: [4]f64 = -a
    x = c[1]
end f
""", None


def execute(directory, case, status, run):
    program = directory / "program"
    command = ["cc", "-no-pie", directory / "landin.o"]
    expected = b""
    if case in PEERS:
        fixture = FIXTURES / "abi" / case
        command.extend(["-O2", fixture / "peer.c"])
        if (fixture / "expected.txt").exists():
            expected = (fixture / "expected.txt").read_bytes()
    subprocess.run([*command, "-o", program], check=True, timeout=30)
    if run([program], directory / "stdout", status=status) != expected:
        raise ValueError(f"{directory}: unexpected output")


def compare(reference, programs, output, host, frame, run):
    def check(request):
        system, level, case, source, status = request
        target = system + "-x86-64"
        directory = output / f"{system}-{level}-{case}"
        directory.mkdir()
        tag = 64853 - SYSTEMS.index(system) * len(LEVELS) - LEVELS.index(level)
        data = tag.to_bytes(2, "big") + frame(host(source))
        (directory / "request").write_bytes(data)
        expected = run([reference], directory / "ada", data)
        manifest, _, assembly = expected.partition(b"\n\n")
        if not manifest.startswith(b" 0\n") or not assembly.startswith(b"\t.text\n"):
            raise ValueError(f"{directory}: Ada emitted no unit")
        (directory / "expected.s").write_bytes(assembly)
        previous = None
        for label, command in programs.items():
            response = run(command, directory / label, data)
            if previous is not None and response != previous:
                raise ValueError(f"{directory}: {label} differs from other readers")
            previous = response
        records, _, actual = previous.partition(b"\n\n")
        (directory / "actual.s").write_bytes(actual)
        if actual != assembly:
            raise ValueError(f"{directory}: assembly differs")
        for a, b in zip(manifest.splitlines(), records.splitlines(), strict=True):
            if a.split() != b.split()[:3]:
                raise ValueError(f"{directory}: routine list differs")
        left = observe(target, assembly, directory / "ada")
        right = observe(target, actual, directory / "landin")
        if left != right:
            raise ValueError(f"{directory}: object differs")
        count = Counter(lines=actual.count(b"\n"),
                        relocations=len(re.findall(rb"^[0-9a-f]+ +(?:R_X86_64_|IMAGE_REL_AMD64_)", right, re.M)))
        if case == "ops-image" and not count["relocations"]:
            raise ValueError(f"{directory}: missing callback relocation")
        required = {
            "vector": (b"\tpaddd " if level in LEVELS[:2] else b"\tvpaddd ",),
            "ops-callback": (b"call *", b"call apply"),
            "spill": (b"subq $112, %rsp", b"104(%rsp)", b"call pressure"),
            "packed-map": (b"_encoded_table:", b"_encoded_loop:"),
            "trap": (b"_trap_overflow:", b"ud2"),
        }
        for pattern in required.get(case, ()):
            if pattern not in actual:
                raise ValueError(f"{directory}: missing {pattern!r}")
        if system == "linux" and status is not None:
            execute(directory, case, status, run)
            count["executions"] += 1
            count["peers"] += int(case in PEERS)
        return count, actual

    requests = [(system, *case) for system in SYSTEMS for case in cases()]
    digest = hashlib.sha256()
    total = Counter()
    with ThreadPoolExecutor(max_workers=6) as pool:
        for count, assembly in pool.map(check, requests):
            total.update(count)
            digest.update(assembly)
    print("x86-64 routines", len(requests), dict(total), digest.hexdigest())
