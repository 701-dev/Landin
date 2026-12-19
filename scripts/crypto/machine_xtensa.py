"""Xtensa (windowed ABI, GNU assembler syntax) for the machine secret-flow check.

The routine is read in its own window: arguments arrive in a2-a7, and a
CALL8 passes them in a10-a15, which the callee sees as its a2-a7.  The
callee's results return in its a2-a5, the caller's a10-a13, and a
declared failure in its a6, the caller's a14.  A CALL8 keeps the caller's
a0-a7 and leaves a8-a15 to the callee.
"""
import re

if __package__:
    from . import machine as M
else:
    import machine as M

AR = tuple(f"a{i}" for i in range(16))

ABI = M.ABI(
    registers=(*AR, "sar_l", "sar_r"),
    args=tuple(f"a{i}" for i in range(10, 16)),        # at a CALL8
    results=("a10", "a11"),
    caller_saved=tuple(f"a{i}" for i in range(8, 16)) + ("sar_l", "sar_r"),
    sp="a1",
    noreturn=frozenset({".Llandin_trap_report"}),
    status="a14",
    word=4,
)


def reg(text):
    t = text.strip().lower()
    if t == "sp":
        return "a1"
    return t if t in AR else None


class Target:
    ABI = ABI

    def __init__(self, target):
        self.target = target

    def locations(self, params, word, call=False):
        first = 10 if call else 2
        return [("reg", f"a{first + i}") if i < 6 else ("stack", 4 * (i - 6))
                for i, _ in enumerate(params)]

    def read_argument(self, machine, st, loc):
        if loc[0] == "reg":
            return st.regs[loc[1]]
        return machine.load(st, M.Instruction("<argument>", []), M.Addr(base="a1", disp=loc[1]), 4)

    def entry(self, params, locations, values, word):
        regs = {"a0": M.PUB, "a1": M.pointer("stack", 0)}
        stack = {}
        for loc, v in zip(locations, values):
            if loc[0] == "reg":
                regs[loc[1]] = v
            else:
                stack[loc[1]] = (4, v)
        return regs, stack

    def result_registers(self, result, word):
        return ("a10",)

    def after_call(self, machine, st):
        pass

    def variable_latency(self, level):
        # MULL and MULUH take fixed time on the ESP32 and ESP32-S3 cores.
        return frozenset()

    def symbols(self, code, routines):
        labels = set(re.findall(r"^([\w.$]+):$", code, re.M))
        out = {}
        for name in routines:
            short = name.rpartition(".")[2]
            if name in labels:
                out[name] = name
            elif short in labels and short not in out:
                out[short] = name
        return out

    def function(self, code, symbols, name):
        label = next((s for s, n in symbols.items() if n == name), None)
        if label is None:
            raise M.Refusal(f"{self.target}: no assembly for {name}")
        start = re.search(rf"^{re.escape(label)}:$", code, re.M)
        rest = code[start.end():]
        end = re.search(rf"^\s*\.size {re.escape(label)}, ", rest, re.M)
        if not end:
            raise M.Refusal(f"{self.target}: no end of {label}")
        return rest[:end.start()]

    def disclosure(self, routine, fold, symbols):
        if __package__:
            from .machine_disclose import Disclosure
        else:
            from machine_disclose import Disclosure
        return Disclosure(routine, fold, symbols)

    def decode(self, body, symbols):
        out = []
        for raw in body.splitlines():
            line = M.strip_comment(raw, ("#", "//")).strip()
            if not line:
                continue
            m = re.fullmatch(r"([\w.$]+):", line)
            if m:
                out.append(M.Instruction(line, [], label=m[1]))
                continue
            if line.startswith("."):
                continue
            out.append(M.Instruction(raw, decode(line)))
        return loops(out)


def for_target(target):
    return Target(target)


# ---------------------------------------------------------------------------

def imm(text):
    try:
        return int(text.strip(), 0)
    except ValueError:
        return None


def read(text):
    r = reg(text)
    if r is not None:
        return r
    v = imm(text)
    if v is None:
        raise M.Refusal(f"unknown operand {text}")
    return v & 0xFFFFFFFF


