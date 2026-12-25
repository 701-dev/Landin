"""AArch64 (GNU and Apple assembler syntax) for the machine secret-flow check."""
import re

if __package__:
    from . import machine as M
else:
    import machine as M

GPR = tuple(f"x{i}" for i in range(31)) + ("sp",)
VEC = tuple(f"v{i}" for i in range(32))

ABI = M.ABI(
    registers=(*GPR, *VEC),
    args=tuple(f"x{i}" for i in range(8)),
    results=("x0", "x1"),
    caller_saved=tuple(f"x{i}" for i in range(19)) + ("x30",) + VEC,
    sp="sp",
    zero=("xzr",),
    # The trap report: a local label, or on Darwin a private symbol.
    noreturn=frozenset({".Llandin_trap_report", "llandin_trap_report"}),
    status="x8",
    word=8,
)
CALLEE_SAVED = tuple(f"x{i}" for i in range(19, 30))

CONDITIONS = {
    "eq": "eq", "ne": "ne", "lo": "ult", "cc": "ult", "hs": "uge", "cs": "uge",
    "hi": "ugt", "ls": "ule", "lt": "slt", "ge": "sge", "gt": "sgt", "le": "sle",
    "mi": "other", "pl": "other", "vs": "other", "vc": "other", "al": "other",
}


def reg(text):
    """(canonical, bits) for a register name, or None."""
    t = text.strip().lower()
    if t in ("sp", "wsp"):
        return ("sp", 64 if t == "sp" else 32)
    if t in ("xzr", "wzr"):
        return ("xzr", 64 if t == "xzr" else 32)
    m = re.fullmatch(r"([xw])(\d+)", t)
    if m and int(m[2]) <= 30:
        return (f"x{m[2]}", 64 if m[1] == "x" else 32)
    if t in ("fp",):
        return ("x29", 64)
    if t in ("lr",):
        return ("x30", 64)
    m = re.fullmatch(r"([qdshbv])(\d+)(?:\.\w+)?(?:\[\d+\])?", t)
    if m and int(m[2]) < 32:
        return (f"v{m[2]}", {"q": 128, "d": 64, "s": 32, "h": 16, "b": 8, "v": 128}[m[1]])
    return None


class Target:
    ABI = ABI

    def __init__(self, target):
        self.target = target
        self.darwin = target.startswith("darwin-")
        self.windows = target.startswith("windows-")

    def locations(self, params, word, call=False):
        return [("reg", ABI.args[i]) if i < 8 else ("stack", 8 * (i - 8))
                for i, _ in enumerate(params)]

    def read_argument(self, machine, st, loc):
        if loc[0] == "reg":
            return st.regs[loc[1]]
        return machine.load(st, M.Instruction("<argument>", []), M.Addr(base="sp", disp=loc[1]), 8)

    def entry(self, params, locations, values, word):
        regs = {r: M.PUB for r in CALLEE_SAVED}
        regs["sp"] = M.pointer("stack", 0)
        regs["x30"] = M.PUB
        stack = {}
        for loc, v in zip(locations, values):
            if loc[0] == "reg":
                regs[loc[1]] = v
            else:
                stack[loc[1]] = (8, v)
        return regs, stack

    def result_registers(self, result, word):
        return ("x0",)

    def after_call(self, machine, st):
        pass

    def variable_latency(self, level):
        # MUL, MADD, MSUB and UMULH take operand-independent time on the
        # Armv8-A cores these levels name; division is refused separately.
        return frozenset()

    def symbols(self, code, routines):
        prefix = "_" if self.darwin else ""
        labels = set(re.findall(r"^([\w.$]+):$", code, re.M))
        out = {}
        for name in routines:
            short = name.rpartition(".")[2]
            if prefix + name in labels:
                out[prefix + name] = name
            elif prefix + short in labels and prefix + short not in out:
                out[prefix + short] = name
        return out

    def function(self, code, symbols, name):
        label = next((s for s, n in symbols.items() if n == name), None)
        if label is None:
            raise M.Refusal(f"{self.target}: no assembly for {name}")
        start = re.search(rf"^{re.escape(label)}:$", code, re.M)
        rest = code[start.end():]
        if self.windows:
            end = re.search(r"^\s*\.seh_endproc$", rest, re.M)
        elif self.darwin:
            # Mach-O has no .size: the next global symbol or section ends it.
            end = re.search(r"^(?:_[\w.$]+:|\s*\.section\b|\s*\.text\b)", rest, re.M)
        else:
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
            line = M.strip_comment(raw, ("//", ";")).strip()
            if not line:
                continue
            m = re.fullmatch(r"([\w.$]+):", line)
            if m:
                out.append(M.Instruction(line, [], label=m[1]))
                continue
            if line.startswith("."):
                continue
            out.append(M.Instruction(raw, decode(line, self.darwin)))
        return fills(expand_stack_probe(out))


