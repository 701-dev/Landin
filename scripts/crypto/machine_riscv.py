"""RISC-V (RV64 and RV32, GNU assembler syntax) for the machine secret-flow check."""
import re

if __package__:
    from . import machine as M
else:
    import machine as M

GPR = tuple(f"x{i}" for i in range(32))
VEC = ("v8", "v10", "v12")
FPR = tuple(f"f{i}" for i in range(32))
NAMES = {"zero": "x0", "ra": "x1", "sp": "x2", "gp": "x3", "tp": "x4",
         "t0": "x5", "t1": "x6", "t2": "x7", "s0": "x8", "fp": "x8", "s1": "x9",
         **{f"a{i}": f"x{10 + i}" for i in range(8)},
         **{f"s{i}": f"x{16 + i}" for i in range(2, 12)},
         **{f"t{i}": f"x{25 + i}" for i in range(3, 7)}}
CALLEE_SAVED = ("x8", "x9", *(f"x{i}" for i in range(18, 28)))


def abi(word):
    return M.ABI(
        registers=(*GPR, *FPR, *VEC),
        args=tuple(f"x{i}" for i in range(10, 18)),
        results=("x10", "x11"),
        caller_saved=("x1", "x5", "x6", "x7", *(f"x{i}" for i in range(10, 18)),
                      "x28", "x29", "x30", "x31", *FPR, *VEC),
        sp="x2",
        zero=("x0",),
        noreturn=frozenset({".Llandin_trap_report"}),
        status="x31",
        word=word,
    )


def reg(text):
    t = text.strip().lower()
    t = NAMES.get(t, t)
    if re.fullmatch(r"x([12]?\d|3[01])", t):
        return t
    m = re.fullmatch(r"f(?:t|s|a)?(\d+)", t)
    if m and t.startswith("f") and re.fullmatch(r"f([12]?\d|3[01])", t):
        return t
    m = re.fullmatch(r"f(t|s|a)(\d+)", t)
    if m:
        n = int(m[2])
        base = {"t": (0, 8, 28), "s": (8, 18), "a": (10,)}[m[1]]
        return f"f{n}"        # float registers only carry data: any name works
    return None


class Target:
    def __init__(self, target):
        self.target = target
        self.word = 4 if target.startswith("rv32") else 8
        self.ABI = abi(self.word)

    def locations(self, params, word, call=False):
        return [("reg", self.ABI.args[i]) if i < 8 else ("stack", word * (i - 8))
                for i, _ in enumerate(params)]

    def read_argument(self, machine, st, loc):
        if loc[0] == "reg":
            return st.regs[loc[1]]
        return machine.load(st, M.Instruction("<argument>", []),
                            M.Addr(base="x2", disp=loc[1]), self.word)

    def entry(self, params, locations, values, word):
        regs = {r: M.PUB for r in CALLEE_SAVED}
        regs["x2"] = M.pointer("stack", 0)
        regs["x1"] = M.PUB
        regs["x3"] = M.PUB
        regs["x4"] = M.PUB
        stack = {}
        for loc, v in zip(locations, values):
            if loc[0] == "reg":
                regs[loc[1]] = v
            else:
                stack[loc[1]] = (word, v)
        return regs, stack

    def result_registers(self, result, word):
        return ("x10",)

    def after_call(self, machine, st):
        pass

    def variable_latency(self, level):
        # MUL, MULH and MULHU are taken as operand-independent on the cores
        # these levels describe: docs/crypto-verification.md says which.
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
        sew = None
        for raw in body.splitlines():
            line = M.strip_comment(raw, ("#",)).strip()
            if not line:
                continue
            m = re.fullmatch(r"([\w.$]+):", line)
            if m:
                sew = None
                out.append(M.Instruction(line, [], label=m[1]))
                continue
            if line.startswith("."):
                continue
            # A long direct branch loads a local label into the reserved
            # scratch and jumps through it. Nothing can enter between them.
            if line == "jr x26" and out:
                direct = re.fullmatch(r"lla x26, (\.L[\w.$]+)", out[-1].text.strip())
                if direct:
                    out.append(M.Instruction(raw, [M.Op("jump", target=direct[1])]))
                    continue
            # The fixed-width access model below applies only inside a
            # straight-line group with a matching four-element setup.
            if line.startswith("vsetivli "):
                sew = "32" if "e32" in line else "64"
            elif line.startswith("v"):
                if not sew or (line.startswith(("vle", "vse")) and line[3:5] != sew):
                    raise M.Refusal(f"unknown vector length or element width: {line}")
            else:
                sew = None
            out.append(M.Instruction(raw, decode(line, self.word)))
        return loops(out, self.word)


