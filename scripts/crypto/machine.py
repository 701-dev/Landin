"""Secret flow over emitted machine code: the abstract machine every ISA shares.

An ISA decoder turns each instruction into the operations below. The
interpreter follows them over the routine's control flow until nothing
changes, with a value per register, per flag set and per memory cell:

- whether it may hold a secret;
- which memory region it may point into, at which offsets;
- the range of public numbers it may hold, so that an index bounds the
  stack bytes a store can reach.

Secrets come from the routine's contract: its secret scalar arguments and
the contents of the memory its pointer arguments reach. A secret may not
decide a branch, form an address, feed a division, give a shift count,
reach a call outside its contract or feed a multiply the level lists as
variable-latency. Anything the decoder does not know stops the check.
"""
import bisect
from dataclasses import dataclass, field
import re

INF = float("inf")
TOP = (-INF, INF)


class Refusal(ValueError):
    """The code cannot be checked: an unknown instruction, callee or store."""


# ---------------------------------------------------------------------------
# Values

@dataclass(frozen=True)
class V:
    sec: bool = False
    ptrs: frozenset = frozenset()      # (region, lo, hi)
    num: tuple | None = None           # interval of a public number
    origin: tuple | None = None        # (cell, stamp) it was loaded from
    same: object = None                # mark shared by values proved equal: N, or (N, K) for N shifted left by K

    def __repr__(self):
        parts = ["S" if self.sec else ""]
        parts += [f"{r}+[{lo},{hi}]" for r, lo, hi in sorted(self.ptrs, key=str)]
        if self.num is not None:
            parts.append(f"#[{self.num[0]},{self.num[1]}]")
        if self.same is not None:
            parts.append(f"={self.same}")
        return "<" + " ".join(p for p in parts if p) + ">"


SEC = V(sec=True, num=TOP)
PUB = V(num=TOP)
NOTHING = V()


def const(n):
    return V(num=(n, n))


def pointer(region, offset=0):
    return V(ptrs=frozenset({(region, offset, offset)}))


def public(v):
    return not v.sec


def _merge_ptrs(a, b):
    out = {}
    for region, lo, hi in (*a, *b):
        if region in out:
            olo, ohi = out[region]
            out[region] = (min(lo, olo), max(hi, ohi))
        else:
            out[region] = (lo, hi)
    return frozenset((r, lo, hi) for r, (lo, hi) in out.items())


NULL = ("null", 0, 0)


def join(a, b):
    if a is b or a == b:
        return a
    if a == NOTHING:
        return b
    if b == NOTHING:
        return a
    # Zero where the other path holds an address is the null data pointer
    # of an empty slice: no access within bounds goes through it.
    if a.ptrs and not b.ptrs and b.num == (0, 0) and not b.sec:
        b = V(ptrs=frozenset({NULL}))
    elif b.ptrs and not a.ptrs and a.num == (0, 0) and not a.sec:
        a = V(ptrs=frozenset({NULL}))
    num = a.num if b.num is None else b.num if a.num is None else (
        min(a.num[0], b.num[0]), max(a.num[1], b.num[1]))
    return V(a.sec or b.sec, _merge_ptrs(a.ptrs, b.ptrs), num,
             a.origin if a.origin == b.origin else None,
             a.same if a.same == b.same else None)


def _up(x, thresholds):
    for t in thresholds:
        if t >= x:
            return t
    return INF


def _down(x, thresholds):
    for t in reversed(thresholds):
        if t <= x:
            return t
    return -INF


def widen(old, new, thresholds=()):
    """Join, moving any bound that grew to the next constant of the routine
    (a loop's limit, usually), then to infinity."""
    j = join(old, new)
    if j == old:
        return old
    num = j.num
    if old.num is not None and num is not None:
        num = (old.num[0] if num[0] >= old.num[0] else _down(num[0], thresholds),
               old.num[1] if num[1] <= old.num[1] else _up(num[1], thresholds))
    ptrs = []
    olds = {r: (lo, hi) for r, lo, hi in old.ptrs}
    for r, lo, hi in j.ptrs:
        if r in olds:
            olo, ohi = olds[r]
            lo = olo if lo >= olo else -INF
            hi = ohi if hi <= ohi else INF
        ptrs.append((r, lo, hi))
    return V(j.sec, frozenset(ptrs), num, j.origin)


def taint(*values):
    """A result of arithmetic with no address or range of its own."""
    return V(sec=any(v.sec for v in values), num=TOP)


def _iv(fn, a, b):
    if a is None or b is None:
        return None
    try:
        values = [fn(x, y) for x in a for y in b]
    except (OverflowError, ValueError, ZeroDivisionError):
        return TOP
    values = [v for v in values if v == v]          # drop nan from inf - inf
    if len(values) < 4:
        return TOP
    return (min(values), max(values))


def add(a, b):
    sec = a.sec or b.sec
    ptrs = set()
    for x, y in ((a, b), (b, a)):
        if x.ptrs and y.num is not None:
            ptrs.update((r, lo + y.num[0], hi + y.num[1]) for r, lo, hi in x.ptrs)
    num = _iv(lambda x, y: x + y, a.num, b.num)
    if a.ptrs and b.ptrs:
        num = TOP
    return V(sec, _merge_ptrs(frozenset(ptrs), frozenset()), num)


def neg(a):
    num = None if a.num is None else (-a.num[1], -a.num[0])
    return V(a.sec, frozenset(), num if not a.ptrs else TOP)


def sub(a, b):
    sec = a.sec or b.sec
    ptrs = frozenset()
    if a.ptrs and b.num is not None:
        ptrs = frozenset((r, lo - b.num[1], hi - b.num[0]) for r, lo, hi in a.ptrs)
    num = _iv(lambda x, y: x - y, a.num, b.num)
    if b.ptrs:
        num = TOP
    return V(sec, ptrs, num)


def scale(a, k):
    num = _iv(lambda x, y: x * y, a.num, (k, k))
    if a.ptrs:
        num = TOP
    return V(a.sec, frozenset(), num)


def truncate(v, bits):
    """The value seen in BITS bits, unsigned."""
    if v.num is None or v.ptrs:
        return v
    lo, hi = v.num
    if lo >= 0 and hi < 2 ** bits:
        return v
    if lo == hi and abs(lo) < INF:
        # One value keeps being one: the register holds it modulo 2**BITS.
        n = int(lo) % 2 ** bits
        return V(v.sec, v.ptrs, (n, n), v.origin)
    return V(v.sec, v.ptrs, (0, 2 ** bits - 1), v.origin)


