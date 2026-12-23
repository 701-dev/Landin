"""x86-64 (AT&T syntax, GNU as) for the machine secret-flow check."""
import re

if __package__:
    from . import machine as M
else:
    import machine as M

GPR = ("rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rbp", "rsp",
       *(f"r{i}" for i in range(8, 16)))
VEC = tuple(f"xmm{i}" for i in range(32))
ALIASES = {}
for _full, _d, _w, _b in (("rax", "eax", "ax", "al"), ("rbx", "ebx", "bx", "bl"),
                          ("rcx", "ecx", "cx", "cl"), ("rdx", "edx", "dx", "dl"),
                          ("rsi", "esi", "si", "sil"), ("rdi", "edi", "di", "dil"),
                          ("rbp", "ebp", "bp", "bpl"), ("rsp", "esp", "sp", "spl")):
    ALIASES.update({_full: (_full, 64), _d: (_full, 32), _w: (_full, 16), _b: (_full, 8)})
for _i in range(8, 16):
    ALIASES.update({f"r{_i}": (f"r{_i}", 64), f"r{_i}d": (f"r{_i}", 32),
                    f"r{_i}w": (f"r{_i}", 16), f"r{_i}b": (f"r{_i}", 8)})
ALIASES.update({"ah": ("rax", 8), "bh": ("rbx", 8), "ch": ("rcx", 8), "dh": ("rdx", 8)})
for _i in range(32):
    ALIASES.update({f"xmm{_i}": (f"xmm{_i}", 128), f"ymm{_i}": (f"xmm{_i}", 256),
                    f"zmm{_i}": (f"xmm{_i}", 512)})

ABI = M.ABI(
    registers=(*GPR, *VEC),
    args=("rdi", "rsi", "rdx", "rcx", "r8", "r9"),
    results=("rax", "rdx"),
    caller_saved=("rax", "rcx", "rdx", "rsi", "rdi", "r8", "r9", "r10", "r11", *VEC),
    sp="rsp",
    stack_bias=8,
    noreturn=frozenset({".Llandin_trap_report"}),
    status="r10",
    word=8,
)
CALLEE_SAVED = ("rbx", "rbp", "r12", "r13", "r14", "r15")
WINDOWS_ARGS = ("rcx", "rdx", "r8", "r9")

CONDITIONS = {
    "b": "ult", "c": "ult", "nae": "ult", "ae": "uge", "nc": "uge", "nb": "uge",
    "a": "ugt", "nbe": "ugt", "be": "ule", "na": "ule", "e": "eq", "z": "eq",
    "ne": "ne", "nz": "ne", "l": "slt", "nge": "slt", "ge": "sge", "nl": "sge",
    "g": "sgt", "nle": "sgt", "le": "sle", "ng": "sle", "s": "other", "ns": "other",
    "o": "other", "no": "other", "p": "other", "np": "other",
}
SUFFIX = {"b": 8, "w": 16, "l": 32, "q": 64}


