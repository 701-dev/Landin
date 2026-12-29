"""Execute the pair probes on the common verified projection.

The inputs use only two-field records, scalar and address slots. An
address is a record and a field number (zero for the whole record).
The only import, touch, writes the first field of its argument.
"""


def execute(rows):
    routines = {}
    homes = {}
    for row in rows:
        if row[0] == 1:
            rid = len(routines) + 1
            slots, code = {}, {}
            routines[rid] = slots, code
        elif row[0] == 2:
            slots[len(slots) + 1] = row[2]
        elif row[0] == 4:
            code[len(code) + 1] = row[1:-3]
        elif row[0] == 30 and row[3]:
            homes[row[1], row[2]] = row[3]

    writes = []

    def call(rid, args):
        kinds, code = routines[rid]
        if not code:
            (record, field), = args
            if field:
                raise ValueError("foreign argument is not a pair")
            record[1] = 9
            writes.append(9)
            return
        slots = {i: {} for i, kind in kinds.items() if kind == 24}
        for i, arg in enumerate(args, 1):
            if (rid, i) in homes:
                if arg == 0:
                    home = slots[homes[rid, i]]
                    home.update({1: 0, 2: 0})
                    arg = home, 0
            elif kinds[i] == 24:
                arg = {1: 0, 2: 0} if arg == 0 else arg[0].copy()
            slots[i] = arg
        values = {}
        block = 1
        for _ in range(32):
            for index, (owner, op, kind, loose, *a) in code.items():
                if owner != block:
                    continue
                if op in (0, 60):
                    values[index] = a[0]
                elif op == 3:
                    values[index] = slots[a[0]]
                elif op == 4:
                    slots[a[0]] = values[a[1]]
                elif op in (5, 6, 18, 19, 24):
                    mode, root, field, path, *tail = a
                    if path or not mode:
                        raise ValueError("unexpected path")
                    record = slots[root]
                    if mode == 2 or (op == 18 and kinds[root] == 16):
                        record, offset = record
                        if offset:
                            raise ValueError("unexpected subobject")
                    if op == 24:
                        record.update({1: 0, 2: 0})
                    elif op == 19:
                        record[field] = values[tail[0]]
                    elif op == 18:
                        values[index] = record[field]
                    else:
                        values[index] = record, field
                elif op == 22:
                    # An inlined by-value argument may still need a snapshot.
                    sm, src, sf, sp, dm, dst, df, dp = a
                    if sf or sp or df or dp or sm not in (1, 2) or dm not in (1, 2):
                        raise ValueError("expected a whole pair copy")
                    source, start = slots[src] if sm == 2 else (slots[src], 0)
                    target, end = slots[dst] if dm == 2 else (slots[dst], 0)
                    if start or end:
                        raise ValueError("expected a pair base")
                    target.update(source)
                elif op in (14, 15):
                    record, field = values[a[1]]
                    if op == 15:
                        record[field] = values[a[2]]
                        writes.append(record[field])
                    else:
                        values[index] = record[field]
                elif op == 43:
                    values[index] = values[a[0]] - values[a[1]]
                elif op == 53:
                    values[index] = values[a[0]] == values[a[1]]
                elif op in (66, 67):
                    target = a[0] if op == 66 else values[a[0]]
                    values[index] = call(target, [values[x] for x in a[1:]])
                elif op == 76:
                    block = a[0]
                    break
                elif op == 77:
                    block = a[0] if values[a[2]] else a[1]
                    break
                elif op == 78:
                    return values[a[0]] if a else None
                else:
                    raise ValueError(f"unhandled pair operation {op}")
        raise ValueError("pair probe did not return")

    return call(len(routines), []), writes