def for_target(target):
    return Target(target)


# ---------------------------------------------------------------------------

LOAD = {"lb": (1, True), "lbu": (1, False), "lh": (2, True), "lhu": (2, False),
        "lw": (4, True), "lwu": (4, False), "ld": (8, True),
        "flw": (4, False), "fld": (8, False)}
STORE = {"sb": 1, "sh": 2, "sw": 4, "sd": 8, "fsw": 4, "fsd": 8}
BRANCH = {"beq": "eq", "bne": "ne", "blt": "slt", "bge": "sge", "bltu": "ult", "bgeu": "uge",
          "bgt": "sgt", "ble": "sle", "bgtu": "ugt", "bleu": "ule"}
ZBRANCH = {"beqz": "eq", "bnez": "ne", "bltz": "slt", "bgez": "sge", "blez": "sle", "bgtz": "sgt"}
ALU = {"add": "add", "sub": "sub", "and": "and", "or": "or", "xor": "xor",
       "sll": "shl", "srl": "shr", "sra": "sar"}
IMM = {"addi": "add", "andi": "and", "ori": "or", "xori": "xor",
       "slli": "shl", "srli": "shr", "srai": "sar", "rori": "ror"}


def imm(text):
    try:
        return int(text.strip(), 0)
    except ValueError:
        return None


def read(text):
    r = reg(text)
    if r == "x0":
        return 0
    if r is not None:
        return r
    v = imm(text)
    if v is None:
        raise M.Refusal(f"unknown operand {text}")
    return v


def write(rd, ops, value, bits=None):
    r = reg(rd)
    if r is None:
        raise M.Refusal(f"unknown destination {rd}")
    if r == "x0":
        return
    ops.append(M.Op("mov", dst=r, srcs=(value,)))


def memory(text):
    m = re.fullmatch(r"(-?\w*)\((\w+)\)", text.strip())
    if not m:
        raise M.Refusal(f"unknown address {text}")
    disp = imm(m[1]) if m[1] else 0
    base = reg(m[2])
    if disp is None or base is None:
        raise M.Refusal(f"unknown address {text}")
    return M.Addr(base=base, disp=disp)