FILL_STORE = re.compile(r"str(b|h)?\s+([wx]\w+),\s*\[(x\d+)\],\s*#(\d+)")
FILL_COUNT = re.compile(r"subs\s+(x\d+),\s*\1,\s*#1")


FILL_LOAD = re.compile(r"ldr(b|h)?\s+([wx]\w+),\s*\[(x\d+)\],\s*#(\d+)")


def expand_stack_probe(out):
    """Unroll only the backend's constant-count page probe at entry.

    Joining a back edge widens sp to an unbounded offset. Keep each
    decrement, zero store and flag update, with the exact page count.
    A branch into the loop from elsewhere must still fail resolution.
    """
    if len(out) < 10:
        return out
    lines = [" ".join(ins.text.split()) for ins in out[:10]]
    if lines[:2] != ["stp x29, x30, [sp, #-16]!", "mov x29, sp"]:
        return out
    count = re.fullmatch(r"movz x15, #([1-9][0-9]?)", lines[2])
    loop = out[4].label
    if (not count or not loop or lines[3] != f"cbz x15, {loop}_tail"
            or out[9].label != loop + "_tail"
            or lines[5:9] != ["sub sp, sp, #1, lsl #12", "str xzr, [sp]",
                              "subs x15, x15, #1", "b.ne " + loop]):
        return out
    return out[:3] + out[5:8] * int(count[1]) + out[9:]


def equal_copies(out, i, dst, src):
    """At OUT[i], the branch of a copy's alignment test to its byte arm:
    `b.ne BYTES; movz C, #K; WORDS: ldr T, [SRC], #8; str T, [DST], #8;
    subs C, C, #1; b.ne WORDS; movz C, #0; b TAIL; BYTES: movz C, #8K;
    TAIL: cbz C, END; BYTE: ldrb U, [SRC], #1; strb U, [DST], #1;
    subs C, C, #1; b.ne BYTE; END:`."""
    part = out[i:i + 19]
    if len(part) < 19:
        return False
    text = [x.text.strip() for x in part]
    label = [x.label for x in part]
    branch = re.fullmatch(r"b\.ne\s+([\w.$]+)", text[0])
    count = re.fullmatch(r"movz\s+(x\d+),\s*#(\d+)", text[1])
    load = re.fullmatch(r"ldr\s+(x\d+),\s*\[" + re.escape(src) + r"\],\s*#8", text[3])
    tail = re.fullmatch(r"b\s+([\w.$]+)", text[8])
    end = re.fullmatch(r"cbz\s+(x\d+),\s*([\w.$]+)", text[12])
    byte = re.fullmatch(r"ldrb\s+(w\d+),\s*\[" + re.escape(src) + r"\],\s*#1", text[14])
    if not (branch and count and load and tail and end and byte
            and label[2] and label[9] and label[11] and label[13] and label[18]):
        return False
    c, k, t, u = count[1], int(count[2]), load[1], byte[1]
    return (text[4:8] == [f"str {t}, [{dst}], #8", f"subs {c}, {c}, #1",
                          f"b.ne {label[2]}", f"movz {c}, #0"]
            and label[9] == branch[1] and text[10] == f"movz {c}, #{8 * k}"
            and label[11] == tail[1] and end[1] == c and label[18] == end[2]
            and text[15:18] == [f"strb {u}, [{dst}], #1", f"subs {c}, {c}, #1",
                                f"b.ne {label[13]}"])


