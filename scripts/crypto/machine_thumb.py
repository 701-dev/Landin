"""Thumb (Cortex-M, GNU assembler syntax) for the machine secret-flow check."""
import re

if __package__:
    from . import machine as M
else:
    import machine as M

GPR = tuple(f"r{i}" for i in range(13)) + ("sp", "lr")
VFP = tuple(f"s{i}" for i in range(32))
CALLEE_SAVED = tuple(f"r{i}" for i in range(4, 12))
# The run-time library's helpers the backend calls: what each reads, and
# that each computes only from its arguments.  A secret argument is a
# finding (their time is the library's, unchecked here); public arguments
# give results that depend on them alone.
HELPERS = {"__aeabi_lmul": 4, "__aeabi_uidivmod": 2, "__aeabi_uidiv": 2,
           "__aeabi_idiv": 2, "__aeabi_idivmod": 2, "__aeabi_uldivmod": 4,
           "__aeabi_llsl": 3, "__aeabi_llsr": 3, "__aeabi_lasr": 3}

ABI = M.ABI(
    registers=(*GPR, *VFP),
    args=("r0", "r1", "r2", "r3"),
    results=("r0", "r1"),
    caller_saved=("r0", "r1", "r2", "r3", "r12", "lr", *VFP),
    sp="sp",
    noreturn=frozenset({".Llandin_trap_report"}),
    status="r12",
    word=4,
    helpers=HELPERS,
)

CONDITIONS = {
    "eq": "eq", "ne": "ne", "cc": "ult", "lo": "ult", "cs": "uge", "hs": "uge",
    "hi": "ugt", "ls": "ule", "lt": "slt", "ge": "sge", "gt": "sgt", "le": "sle",
    "mi": "other", "pl": "other", "vs": "other", "vc": "other",
}
# Cortex-M3 (armv7-m) ends a long multiply early on small operands: its
# time depends on them.  Cortex-M0/M0+ multiply in fixed time (one cycle,
# or 32 with the small multiplier, never data-dependent), and M4, M7 and
# M33 take fixed time for every multiply these levels can emit.
VARIABLE = {"armv7-m": frozenset({"umull", "smull", "umlal", "smlal"})}


def reg(text):
    t = text.strip().lower()
    if t in ("r13",):
        return "sp"
    if t in ("r14",):
        return "lr"
    if t in ("fp",):
        return "r11"
    if t in ("ip",):
        return "r12"
    if t in GPR:
        return t
    m = re.fullmatch(r"([sd])(\d+)", t)
    if m:
        return f"s{int(m[2]) * (2 if m[1] == 'd' else 1) % 32}"
    return None


