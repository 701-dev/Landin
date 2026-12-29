"""Private scalar IR comparisons and independent machine-code witnesses."""
import hashlib
import operator
import signal
import subprocess


def cases():
    # An integer is the exit code. A string identifies the trapping
    # instruction by its source bytes. Pairs give the 64 and 32 answers.
    for name, body, expected in (
        ("literal", "42", 42),
        ("local", "mut x: i32\nx = 3\nx *= 5\ninc x\ndec x\nx", 15),
        ("zero", "mut x: i32 = 8\nx = zeroed\nx", 0),
        ("negative", "(-17 / 5) * 2 - (-17 % 5) + 10", 6),
        ("bits", "((~3 & 15) ^ 5) | 2", 11),
        ("shifts", "(6 << 2) >> 1", 12),
        ("wide-shift", "n: i32 = 32\ncode = -1 >> n", 0),
        ("wrap", "i32(u8(255) +% 2)", 1),
        ("width", "i32(sizeof usize)", (8, 4)),
        ("pointer-wrap", "n: usize = 4294967295\ni32((n +% 1) >> 32)", (1, 0)),
        ("pointer-check", "n: usize = 4294967295\n_ = n + 1\n7", (7, "n + 1")),
        ("overflow", "x: i32 = 2147483647\nx + 1", "x + 1"),
        ("negative-shift", "x: i32 = -1\n1 << x", "1 << x"),
        ("divide", "x: i32 = 0\n1 / x", "1 / x"),
        ("least", "x: i32 = -2147483648\nx / -1", "x / -1"),
        ("least-rem", "x: i32 = -2147483648\nx % -1", 0),
        ("negate", "x: i32 = -2147483648\ncode = -x", "-x"),
        ("cast", "x: i32 = 256\ni32(u8(x))", "u8(x)"),
        ("shadow", "x: i32 = 3\nif x == 3 then x: i32 = x + 1\nx else x end if", 4),
        ("block", "begin x: i32 = 9\nx + 1 end", 10),
        ("loop", "mut i: i32 = 0\nloop do inc i\nbreak when i >= 3 end loop\ni", 3),
        ("unchecked", """mut i: u8 = 255
unchecked begin
    inc i
    i += 5
end unchecked
code = i32(i)""", 5),
        ("still-traps", """x: i32 = 0
unchecked begin
    code = 1 / x
end unchecked""", "1 / x"),
        ("guard", "code = 17\nreturn when true\ncode = 5", 17),
        ("return-arm", "if true then code = 8\nreturn else 0 end if", 8),
        ("arms", "if false then 3 elsif true then 4 else 5 end if", 4),
        ("assigned", "if false then code = 11 else code = 9 end if", 9),
        ("diverge", "if false then compiler.unreachable() else 7 end if", 7),
        ("join", "1 + (if false then 3 else 8 end if)", 9),
        ("while", """mut i: i32 = 0
mut sum: i32 = 0
while i < 10 and sum < 20 do
    inc i
    continue when i == 2
    break when i == 5
    sum += i
end while
sum""", 8),
        ("logical", """x: i32 = 0
safe: bool = false and 1 / x == 3
if not (safe or x <> 0) and (true or 2 / x == 2) then 7 else 9 end if""", 7),
    ):
        yield name, f"public main: () -> (code: i32) = {body} end main\n", expected

    yield "recur", """public main: () -> (code: i32) = fac(5) end main
fac: (n: i32) -> (r: i32) = if n <= 1 then 1 else n * fac(n - 1) end if end fac
""", 120
    yield "halt", """public main: () -> (code: i32) = stop() end main
stop: () -> noreturn = compiler.unreachable() end stop
""", "compiler.unreachable()"
    for name, body, expected in (
        ("binary", "tick() * 10 + tick()", 12),
        ("positional", "pair(tick(), tick())", 12),
        ("labeled", "pair(b: tick(), a: tick())", 21),
        ("actual-join", "pair(tick(), if tick() == 2 then tick() else 0 end if)", 13),
        ("nested", "pair(pair(tick(), tick()), tick())", 123),
        ("compound", "counter += tick()\ncounter", 1),
        ("short", "if tick() == 1 or tick() == 2 then counter else 0 end if", 1),
        ("first-trap", "z: i32 = 0\npair(tick() / z, 2 / z)", "tick() / z"),
    ):
        yield name, f"""mut counter: i32 = 0
public main: () -> (code: i32) = {body} end main
tick: () -> (n: i32) = inc counter
counter end tick
pair: (a: i32, b: i32) -> (r: i32) = a * 10 + b end pair
""", expected
    yield "static", """ready: bool = true
base: i32 = 2 * 7
public main: () -> (code: i32) = if ready then base else 2 end if end main
""", 14
    yield "implicit", """mut n: i32
mut ready: bool
public main: () -> (code: i32) = if ready then 5 else n end if end main
""", 0
    yield "explicit", """n: i32 = zeroed
public main: () -> (code: i32) = n + 4 end main
""", 4
    yield "void", """mut x: i32 = 2
public main: () -> (code: i32) = bump()
x end main
bump: () -> none = inc x end bump
""", 3


