"""Conservative secret-flow check on refine's compact backend input."""

import argparse
from pathlib import Path
import re


def matches(header, link):
    if link.startswith("@"):
        return f" ROUTINE {link[1:]} " in header and " link " not in header
    return f" link {link} " in header


def routine(dump, link):
    bodies = [item for item in re.split(r"^item ", dump, flags=re.M)
              if matches(item.partition("\n")[0], link)]
    if len(bodies) != 1:
        raise ValueError(f"expected one definition of {link}")
    return bodies[0]


# Only operations with understood data flow are admitted. In particular,
# no opaque calls, inline assembly, indirect writes or aggregate copies.
PURE = set("""
NUMBER LOAD STORE LEAVE JUMP BITWISE_AND BITWISE_OR BITWISE_XOR COMPLEMENT
WRAPPING_SUBTRACT WRAPPING_ADD SHIFT_LEFT SHIFT_RIGHT
""".split())
# Materializing even a returned bool can select a branch on a backend
# without a flag-to-register instruction. Apply the same rule everywhere.
SINK = dict.fromkeys("""
EQUAL_TO NOT_EQUAL_TO LESS_THAN GREATER_THAN LESS_OR_EQUAL GREATER_OR_EQUAL
LOGICAL_NOT
""".split(), "comparison") | {
    "BRANCH": "branch", "DIVIDE": "division", "REMAINDER": "division",
    "STORAGE_ADDRESS": "address", "POINTER_ADDRESS": "address",
    "SLICE_ADDRESS": "address", "LOAD_INDIRECT": "address",
}


def findings(dump, link, secrets):
    body = routine(dump, link)
    params = {name: slot for slot, name in re.findall(
        r"^  slot (\d+) (\w+) (?:[iu](?:8|16|32|64|size)|bool) param \d+$",
        body, re.M)}
    if not secrets or not set(secrets) <= params.keys():
        raise ValueError(f"{link}: expected scalar secret parameters from {list(params)}")
    slots = {params[name] for name in secrets}
    values = set()
    instructions = []
    for line in body.splitlines()[1:]:
        if line.startswith(("  slot ", "  inline ", "  block ")):
            continue
        match = re.fullmatch(r"    (\d+) (\w+)(.*)", line)
        if not match:
            raise ValueError(f"{link}: unsupported IR {line}")
        number, op, detail = match.groups()
        if op not in PURE and op not in SINK:
            raise ValueError(f"{link}: unsupported operation {op}")
        before, _, after = detail.partition("<-")
        refs = re.findall(r"\b\d+\b", after)
        storage = re.findall(r"\bslot (\d+)", before)
        if (op in {"LOAD", "STORE"} and len(storage) != 1 or
                op not in {"LOAD", "JUMP", "LEAVE", "NUMBER", "STORAGE_ADDRESS"}
                and not refs):
            raise ValueError(f"{link}: missing operand in {line}")
        instructions.append((number, op, storage, refs))
    count = int(re.search(r" values (\d+)", body.splitlines()[0])[1])
    if not count or len(instructions) != count:
        raise ValueError(f"{link}: incomplete IR")
    # Union across paths, including back edges. Never kill a tainted slot.
    errors = set()
    while True:
        size = len(slots) + len(values)
        for number, op, storage, refs in instructions:
            tainted = not values.isdisjoint(refs)
            if op != "STORE":
                tainted |= not slots.isdisjoint(storage)
            if tainted and op in SINK:
                errors.add(f"{link}:{number}: secret {SINK[op]} ({op})")
            if op.startswith("SHIFT_") and refs[-1] in values:
                errors.add(f"{link}:{number}: secret shift count")
            if tainted and op == "STORE":
                slots.update(storage)
            # Even a public pointer can refer to secret data.
            if tainted or op == "LOAD_INDIRECT":
                values.add(number)
        if size == len(slots) + len(values):
            return sorted(errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ir", type=Path)
    parser.add_argument("link")
    parser.add_argument("secret", nargs="+")
    args = parser.parse_args()
    try:
        problems = findings(args.ir.read_text(), args.link, args.secret)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if problems:
        raise SystemExit("\n".join(problems))
    print(f"{args.link}: no secret sinks")