class Target:
    ABI = ABI

    def __init__(self, target):
        self.target = target

    def locations(self, params, word, call=False):
        return [("reg", ABI.args[i]) if i < 4 else ("stack", 4 * (i - 4))
                for i, _ in enumerate(params)]

    def read_argument(self, machine, st, loc):
        if loc[0] == "reg":
            return st.regs[loc[1]]
        return machine.load(st, M.Instruction("<argument>", []), M.Addr(base="sp", disp=loc[1]), 4)

    def entry(self, params, locations, values, word):
        regs = {r: M.PUB for r in CALLEE_SAVED}
        regs["sp"] = M.pointer("stack", 0)
        regs["lr"] = M.PUB
        stack = {}
        for loc, v in zip(locations, values):
            if loc[0] == "reg":
                regs[loc[1]] = v
            else:
                stack[loc[1]] = (4, v)
        return regs, stack

    def result_registers(self, result, word):
        return ("r0",)

    def after_call(self, machine, st):
        pass

    def variable_latency(self, level):
        return VARIABLE.get(level, frozenset())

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
        body = rest[:end.start()]
        # A BL to this tail gives up lr. The tail restores the original
        # lr from the frame and returns directly. Check its actual text.
        tail = ".Llandin_clear_return"
        if tail in body:
            start = code.partition("\n" + tail + ":\n")[2]
            text, marker, _ = start.partition(".size " + tail + ",")
            if not marker:
                raise M.Refusal("missing frame clear tail")
            body = body.replace("bl " + tail, text)
        return body

    def disclosure(self, routine, fold, symbols):
        if __package__:
            from .machine_disclose import Disclosure
        else:
            from machine_disclose import Disclosure
        return Disclosure(routine, fold, symbols)

    def decode(self, body, symbols):
        lines = []
        for raw in body.splitlines():
            line = M.strip_comment(raw, ("@", "//")).strip()
            if line:
                lines.append((raw, line))
        # The literal pool: a label, then the word it holds.
        pool = {}
        for (_, a), (_, b) in zip(lines, lines[1:]):
            m = re.fullmatch(r"([\w.$]+):", a)
            w = re.fullmatch(r"\.word\s+(.+)", b)
            if m and w:
                pool[m[1]] = w[1].strip()
        out = []
        it = []
        for k, (raw, line) in enumerate(lines):
            m = re.fullmatch(r"([\w.$]+):", line)
            if m and m[1] in pool:
                continue        # a literal pool entry: data, no block
            if m:
                out.append(M.Instruction(line, [], label=m[1]))
                continue
            if line.startswith("."):
                continue
            mn = line.split(None, 1)[0].lower()
            if re.fullmatch(r"it[te]{0,3}", mn):
                it = list(mn[1:])
                out.append(M.Instruction(raw, [M.Op("nop")]))
                continue
            conditional = bool(it)
            if it:
                it.pop(0)
            # A far branch: the address of a label plus the Thumb bit,
            # loaded from the pool, then BX.
            lm = re.fullmatch(r"ldr\s+(r\d+),\s*([\w.$]+)", line)
            if lm and k + 1 < len(lines):
                far = re.fullmatch(r"([\w.$]+)\s*\+\s*1", pool.get(lm[2], ""))
                nxt = re.fullmatch(r"bx\s+(r\d+)", lines[k + 1][1])
                if far and nxt and nxt[1] == lm[1]:
                    out.append(M.Instruction(raw, [M.Op("set", dst=lm[1], extra={"value": M.PUB})]))
                    continue
            if (re.fullmatch(r"bx\s+(r\d+)", line) and out and out[-1].ops
                    and lines[k - 1][1].startswith("ldr")):
                lm = re.fullmatch(r"ldr\s+(r\d+),\s*([\w.$]+)", lines[k - 1][1])
                far = re.fullmatch(r"([\w.$]+)\s*\+\s*1", pool.get(lm[2], "")) if lm else None
                if far:
                    out.append(M.Instruction(raw, [M.Op("jump", target=far[1])]))
                    continue
            out.append(M.Instruction(raw, decode(line, pool, conditional)))
        return loops(out)


def for_target(target):
    return Target(target)


# ---------------------------------------------------------------------------

def imm(text):
    t = text.strip().lstrip("#")
    try:
        return int(t, 0)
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


def write(rd, ops, value, conditional=False):
    r = reg(rd)
    if r is None:
        raise M.Refusal(f"unknown destination {rd}")
    if conditional:
        # A conditional instruction in an IT block: the old value or the
        # new, chosen by the flags without a branch.
        ops.append(M.Op("select", dst=r, srcs=(r, value)))
    else:
        ops.append(M.Op("mov", dst=r, srcs=(value,)))


def reglist(text):
    t = text.strip().strip("{}")
    out = []
    for part in t.split(","):
        part = part.strip()
        m = re.fullmatch(r"r(\d+)\s*-\s*r(\d+)", part)
        if m:
            out += [f"r{i}" for i in range(int(m[1]), int(m[2]) + 1)]
        else:
            out.append(reg(part) or part)
    return out