def fills(out):
    """The backend fills and copies storage with a counted loop: LABEL,
    an optional post-indexed load, a post-indexed store of a register, a
    decrement of the count and a branch back.  Read as one block fill or
    copy, the store's extent is the count times its width, which
    per-iteration widening cannot see."""
    result = []
    i = 0
    while i < len(out):
        ins = out[i]
        both = re.fullmatch(r"orr\s+(x\d+),\s*(x\d+),\s*(x\d+)", ins.text.strip())
        test = (re.fullmatch(r"tst\s+(x\d+),\s*#(\d+)", out[i + 1].text.strip())
                if both and i + 1 < len(out) else None)
        if test and test[1] == both[1] and int(test[2]) < 16:
            # An alignment test of two addresses: the low bits of their or
            # are the or of their low bits, which a stack address knows.
            m = int(test[2])
            result.append(ins)
            result.append(M.Instruction(out[i + 1].text, [
                M.Op("alu", dst="%t1", srcs=(both[2], m), detail="and"),
                M.Op("alu", dst="%t2", srcs=(both[3], m), detail="and"),
                M.Op("alu", dst="%t0", srcs=("%t1", "%t2"), detail="or"),
                M.Op("flags", srcs=("%t0",), extra={"cmp": ("%t0", 0, 64)}),
            ]))
            i += 2
            if equal_copies(out, i, both[2], both[3]):
                # Both arms copy the same bytes between the same two
                # addresses, so the analysis follows the word arm alone:
                # joined at their tail, a path-insensitive count would
                # smear the copy past its end.
                result.append(M.Instruction(out[i].text, []))
                i += 1
            continue
        if ins.label:
            body = [x.text.strip() for x in out[i + 1:i + 5]]
            # A speed-profile frame clear repeats the same register
            # twice. Model its actual value, including any taint.
            if (len(body) >= 3 and body[:3] == [
                    "stp q16, q16, [x9], #32", "subs x11, x11, #1", "b.ne " + ins.label]):
                result.append(ins)
                result.append(M.Instruction("; ".join(body[:3]), [
                    M.Op("copy", srcs=("x9", "x9", "x11"), width=32, extra={"fill": "v16"}),
                    M.Op("alu", dst="x9", srcs=("x9", "x11"), detail="add", extra={"scale": 32}),
                    M.Op("set", dst="x11", extra={"value": M.const(0)}),
                    M.Op("flags", srcs=("x11",)),
                ]))
                i += 4
                continue
            load = FILL_LOAD.fullmatch(body[0]) if body else None
            if load:
                body = body[1:]
            if len(body) >= 3:
                store = FILL_STORE.fullmatch(body[0])
                count = FILL_COUNT.fullmatch(body[1])
                back = re.fullmatch(r"b\.ne\s+([\w.$]+)", body[2])
            if (len(body) >= 3 and store and count and back and back[1] == ins.label
                    and int(store[4]) == {"b": 1, "h": 2}.get(store[1], 4 if store[2][0] == "w" else 8)
                    and (not load or (load[2] == store[2] and load[1] == store[1]
                                      and load[4] == store[4]))):
                width = int(store[4])
                pointer, counter = store[3], count[1]
                n = 4 if load else 3
                text = "; ".join(out[j].text.strip() for j in range(i + 1, i + 1 + n))
                if load:
                    source = load[3]
                    ops = [M.Op("copy", srcs=(pointer, source, counter), width=width),
                           M.Op("alu", dst=source, srcs=(source, counter), detail="add", extra={"scale": width})]
                else:
                    ops = [M.Op("copy", srcs=(pointer, pointer, counter), width=width,
                                extra={"fill": read(store[2])})]
                ops += [M.Op("alu", dst=pointer, srcs=(pointer, counter), detail="add", extra={"scale": width}),
                        M.Op("set", dst=counter, extra={"value": M.const(0)}),
                        M.Op("flags", srcs=(counter,))]
                if load:
                    ops.append(M.Op("set", dst=reg(load[2])[0], extra={"value": M.SEC}))
                result.append(ins)
                result.append(M.Instruction(text, ops))
                i += 1 + n
                continue
        result.append(ins)
        i += 1
    return result


def for_target(target):
    return Target(target)


# ---------------------------------------------------------------------------

def imm(text):
    t = text.strip().lstrip("#")
    try:
        return int(t, 0)
    except ValueError:
        return None


def symbol_of(text):
    t = text.strip()
    m = re.fullmatch(r"(?::lo12:)?([\w.$]+?)(?:@PAGE(?:OFF)?)?", t)
    return m[1] if m else None