class Target:
    ABI = ABI

    def __init__(self, target):
        self.target = target
        self.windows = target.startswith("windows-")
        self.c_routine = False      # set for an extern(c) routine's own entry

    # -- calling convention ------------------------------------------------
    def microsoft(self, call):
        """Whether the routine's own parameters follow the Microsoft x64
        convention: an extern(c) routine on Windows.  Landin's own calls,
        and every routine elsewhere, take the System V registers."""
        return self.windows and self.c_routine and not call

    def locations(self, params, word, call=False):
        out = []
        for i, _ in enumerate(params):
            if self.microsoft(call):
                # Four registers, then the stack past the 32-byte home area.
                out.append(("reg", WINDOWS_ARGS[i]) if i < 4 else ("stack", 32 + 8 * (i - 4)))
            else:
                out.append(("reg", ABI.args[i]) if i < 6 else ("stack", 8 * (i - 6)))
        return out

    def read_argument(self, machine, st, loc):
        if loc[0] == "reg":
            return st.regs[loc[1]]
        return machine.load(st, M.Instruction("<argument>", []), M.Addr(base="rsp", disp=loc[1]), 8)

    def entry(self, params, locations, values, word):
        regs = {r: M.PUB for r in CALLEE_SAVED + (("rdi", "rsi") if self.microsoft(False) else ())}
        regs["rsp"] = M.pointer("stack", 0)
        stack = {0: (8, M.PUB)}
        for loc, v in zip(locations, values):
            if loc[0] == "reg":
                regs[loc[1]] = v
            else:
                stack[8 + loc[1]] = (8, v)
        return regs, stack

    def result_registers(self, result, word):
        return ("rax",)

    def after_call(self, machine, st):
        pass

    def variable_latency(self, level):
        # Every x86-64 level's integer multiplies take operand-independent
        # time; division is refused separately.
        return frozenset()

    # -- the assembly file -------------------------------------------------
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
        if self.windows:
            end = re.search(r"^\s*\.seh_endproc$", rest, re.M)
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

    # -- instructions ------------------------------------------------------
    def decode(self, body, symbols):
        out = []
        for raw in body.splitlines():
            line = M.strip_comment(raw, ("#",)).strip()
            if not line:
                continue
            m = re.fullmatch(r"([\w.$]+):", line)
            if m:
                out.append(M.Instruction(line, [], label=m[1]))
                continue
            if line.startswith("."):
                continue            # directives, including data after a trap call
            out.append(M.Instruction(raw, decode(line)))
        return out


def for_target(target):
    return Target(target)


# ---------------------------------------------------------------------------

def reg(text):
    text = text.strip()
    if not text.startswith("%"):
        return None
    name = text[1:]
    if name not in ALIASES:
        raise M.Refusal(f"unknown register {text}")
    return ALIASES[name]


MEM = re.compile(r"^(?P<disp>[^(]*)\((?P<base>%\w+)?(?:,\s*(?P<index>%\w+)(?:,\s*(?P<scale>\d+))?)?\)$")


def operand(text):
    """('reg', name, bits) | ('imm', n) | ('mem', Addr) | ('label', name)."""
    text = text.strip()
    if text.startswith("$"):
        try:
            return ("imm", int(text[1:], 0))
        except ValueError:
            return ("imm_sym", text[1:])
    if text.startswith("%"):
        name, bits = reg(text)
        return ("reg", name, bits)
    m = MEM.match(text)
    if m:
        disp = m["disp"].strip()
        symbol = None
        value = 0
        if disp:
            try:
                value = int(disp, 0)
            except ValueError:
                # sym, sym+N or a constant expression
                sm = re.fullmatch(r"([\w.$]+)(?:([+-])(\d+))?", disp)
                if not sm:
                    try:
                        value = int(eval(disp, {"__builtins__": {}}))  # e.g. 8*2
                    except Exception:
                        raise M.Refusal(f"unknown displacement {disp}")
                else:
                    symbol = sm[1]
                    value = int(sm[3] or 0) * (-1 if sm[2] == "-" else 1)
        base = reg(m["base"])[0] if m["base"] else None
        index = reg(m["index"])[0] if m["index"] else None
        if base == "rip":
            base = None
        return ("mem", M.Addr(base=base, index=index, scale=int(m["scale"] or 1),
                              disp=value, symbol=symbol))
    if re.fullmatch(r"[\w.$]+", text):
        return ("label", text)
    raise M.Refusal(f"unknown operand {text}")


ALIASES["rip"] = ("rip", 64)