def memory(text):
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
            index = reg(parts[1])
            if index is None:
                raise M.Refusal(f"unknown offset {text}")
            if len(parts) > 2:
                sm = re.fullmatch(r"lsl\s+#(\d+)", parts[2])
                if not sm:
                    raise M.Refusal(f"unknown shift {text}")
                scale = 2 ** int(sm[1])
    return M.Addr(base=base, index=index, scale=scale, disp=disp), bool(m[2])


ALU = {"add": "add", "adds": "add", "sub": "sub", "subs": "sub", "and": "and", "ands": "and",
       "orr": "or", "orrs": "or", "eor": "xor", "eors": "xor", "bic": "other", "bics": "other",
       "orn": "other", "adc": "other", "adcs": "other", "sbc": "other", "sbcs": "other",
       "rsb": "rsb", "rsbs": "rsb"}
SHIFTS = {"lsl": "shl", "lsls": "shl", "lsr": "shr", "lsrs": "shr", "asr": "sar", "asrs": "sar",
          "ror": "ror", "rors": "ror"}
WIDTH = {"ldr": 4, "str": 4, "ldrb": 1, "strb": 1, "ldrh": 2, "strh": 2,
         "ldrsb": 1, "ldrsh": 2, "ldrd": 4, "strd": 4}


def split_condition(mn):
    """An instruction's base mnemonic and condition suffix inside an IT block."""
    base = re.sub(r"\.[nw]$", "", mn)
    return base