def decode(line, word):
    parts = line.split(None, 1)
    mn = parts[0].lower()
    rest = parts[1] if len(parts) > 1 else ""
    texts = M.split_operands(rest)
    ops = []
    T, T1 = "%t0", "%t1"
    bits = 8 * word
    w32 = word == 8 and mn.endswith("w") and mn not in ("sw", "lw", "fsw", "flw")
    base_mn = mn[:-1] if w32 else mn

    if re.fullmatch(r"sha(?:256|512)(?:sum|sig)[01]", mn):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]),), detail="vector"))
        write(texts[0], ops, T)
        return ops
    if line in ("vsetivli zero, 4, e32, m1, ta, ma", "vsetivli zero, 4, e64, m2, ta, ma"):
        return [M.Op("nop")]
    vector = re.fullmatch(r"v([ls])e(32|64)\.v", mn)
    if vector and texts[0] in VEC and len(texts) == 2:
        width = 4 * (int(vector[2]) // 8)
        addr = memory(texts[1])
        if vector[1] == "l":
            return [M.Op("load", dst=texts[0], addr=addr, width=width)]
        return [M.Op("store", srcs=(texts[0],), addr=addr, width=width)]
    if mn in ("vsha2cl.vv", "vsha2ch.vv") and len(texts) == 3 and set(texts) == set(VEC):
        return [M.Op("alu", dst=texts[0], srcs=tuple(texts), detail="vector")]
    if mn == "vmv.v.i" and texts[0] in VEC and texts[1:] == ["0"]:
        return [M.Op("set", dst=texts[0], extra={"value": M.const(0)})]

    if mn in ("ret",) or (mn == "jr" and reg(texts[0]) == "x1"):
        return [M.Op("ret")]
    if mn == "unimp" or mn == "ebreak":
        return [M.Op("trap")]
    if mn in ("nop", "fence", "fence.i"):
        return [M.Op("nop")]
    if mn == "j":
        return [M.Op("jump", target=texts[0])]
    if mn in ("jr", "jalr") and len(texts) == 1:
        return [M.Op("ijump")]
    if mn == "ecall":
        return [M.Op("opaque", detail="system call")]
    if mn in ("call", "tail"):
        target = texts[0].removesuffix("@plt")
        if target in (".Llandin_trap_report",):
            return [M.Op("noreturn")]
        ops = [M.Op("call", target=target)]
        if mn == "tail":
            ops.append(M.Op("ret"))
        return ops
    if mn in BRANCH:
        a, b = read(texts[0]), read(texts[1])
        return [M.Op("branch_regs", srcs=(a, b), cond=BRANCH[mn], target=texts[2], width=bits)]
    if mn in ZBRANCH:
        a = read(texts[0])
        cond = ZBRANCH[mn]
        if cond in ("eq", "ne"):
            return [M.Op("branch_regs", srcs=(a,), cond=cond, target=texts[1], width=bits)]
        return [M.Op("branch_regs", srcs=(a, 0), cond=cond, target=texts[1], width=bits)]

    if mn == "li":
        v = imm(texts[1])
        if v is None:
            raise M.Refusal(f"unknown constant {line}")
        write(texts[0], ops, v & (2 ** bits - 1) if v >= 0 else v)
        return ops
    if mn in ("la", "lla"):
        ops.append(M.Op("lea", dst=T, addr=M.Addr(symbol=texts[1])))
        write(texts[0], ops, T)
        return ops
    if mn == "mv":
        write(texts[0], ops, read(texts[1]))
        return ops
    if mn in ("not", "neg", "negw"):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]),),
                        detail="neg" if mn.startswith("neg") else "other",
                        extra={"bits": 32 if mn == "negw" else bits}))
        sext(ops, T, mn == "negw")
        write(texts[0], ops, T)
        return ops
    if mn in ("sext.w",):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]),), detail="sext32"))
        write(texts[0], ops, T)
        return ops
    if mn in ("zext.w", "zext.b", "zext.h"):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]),), detail="zext",
                        extra={"bits": {"w": 32, "b": 8, "h": 16}[mn[-1]]}))
        write(texts[0], ops, T)
        return ops
    if mn in ("seqz", "snez", "sltz", "sgtz"):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]),), detail="bool"))
        write(texts[0], ops, T)
        return ops
    if mn in ("slt", "sltu", "slti", "sltiu"):
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[1]), read(texts[2])), detail="bool"))
        write(texts[0], ops, T)
        return ops
    if base_mn in ALU or base_mn in IMM:
        kind = ALU.get(base_mn) or IMM[base_mn]
        a, b = read(texts[1]), read(texts[2])
        ops.append(M.Op("alu", dst=T, srcs=(a, b), detail=kind, extra={"bits": 32 if w32 else bits}))
        sext(ops, T, w32)
        write(texts[0], ops, T)
        return ops
    if mn in ("sh1add", "sh2add", "sh3add", "sh1add.uw", "sh2add.uw", "sh3add.uw",
              "add.uw", "slli.uw", "th.addsl"):
        a, b = read(texts[1]), read(texts[2])
        if mn == "th.addsl":
            shift, a, b = imm(texts[3]), b, a
        elif mn.startswith("sh"):
            shift = int(mn[2])
        elif mn == "slli.uw":
            shift = None
        else:
            shift = 0
        if mn.endswith(".uw"):
            ops.append(M.Op("alu", dst=T1, srcs=(a,), detail="zext", extra={"bits": 32}))
            a = T1
        if shift is None:
            ops.append(M.Op("alu", dst=T, srcs=(a, b), detail="shl", extra={"bits": bits}))
        else:
            if shift:
                ops.append(M.Op("alu", dst=T1, srcs=(a, shift), detail="shl", extra={"bits": bits}))
                a = T1
            ops.append(M.Op("alu", dst=T, srcs=(a, b), detail="add", extra={"bits": bits}))
        write(texts[0], ops, T)
        return ops
    if base_mn in ("mul", "mulh", "mulhu", "mulhsu"):
        a, b = read(texts[1]), read(texts[2])
        ops.append(M.Op("mulcheck", srcs=(a, b), detail=mn))
        kind = {"mul": "mullo", "mulhu": "mulhi"}.get(base_mn, "other")
        ops.append(M.Op("alu", dst=T, srcs=(a, b), detail=kind, extra={"bits": 32 if w32 else bits}))
        sext(ops, T, w32)
        write(texts[0], ops, T)
        return ops
    if base_mn in ("div", "divu", "rem", "remu"):
        a, b = read(texts[1]), read(texts[2])
        ops.append(M.Op("div", dst=T, srcs=(a, b)))
        write(texts[0], ops, T)
        return ops
    if mn in LOAD:
        width, signed = LOAD[mn]
        addr = memory(texts[1])
        ops.append(M.Op("load", dst=T, addr=addr, width=width,
                        extra={"bits": 8 * width} if width < word and not signed else {}))
        write(texts[0], ops, T)
        return ops
    if mn in STORE:
        ops.append(M.Op("store", addr=memory(texts[1]), srcs=(read(texts[0]),), width=STORE[mn]))
        return ops
    if mn.startswith("f") and "." in mn:
        # Floating moves and conversions carry data, never an address.
        srcs = tuple(read(t) for t in texts[1:] if reg(t) is not None)
        ops.append(M.Op("alu", dst=T, srcs=srcs, detail="other"))
        write(texts[0], ops, T)
        return ops
    raise M.Refusal(f"unknown instruction {line}")