def shapes(host):
    # Also compare non-entry routines without imposing a hosted ABI.
    for kind in ("u8", "u16", "u32", "u64", "usize", "i8", "i16", "i32",
                 "i64", "isize"):
        yield kind, host(f"""f: (x: {kind}, y: {kind}) -> (r: {kind}) =
    mut n: {kind} = x
    n +%= y
    n -%= y
    n *%= y
    n &= x
    n |= y
    n ^= x
    n <<= y
    n >>= x
    n /= y
    n %= x
    if n >= y and y > x then n else x end if
end f
""")
    for kind in ("f32", "f64"):
        yield kind, host(f"""f: (x: {kind}) -> (r: {kind}) =
    if x < -1.5 then -x else x * 0.125 + 3.25 end if
end f
""")
    yield "float-data", host("x: f32 = 1.5\nf: () -> (r: f32) = x end f\n")
    yield "rooted", host("import lib as l\npublic main: () -> (code: i32) = l.read() end main\n", {
        "root/lib/read.ldn": "unused: i32 = 8\npublic read: () -> (r: i32) = 5 end read\n"})
    yield "cross", host("import lib as l\nf: () -> (r: i32) = l.read() end f\n", {
        "root/lib/read.ldn": "public read: () -> (r: i32) = 5 end read\n"})
    yield "siblings", host("f: () -> (r: usize) = g() end f\n", {
        "entry/z.ldn": "g: () -> (r: usize) = alignof usize end g\n"})
    yield "carry", host("""f: (x: bool) -> (r: bool) = g(x, x and not x) end f
g: (a: bool, b: bool) -> (r: bool) = a == (a or b) end g
""")


def native(refine, path, width, objective="none"):
    """Run code from the Ada compiler, independently of the IR evaluator."""
    exe = path.with_suffix(".exe")
    if width == 64:
        subprocess.run([refine, "compile", "--link=libc", f"--optimize={objective}",
                        path, "-o", exe], check=True, timeout=30)
        command = [exe]
    else:
        # Run just the RV32IMC routine under user-mode QEMU. The shim
        # consumes the ordinary scalar return register as an exit code.
        asm = path.with_suffix(".s")
        obj = path.with_suffix(".o")
        subprocess.run([refine, "compile", "--target=rv32", "--emit=asm",
                        f"--optimize={objective}", path, "-o", asm], check=True, timeout=30)
        with asm.open("a") as out:
            out.write("\n.text\n.global _start\n_start:\n call main\n li a7,93\n ecall\n")
        subprocess.run(["riscv64-linux-gnu-as", "-march=rv32imc", "-mabi=ilp32",
                        "-o", obj, asm], check=True, timeout=30)
        subprocess.run(["riscv64-linux-gnu-ld", "-melf32lriscv", "--no-relax",
                        "-o", exe, obj], check=True, timeout=30)
        command = ["qemu-riscv32", exe]
    result = subprocess.run(command, capture_output=True, timeout=5)
    path.with_suffix(".stderr").write_bytes(result.stderr)
    return result.returncode


# Execute only the integer/Boolean comparison records. There is no
# reader into either compiler, and these are not the public dump format.
BINARY = {
    38: operator.mul, 41: operator.mul, 42: operator.add, 43: operator.sub,
    44: operator.add, 45: operator.sub, 48: operator.and_, 49: operator.xor,
    50: operator.or_, 53: operator.eq, 54: operator.ne, 55: operator.lt,
    56: operator.le, 57: operator.gt, 58: operator.ge,
}


class Trap(Exception):
    pass