def src_value(op, ops, bits, tmp):
    """Read operand OP into a register name or int, appending loads to OPS."""
    if op[0] == "imm":
        return op[1]
    if op[0] == "imm_sym":
        ops.append(M.Op("lea", dst=tmp, addr=M.Addr(symbol=op[1])))
        return tmp
    if op[0] == "reg":
        if op[2] == 8 and op[1] in GPR:
            return op[1] + ":8"
        return op[1]
    if op[0] == "mem":
        ops.append(M.Op("load", dst=tmp, addr=op[1], width=bits // 8))
        return tmp
    raise M.Refusal(f"cannot read {op}")


def write_dst(op, ops, value_reg, bits):
    """Write VALUE_REG to operand OP with x86's partial-register rules."""
    if op[0] == "reg":
        name, rbits = op[1], op[2]
        if rbits >= 32 and name in GPR:
            ops.append(M.Op("mov", dst=name, srcs=(value_reg,), width=rbits,
                            extra={"bits": rbits} if rbits == 32 else {}))
        elif name.startswith("xmm"):
            ops.append(M.Op("mov", dst=name, srcs=(value_reg,)))
        else:
            ops.append(M.Op("merge", dst=name, srcs=(value_reg,), extra={"bits": rbits}))
            if rbits == 8:
                ops.append(M.Op("mov", dst=name + ":8", srcs=(value_reg,), extra={"bits": 8}))
    elif op[0] == "mem":
        ops.append(M.Op("store", addr=op[1], srcs=(value_reg,), width=bits // 8))
    else:
        raise M.Refusal(f"cannot write {op}")


def mnemonic_width(mn, operands):
    for o in operands:
        if o[0] == "reg" and o[1] in GPR:
            return o[2]
    if mn[-1] in SUFFIX:
        return SUFFIX[mn[-1]]
    return 64


ALU = {"add": "add", "sub": "sub", "and": "and", "or": "or", "xor": "xor",
       "adc": "adc", "sbb": "sbb", "shl": "shl", "sal": "shl", "shr": "shr", "sar": "sar",
       "rol": "rol", "ror": "ror", "imul": "mul"}


def decode(line):
    parts = line.split(None, 1)
    mn = parts[0]
    rest = parts[1] if len(parts) > 1 else ""
    if mn == "rep":
        return rep(rest.strip())
    texts = M.split_operands(rest)
    ops = []
    T = "%t0"

    def base(mn):
        for stem in ("movabs", "movzb", "movzw", "movsb", "movsw", "movsl", "movs", "movz",
                     "lea", "push", "pop", "cmov", "set", "test", "cmp", "not", "neg",
                     "inc", "dec", "mul", "imul", "div", "idiv", *ALU, "mov", "xchg", "bswap"):
            if mn.startswith(stem):
                return stem, mn[len(stem):]
        return mn, ""

    if mn in ("ret", "retq"):
        return [M.Op("ret")]
    if mn in ("ud2", "hlt", "int3"):
        return [M.Op("trap")]
    if mn in ("cld", "nop", "vzeroupper", "endbr64", "pause"):
        return [M.Op("nop")]
    if mn == "jmp":
        o = operand(texts[0]) if not texts[0].startswith("*") else ("ind",)
        if o[0] != "label":
            return [M.Op("ijump")]
        return [M.Op("jump", target=o[1])]
    if mn.startswith("j") and mn[1:] in CONDITIONS:
        return [M.Op("cbranch", cond=CONDITIONS[mn[1:]], target=texts[0])]
    if mn in ("call", "callq"):
        if texts[0].startswith("*"):
            return [M.Op("icall")]
        if texts[0] in ABI.noreturn:
            return [M.Op("noreturn")]
        return [M.Op("call", target=texts[0])]
    if mn in ("cqto", "cqo", "cltd", "cdq"):
        return [M.Op("alu", dst="rdx", srcs=("rax",), detail="sext")]
    if mn in ("cltq", "cdqe"):
        return [M.Op("alu", dst="rax", srcs=("rax",), detail="sext")]

    operands = [operand(t) for t in texts]
    # Branches and calls handled above may name labels. In a data operand
    # a bare symbol denotes absolute memory, which we do not model.
    if any(o[0] == "label" for o in operands):
        raise M.Refusal(f"unsupported bare memory operand in {line}")
    stem, suffix = base(mn)
    bits = mnemonic_width(mn, operands)

    if mn == "sha256rnds2":
        if len(operands) != 3 or any(o[0] != "reg" for o in operands):
            raise M.Refusal(line)
        return [M.Op("alu", dst=operands[-1][1],
                     srcs=tuple(o[1] for o in operands), detail="vector")]
    if mn == "palignr":
        if len(operands) != 3 or operands[0][0] != "imm":
            raise M.Refusal(line)
        operands = operands[1:]
    if mn in ("palignr", "paddd", "sha256msg1", "sha256msg2", "aesenc", "aesenclast", "pshufb", "pclmulqdq"):
        source, dest = operands[-2:]
        if source[0] != "reg" or dest[0] != "reg":
            raise M.Refusal(line)
        return [M.Op("alu", dst=dest[1], srcs=(dest[1], source[1]), detail="vector")]

    # Vector moves and the few vector operations a fill uses.
    if mn in ("vmovdqu", "movdqu", "vmovupd", "movupd", "vmovdqa", "movdqa", "vmovups",
              "movups", "vmovaps", "movaps", "vmovd", "movd", "vmovq"):
        s, d = operands
        width = {"vmovd": 4, "movd": 4, "vmovq": 8}.get(mn)
        if width is None:
            width = 32 if any(o[0] == "reg" and o[2] == 256 for o in operands) else 16
        if s[0] == "mem":
            ops.append(M.Op("load", dst=d[1], addr=s[1], width=width))
        elif d[0] == "mem":
            ops.append(M.Op("store", addr=d[1], srcs=(s[1],), width=width))
        else:
            ops.append(M.Op("mov", dst=d[1], srcs=(s[1],)))
        return ops
    if mn in ("vpbroadcastb", "punpcklbw", "pshuflw", "pshufd", "vpbroadcastd",
              "vpbroadcastq", "pxor", "vpxor", "punpcklqdq", "vinserti128"):
        d = operands[-1]
        # PXOR reads its destination. VPXOR has two explicit sources,
        # independent of the destination. A memory source never cancels.
        if mn in ("pxor", "vpxor"):
            a, b = operands if mn == "pxor" else operands[:-1]
            if a[0] == "reg" and a == b:
                return [M.Op("set", dst=d[1], extra={"value": M.const(0)})]
        # VINSERTI128 still inserts only a 128-bit memory operand.
        source_bits = d[2] if mn == "vpxor" else 128
        srcs = []
        for o in operands[:-1]:
            if o[0] in ("reg", "mem"):
                srcs.append(src_value(o, ops, source_bits, T))
        ops.append(M.Op("alu", dst=d[1], srcs=tuple(srcs + ([d[1]] if mn.startswith("p") else [])),
                        detail="vector"))
        return ops

    if stem in ("mov", "movabs"):
        s, d = operands
        if s[0] == "mem":
            if d[0] != "reg":
                raise M.Refusal(line)
            ops.append(M.Op("load", dst=T, addr=s[1], width=bits // 8))
            write_dst(d, ops, T, bits)
        else:
            v = src_value(s, ops, bits, T)
            write_dst(d, ops, v, bits)
        return ops
    if stem in ("movzb", "movzw", "movz", "movsb", "movsw", "movsl", "movs"):
        s, d = operands
        sbits = {"movzb": 8, "movsb": 8, "movzw": 16, "movsw": 16, "movsl": 32}.get(stem)
        if sbits is None:
            sbits = s[2] if s[0] == "reg" else 8
        v = src_value(s, ops, sbits, T)
        if stem.startswith("movz"):
            ops.append(M.Op("alu", dst=T, srcs=(v,), detail="zext", extra={"bits": sbits}))
        else:
            ops.append(M.Op("alu", dst=T, srcs=(v,), detail="sext"))
        write_dst(d, ops, T, d[2])
        return ops
    if stem == "lea":
        s, d = operands
        ops.append(M.Op("lea", dst=T, addr=s[1]))
        write_dst(d, ops, T, d[2])
        return ops
    if stem == "push":
        v = src_value(operands[0], ops, 64, T)
        ops.append(M.Op("alu", dst="rsp", srcs=("rsp", -8), detail="add"))
        ops.append(M.Op("store", addr=M.Addr(base="rsp"), srcs=(v,), width=8))
        return ops
    if stem == "pop":
        ops.append(M.Op("load", dst=T, addr=M.Addr(base="rsp"), width=8))
        ops.append(M.Op("alu", dst="rsp", srcs=("rsp", 8), detail="add"))
        write_dst(operands[0], ops, T, 64)
        return ops
    if stem in ("cmp", "test"):
        s, d = operands
        a = src_value(d, ops, bits, T)
        b = src_value(s, ops, bits, "%t1")
        if stem == "test" and a == b:
            ops.append(M.Op("flags", srcs=(a,), extra={"cmp": (a, 0, bits)}))
        elif stem == "test":
            ops.append(M.Op("flags", srcs=(a, b)))
        else:
            ops.append(M.Op("flags", srcs=(a, b), extra={"cmp": (a, b, bits)}))
        return ops
    if stem == "set":
        cond = suffix
        if cond not in CONDITIONS:
            raise M.Refusal(line)
        ops.append(M.Op("select", dst=T, srcs=(), extra={"bool": True}))
        write_dst(operands[0], ops, T, 8)
        return ops
    if stem == "cmov":
        s, d = operands
        v = src_value(s, ops, bits, T)
        ops.append(M.Op("select", dst="%t1", srcs=(v, d[1])))
        write_dst(d, ops, "%t1", bits)
        return ops
    if stem in ("not", "neg", "inc", "dec", "bswap"):
        d = operands[0]
        v = src_value(d, ops, bits, T)
        kind = {"neg": "neg", "inc": "add", "dec": "add"}.get(stem, "other")
        srcs = (v, 1) if stem == "inc" else (v, -1) if stem == "dec" else (v,)
        ops.append(M.Op("alu", dst="%t1", srcs=srcs, detail=kind, extra={"bits": bits}))
        if stem in ("inc", "dec"):
            ops.append(M.Op("flags", srcs=("%t1",), extra={"partial": True}))   # CF kept
        elif stem != "not" and stem != "bswap":
            ops.append(M.Op("flags", srcs=("%t1",)))
        write_dst(d, ops, "%t1", bits)
        return ops
    if mn == "mulxq":
        # AT&T order is source, low, high. Both products read the
        # original rdx and source, even if a destination aliases one.
        # Unlike mul, this instruction leaves flags unchanged.
        source, low, high = operands
        v = src_value(source, ops, 64, T)
        ops.append(M.Op("mulcheck", srcs=("rdx", v), detail=mn))
        for dst, part in (("%t1", "mullo"), ("%t2", "mulhi")):
            ops.append(M.Op("alu", dst=dst, srcs=("rdx", v), detail=part, extra={"bits": 64}))
        write_dst(low, ops, "%t1", 64)
        write_dst(high, ops, "%t2", 64)
        return ops
    if stem in ("mul", "imul") and len(operands) == 1:
        # rdx:rax = rax * src
        v = src_value(operands[0], ops, bits, T)
        ops.append(M.Op("mulcheck", srcs=("rax", v), detail=mn))
        if stem == "mul":
            ops.append(M.Op("alu", dst="%t1", srcs=("rax", v), detail="mullo", extra={"bits": bits}))
            ops.append(M.Op("alu", dst="%t2", srcs=("rax", v), detail="mulhi", extra={"bits": bits}))
        else:
            ops.append(M.Op("alu", dst="%t1", srcs=("rax", v), detail="other"))
            ops.append(M.Op("mov", dst="%t2", srcs=("%t1",)))
        ops.append(M.Op("mov", dst="rax", srcs=("%t1",)))
        ops.append(M.Op("mov", dst="rdx", srcs=("%t2",)))
        ops.append(M.Op("flags", srcs=("%t1",)))
        return ops
    if stem in ("div", "idiv"):
        v = src_value(operands[0], ops, bits, T)
        ops.append(M.Op("div", dst=("rax", "rdx"), srcs=("rax", "rdx", v)))
        return ops
    if stem == "imul" and len(operands) == 3:
        imm, s, d = operands
        v = src_value(s, ops, bits, T)
        ops.append(M.Op("mulcheck", srcs=(v,), detail=mn))
        ops.append(M.Op("alu", dst="%t1", srcs=(v, imm[1]), detail="mul", extra={"bits": bits}))
        ops.append(M.Op("flags", srcs=("%t1",)))
        write_dst(d, ops, "%t1", bits)
        return ops
    if mn in ("shlx", "shrx", "sarx", "rorx"):
        cnt, s, d = operands
        c = src_value(cnt, ops, bits, "%t1")
        v = src_value(s, ops, bits, T)
        kind = {"shlx": "shl", "shrx": "shr", "sarx": "sar", "rorx": "ror"}[mn]
        ops.append(M.Op("alu", dst="%t2", srcs=(v, c), detail=kind, extra={"bits": bits}))
        write_dst(d, ops, "%t2", bits)
        return ops
    if stem in ALU:
        kind = ALU[stem]
        if len(operands) == 1 and kind in ("shl", "shr", "sar", "rol", "ror"):
            operands = [("imm", 1), operands[0]]
        s, d = operands
        if kind == "or" and s == ("imm", 0) and d[0] == "mem" and d[1].base == "rsp" \
                and not d[1].index and not d[1].symbol:
            return [M.Op("nop")]        # a stack probe touches a page
        if kind == "xor" and s == d and d[0] == "reg":
            ops.append(M.Op("set", dst="%t1", extra={"value": M.const(0)}))
            write_dst(d, ops, "%t1", bits)
            ops.append(M.Op("flags", srcs=("%t1",)))
            return ops
        if kind in ("shl", "shr", "sar", "rol", "ror") and s[0] == "reg":
            cnt = src_value(s, ops, 8, "%t2")          # %cl
            dv = src_value(d, ops, bits, T)
            ops.append(M.Op("alu", dst="%t1", srcs=(dv, cnt), detail=kind, extra={"bits": bits}))
        else:
            sv = src_value(s, ops, bits, "%t2")
            dv = src_value(d, ops, bits, T)
            if kind == "mul":
                ops.append(M.Op("mulcheck", srcs=(dv, sv), detail=mn))
            srcs = (dv, sv)
            if kind == "sbb" and s == d and d[0] == "reg":
                srcs = (0, 0)       # R - R - CF: minus the carry, whatever R holds
            if kind in ("adc", "sbb"):
                ops.append(M.Op("alu", dst="%t1", srcs=srcs, detail="other",
                                extra={"bits": bits, "carry": True}))
                ops.append(M.Op("flags_merge", srcs=("%t1",)))
                write_dst(d, ops, "%t1", bits)
                return ops
            ops.append(M.Op("alu", dst="%t1", srcs=srcs, detail=kind, extra={"bits": bits}))
        if kind in ("sub",) and not isinstance(srcs_last(ops), type(None)):
            pass
        ops.append(M.Op("flags", srcs=("%t1",)))
        write_dst(d, ops, "%t1", bits)
        return ops
    if stem == "xchg":
        a, b = operands
        va = src_value(a, ops, bits, T)
        vb = src_value(b, ops, bits, "%t1")
        ops.append(M.Op("mov", dst="%t2", srcs=(va,)))
        write_dst(a, ops, vb, bits)
        write_dst(b, ops, "%t2", bits)
        return ops
    raise M.Refusal(f"unknown instruction {line}")


def srcs_last(ops):
    return None


def rep(text):
    m = re.fullmatch(r"(movs|stos)([bwlq])", text)
    if not m:
        raise M.Refusal(f"unknown rep form {text}")
    width = SUFFIX[m[2]] // 8
    ops = []
    if m[1] == "movs":
        ops.append(M.Op("copy", srcs=("rdi", "rsi", "rcx"), width=width))
        ops.append(M.Op("alu", dst="rsi", srcs=("rsi", "rcx"), detail="add", extra={"scale": width}))
    else:
        ops.append(M.Op("copy", srcs=("rdi", "rdi", "rcx"), width=width, extra={"fill": "rax"}))
    ops.append(M.Op("alu", dst="rdi", srcs=("rdi", "rcx"), detail="add", extra={"scale": width}))
    ops.append(M.Op("set", dst="rcx", extra={"value": M.const(0)}))
    return ops