def memory(text):
    """Parse [base{, off|, reg{, ext #n}}]{!} with a post-index after it."""
    m = re.fullmatch(r"\[([^\]]*)\](!?)", text.strip())
    if not m:
        raise M.Refusal(f"unknown address {text}")
    parts = [p.strip() for p in m[1].split(",")]
    base = reg(parts[0])
    if base is None:
        raise M.Refusal(f"unknown base {text}")
    disp, index, scale = 0, None, 1
    if len(parts) > 1:
        v = imm(parts[1])
        if v is not None:
            disp = v
        else:
            r = reg(parts[1])
            if r is None:
                if not re.fullmatch(r":lo12:[\w.$]+|[\w.$]+@PAGEOFF", parts[1]):
                    raise M.Refusal(f"unknown offset {text}")
                return M.Addr(base=base[0]), bool(m[2]), r
            index = r[0]
            if len(parts) > 2:
                em = re.fullmatch(r"(lsl|uxtw|sxtw|sxtx|uxtx)(?:\s+#(\d+))?", parts[2])
                if not em:
                    raise M.Refusal(f"unknown extend {text}")
                scale = 2 ** int(em[2] or 0)
                if em[1] in ("uxtw", "sxtw"):
                    index = index + ":32"
    return M.Addr(base=base[0], index=index, scale=scale, disp=disp), bool(m[2]), None


WIDTH = {"ldrb": 1, "strb": 1, "ldurb": 1, "sturb": 1, "ldrsb": 1, "ldursb": 1,
         "ldrh": 2, "strh": 2, "ldurh": 2, "sturh": 2, "ldrsh": 2, "ldursh": 2,
         "ldrsw": 4, "ldursw": 4}


def operand2(text, ops, tmp):
    """A flexible second operand: #imm, reg, or reg, shift #n."""
    parts = [p.strip() for p in M.split_operands(text)]
    v = imm(parts[0])
    if v is not None:
        if len(parts) > 1:
            sm = re.fullmatch(r"lsl\s+#(\d+)", parts[1])
            if sm:
                v <<= int(sm[1])
        return v
    r = reg(parts[0])
    if r is None:
        if re.fullmatch(r":lo12:[\w.$]+|[\w.$]+@PAGEOFF", parts[0]):
            return 0        # adrp already gave the symbol's address
        raise M.Refusal(f"unknown operand {text}")
    name = r[0]
    if r[1] == 32 and name != "xzr":
        name = name + ":32"
    if len(parts) > 1:
        sm = re.fullmatch(r"(lsl|lsr|asr|ror|uxtw|sxtw|uxtb|uxth|sxtb|sxth|uxtx|sxtx)(?:\s+#(\d+))?", parts[1])
        if not sm:
            raise M.Refusal(f"unknown shift {text}")
        kind, n = sm[1], int(sm[2] or 0)
        if kind in ("uxtb", "uxth"):
            ops.append(M.Op("alu", dst=tmp, srcs=(name,), detail="zext",
                            extra={"bits": 8 if kind == "uxtb" else 16}))
            name = tmp
            kind = "lsl"
        elif kind in ("uxtw", "sxtw", "sxtb", "sxth", "uxtx", "sxtx"):
            if kind.startswith("s"):
                ops.append(M.Op("alu", dst=tmp, srcs=(name,), detail="sext"))
                name = tmp
            kind = "lsl"
        if n:
            ops.append(M.Op("alu", dst=tmp, srcs=(name, n),
                            detail={"lsl": "shl", "lsr": "shr", "asr": "sar", "ror": "ror"}[kind]))
            name = tmp
    return name


def write(rd, ops, value):
    """Write VALUE to register text RD: a W register zero-extends."""
    r = reg(rd)
    if r is None:
        raise M.Refusal(f"unknown destination {rd}")
    name, bits = r
    if name == "xzr":
        return
    if name.startswith("v"):
        ops.append(M.Op("mov", dst=name, srcs=(value,)))
        return
    if bits == 32:
        ops.append(M.Op("mov", dst=name, srcs=(value,), width=32, extra={"bits": 32}))
    else:
        ops.append(M.Op("mov", dst=name, srcs=(value,)))


def read(text):
    r = reg(text)
    if r is None:
        v = imm(text)
        if v is None:
            raise M.Refusal(f"unknown operand {text}")
        return v
    if r[0] == "xzr":
        return 0
    if r[1] == 32:
        return r[0] + ":32"
    return r[0]