def write(rd, ops, value):
    r = reg(rd)
    if r is None:
        raise M.Refusal(f"unknown destination {rd}")
    ops.append(M.Op("mov", dst=r, srcs=(value,)))


LOAD = {"l8ui": (1, False), "l16ui": (2, False), "l16si": (2, True), "l32i": (4, False),
        "l32i.n": (4, False), "l32e": (4, False)}
STORE = {"s8i": 1, "s16i": 2, "s32i": 4, "s32i.n": 4, "s32e": 4}
BRANCH = {"beq": "eq", "bne": "ne", "blt": "slt", "bge": "sge", "bltu": "ult", "bgeu": "uge"}
BRANCHI = {"beqi": "eq", "bnei": "ne", "blti": "slt", "bgei": "sge", "bltui": "ult", "bgeui": "uge"}
ZBRANCH = {"beqz": "eq", "bnez": "ne", "bltz": "slt", "bgez": "sge",
           "beqz.n": "eq", "bnez.n": "ne"}
ALU = {"add": "add", "add.n": "add", "sub": "sub", "and": "and", "or": "or", "xor": "xor",
       "addx2": "addx2", "addx4": "addx4", "addx8": "addx8", "subx2": "other", "subx4": "other",
       "subx8": "other", "minu": "other", "maxu": "other", "min": "other", "max": "other"}