def sext(ops, value, w32):
    if w32:
        ops.append(M.Op("alu", dst=value, srcs=(value,), detail="sext32"))


STEP = re.compile(r"addi\s+(\w+),\s*(\w+),\s*(-?\d+)")


def loops(out, word):
    """The backend fills and copies storage with a counted loop: LABEL, an
    optional load, a store at offset 0, a step of the pointers by the width,
    a decrement of the count and a branch back.  Read as one block fill or
    copy, the store's extent is the count times its width, which
    per-iteration widening cannot see."""
    result = []
    i = 0
    while i < len(out):
        ins = out[i]
        left = re.fullmatch(r"slli\s+(\w+),\s*(\w+),\s*(\d+)", ins.text.strip())
        right = (re.fullmatch(r"srli\s+(\w+),\s*(\w+),\s*(\d+)", out[i + 1].text.strip())
                 if left and i + 1 < len(out) else None)
        if (right and reg(left[1]) == reg(right[1]) == reg(right[2])
                and left[3] == right[3] and reg(left[1]) != "x0"):
            # Shifting left and back right by K keeps the low bits: a
            # zero extension, which a later comparison may rely on.
            ops = [M.Op("alu", dst="%t0", srcs=(read(left[2]),), detail="zext",
                        extra={"bits": 8 * word - int(left[3])}),
                   M.Op("mov", dst=reg(left[1]), srcs=("%t0",))]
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


def block_loop(out, i):
    label = out[i].label
    body = []
    extra = 0
    for x in out[i + 1:i + 8]:
        if x.label:
            return None
        body.append(x.text.strip())
        # Long back edge: a zero count skips the scratch load and
        # jump. Require the exact adjacent continuation and loop label.
        guard = re.fullmatch(r"beqz (x[0-9]+), (\.L[\w.$]+)", body[-1])
        j = i + len(body)
        if (guard and guard[1] != "x26" and j + 3 < len(out)
                and out[j + 1].text.strip() == f"lla x26, {label}"
                and out[j + 2].text.strip() == "jr x26" and out[j + 3].label == guard[2]):
            body[-1] = f"bnez {guard[1]}, {label}"
            extra = 2
            break
        if x.text.strip().startswith("bnez"):
            break
    else:
        return None
    m = re.fullmatch(r"bnez\s+(\w+),\s*([\w.$]+)", body[-1])
    if not m or m[2] != label:
        return None
    counter = reg(m[1])
    rest = body[:-1]
    load = None
    lm = re.fullmatch(r"(l[bhwd]u?)\s+(\w+),\s*0\((\w+)\)", rest[0]) if rest else None
    if lm and lm[1] in LOAD:
        load, rest = lm, rest[1:]
    sm = re.fullmatch(r"(s[bhwd])\s+(\w+),\s*0\((\w+)\)", rest[0]) if rest else None
    if not sm or sm[1] not in STORE:
        return None
    width = STORE[sm[1]]
    if load and (LOAD[load[1]][0] != width or reg(load[2]) != reg(sm[2])):
        return None
    steps = {}
    for t in rest[1:]:
        st = STEP.fullmatch(t)
        if not st or reg(st[1]) != reg(st[2]):
            return None
        steps[reg(st[1])] = int(st[3])
    dst = reg(sm[3])
    src = reg(load[3]) if load else None
    want = {dst: width, counter: -1}
    if src:
        want[src] = width
    if steps != want or len(set(want)) != len(want):
        return None
    if load:
        ops = [M.Op("copy", srcs=(dst, src, counter), width=width),
               M.Op("alu", dst=src, srcs=(src, counter), detail="add", extra={"scale": width})]
    else:
        ops = [M.Op("copy", srcs=(dst, dst, counter), width=width, extra={"fill": read(sm[2])})]
    ops += [M.Op("alu", dst=dst, srcs=(dst, counter), detail="add", extra={"scale": width}),
            M.Op("set", dst=counter, extra={"value": M.const(0)})]
    if load and reg(load[2]) != "x0":
        ops.append(M.Op("set", dst=reg(load[2]), extra={"value": M.SEC}))
    return len(body) + extra, ops