def bits_of(text):
    r = reg(text)
    return r[1] if r else 64


ALU = {"add": "add", "adds": "add", "sub": "sub", "subs": "sub", "and": "and", "ands": "and",
       "orr": "or", "eor": "xor", "bic": "other", "bics": "other", "orn": "other", "eon": "other",
       "adc": "other", "adcs": "other", "sbc": "other", "sbcs": "other"}
SHIFTS = {"lsl": "shl", "lsr": "shr", "asr": "sar", "ror": "ror",
          "lslv": "shl", "lsrv": "shr", "asrv": "sar", "rorv": "ror"}


def decode(line, darwin=False):
    parts = line.split(None, 1)
    mn = parts[0].lower()
    rest = parts[1] if len(parts) > 1 else ""
    texts = M.split_operands(rest)
    ops = []
    T, T1 = "%t0", "%t1"

    if mn == "ret":
        return [M.Op("ret")]
    if mn in ("brk", "udf", "hlt"):
        return [M.Op("trap")]
    if mn in ("nop", "hint", "bti", "dmb", "dsb", "isb"):
        return [M.Op("nop")]
    if mn == "b":
        return [M.Op("jump", target=texts[0])]
    if mn.startswith("b.") and mn[2:] in CONDITIONS:
        return [M.Op("cbranch", cond=CONDITIONS[mn[2:]], target=texts[0])]
    if mn in ("cbz", "cbnz"):
        return [M.Op("branch_regs", srcs=(read(texts[0]),), cond="eq" if mn == "cbz" else "ne",
                     target=texts[1], width=bits_of(texts[0]))]
    if mn in ("tbz", "tbnz"):
        return [M.Op("branch_regs", srcs=(read(texts[0]),), cond="other", target=texts[2])]
    if mn == "bl":
        if texts[0] in ABI.noreturn:
            return [M.Op("noreturn")]
        return [M.Op("call", target=texts[0])]
    if mn == "blr":
        return [M.Op("icall")]
    if mn == "br":
        return [M.Op("ijump")]
    if mn == "svc":
        return [M.Op("opaque", detail="system call")]

    if mn in ("mov", "movz", "movn", "mvn", "neg", "negs"):
        src = texts[1]
        v = imm(src) if mn != "mvn" else None
        if mn in ("movz", "movn") or (mn == "mov" and v is not None):
            v = imm(src)
            if len(texts) > 2:
                sm = re.fullmatch(r"lsl\s+#(\d+)", texts[2])
                v <<= int(sm[1])
            if mn == "movn":
                v = ~v & (2 ** bits_of(texts[0]) - 1)
            write(texts[0], ops, v & (2 ** bits_of(texts[0]) - 1))
            return ops
        s = operand2(",".join(texts[1:]), ops, T1)
        if mn == "mov":
            write(texts[0], ops, s)
        else:
            ops.append(M.Op("alu", dst=T, srcs=(s,), detail="neg" if mn.startswith("neg") else "other",
                            extra={"bits": bits_of(texts[0])}))
            if mn == "negs":
                ops.append(M.Op("flags", srcs=(T,)))
            write(texts[0], ops, T)
        return ops
    if mn == "movk":
        v = imm(texts[1])
        shift = 0
        if len(texts) > 2:
            shift = int(re.fullmatch(r"lsl\s+#(\d+)", texts[2])[1])
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[0]), v, shift), detail="movk",
                        extra={"bits": bits_of(texts[0])}))
        write(texts[0], ops, T)
        return ops
    if mn == "adrp":
        sym = symbol_of(texts[1])
        # The page and the low twelve bits that follow name the symbol.
        ops.append(M.Op("lea", dst=T, addr=M.Addr(symbol=sym)))
        write(texts[0], ops, T)
        return ops
    if mn in ("cmp", "cmn", "tst"):
        a = read(texts[0])
        b = operand2(",".join(texts[1:]), ops, T1)
        if mn == "tst":
            # Flags of A and B against zero: eq and ne read them exactly.
            ops.append(M.Op("alu", dst=T, srcs=(a, b), detail="and", extra={"bits": bits_of(texts[0])}))
            ops.append(M.Op("flags", srcs=(T,), extra={"cmp": (T, 0, bits_of(texts[0]))}))
            return ops
        cmp = (a, b, bits_of(texts[0])) if mn == "cmp" else None
        ops.append(M.Op("flags", srcs=(a, b), extra={"cmp": cmp} if cmp else {}))
        return ops
    if mn in ALU:
        a = read(texts[1])
        b = operand2(",".join(texts[2:]), ops, T1)
        if mn in ("adc", "adcs", "sbc", "sbcs"):
            ops.append(M.Op("alu", dst=T, srcs=(a, b), detail="other",
                            extra={"bits": bits_of(texts[0]), "carry": True}))
            ops.append(M.Op("flags_merge", srcs=(T,)))
            write(texts[0], ops, T)
            return ops
        ops.append(M.Op("alu", dst=T, srcs=(a, b), detail=ALU[mn], extra={"bits": bits_of(texts[0])}))
        if mn.endswith("s") and mn not in ("bics",):
            # subs xzr, a, b is cmp.
            ops.append(M.Op("flags", srcs=(a, b),
                            extra={"cmp": (a, b, bits_of(texts[0]))} if mn == "subs" else {}))
        elif mn == "bics":
            ops.append(M.Op("flags", srcs=(T,)))
        if mn == "add" and isinstance(b, str) and b.startswith("%t1") and False:
            pass
        write(texts[0], ops, T)
        return ops
    if mn in SHIFTS:
        a = read(texts[1])
        b = read(texts[2])
        ops.append(M.Op("alu", dst=T, srcs=(a, b), detail=SHIFTS[mn], extra={"bits": bits_of(texts[0])}))
        write(texts[0], ops, T)
        return ops
    if mn in ("ubfx", "sbfx", "ubfiz", "sbfiz", "bfi", "bfxil", "extr"):
        if mn == "extr":
            a, b = read(texts[1]), read(texts[2])
            ops.append(M.Op("alu", dst=T, srcs=(a, b), detail="other", extra={"bits": bits_of(texts[0])}))
            write(texts[0], ops, T)
            return ops
        a = read(texts[1])
        lsb, width = imm(texts[2]), imm(texts[3])
        if mn == "ubfx" and lsb == 0:
            ops.append(M.Op("alu", dst=T, srcs=(a, 2 ** width - 1), detail="and", extra={"bits": 64}))
        elif mn == "ubfx":
            ops.append(M.Op("alu", dst=T1, srcs=(a, lsb), detail="shr", extra={"bits": 64}))
            ops.append(M.Op("alu", dst=T, srcs=(T1, 2 ** width - 1), detail="and", extra={"bits": 64}))
        elif mn == "ubfiz":
            ops.append(M.Op("alu", dst=T1, srcs=(a, 2 ** width - 1), detail="and", extra={"bits": 64}))
            ops.append(M.Op("alu", dst=T, srcs=(T1, lsb), detail="shl", extra={"bits": bits_of(texts[0])}))
        elif mn in ("bfi", "bfxil"):
            ops.append(M.Op("alu", dst=T, srcs=(read(texts[0]), a), detail="other",
                            extra={"bits": bits_of(texts[0])}))
        else:
            ops.append(M.Op("alu", dst=T, srcs=(a,), detail="sext"))
        write(texts[0], ops, T)
        return ops
    if mn in ("sxtw", "sxtb", "sxth", "uxtb", "uxth", "uxtw"):
        a = read(texts[1])
        if mn.startswith("u"):
            ops.append(M.Op("alu", dst=T, srcs=(a,), detail="zext",
                            extra={"bits": {"uxtb": 8, "uxth": 16, "uxtw": 32}[mn]}))
        else:
            ops.append(M.Op("alu", dst=T, srcs=(a,), detail="sext"))
        write(texts[0], ops, T)
        return ops
    if mn in ("mul", "mneg", "madd", "msub", "umulh", "smulh", "umull", "smull",
              "umaddl", "smaddl", "umsubl", "smsubl"):
        srcs = [read(t) for t in texts[1:]]
        ops.append(M.Op("mulcheck", srcs=tuple(srcs[:2]), detail=mn))
        kind = "other"
        if mn == "mul" and isinstance(srcs[1], int):
            kind = "mul"
        if mn in ("mul", "umull", "madd", "msub", "umaddl", "umsubl"):
            kind = "mullo"
        if mn == "umulh":
            kind = "mulhi"
        ops.append(M.Op("alu", dst=T, srcs=tuple(srcs[:2]), detail=kind,
                        extra={"bits": 64 if mn in ("umull", "smull", "umulh", "smulh") else bits_of(texts[0])}))
        if len(srcs) > 2:
            if mn in ("madd", "umaddl", "smaddl"):
                ops.append(M.Op("alu", dst=T, srcs=(T, srcs[2]), detail="add",
                                extra={"bits": bits_of(texts[0])}))
            else:
                ops.append(M.Op("alu", dst=T, srcs=(srcs[2], T), detail="sub",
                                extra={"bits": bits_of(texts[0])}))
        write(texts[0], ops, T)
        return ops
    if mn in ("udiv", "sdiv"):
        a, b = read(texts[1]), read(texts[2])
        ops.append(M.Op("div", dst=T, srcs=(a, b)))
        write(texts[0], ops, T)
        return ops
    if mn in ("csel", "csinc", "csinv", "csneg"):
        a, b = read(texts[1]), read(texts[2])
        if mn != "csel":
            # The second choice is B plus one, inverted or negated.
            detail = {"csinc": "add", "csinv": "not", "csneg": "neg"}[mn]
            srcs = (b, 1) if mn == "csinc" else (b,)
            ops.append(M.Op("alu", dst=T1, srcs=srcs, detail=detail if mn != "csinv" else "other",
                            extra={"bits": bits_of(texts[0])}))
            b = T1
        ops.append(M.Op("select", dst=T, srcs=(a, b)))
        write(texts[0], ops, T)
        return ops
    if mn in ("cset", "csetm", "cinc", "cneg", "cinv"):
        if mn in ("cset", "csetm"):
            ops.append(M.Op("select", dst=T, srcs=(), extra={"bool": mn == "cset"}))
        else:
            # cinc, cneg and cinv choose between A and A transformed.
            a = read(texts[1])
            detail = {"cinc": "add", "cneg": "neg", "cinv": "other"}[mn]
            ops.append(M.Op("alu", dst=T1, srcs=(a, 1) if mn == "cinc" else (a,), detail=detail,
                            extra={"bits": bits_of(texts[0])}))
            ops.append(M.Op("select", dst=T, srcs=(a, T1)))
        write(texts[0], ops, T)
        return ops
    if mn in ("aese", "sha256h", "sha256h2"):
        return [M.Op("alu", dst=read(texts[0]), srcs=tuple(map(read, texts)), detail="vector")]
    if mn in ("eor3", "rev32", "aesmc", "pmull", "dup", "umov", "fmov", "cmeq", "umaxv", "movi"):
        srcs = [read(t) for t in texts[1:] if reg(t) is not None]
        ops.append(M.Op("alu", dst=T, srcs=tuple(srcs), detail="vector"))
        write(texts[0], ops, T)
        return ops

    # Loads and stores.
    m = re.fullmatch(r"(ldr|str|ldur|stur|ldp|stp|ldrs|ldurs)(b|h|w|sb|sh|sw)?", mn)
    if m or mn in WIDTH:
        pair = mn in ("ldp", "stp")
        regs_ = texts[:2] if pair else texts[:1]
        rest = texts[2:] if pair else texts[1:]
        if mn == "ldr" and rest and rest[0].startswith("="):
            raise M.Refusal(f"literal load {line}")
        addr, pre, _ = memory(rest[0])
        post = imm(rest[1]) if len(rest) > 1 else None
        width = WIDTH.get(mn) or bits_of(regs_[0]) // 8
        load = mn.startswith("ld")
        base = addr.base
        if pre:
            ops.append(M.Op("alu", dst=base, srcs=(base, addr.disp), detail="add"))
            addr = M.Addr(base=base)
        for i, r in enumerate(regs_):
            a = M.Addr(base=addr.base, index=addr.index, scale=addr.scale,
                       disp=addr.disp + i * width, symbol=addr.symbol)
            if load:
                ops.append(M.Op("load", dst=T, addr=a, width=width,
                                extra={"bits": 8 * width} if width < 8 and "s" not in mn[2:] else {}))
                write(r, ops, T)
            else:
                ops.append(M.Op("store", addr=a, srcs=(read(r),), width=width))
        if post is not None:
            ops.append(M.Op("alu", dst=base, srcs=(base, post), detail="add"))
        return ops
    raise M.Refusal(f"unknown instruction {line}")