def decode(line):
    parts = line.split(None, 1)
    mn = parts[0].lower()
    rest = parts[1] if len(parts) > 1 else ""
    texts = M.split_operands(rest)
    ops = []
    T, T1 = "%t0", "%t1"

    if mn in ("retw", "retw.n"):
        return [M.Op("ret")]
    if mn in ("ill", "ill.n", "break", "break.n"):
        return [M.Op("trap")]
    if mn in ("nop", "nop.n", "memw", "extw", "isync", "dsync", "esync"):
        return [M.Op("nop")]
    if mn == "entry":
        ops.append(M.Op("alu", dst="a1", srcs=("a1", -imm(texts[1])), detail="add"))
        return ops
    if mn == "j":
        return [M.Op("jump", target=texts[0])]
    if mn in ("jx",):
        return [M.Op("ijump")]
    if mn in ("call8", "call4", "call12"):
        if mn != "call8":
            raise M.Refusal(f"window other than eight: {line}")
        if texts[0] in ABI.noreturn:
            return [M.Op("noreturn")]
        return [M.Op("call", target=texts[0])]
    if mn in ("callx8", "callx4", "callx12"):
        return [M.Op("icall")]
    if mn in ("syscall", "rsr", "wsr", "xsr", "rsil", "waiti"):
        return [M.Op("opaque", detail="system instruction")]
    if mn in BRANCH:
        return [M.Op("branch_regs", srcs=(read(texts[0]), read(texts[1])), cond=BRANCH[mn],
                     target=texts[2], width=32)]
    if mn in BRANCHI:
        return [M.Op("branch_regs", srcs=(read(texts[0]), imm(texts[1])), cond=BRANCHI[mn],
                     target=texts[2], width=32)]
    if mn in ZBRANCH:
        cond = ZBRANCH[mn]
        if cond in ("eq", "ne"):
            return [M.Op("branch_regs", srcs=(read(texts[0]),), cond=cond, target=texts[1], width=32)]
        return [M.Op("branch_regs", srcs=(read(texts[0]), 0), cond=cond, target=texts[1], width=32)]
    if mn in ("bnone", "bany", "ball", "bnall", "bbc", "bbs"):
        return [M.Op("branch_regs", srcs=(read(texts[0]), read(texts[1])), cond="other",
                     target=texts[2], width=32)]
    if mn in ("bbci", "bbsi"):
        return [M.Op("branch_regs", srcs=(read(texts[0]),), cond="other", target=texts[2], width=32)]

    if mn in ("movi", "movi.n"):
        v = imm(texts[1])
        if v is None:
            ops.append(M.Op("lea", dst=T, addr=M.Addr(symbol=texts[1].strip())))
            write(texts[0], ops, T)
            return ops
        write(texts[0], ops, v & 0xFFFFFFFF)
        return ops
    if mn in ("mov", "mov.n"):
        write(texts[0], ops, read(texts[1]))
        return ops
    if mn in ("moveqz", "movnez", "movltz", "movgez"):
        # A conditional move: data chosen by a register, without a branch.
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[0]), read(texts[1]), read(texts[2])),
                        detail="choose"))
        write(texts[0], ops, T)
        return ops
    if mn in ("neg", "abs"):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]),), detail="neg" if mn == "neg" else "other",
                        extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in ("addi", "addi.n", "addmi"):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]), imm(texts[2])), detail="add",
                        extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in ALU:
        a, b = read(texts[1]), read(texts[2])
        kind = ALU[mn]
        if kind.startswith("addx"):
            ops.append(M.Op("alu", dst=T1, srcs=(a, {"2": 1, "4": 2, "8": 3}[kind[-1]]), detail="shl",
                            extra={"bits": 32}))
            a, kind = T1, "add"
        ops.append(M.Op("alu", dst=T, srcs=(a, b), detail=kind, extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in ("slli", "srli", "srai"):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]), imm(texts[2])),
                        detail={"slli": "shl", "srli": "shr", "srai": "sar"}[mn], extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn == "extui":
        a, shift, width = read(texts[1]), imm(texts[2]), imm(texts[3])
        if shift:
            ops.append(M.Op("alu", dst=T1, srcs=(a, shift), detail="shr", extra={"bits": 32}))
            a = T1
        ops.append(M.Op("alu", dst=T, srcs=(a, 2 ** width - 1), detail="and", extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in ("ssr", "ssl", "ssa8l", "ssa8b", "ssai"):
        if mn == "ssai":
            ops.append(M.Op("mov", dst="sar_r", srcs=(imm(texts[0]),)))
            return ops
        a = read(texts[0])
        ops.append(M.Op("shiftcheck", srcs=(a,)))
        if mn == "ssr":
            ops.append(M.Op("mov", dst="sar_r", srcs=(a,)))
        elif mn == "ssl":
            ops.append(M.Op("mov", dst="sar_l", srcs=(a,)))
        else:
            ops.append(M.Op("alu", dst="sar_r", srcs=(a,), detail="other"))
        return ops
    if mn in ("srl", "sra", "sll"):
        count = "sar_l" if mn == "sll" else "sar_r"
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]), count),
                        detail={"srl": "shr", "sra": "sar", "sll": "shl"}[mn], extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn == "src":
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]), read(texts[2]), "sar_r"),
                        detail="other", extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in ("mull", "muluh", "mulsh", "mul16u", "mul16s"):
        a, b = read(texts[1]), read(texts[2])
        ops.append(M.Op("mulcheck", srcs=(a, b), detail=mn))
        kind = {"mull": "mullo", "muluh": "mulhi"}.get(mn, "other")
        ops.append(M.Op("alu", dst=T, srcs=(a, b), detail=kind, extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in ("quou", "quos", "remu", "rems"):
        a, b = read(texts[1]), read(texts[2])
        ops.append(M.Op("div", dst=T, srcs=(a, b)))
        write(texts[0], ops, T)
        return ops
    if mn in ("sext", "nsau", "nsa", "clamps"):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]),), detail="other", extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in LOAD:
        width, signed = LOAD[mn]
        addr = M.Addr(base=reg(texts[1]), disp=imm(texts[2]))
        ops.append(M.Op("load", dst=T, addr=addr, width=width,
                        extra={"bits": 8 * width} if width < 4 and not signed else {}))
        write(texts[0], ops, T)
        return ops
    if mn in STORE:
        addr = M.Addr(base=reg(texts[1]), disp=imm(texts[2]))
        ops.append(M.Op("store", addr=addr, srcs=(read(texts[0]),), width=STORE[mn]))
        return ops
    raise M.Refusal(f"unknown instruction {line}")