def masked(a, m):
    """A and M for a non-negative constant M. A secret keeps its range too:
    the range is a fact about the code, the same for every secret."""
    hi = m
    if a.num is not None and not a.ptrs and a.num[0] >= 0:
        hi = min(m, a.num[1])
    return V(a.sec, num=(0, hi))


def decided(cond, a, b):
    """Whether A COND B holds for every value the ranges allow: True,
    False, or None when the ranges leave it open."""
    if a.ptrs or b.ptrs or a.num is None or b.num is None:
        return None
    (alo, ahi), (blo, bhi) = a.num, b.num
    unsigned = cond.startswith("u")
    if unsigned and (alo < 0 or blo < 0):
        return None
    c = cond[1:] if cond[0] in "us" else cond
    if c == "lt":
        return True if ahi < blo else False if alo >= bhi else None
    if c == "le":
        return True if ahi <= blo else False if alo > bhi else None
    if c == "gt":
        return True if alo > bhi else False if ahi <= blo else None
    if c == "ge":
        return True if alo >= bhi else False if ahi < blo else None
    if cond in ("eq", "ne") and a.same is not None and a.same == b.same:
        return cond == "eq"
    if cond == "eq":
        return True if alo == ahi == blo == bhi else False if ahi < blo or bhi < alo else None
    if cond == "ne":
        return False if alo == ahi == blo == bhi else True if ahi < blo or bhi < alo else None
    return None


def refine(v, lo, hi):
    if v.sec or v.ptrs or v.num is None:
        return v
    nlo, nhi = max(v.num[0], lo), min(v.num[1], hi)
    if nlo > nhi:
        return V(num=None)          # an impossible path
    return V(False, frozenset(), (nlo, nhi), v.origin)


# ---------------------------------------------------------------------------
# Memory

@dataclass
class Region:
    """What a pointer at entry reaches. LAYOUT gives an untouched cell."""
    name: str
    layout: object                      # (offset, width) -> V
    writable: bool = True
    extent: int | None = None
    kept: tuple = ()                    # (lo, end) byte ranges no secret may reach