def decode(line, pool, conditional=False):
    parts = line.split(None, 1)
    mn = split_condition(parts[0].lower())
    rest = parts[1] if len(parts) > 1 else ""
    texts = M.split_operands(rest)
    ops = []
    T, T1 = "%t0", "%t1"
    if conditional:
        cm = re.fullmatch(r"(mov|movs|add|adds|sub|subs|orr|orrs|and|ands|eor|eors)(eq|ne|cc|lo|cs|hs|hi|ls|lt|ge|gt|le|mi|pl)", mn)
        if not cm:
            raise M.Refusal(f"conditional instruction {line}")
        mn = cm[1]

    if mn == "bx" and reg(texts[0]) == "lr":
        return [M.Op("ret")]
    if mn == "pop" and "pc" in rest:
        ops = [M.Op("load", dst=r, addr=M.Addr(base="sp", disp=4 * i), width=4)
               for i, r in enumerate(reglist(rest)) if r != "pc"]
        ops.append(M.Op("alu", dst="sp", srcs=("sp", 4 * len(reglist(rest))), detail="add"))
        ops.append(M.Op("ret"))
        return ops
    if mn in ("udf", "bkpt"):
        return [M.Op("trap")]
    if mn in ("nop", "dmb", "dsb", "isb"):
        return [M.Op("nop")]
    if mn == "b":
        return [M.Op("jump", target=texts[0])]
    if mn.startswith("b") and mn[1:] in CONDITIONS:
        return [M.Op("cbranch", cond=CONDITIONS[mn[1:]], target=texts[0])]
    if mn in ("cbz", "cbnz"):
        return [M.Op("branch_regs", srcs=(read(texts[0]),), cond="eq" if mn == "cbz" else "ne",
                     target=texts[1], width=32)]
    if mn == "bl":
        if texts[0] in ABI.noreturn:
            return [M.Op("noreturn")]
        if texts[0].startswith(".L"):
            return [M.Op("jump", target=texts[0])]     # BL's reach as a branch
        return [M.Op("call", target=texts[0])]
    if mn in ("blx",):
        return [M.Op("icall")]
    if mn == "bx":
        return [M.Op("ijump")]
    if mn in ("svc", "cpsid", "cpsie", "wfi", "wfe", "msr", "mrs"):
        return [M.Op("opaque", detail="system instruction")]

    if mn == "push":
        regs_ = reglist(rest)
        n = len(regs_)
        ops.append(M.Op("alu", dst="sp", srcs=("sp", -4 * n), detail="add"))
        for i, r in enumerate(regs_):
            ops.append(M.Op("store", addr=M.Addr(base="sp", disp=4 * i), srcs=(r,), width=4))
        return ops
    if mn == "pop":
        regs_ = reglist(rest)
        for i, r in enumerate(regs_):
            ops.append(M.Op("load", dst=r, addr=M.Addr(base="sp", disp=4 * i), width=4))
        ops.append(M.Op("alu", dst="sp", srcs=("sp", 4 * len(regs_)), detail="add"))
        return ops
    if mn in ("stmia", "stm", "ldmia", "ldm"):
        base_text = texts[0]
        wb = base_text.endswith("!")
        base = reg(base_text.rstrip("!"))
        regs_ = reglist(",".join(texts[1:]))
        for i, r in enumerate(regs_):
            a = M.Addr(base=base, disp=4 * i)
            if mn.startswith("st"):
                ops.append(M.Op("store", addr=a, srcs=(r,), width=4))
            else:
                ops.append(M.Op("load", dst=T, addr=a, width=4))
                if wb or r != base:
                    ops.append(M.Op("mov", dst=r, srcs=(T,)))
        if wb and not (mn.startswith("ld") and base in regs_):
            ops.append(M.Op("alu", dst=base, srcs=(base, 4 * len(regs_)), detail="add"))
        return ops

    if mn in ("mov", "movs", "mvn", "mvns", "movw"):
        src = texts[1]
        if mn.startswith("mvn"):
            ops.append(M.Op("alu", dst=T, srcs=(read(src),), detail="other", extra={"bits": 32}))
            write(texts[0], ops, T, conditional)
        else:
            v = imm(src)
            if v is None and src.startswith("#:lower16:"):
                ops.append(M.Op("lea", dst=T, addr=M.Addr(symbol=src.split(":", 2)[2])))
                write(texts[0], ops, T, conditional)
                return ops
            write(texts[0], ops, read(src), conditional)
        if mn in ("movs", "mvns"):
            ops.append(M.Op("flags", srcs=(reg(texts[0]),), extra={"partial": True}))
        return ops
    if mn == "movt":
        if texts[1].startswith("#:upper16:"):
            return ops          # the symbol's address came with movw
        ops.append(M.Op("alu", dst=T, srcs=(read(texts[0]),), detail="other", extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in ("cmp", "cmn", "tst"):
        a = read(texts[0])
        b = read(texts[1])
        if mn == "tst":
            ops.append(M.Op("alu", dst=T, srcs=(a, b), detail="and", extra={"bits": 32}))
            ops.append(M.Op("flags", srcs=(T,), extra={"cmp": (T, 0, 32), "partial": True}))
            return ops
        cmp = (a, b, 32) if mn == "cmp" else None
        ops.append(M.Op("flags", srcs=(a, b), extra={"cmp": cmp} if cmp else {}))
        return ops
    if mn in ALU:
        if len(texts) == 2:
            dst, a, b = texts[0], read(texts[0]), read(texts[1])
        else:
            dst, a, b = texts[0], read(texts[1]), read(texts[2])
            if len(texts) > 3:
                sm = re.fullmatch(r"(lsl|lsr|asr)\s+#(\d+)", texts[3])
                if not sm or not isinstance(b, str):
                    raise M.Refusal(f"unknown operand {line}")
                ops.append(M.Op("alu", dst=T1, srcs=(b, int(sm[2])), detail=SHIFTS[sm[1]],
                                extra={"bits": 32}))
                b = T1
        kind = ALU[mn]
        if mn in ("sbc", "sbcs") and a == b and isinstance(a, str):
            # R - R - borrow: minus the borrow, whatever R holds.
            a = b = 0
        if kind == "rsb":
            ops.append(M.Op("alu", dst=T, srcs=(b, a), detail="sub", extra={"bits": 32}))
        else:
            ops.append(M.Op("alu", dst=T, srcs=(a, b), detail=kind,
                            extra={"bits": 32, "carry": mn in ("adcs", "sbcs", "adc", "sbc")}))
        if mn in ("adcs", "sbcs", "adc", "sbc"):
            ops.append(M.Op("flags_merge", srcs=(T,)))
        elif mn.endswith("s") and not conditional:
            # ANDS, ORRS, EORS, BICS and the like set only N and Z.
            ops.append(M.Op("flags", srcs=(a, b),
                            extra={"cmp": (a, b, 32)} if mn == "subs"
                            else {} if kind in ("add", "sub", "rsb") else {"partial": True}))
        if reg(dst) != "sp" or isinstance(a, str):
            write(dst, ops, T, conditional)
        return ops
    if mn in SHIFTS:
        if len(texts) == 2:
            a, b = read(texts[0]), read(texts[1])
        else:
            a, b = read(texts[1]), read(texts[2])
        if isinstance(b, int):
            b &= 31
        ops.append(M.Op("alu", dst=T, srcs=(a, b), detail=SHIFTS[mn], extra={"bits": 32}))
        if mn.endswith("s"):
            ops.append(M.Op("flags", srcs=(T, b), extra={"partial": True}))
        write(texts[0], ops, T, conditional)
        return ops
    if mn in ("uxtb", "uxth", "sxtb", "sxth"):
        a = read(texts[1])
        if mn.startswith("u"):
            ops.append(M.Op("alu", dst=T, srcs=(a,), detail="zext",
                            extra={"bits": 8 if mn == "uxtb" else 16}))
        else:
            ops.append(M.Op("alu", dst=T, srcs=(a,), detail="other", extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in ("mul", "muls"):
        a, b = read(texts[1]), read(texts[2]) if len(texts) > 2 else read(texts[0])
        ops.append(M.Op("mulcheck", srcs=(a, b), detail=mn))
        ops.append(M.Op("alu", dst=T, srcs=(a, b), detail="mullo", extra={"bits": 32}))
        if mn == "muls":
            ops.append(M.Op("flags", srcs=(T,), extra={"partial": True}))
        write(texts[0], ops, T)
        return ops
    if mn in ("umull", "smull", "umlal", "smlal"):
        lo, hi, a, b = texts[0], texts[1], read(texts[2]), read(texts[3])
        ops.append(M.Op("mulcheck", srcs=(a, b), detail=mn))
        srcs = (a, b) if mn in ("umull", "smull") else (a, b, read(lo), read(hi))
        ops.append(M.Op("alu", dst=T, srcs=srcs[:2], detail="mullo" if mn == "umull" else "other",
                        extra={"bits": 32}))
        ops.append(M.Op("alu", dst=T1, srcs=srcs[:2], detail="mulhi" if mn == "umull" else "other",
                        extra={"bits": 32}))
        if mn in ("umlal", "smlal"):
            ops.append(M.Op("alu", dst=T, srcs=(T, srcs[2], srcs[3]), detail="other"))
            ops.append(M.Op("alu", dst=T1, srcs=(T1, srcs[2], srcs[3]), detail="other"))
        write(lo, ops, T)
        write(hi, ops, T1)
        return ops
    if mn in ("mla", "mls"):
        a, b, c = read(texts[1]), read(texts[2]), read(texts[3])
        ops.append(M.Op("mulcheck", srcs=(a, b), detail=mn))
        ops.append(M.Op("alu", dst=T, srcs=(a, b), detail="mullo", extra={"bits": 32}))
        ops.append(M.Op("alu", dst=T, srcs=(c, T) if mn == "mls" else (T, c),
                        detail="sub" if mn == "mls" else "add", extra={"bits": 32}))
        write(texts[0], ops, T)
        return ops
    if mn in ("udiv", "sdiv"):
        a, b = read(texts[1]), read(texts[2])
        ops.append(M.Op("div", dst=T, srcs=(a, b)))
        write(texts[0], ops, T)
        return ops
    if mn.startswith("v"):
        srcs = tuple(r for r in (reg(t) for t in texts[1:]) if r)
        if mn in ("vldr", "vstr"):
            addr, _ = memory(texts[1])
            if mn == "vldr":
                ops.append(M.Op("load", dst=reg(texts[0]), addr=addr, width=4))
            else:
                ops.append(M.Op("store", addr=addr, srcs=(reg(texts[0]),), width=4))
            return ops
        if mn == "vmrs":
            ops.append(M.Op("flags", srcs=()))
            return ops
        if mn.startswith("vcmp"):
            ops.append(M.Op("flags", srcs=tuple(r for r in (reg(t) for t in texts) if r)))
            return ops
        ops.append(M.Op("alu", dst=T, srcs=srcs, detail="other"))
        write(texts[0], ops, T)
        return ops

    m = re.fullmatch(r"(ldr|str)(b|h|sb|sh|d)?", mn)
    if m:
        load = mn.startswith("ld")
        pair = m[2] == "d"
        regs_ = texts[:2] if pair else texts[:1]
        rest = texts[2:] if pair else texts[1:]
        width = WIDTH[mn]
        if load and not rest[0].startswith("["):
            word = pool.get(rest[0].strip())
            if word is None:
                raise M.Refusal(f"unknown literal {line}")
            v = imm(word)
            if v is not None:
                write(regs_[0], ops, v & 0xFFFFFFFF)
            else:
                ops.append(M.Op("lea", dst=T, addr=M.Addr(symbol=word.split("+")[0].strip())))
                write(regs_[0], ops, T)
            return ops
        addr, pre = memory(rest[0])
        post = imm(rest[1]) if len(rest) > 1 else None
        base = addr.base
        if pre:
            ops.append(M.Op("alu", dst=base, srcs=(base, addr.disp), detail="add"))
            addr = M.Addr(base=base)
        for i, r in enumerate(regs_):
            a = M.Addr(base=addr.base, index=addr.index, scale=addr.scale, disp=addr.disp + 4 * i)
            if load:
                ops.append(M.Op("load", dst=T, addr=a, width=width,
                                extra={"bits": 8 * width} if width < 4 and "s" not in m[2] else {}))
                write(r, ops, T, conditional)
            else:
                ops.append(M.Op("store", addr=a, srcs=(read(r),), width=width))
        if post is not None:
            ops.append(M.Op("alu", dst=base, srcs=(base, post), detail="add"))
        return ops
    raise M.Refusal(f"unknown instruction {line}")


def loops(out):
    """The backend fills and copies storage with counted loops:
        str rV, [rD]; adds rD, #W; subs rC, #1; bne LABEL
        ldmia rS!, {rT}; stmia rD!, {rT}; subs rC, #1; bne LABEL
        ldrb rT, [rS]; strb rT, [rD]; adds rS, #1; adds rD, #1; subs rC, #1; bne LABEL
    Read as one block fill or copy, the store's extent is the count times
    its width, which per-iteration widening cannot see."""
    result = []
    i = 0
    while i < len(out):
        ins = out[i]
        left = re.fullmatch(r"lsls?\s+(r\d+),\s*(r\d+),\s*#(\d+)", M.strip_comment(ins.text, ("@",)).strip())
        right = (re.fullmatch(r"(lsrs?)\s+(r\d+),\s*(r\d+),\s*#(\d+)",
                              M.strip_comment(out[i + 1].text, ("@",)).strip())
                 if left and i + 1 < len(out) and not out[i + 1].label else None)
        if right and left[1] == right[2] == right[3] and left[3] == right[4]:
            # Shifting left and back right by K keeps the low bits: a
            # zero extension, which a later comparison may rely on.
            ops = [M.Op("alu", dst="%t0", srcs=(left[2],), detail="zext",
                        extra={"bits": 32 - int(left[3])}),
                   M.Op("mov", dst=left[1], srcs=("%t0",))]
            if right[1] == "lsrs":
                ops.append(M.Op("flags", srcs=(left[1], left[2]), extra={"partial": True}))
            result.append(M.Instruction(ins.text.strip() + "; " + out[i + 1].text.strip(), ops))
            i += 2
            continue
        # A literal pool can separate the loop header from its first
        # store. The decoder has omitted the data. Keep the jump and
        # both entry labels, and require the very next block as target.
        start = i
        if ins.label and i + 2 < len(out) and out[i+2].label:
            jump = out[i+1].ops
            if (len(jump) == 1 and jump[0].kind == "jump"
                    and jump[0].target == out[i+2].label):
                start += 2
        found = ins.label and block_loop(out, start, ins.label)
        if found:
            n, ops = found
            result.extend(out[i:start+1])
            body = out[start+1:start+1+n]
            result.append(M.Instruction("; ".join(x.text.strip() for x in body), ops))
            i = start + 1 + n
            continue
        result.append(ins)
        i += 1
    return result


def block_loop(out, i, label):
    body = []
    for x in out[i + 1:i + 8]:
        if x.label:
            return None
        body.append(M.strip_comment(x.text, ("@",)).strip())
        if body[-1].startswith("bne"):
            break
    else:
        return None
    if body[-1] != f"bne {label}" or len(body) < 4:
        return None
    cm = re.fullmatch(r"subs\s+(r\d+),\s*#1", body[-2])
    if not cm:
        return None
    counter = cm[1]
    inner = body[:-2]
    src = None
    value = None
    m = re.fullmatch(r"str(b|h)?\s+(r\d+),\s*\[(r\d+)\]", inner[0])
    if m and len(inner) == 2:
        width = {"b": 1, "h": 2}.get(m[1], 4)
        st = re.fullmatch(r"adds\s+(r\d+),\s*#(\d+)", inner[1])
        if not st or st[1] != m[3] or int(st[2]) != width:
            return None
        dst, value = m[3], m[2]
    elif len(inner) == 2:
        lm = re.fullmatch(r"ldmia\s+(r\d+)!,\s*\{(r\d+)\}", inner[0])
        sm = re.fullmatch(r"stmia\s+(r\d+)!,\s*\{(r\d+)\}", inner[1])
        if not lm or not sm or lm[2] != sm[2]:
            return None
        width, src, dst, value = 4, lm[1], sm[1], lm[2]
    elif len(inner) == 4:
        lm = re.fullmatch(r"ldr(b|h)?\s+(r\d+),\s*\[(r\d+)\]", inner[0])
        sm = re.fullmatch(r"str(b|h)?\s+(r\d+),\s*\[(r\d+)\]", inner[1])
        if not lm or not sm or lm[1] != sm[1] or lm[2] != sm[2]:
            return None
        width = {"b": 1, "h": 2}.get(lm[1], 4)
        src, dst, value = lm[3], sm[3], lm[2]
        steps = set()
        for t in inner[2:]:
            st = re.fullmatch(r"adds\s+(r\d+),\s*#(\d+)", t)
            if not st or int(st[2]) != width:
                return None
            steps.add(st[1])
        if steps != {src, dst}:
            return None
    else:
        return None
    if len({counter, dst, src or dst, value}) < (4 if src else 3):
        return None
    if src:
        ops = [M.Op("copy", srcs=(dst, src, counter), width=width),
               M.Op("alu", dst=src, srcs=(src, counter), detail="add", extra={"scale": width}),
               M.Op("set", dst=value, extra={"value": M.SEC})]
    else:
        ops = [M.Op("copy", srcs=(dst, dst, counter), width=width, extra={"fill": value})]
    ops += [M.Op("alu", dst=dst, srcs=(dst, counter), detail="add", extra={"scale": width}),
            M.Op("set", dst=counter, extra={"value": M.const(0)}),
            M.Op("flags", srcs=(counter,), extra={"cmp": (counter, 0, 32)})]
    return len(body), ops