def loops(out):
    """The backend fills and copies storage with counted loops:
        movi aV, K; sNi aV, aD, 0; addi aD, aD, W; addi aC, aC, -1; bnez aC, LABEL
        lNi aT, aS, 0; sNi aT, aD, 0; addi aS, aS, W; addi aD, aD, W; addi aC, aC, -1; bnez aC, LABEL
    Read as one block fill or copy, the store's extent is the count times
    its width, which per-iteration widening cannot see."""
    result = []
    i = 0
    while i < len(out):
        ins = out[i]
        left = re.fullmatch(r"slli\s+(a\d+),\s*(a\d+),\s*(\d+)", ins.text.strip())
        right = (re.fullmatch(r"extui\s+(a\d+),\s*(a\d+),\s*(\d+),\s*(\d+)", out[i + 1].text.strip())
                 if left and i + 1 < len(out) else None)
        if (right and left[1] == right[1] == right[2] and left[3] == right[3]
                and int(right[4]) == 32 - int(left[3])):
            # Shifting left by K and extracting the top 32 - K bits keeps
            # the low bits: a zero extension, which a later comparison
            # may rely on.
            ops = [M.Op("alu", dst="%t0", srcs=(read(left[2]),), detail="zext",
                        extra={"bits": 32 - int(left[3])}),
                   M.Op("mov", dst=left[1], srcs=("%t0",))]
            result.append(M.Instruction(ins.text.strip() + "; " + out[i + 1].text.strip(), ops))
            i += 2
            continue
        found = ins.label and block_loop(out, i)
        if found:
            n, ops = found
            result.append(ins)
            result.append(M.Instruction("; ".join(out[j].text.strip() for j in range(i + 1, i + 1 + n)), ops))
            i += 1 + n
            continue
        result.append(ins)
        i += 1
    return result


STEP = re.compile(r"addi(?:\.n)?\s+(a\d+),\s*(a\d+),\s*(-?\d+)")


def block_loop(out, i):
    label = out[i].label
    body = []
    for x in out[i + 1:i + 8]:
        if x.label:
            return None
        body.append(M.strip_comment(x.text, ("#",)).strip())
        if body[-1].startswith("bnez"):
            break
    else:
        return None
    m = re.fullmatch(r"bnez(?:\.n)?\s+(a\d+),\s*([\w.$]+)", body[-1])
    if not m or m[2] != label:
        return None
    counter = m[1]
    inner = body[:-1]
    fill = src = value = None
    first = re.fullmatch(r"movi(?:\.n)?\s+(a\d+),\s*(-?\d+)", inner[0]) if inner else None
    if first:
        fill, value = int(first[2]) & 0xFFFFFFFF, first[1]
        inner = inner[1:]
    else:
        lm = re.fullmatch(r"(l8ui|l16ui|l32i)\s+(a\d+),\s*(a\d+),\s*0", inner[0]) if inner else None
        if not lm:
            return None
        src, value = lm[3], lm[2]
        inner = inner[1:]
    sm = re.fullmatch(r"(s8i|s16i|s32i)\s+(a\d+),\s*(a\d+),\s*0", inner[0]) if inner else None
    if not sm or sm[2] != value:
        return None
    width = STORE[sm[1]]
    if src and LOAD[lm[1]][0] != width:
        return None
    dst = sm[3]
    steps = {}
    for t in inner[1:]:
        st = STEP.fullmatch(t)
        if not st or st[1] != st[2]:
            return None
        steps[st[1]] = int(st[3])
    want = {dst: width, counter: -1}
    if src:
        want[src] = width
    if steps != want or len({dst, counter, value, src or dst}) < (4 if src else 3):
        return None
    if src:
        ops = [M.Op("copy", srcs=(dst, src, counter), width=width),
               M.Op("alu", dst=src, srcs=(src, counter), detail="add", extra={"scale": width}),
               M.Op("set", dst=value, extra={"value": M.SEC})]
    else:
        ops = [M.Op("mov", dst=value, srcs=(fill,)),
               M.Op("copy", srcs=(dst, dst, counter), width=width, extra={"fill": value})]
    ops += [M.Op("alu", dst=dst, srcs=(dst, counter), detail="add", extra={"scale": width}),
            M.Op("set", dst=counter, extra={"value": M.const(0)})]
    return len(body), ops