class Memory:
    """Disjoint cells (lo, hi_exclusive, V) of one region, sorted.

    A gap holds what the region's layout gives. Adjacent cells with one
    value merge, which loses nothing: a load joins every cell it overlaps.
    """

    def __init__(self, cells=None, smear=None):
        self.cells = list(cells or [])
        self.smear = smear if smear is not None else NOTHING   # written anywhere

    def copy(self):
        return Memory(self.cells, self.smear)

    def __eq__(self, other):
        return self.cells == other.cells and self.smear == other.smear

    def _span(self, lo, hi):
        """Cells overlapping [lo, hi) and the gaps between them."""
        found, gaps, at = [], [], lo
        for c in self.cells:
            if c[1] <= lo:
                continue
            if c[0] >= hi:
                break
            if c[0] > at:
                gaps.append((at, c[0]))
            found.append(c)
            at = max(at, c[1])
        if at < hi:
            gaps.append((at, hi))
        return found, gaps

    def pieces(self, region, lo, n, word=8):
        """[lo, lo+n) as (start, end, value) pieces in order; an untouched
        gap is read from the region's layout a word at a time."""
        found, gaps = self._span(lo, lo + n)
        out = [(max(c[0], lo), min(c[1], lo + n), join(c[2], self.smear)) for c in found]
        for g0, g1 in gaps:
            at = g0
            while at < g1:
                end = min(g1, (at // word + 1) * word)
                out.append((at, end, join(region.layout(at, at, end - at), self.smear)))
                at = end
        return sorted(out, key=lambda p: p[0])

    def load(self, region, lo, hi, width):
        end = hi + width
        if lo == -INF or end == INF:
            out = join(region.layout(lo, hi, width), self.smear)
            for c in self.cells:
                out = join(out, c[2])
            return out
        found, gaps = self._span(lo, end)
        out = self.smear
        for c in found:
            out = join(out, c[2])
        for g0, g1 in gaps:
            out = join(out, region.layout(g0, g0, g1 - g0) if lo == hi else region.layout(lo, hi, width))
        if out.same is not None and not (lo == hi and not gaps and len(found) == 1
                                         and found[0][0] == lo and found[0][1] == end):
            out = V(out.sec, out.ptrs, out.num, out.origin)   # only a whole cell is its value
        return out

    def store(self, lo, hi, width, value, region=None, weak=False):
        end = hi + width
        if lo == -INF or end == INF:
            if region is None or region.name == "stack":
                raise Refusal("store at an unbounded offset")
            # Anywhere in a parameter's object: every cell may hold it.
            self.smear = join(self.smear, value)
            self.cells = [(a, b, join(v, value)) for a, b, v in self.cells]
            self._coalesce()
            return
        lo, end = int(lo), int(end)
        if lo == hi and not weak:
            # Replace the bytes [lo, end) in place: the cells are sorted
            # and disjoint, so only the ones overlapping it change.
            cells = self.cells = list(self.cells)      # copies share the old list
            i = bisect.bisect_right(cells, lo, key=lambda c: c[1])
            j = i
            new = []
            while j < len(cells) and cells[j][0] < end:
                c = cells[j]
                if c[0] < lo:
                    new.append((c[0], lo, c[2]))
                j += 1
            new.append((lo, end, value))
            if j > i and cells[j - 1][1] > end:
                new.append((end, cells[j - 1][1], cells[j - 1][2]))
            cells[i:j] = new
            self._coalesce(max(i - 1, 0), i + len(new) + 1)
            return
        else:
            out = []
            for c in self.cells:
                if c[1] <= lo or c[0] >= end:
                    out.append(c)
                    continue
                if c[0] < lo:
                    out.append((c[0], lo, c[2]))
                out.append((max(c[0], lo), min(c[1], end), join(c[2], value)))
                if c[1] > end:
                    out.append((end, c[1], c[2]))
            _, gaps = self._span(lo, end)
            for g0, g1 in gaps:
                base = region.layout(g0, g0, g1 - g0) if region is not None else SEC
                out.append((g0, g1, join(base, value)))
            self.cells = sorted(out, key=lambda c: c[0])
        self._coalesce()

    def _coalesce(self, start=None, stop=None):
        if start is not None:
            # Only cells in [start, stop) changed: merge around them.
            cells = self.cells
            k = max(start, 1)
            while k < min(stop, len(cells)):
                a, b = cells[k - 1], cells[k]
                if a[1] == b[0] and a[2] == b[2]:
                    cells[k - 1:k + 1] = [(a[0], b[1], a[2])]
                    stop -= 1
                else:
                    k += 1
            return
        out = []
        for c in self.cells:
            if out and out[-1][1] == c[0] and out[-1][2] == c[2]:
                out[-1] = (out[-1][0], c[1], c[2])
            else:
                out.append(c)
        self.cells = out

    def exact(self, off, width):
        for i, c in enumerate(self.cells):
            if c[0] == off and c[1] == off + width:
                return i
        return None

    def joined(self, other, region, fn=join):
        out = Memory(smear=fn(self.smear, other.smear))
        if self.cells == other.cells and out.smear == self.smear:
            out.cells = list(self.cells)
            return out
        # Walk both sorted, disjoint cell lists once. A byte only one side
        # wrote joins that side's cell with what the region holds there.
        a_cells, b_cells, res = self.cells, other.cells, out.cells
        i = j = 0
        x = -INF
        while True:
            while i < len(a_cells) and a_cells[i][1] <= x:
                i += 1
            while j < len(b_cells) and b_cells[j][1] <= x:
                j += 1
            a = a_cells[i] if i < len(a_cells) else None
            b = b_cells[j] if j < len(b_cells) else None
            if a is None and b is None:
                break
            if a is not None and a == b and a[0] >= x:
                res.append(a)
                x = a[1]
                continue
            sa = max(a[0], x) if a is not None else INF
            sb = max(b[0], x) if b is not None else INF
            lo = min(sa, sb)
            if sa == sb:
                hi = min(a[1], b[1])
                v = fn(a[2], b[2])
            elif sa < sb:
                hi = min(a[1], sb)
                v = fn(a[2], region.layout(lo, lo, hi - lo))
            else:
                hi = min(b[1], sa)
                v = fn(region.layout(lo, lo, hi - lo), b[2])
            res.append((lo, hi, v))
            x = hi
        out._coalesce()
        return out


# ---------------------------------------------------------------------------
# Operations an ISA decoder produces

@dataclass(frozen=True)
class Addr:
    base: str | None = None
    index: str | None = None
    scale: int = 1
    disp: int = 0
    symbol: str | None = None


@dataclass
class Op:
    kind: str
    dst: object = None
    srcs: tuple = ()
    width: int = 0
    addr: Addr | None = None
    cond: str | None = None
    target: str | None = None
    detail: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class Instruction:
    text: str
    ops: list
    label: str | None = None


# ---------------------------------------------------------------------------
# Control flow

@dataclass
class Block:
    name: str
    instructions: list
    successors: list            # (label, condition or None, taken)


def blocks_of(instructions):
    """Split decoded instructions at labels and transfers."""
    out = []
    current = Block("<entry>", [], [])
    order = []

    def close(nxt):
        nonlocal current
        out.append(current)
        order.append(current.name)
        current = Block(nxt, [], [])

    for ins in instructions:
        if ins.label is not None:
            if current.instructions or current.name != "<entry>" or out:
                last = current.instructions[-1].ops[-1] if current.instructions and current.instructions[-1].ops else None
                dead = current.name.startswith("<dead") and not current.instructions
                if not dead and not (last and last.kind in ("jump", "ret", "trap", "noreturn")):
                    current.successors.append((ins.label, None, None))
                close(ins.label)
            else:
                current.name = ins.label
            continue
        current.instructions.append(ins)
        kinds = [op.kind for op in ins.ops]
        if any(k in ("jump", "ret", "trap", "noreturn", "cbranch", "branch_regs", "ijump") for k in kinds):
            for op in ins.ops:
                if op.kind in ("cbranch", "branch_regs"):
                    current.successors.append((op.target, op, True))
                    current.successors.append((None, op, False))
                elif op.kind == "jump":
                    current.successors.append((op.target, None, None))
            if kinds[-1] in ("cbranch", "branch_regs"):
                close(f"<fall {len(out)}>")
                # fallthrough edge recorded as None target -> resolved below
            elif kinds[-1] in ("jump", "ret", "trap", "noreturn", "ijump"):
                close(f"<dead {len(out)}>")
    out.append(current)
    names = [b.name for b in out]
    resolved = []
    for i, b in enumerate(out):
        succ = []
        for target, op, taken in b.successors:
            if target is None:
                target = names[i + 1] if i + 1 < len(out) else None
                if target is None:
                    raise Refusal(f"{b.name}: falls off the end")
            succ.append((target, op, taken))
        b.successors = succ
        resolved.append(b)
    return {b.name: b for b in resolved}, names[0]


# ---------------------------------------------------------------------------
# State and interpretation

@dataclass
class Finding:
    where: str
    what: str

    def __str__(self):
        return f"{self.what}: {self.where}"


class State:
    def __init__(self, regs, mems, flags, flagcmp=None, carry=None, nzonly=False):
        self.regs = regs            # name -> V
        self.mems = mems            # region -> Memory
        self.flags = flags          # V: the zero and sign flags
        self.flagcmp = flagcmp      # (a, b, width) of the last compare
        # The carry and overflow flags, which an instruction that sets
        # only the zero and sign flags (Thumb's MOVS, ANDS or TST, x86's
        # INC) leaves as they were; NZONLY says the last compare wrote
        # only the zero and sign flags, so it decides only EQ and NE.
        self.carry = flags if carry is None else carry
        self.nzonly = nzonly

    def copy(self):
        return State(dict(self.regs), {k: m.copy() for k, m in self.mems.items()},
                     self.flags, self.flagcmp, self.carry, self.nzonly)

    def __eq__(self, other):
        return (self.regs == other.regs and self.mems == other.mems
                and self.flags == other.flags and self.flagcmp == other.flagcmp
                and self.carry == other.carry and self.nzonly == other.nzonly)

    def reads(self, cond):
        """The secrecy of the flags a condition reads."""
        if cond in ("eq", "ne"):
            return self.flags.sec
        return self.flags.sec or self.carry.sec


class Machine:
    """Interpret one routine. ISA-specific knowledge comes from ABI."""

    def __init__(self, name, blocks, entry, abi, regions, entry_regs,
                 entry_stack, calls, policy, disclosure=None):
        self.name = name
        self.blocks = blocks
        self.entry = entry
        self.abi = abi
        self.regions = regions          # name -> Region
        self.calls = calls              # callee symbol -> Contract
        self.policy = policy            # mnemonic set of variable-latency multiplies
        self.findings = []
        self.stamp = 0
        self.disclosure = disclosure
        self.disclosed = set()
        self.marks = 0
        self.loops = set()
        self.public_inputs = False
        regs = {r: SEC for r in abi.registers}
        regs.update(entry_regs)
        mems = {"stack": Memory()}
        for off, (width, v) in sorted(entry_stack.items()):
            mems["stack"].cells.append((off, off + width, v))
        self.initial = State(regs, mems, PUB)

    # -- reporting ---------------------------------------------------------
    def find(self, ins, what):
        f = Finding(f"{self.name}: {ins.text.strip()}", what)
        if all(str(f) != str(g) for g in self.findings):
            self.findings.append(f)

    # -- operands ----------------------------------------------------------
    def value(self, st, operand):
        if operand is None:
            return PUB
        if isinstance(operand, int):
            return const(operand)
        if isinstance(operand, tuple) and operand[0] == "sym":
            return pointer(("sym", operand[1]))
        if operand in self.abi.zero:
            return const(0)
        if operand in st.regs:
            return st.regs[operand]
        if ":" in operand:
            # A low part never written alone reads as its whole register.
            return truncate(st.regs.get(operand.partition(":")[0], SEC), int(operand.partition(":")[2]))
        return SEC

    def address(self, st, addr):
        v = const(addr.disp)
        if addr.symbol:
            v = add(v, pointer(("sym", addr.symbol)))
        if addr.base:
            v = add(v, self.value(st, addr.base))
            if self.value(st, addr.base).sec:
                v = V(True, v.ptrs, v.num)
        if addr.index:
            iv = self.value(st, addr.index)
            v = add(v, scale(iv, addr.scale))
        return v

    def region(self, name):
        if isinstance(name, tuple) and name[0] == "sym":
            return Region(str(name), lambda lo, hi, w: PUB, writable=False)
        if name == "stack":
            # A cell no path wrote holds nothing; a load of only such cells
            # gives a secret (whatever an earlier frame left there).
            return Region("stack", lambda lo, hi, w: NOTHING)
        return self.regions[name]

    def load(self, st, ins, addr, width):
        a = self.address(st, addr)
        if a.sec:
            self.find(ins, "secret address")
        out = NOTHING
        for name, lo, hi in a.ptrs:
            if name == "null":
                continue
            region = self.region(name)
            mem = st.mems.get(name)
            if mem is None:
                out = join(out, region.layout(lo, hi, width))
            else:
                out = join(out, mem.load(region, lo, hi, width))
            if lo == hi and name == "stack":
                self.stamp += 1
        if a.num is not None or not a.ptrs or (out == NOTHING and any(p[0] != "null" for p in a.ptrs)):
            out = join(out, SEC)
        if width < 8:
            out = truncate(out, 8 * width)
        if len(a.ptrs) == 1 and not a.num:
            (name, lo, hi), = a.ptrs
            if lo == hi:
                out = V(out.sec, out.ptrs, out.num, (name, lo, width), out.same)
        return out

    def store(self, st, ins, addr, width, v):
        a = self.address(st, addr)
        if a.sec:
            self.find(ins, "secret address")
        if not a.ptrs or a.num is not None:
            if v.sec:
                raise Refusal(f"{self.name}: secret store through an unknown address: {ins.text.strip()}")
            if not a.ptrs:
                return
        weak = len(a.ptrs) > 1
        # A cell written at one known offset holds the value, equality mark
        # included; anywhere else the mark would claim too much.
        v = V(v.sec, v.ptrs, v.num, None,
              v.same if not weak and all(lo == hi for _, lo, hi in a.ptrs) else None)
        for name, lo, hi in a.ptrs:
            if name == "null":
                continue
            region = self.region(name)
            if not region.writable:
                if v.sec:
                    raise Refusal(f"{self.name}: secret store to {name}: {ins.text.strip()}")
                continue
            self.keep(ins, region, lo, hi + width, v)
            mem = st.mems.setdefault(name, Memory())
            if region.extent is not None and (lo < 0 or hi + width > region.extent):
                # Bytes outside a parameter's object are no cells of it.
                lo, hi = max(lo, 0), min(hi, region.extent - width)
                if lo > hi:
                    continue
                weak = True
            mem.store(lo, hi, width, v, region=region, weak=weak)

    def keep(self, ins, region, lo, end, v):
        """A secret stored in [lo, end) of REGION must miss its public fields."""
        if v.sec and any(lo < b and end > a for a, b in region.kept):
            self.find(ins, "secret store to a public field")

    # -- the transfer function ---------------------------------------------
    def step(self, st, ins, block):
        for op in ins.ops:
            k = op.kind
            if k == "mov":
                v = self.value(st, op.srcs[0])
                if op.width and op.extra.get("bits"):
                    v = truncate(v, op.extra["bits"])
                src = op.srcs[0]
                if (v.same is None and isinstance(src, str) and ":" not in src and src in st.regs
                        and st.regs[src] == v and not v.ptrs and v.num is not None
                        and v.num[0] != v.num[1]):
                    # A copy holds the value it copied, which a later
                    # comparison of the two may rely on.
                    self.marks += 1
                    v = V(v.sec, v.ptrs, v.num, v.origin, self.marks)
                    set_reg(st, src, v)
                set_reg(st, op.dst, v)
            elif k == "merge":
                # A partial register write keeps the rest of the old value.
                old, new = self.value(st, op.dst), self.value(st, op.srcs[0])
                v = taint(old, new)
                bits = op.extra.get("bits")
                if bits and old.num is not None and not old.ptrs and old.num[0] >= 0 and old.num[1] < INF:
                    v = V(v.sec, num=(0, int(old.num[1]) | (2 ** bits - 1)))
                set_reg(st, op.dst, v)
            elif k == "lea":
                set_reg(st, op.dst, self.address(st, op.addr))
            elif k == "load":
                v = self.load(st, ins, op.addr, op.width)
                if op.extra.get("bits"):
                    v = truncate(v, op.extra["bits"])
                if op.dst is not None:
                    set_reg(st, op.dst, v)
            elif k == "store":
                self.store(st, ins, op.addr, op.width, self.value(st, op.srcs[0]))
            elif k == "alu":
                set_reg(st, op.dst, self.alu(st, ins, op))
            elif k == "div":
                if any(self.value(st, s).sec for s in op.srcs):
                    self.find(ins, "secret division")
                for d in (op.dst if isinstance(op.dst, tuple) else (op.dst,)):
                    if d is not None:
                        set_reg(st, d, taint(*(self.value(st, s) for s in op.srcs)))
            elif k == "flags":
                vals = [self.value(st, s) for s in op.srcs]
                st.flags = taint(*vals)
                if op.extra.get("partial"):
                    # Zero and sign only; a shift may also set the carry
                    # from the value, so the carry joins it.
                    st.carry = taint(st.carry, *vals)
                    st.nzonly = True
                else:
                    st.carry = st.flags
                    st.nzonly = False
                st.flagcmp = op.extra.get("cmp")
                if st.flagcmp:
                    a, b, w = st.flagcmp
                    st.flagcmp = (a, b, w, self.value(st, a), self.value(st, b))
            elif k == "flags_merge":
                # Carry chains: flags depend on the old flags too.
                vals = [self.value(st, s) for s in op.srcs]
                st.flags = st.carry = taint(st.carry, *vals)
                st.nzonly = False
                st.flagcmp = None
            elif k == "select":
                # A conditional move or set reads the flags as data.
                vals = [self.value(st, s) for s in op.srcs]
                v = vals[0] if vals else NOTHING
                for x in vals[1:]:
                    v = join(v, x)
                if op.extra.get("bool"):
                    v = V(num=(0, 1))
                set_reg(st, op.dst, V(v.sec or st.reads(op.cond), v.ptrs, v.num))
            elif k == "cbranch":
                if st.reads(op.cond):
                    self.secret_branch(st, ins, block)
            elif k == "branch_regs":
                vals = [self.value(st, s) for s in op.srcs]
                if any(v.sec for v in vals):
                    self.secret_branch(st, ins, block)
            elif k == "shiftcheck":
                if self.value(st, op.srcs[0]).sec:
                    self.find(ins, "secret shift count")
            elif k == "condcheck":
                if self.value(st, op.srcs[0]).sec:
                    if (op.extra.get("zero") and self.disclosure
                            and self.disclosure(self, st, ins, block)):
                        self.disclosed.add((ins.text.strip(), id(ins)))
                    else:
                        self.find(ins, op.detail)
            elif k == "mulcheck":
                if op.detail in self.policy and any(self.value(st, s).sec for s in op.srcs):
                    self.find(ins, f"secret operand of variable-latency {op.detail}")
            elif k == "call":
                self.call(st, ins, op)
            elif k == "icall":
                raise Refusal(f"{self.name}: indirect call {ins.text.strip()}")
            elif k == "ijump":
                raise Refusal(f"{self.name}: indirect jump {ins.text.strip()}")
            elif k == "clobber":
                for r in op.srcs:
                    set_reg(st, r, SEC)
            elif k == "set":
                set_reg(st, op.dst, op.extra["value"])
            elif k == "copy":
                self.block_copy(st, ins, op)
            elif k in ("jump", "ret", "trap", "noreturn", "nop"):
                pass
            elif k == "opaque":
                raise Refusal(f"{self.name}: {op.detail or 'opaque operation'} {ins.text.strip()}")
            else:
                raise Refusal(f"{self.name}: internal op {k}")

    def secret_branch(self, st, ins, block):
        for op in ins.ops:
            if op.kind == "cbranch" and st.flagcmp and (not st.nzonly or op.cond in ("eq", "ne")):
                _, _, _, va, vb = st.flagcmp
                if decided(op.cond, va, vb) is not None:
                    return              # a check the ranges prove, never taken
            if op.kind == "branch_regs":
                vals = [self.value(st, s) for s in op.srcs] + [const(0)]
                if decided(op.cond, vals[0], vals[1]) is not None:
                    return
        if self.disclosure and self.disclosure(self, st, ins, block):
            # By the instruction, not its text: two tests may read alike.
            self.disclosed.add((ins.text.strip(), id(ins)))
            return
        self.find(ins, "secret branch")

    def alu(self, st, ins, op):
        v = self._alu(st, ins, op)
        if op.extra.get("carry") and st.carry.sec:
            # A carry chain reads the carry: the old flags are an input.
            v = V(True, v.ptrs, v.num)
        return v

    def _alu(self, st, ins, op):
        vals = [self.value(st, s) for s in op.srcs]
        if op.extra.get("scale") and len(vals) == 2:
            # A block loop's pointer advances by its count of elements.
            vals[1] = scale(vals[1], op.extra["scale"])
        kind = op.detail
        bits = op.extra.get("bits", 64)
        srcs = list(op.srcs)
        if kind in ("shl", "shr", "sar") and len(vals) == 2 and not isinstance(srcs[1], int):
            c = vals[1]
            if c.num is not None and c.num[0] == c.num[1] and not c.ptrs and not c.sec:
                srcs[1] = int(c.num[0]) % bits
        op = Op(op.kind, op.dst, tuple(srcs), op.width, op.addr, op.cond, op.target, op.detail, op.extra) if srcs != list(op.srcs) else op
        if kind in ("add", "sub") and any(x.ptrs for x in vals):
            # An address plus a word that wrapped: the word is a negative
            # offset, as the hardware's modular addition takes it.
            vals = [V(x.sec, x.ptrs, (x.num[0] - 2 ** bits,) * 2, x.origin)
                    if (not x.ptrs and x.num is not None and x.num[0] == x.num[1]
                        and 2 ** (bits - 1) <= x.num[0] < 2 ** bits) else x
                    for x in vals]
        if kind == "add":
            v = vals[0]
            for x in vals[1:]:
                v = add(v, x)
        elif kind == "sub":
            v = sub(vals[0], vals[1])
        elif kind == "neg":
            v = neg(vals[0])
        elif kind == "shl" and isinstance(op.srcs[1], int):
            a, k = vals[0], op.srcs[1]
            v = scale(a, 2 ** k)
            v = truncate(v, bits)
            if (k and a.num is not None and not a.ptrs and a.num[0] >= 0 and a.num[0] != a.num[1]
                    and v.num == (a.num[0] * 2 ** k, a.num[1] * 2 ** k)
                    and isinstance(op.srcs[0], str) and ":" not in op.srcs[0]):
                # No bit lost: shifting back right by K gives the operand.
                if a.same is None:
                    self.marks += 1
                    a = V(a.sec, a.ptrs, a.num, a.origin, self.marks)
                    set_reg(st, op.srcs[0], a)
                m, j = a.same if isinstance(a.same, tuple) else (a.same, 0)
                v = V(v.sec, v.ptrs, v.num, None, (m, j + k))
        elif kind in ("shr", "sar") and isinstance(op.srcs[1], int):
            a = vals[0]
            if (a.num is not None and not a.ptrs and a.num[0] >= 0 and a.num[1] < INF
                    and (kind == "shr" or a.num[1] < 2 ** (bits - 1))):
                # An arithmetic shift is a logical one only while the
                # sign bit is clear.
                v = V(a.sec, num=(int(a.num[0]) >> op.srcs[1], int(a.num[1]) >> op.srcs[1]))
                if isinstance(a.same, tuple) and a.same[1] >= op.srcs[1]:
                    m, j = a.same[0], a.same[1] - op.srcs[1]
                    v = V(v.sec, v.ptrs, v.num, None, m if j == 0 else (m, j))
            else:
                v = V(a.sec, num=(0, 2 ** max(bits - op.srcs[1], 0) - 1)) if kind == "shr" else taint(a)
        elif (kind == "and" and len(op.srcs) == 2 and isinstance(op.srcs[1], int)
              and 0 <= op.srcs[1] < 16 and len(vals[0].ptrs) == 1 and vals[0].num is None
              and not vals[0].sec and next(iter(vals[0].ptrs))[0] == "stack"
              and next(iter(vals[0].ptrs))[1] == next(iter(vals[0].ptrs))[2]
              and abs(next(iter(vals[0].ptrs))[1]) < INF):
            # The low bits of a stack address: the entry stack pointer's
            # alignment is the ABI's.
            off = int(next(iter(vals[0].ptrs))[1])
            v = const((off + self.abi.stack_bias) & op.srcs[1])
        elif kind == "and" and len(op.srcs) == 2 and isinstance(op.srcs[1], int) and op.srcs[1] >= 0:
            v = masked(vals[0], op.srcs[1])
        elif kind in ("or", "xor", "and") and len(vals) == 2 and all(
                x.num is not None and x.num[0] == x.num[1] and not x.ptrs and abs(x.num[0]) < INF
                for x in vals):
            a, b = int(vals[0].num[0]), int(vals[1].num[0])
            n = a | b if kind == "or" else a ^ b if kind == "xor" else a & b
            v = V(vals[0].sec or vals[1].sec, num=(n, n))
        elif kind in ("and", "or", "xor") and len(vals) == 2 and all(
                x.num is not None and not x.ptrs and x.num[0] >= 0 and x.num[1] < INF for x in vals):
            sec = vals[0].sec or vals[1].sec
            if kind == "and":
                v = V(sec, num=(0, min(vals[0].num[1], vals[1].num[1])))
            else:
                top = max(int(vals[0].num[1]), int(vals[1].num[1]))
                v = V(sec, num=(0, 2 ** top.bit_length() - 1))
        elif kind == "and" and len(vals) == 2 and any(
                x.num is not None and not x.ptrs and x.num[0] >= 0 and x.num[1] < INF for x in vals):
            m = min(x.num[1] for x in vals if x.num is not None and not x.ptrs and x.num[0] >= 0)
            v = V(vals[0].sec or vals[1].sec, num=(0, m))
        elif kind == "mul" and len(op.srcs) == 2 and isinstance(op.srcs[1], int):
            v = scale(vals[0], op.srcs[1])
        elif kind == "mullo" and len(vals) == 2 and any(
                x.num is not None and x.num[0] == x.num[1] and not x.ptrs and not x.sec
                and x.num[0] in (0, 1) for x in vals):
            # Times one or zero, the form an unoptimized index takes.
            a, b = vals if vals[1].num is not None and vals[1].num[0] == vals[1].num[1] and not vals[1].ptrs and not vals[1].sec and vals[1].num[0] in (0, 1) else (vals[1], vals[0])
            v = V(a.sec, a.ptrs, a.num) if b.num[0] == 1 else const(0)
        elif kind in ("mullo", "mulhi") and all(
                x.num is not None and not x.ptrs and x.num[0] >= 0 and x.num[1] < INF for x in vals):
            lo = int(vals[0].num[0]) * int(vals[1].num[0])
            hi = int(vals[0].num[1]) * int(vals[1].num[1])
            sec = vals[0].sec or vals[1].sec
            if kind == "mulhi":
                v = V(sec, num=(lo >> bits, hi >> bits))
            elif hi < 2 ** bits:
                v = V(sec, num=(lo, hi))
            else:
                v = V(sec, num=(0, 2 ** bits - 1))
        elif kind == "movk":
            old = vals[0]
            k, shift = op.srcs[1], op.srcs[2]
            if old.num is not None and old.num[0] == old.num[1] and not old.ptrs and old.num[0] >= 0:
                n = (int(old.num[0]) & ~(0xFFFF << shift)) | (k << shift)
                v = V(old.sec, num=(n, n))
            else:
                v = taint(old)
        elif kind == "zext":
            v = truncate(vals[0], bits)
            v = V(v.sec, v.ptrs, v.num)
        elif kind == "choose":
            # One of the first two values, picked by the third without a
            # branch: either value, secret if any input is.
            v = join(vals[0], vals[1])
            v = V(any(x.sec for x in vals), v.ptrs, v.num)
        elif kind == "bool":
            # A comparison's truth value in a register, made without a branch.
            v = V(any(x.sec for x in vals), num=(0, 1))
        elif kind == "sext32":
            a = vals[0]
            if a.num is not None and not a.ptrs and -2 ** 31 <= a.num[0] and a.num[1] < 2 ** 31:
                v = V(a.sec, num=a.num)
            elif a.num is not None and not a.ptrs and 2 ** 31 <= a.num[0] and a.num[1] < 2 ** 32:
                v = V(a.sec, num=(a.num[0] - 2 ** 32, a.num[1] - 2 ** 32))
            else:
                v = V(a.sec, num=(-2 ** 31, 2 ** 31 - 1))
        else:
            v = taint(*vals)
            if kind in ("and",) and any(isinstance(s, int) for s in op.srcs):
                pass
        if kind in ("shl", "shr", "sar", "rol", "ror") and not isinstance(op.srcs[-1], int):
            if vals[-1].sec:
                self.find(ins, "secret shift count")
        if kind != "zext" and bits < 64:
            v = truncate(v, bits)
        a = vals[0] if vals else None
        if (kind in ("and", "zext") and isinstance(op.srcs[0], str) and ":" not in op.srcs[0]
                and a is not None and not a.ptrs and a.num is not None
                and v.num == a.num and v.sec == a.sec and not v.ptrs):
            # A narrowing that keeps every value the range allows: the
            # result is the operand, which a later comparison may rely on.
            if a.same is None:
                self.marks += 1
                a = V(a.sec, a.ptrs, a.num, a.origin, self.marks)
                set_reg(st, op.srcs[0], a)
            v = a
        return v

    def block_copy(self, st, ins, op):
        """rep movs/stos style: DST, SRC regions over COUNT bytes."""
        dst, src, count = (self.value(st, r) for r in op.srcs)
        if dst.sec or src.sec or count.sec:
            self.find(ins, "secret address")
        if count.num is None or count.num[1] == INF:
            raise Refusal(f"{self.name}: unbounded block copy {ins.text.strip()}")
        n = int(count.num[1]) * op.width
        if (n and count.num[0] == count.num[1] and "fill" not in op.extra
                and len(src.ptrs) == 1 and len(dst.ptrs) == 1 and src.num is None
                and dst.num is None and not src.sec and not dst.sec):
            (sname, slo, shi), = src.ptrs
            (dname, dlo, dhi), = dst.ptrs
            if slo == shi and dlo == dhi and sname != "null" and dname != "null" \
                    and slo > -INF and dlo > -INF:
                # One exact source and destination: copy cell by cell.
                region = self.region(sname)
                mem = st.mems.get(sname) or Memory()
                parts = mem.pieces(region, int(slo), n, self.abi.word)
                dregion = self.region(dname)
                if not dregion.writable:
                    raise Refusal(f"{self.name}: block copy into {dname}")
                dmem = st.mems.setdefault(dname, Memory())
                for a, b, v in parts:
                    at = int(a - slo + dlo)
                    if v == NOTHING:
                        v = SEC         # never written: whatever it holds
                    self.keep(ins, dregion, at, at + b - a, v)
                    dmem.store(at, at, b - a, V(v.sec, v.ptrs, v.num), region=dregion)
                return
        sources = [p for p in src.ptrs if p[0] != "null"]
        if (n and count.num[0] == count.num[1] and "fill" not in op.extra and len(sources) > 1
                and len(dst.ptrs) == 1 and src.num is None and dst.num is None
                and all(lo == hi > -INF for _, lo, hi in sources)):
            (dname, dlo, dhi), = dst.ptrs
            if dlo == dhi and dname != "null" and dlo > -INF and self.region(dname).writable:
                # One of a few exact sources (a parameter or a local
                # stand-in for it): each word is what any of them holds.
                word = self.abi.word
                dregion = self.region(dname)
                dmem = st.mems.setdefault(dname, Memory())
                for off in range(0, n, word):
                    w = min(word, n - off)
                    v = NOTHING
                    for sname, slo, _ in sources:
                        region = self.region(sname)
                        mem = st.mems.get(sname)
                        cell = (mem.load(region, slo + off, slo + off, w) if mem
                                else region.layout(slo + off, slo + off, w))
                        v = join(v, SEC if cell == NOTHING else cell)
                    at = int(dlo + off)
                    self.keep(ins, dregion, at, at + w, v)
                    dmem.store(at, at, w, V(v.sec, v.ptrs, v.num), region=dregion)
                return
        v = NOTHING
        if "fill" in op.extra:
            v = self.value(st, op.extra["fill"])
        else:
            for name, lo, hi in src.ptrs:
                if name == "null":
                    continue
                region = self.region(name)
                mem = st.mems.get(name)
                for off in range(0, max(n, 1), 8):
                    w = min(8, n - off) if n else 1
                    cell = (mem.load(region, lo + off, hi + off, w) if mem
                            else region.layout(lo + off, hi + off, w))
                    v = join(v, cell)
            if src.num is not None or not src.ptrs:
                v = join(v, SEC)
        if not dst.ptrs or dst.num is not None:
            if v.sec:
                raise Refusal(f"{self.name}: block copy to an unknown address")
            return
        for name, lo, hi in dst.ptrs:
            if name == "null":
                continue
            region = self.region(name)
            if not region.writable:
                raise Refusal(f"{self.name}: block copy into {name}")
            mem = st.mems.setdefault(name, Memory())
            if n:
                self.keep(ins, region, lo, hi + n, v)
                mem.store(lo, hi + n - 1, 1, V(v.sec, v.ptrs, v.num), region=region, weak=True)

    def call(self, st, ins, op):
        target = op.target
        if target in self.abi.noreturn:
            return
        contract = self.calls.get(target)
        if contract is None and target in self.abi.helpers:
            # A run-time library helper: computes from its arguments alone.
            args = [self.value(st, r) for r in self.abi.args[:self.abi.helpers[target]]]
            if any(v.sec for v in args):
                self.find(ins, f"secret argument to helper {target}")
            out = taint(*args)
            for r in self.abi.caller_saved:
                set_reg(st, r, out)
            return
        if contract is None:
            args = [self.value(st, r) for r in self.abi.args]
            if any(v.sec for v in args):
                self.find(ins, f"secret argument to helper {target}")
            raise Refusal(f"{self.name}: unknown callee {target}")
        contract.apply(self, st, ins)

    # -- branch refinement -------------------------------------------------
    def refined(self, st, op, taken):
        """The state on one edge of a conditional transfer."""
        if op is None:
            return st
        if op.kind == "cbranch":
            if not st.flagcmp:
                return st
            a, b, width, va, vb = st.flagcmp
            cond = op.cond
        else:
            if len(op.srcs) == 1:
                a, b = op.srcs[0], 0
            else:
                a, b = op.srcs
            width = op.width
            va, vb = self.value(st, a), self.value(st, b)
            cond = op.cond
        if not taken:
            cond = NEGATE[cond]
        if decided(cond, va, vb) is False:
            return None
        out = st.copy()
        for x, y, vx, vy, c in ((a, b, va, vb, cond), (b, a, vb, va, SWAP[cond])):
            if (c == "eq" and isinstance(x, str) and vx.ptrs and len(vy.ptrs) == 1
                    and vy.num is None and not vy.sec and not vx.sec):
                # Two equal addresses: a loop that moves sp to a mark ends there.
                (region, lo, hi), = vy.ptrs
                if lo == hi and any(r == region for r, _, _ in vx.ptrs):
                    out.regs[x] = vy
                continue
            if not isinstance(x, str) or vy.num is None or vy.ptrs or vy.sec:
                continue
            lo, hi = vy.num
            if c in ("ult", "slt"):
                rng = (0 if c == "ult" else -INF, hi - 1)
            elif c in ("ule", "sle"):
                rng = (0 if c == "ule" else -INF, hi)
            elif c in ("ugt", "sgt"):
                rng = (lo + 1, INF)
            elif c in ("uge", "sge"):
                rng = (lo, INF)
            elif c == "eq":
                rng = (lo, hi)
            else:
                continue
            if not self.narrow(out, x, vx, rng):
                return None         # no value takes this edge
        return out

    def narrow(self, st, reg, v, rng):
        nv = refine(v, *rng)
        if nv == v:
            return True
        if nv.num is None:
            return False
        st.regs[reg] = nv
        if v.origin:
            for r, x in st.regs.items():
                if x.origin == v.origin and x == v:
                    st.regs[r] = nv
            name, off, width = v.origin
            mem = st.mems.get(name)
            if mem is not None:
                found, gaps = mem._span(off, off + width)
                if len(found) == 1 and not gaps:
                    old = found[0][2]
                    if old.num == v.num and not old.sec and not old.ptrs:
                        mem.store(off, off, width, V(num=nv.num))
        return True

    # -- fixed point ---------------------------------------------------------
    def thresholds(self):
        out = {0}
        for block in self.blocks.values():
            loaded = {}         # register -> constant last moved into it
            for ins in block.instructions:
                for op in ins.ops:
                    values = []
                    if op.kind == "branch_regs":
                        values = [x if isinstance(x, int) else loaded.get(x) for x in op.srcs]
                    cmp = op.extra.get("cmp")
                    if cmp:
                        values += [x if isinstance(x, int) else loaded.get(x) for x in cmp[:2]]
                    for x in values:
                        if x is not None:
                            out.update((x - 1, x, x + 1, -x))
                    if op.kind == "mov" and op.srcs and isinstance(op.srcs[0], int):
                        # A bound a compare reads from a register (RISC-V,
                        # Xtensa, Thumb) is moved into it first.
                        loaded[op.dst] = op.srcs[0]
                    elif op.kind == "mov" and op.srcs and op.srcs[0] in loaded:
                        loaded[op.dst] = loaded[op.srcs[0]]     # and copied on
                    elif op.dst is not None and not isinstance(op.dst, tuple):
                        loaded.pop(op.dst, None)
        return tuple(sorted(out))

    def loop_headers(self):
        """The targets of back edges in a depth-first walk from the entry."""
        headers, colour = set(), {}
        stack = [(self.entry, iter(self.blocks[self.entry].successors))]
        colour[self.entry] = 1
        while stack:
            name, edges = stack[-1]
            for target, _, _ in edges:
                if target not in self.blocks:
                    continue
                if colour.get(target) == 1:
                    headers.add(target)
                elif target not in colour:
                    colour[target] = 1
                    stack.append((target, iter(self.blocks[target].successors)))
                    break
            else:
                colour[name] = 2
                stack.pop()
        return headers

    def run(self):
        thresholds = self.thresholds()
        states = {self.entry: self.initial}
        visits = {}
        work = [self.entry]
        order = {name: i for i, name in enumerate(self.blocks)}
        preds = {}
        for b in self.blocks.values():
            for target, _, _ in b.successors:
                preds.setdefault(target, set()).add(b.name)
        headers = self.loop_headers()
        while work:
            work.sort(key=lambda n: order[n])
            name = work.pop(0)
            block = self.blocks[name]
            st = states[name].copy()
            for ins in block.instructions:
                try:
                    self.step(st, ins, block)
                except Refusal as error:
                    if str(error).startswith(self.name):
                        raise
                    raise Refusal(f"{self.name}: {error}: {ins.text.strip()}") from None
            for target, op, taken in block.successors:
                if target not in self.blocks:
                    raise Refusal(f"{self.name}: branch to unknown {target}")
                edge = self.refined(st, op, taken) if op is not None else st
                if edge is None:
                    continue
                old = states.get(target)
                if old is None:
                    states[target] = edge.copy()
                    work.append(target)
                    continue
                # Widen only where paths meet, so an edge's refinement
                # survives; count the changes a block's state takes, not
                # the edges that arrive (a trap block has hundreds).
                fn = join
                if visits.get(target, 0) > 3 and target in headers:
                    # Every cycle passes a back edge's target, so widening
                    # there alone ends the iteration; widening at a join
                    # inside a loop body would lose the bound its
                    # header's test gives (an index below 16).
                    fn = lambda a, b: widen(a, b, thresholds)
                new = merge(old, edge, fn, self)
                if not (new == old):
                    visits[target] = visits.get(target, 0) + 1
                    if visits[target] > 400 and self.blocks[target].successors:
                        raise Refusal(f"{self.name}: no fixed point at {target}")
                    states[target] = new
                    if target not in work:
                        work.append(target)
        return self.findings


def set_reg(st, name, v):
    st.regs[name] = v
    if ":" not in name:
        for part in (":8", ":16", ":32"):
            st.regs.pop(name + part, None)


def merge(a, b, fn, machine):
    def get(st, r):
        if r in st.regs:
            return st.regs[r]
        if ":" in r:
            return truncate(st.regs.get(r.partition(":")[0], SEC), int(r.partition(":")[2]))
        return SEC
    regs = {r: fn(get(a, r), get(b, r)) for r in a.regs.keys() | b.regs.keys()}
    mems = {}
    for name in a.mems.keys() | b.mems.keys():
        region = machine.region(name)
        ma, mb = a.mems.get(name), b.mems.get(name)
        if ma is None:
            ma = Memory()
        if mb is None:
            mb = Memory()
        mems[name] = ma.joined(mb, region, fn)
    flagcmp = a.flagcmp if a.flagcmp == b.flagcmp else None
    return State(regs, mems, fn(a.flags, b.flags), flagcmp, fn(a.carry, b.carry),
                 a.nzonly or b.nzonly)


NEGATE = {"eq": "ne", "ne": "eq", "ult": "uge", "uge": "ult", "ule": "ugt", "ugt": "ule",
          "slt": "sge", "sge": "slt", "sle": "sgt", "sgt": "sle", "other": "other"}
SWAP = {"eq": "eq", "ne": "ne", "ult": "ugt", "ugt": "ult", "ule": "uge", "uge": "ule",
        "slt": "sgt", "sgt": "slt", "sle": "sge", "sge": "sle", "other": "other"}


@dataclass
class ABI:
    registers: tuple
    args: tuple                     # integer argument registers in order
    results: tuple                  # integer result registers
    caller_saved: tuple
    sp: str
    zero: tuple = ()
    noreturn: frozenset = frozenset()
    status: str | None = None       # register a fallible call's status returns in
    word: int = 8
    stack_args: int = 0             # offset of the first stack argument at entry
    stack_bias: int = 0             # entry stack pointer modulo 16
    helpers: dict = field(default_factory=dict)   # run-time helper -> arguments read
    callee_view: object = None      # Xtensa's window: caller register of argument i
    result_view: object = None


def strip_comment(line, markers):
    for m in markers:
        i = line.find(m)
        if i >= 0:
            line = line[:i]
    return line.rstrip()


def split_operands(text):
    """Split at commas outside brackets and parentheses."""
    out, depth, cur = [], 0, ""
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def parse_int(text):
    text = text.strip().lstrip("#$")
    return int(text, 0)


INT = re.compile(r"^[#$]?-?(0x[0-9a-fA-F]+|\d+)$")
