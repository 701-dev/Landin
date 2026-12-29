"""Execute the projection shared by Ada and the private reader.

Limited to the single-routine copy, search and division probes. Treat
addresses as byte offsets so overlap and alignment survive the projection.
An unexpected instruction or a memory access outside the backing store
is a test failure, never an emulated program trap.
"""
from collections import defaultdict
import struct


def execute(rows, arguments, initial, bits):
    code = defaultdict(list)
    values = {}
    memory = initial.copy()
    slots = {}
    count = 0
    for row in rows:
        if row[0] == 9:
            slots.update(zip(row[1:], arguments, strict=True))
        if row[0] == 4:
            count += 1
            code[row[1]].append((count, row))
    mask = (1 << bits) - 1
    packed = 0
    reads = writes = 0
    block = 1
    for _ in range(1000):
        for index_id, row in code[block]:
            _, _, op, kind, loose, *a = row[:-3]
            if op == 0:
                value = a[0]
                if kind == 19:
                    value = struct.unpack(">d", value.to_bytes(8, "big"))[0]
            elif op == 1:
                value = bool(a[0])
            elif op == 3:
                value = slots[a[0]]
            elif op == 4:
                slots[a[0]] = values[a[-1]]
                continue
            elif op == 7:
                base, length, index, high = (values[n] for n in a[2:])
                if not loose and not index <= high < length:
                    return ("bounds", row[-3:]), memory, packed
                value = base + index * {6: 1, 8: 4, 19: 8}[a[1]]
            elif op == 9 and kind == 19:
                value = float(values[a[0]])
            elif op == 14:
                address = values[a[-1]]
                if kind == 25:
                    size = {6: 1, 8: 4, 19: 8}[a[2]]
                    # The copy reads its second slice. Search and
                    # division read their first. No probe permits
                    # rounding the base down to a register boundary.
                    source = arguments[1] if a[2] == 8 else arguments[0]
                    if address != source[0] + reads:
                        raise ValueError(f"wrong vector load address {address}")
                    reads += a[1] * size
                    value = [memory[address + i * size] for i in range(a[1])]
                else:
                    value = memory[address]
            elif op == 15:
                address, data = (values[n] for n in a[-2:])
                if isinstance(data, list):
                    if address != arguments[0][0] + writes:
                        raise ValueError(f"wrong vector store address {address}")
                    writes += len(data) * 4
                for i, item in enumerate(data if isinstance(data, list) else [data]):
                    target = address + 4 * i
                    if target not in memory:
                        raise ValueError(f"out of range store at {target}")
                    memory[target] = item
                continue
            elif op == 18:
                value = slots[a[1]][a[2] - 1]
            elif op in (38, 39, 42, 44, 45, 48, 53, 54, 55, 56, 57, 58):
                x, y = (values[n] for n in a)
                if op == 42 and kind == 16 and not loose and x + y > mask:
                    return ("overflow", row[-3:]), memory, packed
                value = binary(op, x, y, mask if kind == 16 else 0xffffffff)
            elif op == 69:
                value = [values[a[-1]]] * a[0]
            elif op == 70:
                packed += 1
                value = [binary(a[2], x, y, 0xffffffff)
                         for x, y in zip(values[a[3]], values[a[4]], strict=True)]
            elif op == 71:
                value = values[a[-1]][a[0]]
            elif op == 72:
                value = values[a[-2]].copy()
                value[a[0]] = values[a[-1]]
            elif op == 73:
                value = any(values[a[-1]])
            elif op in (76, 77):
                block = a[0] if op == 76 or values[a[2]] else a[1]
                break
            elif op == 78:
                return (values[a[0]] if a else None), memory, packed
            else:
                raise ValueError(f"unexpected instruction {row}")
            values[index_id] = value
        else:
            raise ValueError(f"no terminator in block {block}")
    raise ValueError("execution budget exhausted")


def binary(op, x, y, mask):
    if op == 38:
        return x * y
    if op == 39:
        return x / y
    if op == 42:
        return x + y
    if op == 44:
        return (x + y) & mask
    if op == 45:
        return (x - y) & mask
    if op == 48:
        return x & y
    return {53: x == y, 54: x != y, 55: x < y, 56: x <= y,
            57: x > y, 58: x >= y}[op]


def scenarios(name, width, bits):
    # The output starts on an element boundary, sometimes in the
    # middle of a register. Distances are in elements, not bytes.
    if name == "copy":
        lanes = width // 4
        for n in (0, 1, lanes - 1, lanes, lanes + 1, 2 * lanes + 3):
            for gap in (0, 1, -1, lanes - 1, lanes, 32):
                for base in (256, 260):
                    dst = base + gap * 4
                    memory = {p + 4 * i: (p // 4 + i) ** 2
                              for p in (base, dst) for i in range(n)}
                    yield [(dst, n), (base, n)], memory, n >= lanes and not 0 < gap < lanes, None
        for length in (1, lanes, lanes + 1):
            n = lanes + 2
            memory = {256 + 4 * i: i for i in range(length)}
            memory.update({512 + 4 * i: 0 for i in range(n)})
            yield [(512, n), (256, length)], memory, length >= lanes, "bounds"
    if name == "search-u8":
        for hit in (0, 7, 15, 16, 33, 35):
            memory = {17 + i: int(i in (hit, hit + 1)) for i in range(35)}
            yield [(17, 35), 1], memory, True, None
    if name in ("steps-load", "steps-trap", "steps-f64"):
        lanes = width // 8
        for n in (0, 1, lanes - 1, lanes, lanes + 1, 2 * lanes + 1):
            if name == "steps-load":
                yield [(264, n)], {264 + i * 8: 1.5 + i for i in range(n)}, n >= lanes, None
            elif name == "steps-f64":
                yield [n], {}, n >= lanes, None
            else:
                yield [n, 3], {}, n >= lanes, None
        if name == "steps-trap":
            for at in (1, lanes - 1, lanes + 1):
                yield [2 * lanes + 1, (1 << bits) - at], {}, at >= lanes, "overflow"


def compare(name, profile, before, after, width):
    bits = 32 if profile == "rv32" else 64
    runs = 0
    for args, memory, packed, trap in scenarios(name, width or 16, bits):
        baseline = execute(before, args, memory, bits)
        result = execute(after, args, memory, bits)
        if baseline[:2] != result[:2] or (trap and result[0][0] != trap):
            raise ValueError(f"{name}-{profile} {args}: {baseline} != {result}")
        if bool(result[2]) != (packed and before != after):
            raise ValueError(f"{name}-{profile} {args}: unexpected vector path {result}")
        runs += 1
    return runs