def execute(records, width, source):
    sizes = {6: 8, 7: 16, 8: 32, 9: 64, 11: 8, 12: 16, 13: 32, 14: 64,
             16: width, 17: width, 20: 1}
    routines, data, symbols = {}, {}, {}
    main = None
    for line in records.splitlines():
        row = list(map(int, line.split()))
        if row[0] == 1:
            _, decl, datum, kind, arity, result, diverges, image, file, first, limit = row
            if decl in symbols or decl <= max(symbols, default=0):
                raise ValueError("unstable definition order")
            item = len(symbols) + 1
            symbols[decl] = item
            if datum:
                data[item] = image if kind == 20 else None
            if b"public main:" in source[first:limit]:
                main = item
            blocks = {}
            routines[item] = (list(range(1, arity + 1)), blocks)
            index = 0
        elif row[0] == 9:
            if len(row) != arity + 1 or len(set(row[1:])) != arity:
                raise ValueError("invalid parameter mapping")
            routines[item] = (row[1:], blocks)
        elif row[0] == 3:
            blocks[len(blocks) + 1] = []
        elif row[0] == 4:
            index += 1
            blocks[row[1]].append((index, row[2:]))
        elif row[0] != 2:
            raise ValueError(line)

    def invoke(target, arguments):
        parameters, code = routines[target]
        if len(parameters) != len(arguments):
            raise ValueError("wrong arity")
        slots = dict(zip(parameters, arguments, strict=True))
        block = 1
        for _ in range(1000):
            values = {}
            for index, row in code[block]:
                op, kind, unchecked, *args, file, start, end = row
                if file != 1:
                    raise ValueError(row)
                at = source[start:end].decode()
                if op in (18, 19):
                    # Only the single scalar field of a frame home.
                    mode, slot, field, depth, *rest = args
                    if (mode, field, depth) != (1, 1, 0):
                        raise ValueError(row)
                    if op == 19:
                        value, = rest
                        slots[slot] = values[value]
                    else:
                        values[index] = slots[slot]
                    continue
                if op in (4, 17):
                    (slots if op == 4 else data)[args[0]] = values[args[1]]
                    continue
                if op == 76:
                    block, = args
                    break
                if op == 77:
                    yes, no, test = args
                    block = yes if values[test] else no
                    break
                if op == 78:
                    return values[args[0]] if args else None
                if op == 80:
                    raise Trap(at)
                if op == 66:
                    answer = invoke(args[0], [values[i] for i in args[1:]])
                    if kind == 3:
                        continue
                elif op == 0:
                    answer = -args[0] if args[1] else args[0]
                elif op == 1:
                    answer, = args
                elif op in (3, 16):
                    if op == 16 and data[args[0]] is None:
                        data[args[0]] = invoke(args[0], [])
                    answer = (slots if op == 3 else data)[args[0]]
                elif op == 30:
                    answer = sizes[args[0]] // 8
                elif op in (9, 33, 34, 35):
                    action = {9: int, 33: operator.neg, 34: operator.invert, 35: operator.not_}
                    answer = action[op](values[args[0]])
                else:
                    a, b = (values[i] for i in args)
                    if op in (39, 40):
                        if not b:
                            raise Trap(at)
                        q = abs(a) // abs(b) * (-1 if (a < 0) != (b < 0) else 1)
                        answer = q if op == 39 else a - q * b
                    elif op in (46, 47):
                        if b < 0:
                            raise Trap(at)
                        answer = 0 if b >= sizes[kind] else (a << b if op == 46 else a >> b)
                    else:
                        answer = BINARY[op](a, b)
                modulus = 1 << sizes[kind]
                low = -(modulus // 2) if kind in (11, 12, 13, 14, 17) else 0
                if unchecked or op in (34, 41, 44, 45, 46):
                    answer = (answer - low) % modulus + low
                if not low <= answer < low + modulus:
                    raise Trap(at)
                values[index] = answer
            else:
                raise ValueError("unterminated block")
        raise ValueError("unexpected loop")

    try:
        return invoke(main, [])
    except Trap as trap:
        return str(trap)


def compare(refine, reference, programs, output, host, frame, run):
    digest = hashlib.sha256()
    groups = [(name, host(text), text, want) for name, text, want in cases()]
    groups.extend((name, group, None, None) for name, group in shapes(host))
    if len(set(name for name, *_ in groups)) != len(groups):
        raise ValueError("duplicate scalar case")
    executions = traps = differences = 0
    for name, group, text, want in groups:
        for width, tag in ((64, 65520), (32, 65519)):
            key = f"scalar-{name}-{width}"
            data = tag.to_bytes(2, "big") + frame(group)
            (output / f"{key}.in").write_bytes(data)
            ada = run([reference], output / f"{key}.ada", data)
            status, records = ada.split(b"\n", 1)
            if int(status) or not records:
                raise ValueError(f"{key}: no Ada unit")
            digest.update(ada)
            for label, command in programs.items():
                path = output / f"{key}.{label}"
                actual = run(command, path, data)
                if actual != ada + records:
                    raise ValueError(f"{path} differs from {key}.ada at one or both capacities")
            if text is None:
                continue
            expected = want if not isinstance(want, tuple) else want[width == 32]
            path = output / f"{key}.ldn"
            path.write_text(text)
            # All the units above are byte-identical. Execute one copy
            # and compare with the separately compiled source program.
            result = execute(actual[len(ada):], width, text.encode())
            status = native(refine, path, width)
            signal_or_code = -signal.SIGILL if isinstance(expected, str) else expected
            if width == 64 and isinstance(expected, str):
                start = text.index(expected)
                line = text.count("\n", 0, start) + 1
                column = start - text.rfind("\n", 0, start)
                prefix = f"{path.name}:{line}:{column}: trap: "
                if not path.with_suffix(".stderr").read_text().startswith(prefix):
                    raise ValueError(f"{key}: expected trap at {prefix}")
            if result != expected or status != signal_or_code:
                raise ValueError(f"{key}: IR {result!r}, machine {status}, expected {expected!r}")
            executions += 1
            traps += isinstance(result, str)
            differences += width == 32 and isinstance(want, tuple) and want[0] != want[1]
    if not (traps and differences and executions > traps):
        raise ValueError("incomplete scalar execution comparison")
    print("scalar", len(groups) * 2, "units", executions, "executions", traps,
          "traps", differences, "target differences", digest.hexdigest(), flush=True)
