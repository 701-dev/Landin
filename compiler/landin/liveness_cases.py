"""Check the translated optimizer on the Ada interval limit and small graphs."""
from types import SimpleNamespace


def controls(reader):
    source, marker, _ = reader.read_text().partition("sys.exit(main())")
    if not marker:
        raise ValueError("expected the translated comparison reader")
    ns = {}
    exec(compile(source, str(reader), "exec"), ns)
    opt = ns["optimization"]
    ir = ns["lowering"]

    def zero(cls, **fields):
        return cls(*([0] * len(cls._fields)))._replace(**fields)

    def workspace(blocks, slots, mentions):
        return opt.workspace([zero(opt.node)] * blocks, [zero(opt.interval)] * slots,
                             [zero(opt.mention)] * mentions)

    def instruction(op, payload=0, **fields):
        return zero(ir.instruction, op=op, payload=payload, **fields)

    # Match the positions of ir opt/slot interval fallback. Number and
    # stores, 255 jumps, loads and leave. Only the liveness inputs are
    # populated. Each slot search costs exactly 255 predecessor visits.
    blocks, slots = 256, 128
    code = [instruction(ir.number)] + [instruction(ir.store, i + 1) for i in range(slots)]
    parts = [zero(ir.block, start=1, count=slots + 2)]
    for target in range(2, blocks + 1):
        code.append(instruction(ir.jump, target))
        parts.append(zero(ir.block, start=len(code) + 1, count=slots + 1 if target == blocks else 1))
    code.extend(instruction(ir.load, i + 1) for i in range(slots))
    code.append(instruction(78))
    table = SimpleNamespace(blocks=parts, values=code)
    routine = zero(ir.item, blocks=blocks, slots=slots, values=len(code))
    for limits in [(blocks - 1, slots, 2 * slots), (blocks, slots - 1, 2 * slots),
                   (blocks, slots, 2 * slots - 1)]:
        try:
            opt.analyze(table, routine, workspace(*limits))
        except ns["Failure"] as error:
            if error.args != (ns["syntax"].no_room,):
                raise
        else:
            raise ValueError(f"short workspace admitted at {limits}")
    w = workspace(blocks, slots, 2 * slots)
    precise = 32 * (len(code) + blocks + 1) // (blocks - 1)
    if not 0 < precise < slots or opt.analyze(table, routine, w) != 2 * slots:
        raise ValueError("missing fallback or unexpected mention count")
    for i, span in enumerate(w.spans):
        expected = (i + 2, slots + blocks + 1 + i, 0) if i < precise else (0, len(code), 1)
        if (span.first, span.last, span.exhausted) != expected:
            raise ValueError(f"slot {i + 1}: {span} differs from {expected}")

    # Reuse dirty scratch. The second loop has two latches, the last
    # block is unreachable. The last graph has a self-loop at entry.
    for edges, expected in [
            ([(2,), (3, 6), (4, 5), (3,), (2,), ()], [0, 1, 2, 2, 1, 0]),
            ([(2,), (3, 4), (2,), (2,), (5,)], [0, 1, 1, 1, 0]),
            ([(1,)], [1])]:
        table.blocks = [zero(ir.block, start=i + 1, count=1) for i in range(len(edges))]
        table.values = [instruction(ir.branch, a[0], extra=a[1]) if len(a) == 2 else
                        instruction(ir.jump, a[0]) if a else instruction(78) for a in edges]
        opt.graph(table, zero(ir.item, blocks=len(edges)), w.nodes)
        if [b.depth for b in w.nodes[:len(edges)]] != expected:
            raise ValueError(f"wrong loop depths for {edges}")
    print(f"{reader.name}: {precise} exact intervals, {slots - precise} fallbacks, "
          "three short workspaces and three loop controls", flush=True)
