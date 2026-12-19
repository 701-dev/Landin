"""A wrapper's one disclosed status in machine code.

`open` may branch on whether its folded tag difference is zero, and X25519
may return whether its result was. The IR audit proves which value is the
whole fold. In the machine code, a secret-fed transfer is that disclosure
only when it tests a value against zero outside every loop of the routine,
and only one such transfer may exist. A test inside the fold's loop, an
early exit on a partial difference among them, stays a secret branch.
"""
if __package__:
    from .machine import Finding
else:
    from machine import Finding


def loop_blocks(blocks):
    """Names of blocks on a cycle of the control-flow graph."""
    index, low, stack, on, out = {}, {}, [], set(), set()
    counter = [0]

    def visit(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w, _, _ in blocks[v].successors:
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            component = []
            while True:
                w = stack.pop()
                on.discard(w)
                component.append(w)
                if w == v:
                    break
            if len(component) > 1 or any(t == v for t, _, _ in blocks[v].successors):
                out.update(component)

    import sys
    limit = sys.getrecursionlimit()
    sys.setrecursionlimit(max(limit, 10000))
    try:
        for v in blocks:
            if v not in index:
                visit(v)
    finally:
        sys.setrecursionlimit(limit)
    return out


class Disclosure:
    def __init__(self, routine, fold, symbols):
        self.routine = routine
        self.fold = fold
        self.loops = None

    def zero_test(self, machine, st, ins):
        for op in ins.ops:
            if op.kind == "condcheck":
                # A selection by a zero test (WebAssembly's select).
                return bool(op.extra.get("zero"))
            if op.kind == "cbranch":
                if not st.flagcmp:
                    return False
                a, b, _, va, vb = st.flagcmp
                return op.cond in ("eq", "ne") and (b == 0 or vb.num == (0, 0) and not vb.sec)
            if op.kind == "branch_regs":
                if op.cond not in ("eq", "ne"):
                    return False
                if len(op.srcs) == 1:
                    return True
                # Against zero: the zero register, a literal zero, or a
                # register the code set to zero just before (RISC-V,
                # Xtensa).
                return any(s in machine.abi.zero or s == 0
                           or (isinstance(s, str) and machine.value(st, s).num == (0, 0)
                               and not machine.value(st, s).sec
                               and not machine.value(st, s).ptrs)
                           for s in op.srcs)
        return False

    def __call__(self, machine, st, ins, block):
        if self.loops is None:
            self.loops = loop_blocks(machine.blocks)
        return block.name not in self.loops and self.zero_test(machine, st, ins)

    def verdict(self, machine):
        if len(machine.disclosed) > 1:
            return [Finding(f"{machine.name}: " + "; ".join(sorted(t for t, _ in machine.disclosed)),
                            "more than one disclosed status")]
        return []
