"""Audit scalar secret flow inside the hash kernels in compact speed IR.

The checked kernels have public indices, loop bounds and addresses. Mark
indirect word loads, array and field reads, the SHA-3 input byte and
the two BLAKE3 message parameters secret. Immutable tables are public.
This is a local check. Review call boundaries and memory layouts separately.
"""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

if __package__:
    from .controls import TARGETS
    from .ct import SINK, routine
else:
    from controls import TARGETS
    from ct import SINK, routine


KERNELS = {
    "library-shared-hkdf": ("compress_256",),
    "crypto-hkdf-512": ("compress_512",),
    "library-shared-sha3": ("permute", "absorb"),
    "library-shared-blake3": ("mix", "compress"),
}


# Positions in the lowered signature, including hidden parameters. Names of
# slots are only debug information. Validate the entire signature when it
# carries secret scalars so a changed calling convention cannot drop one.
SCALAR_SECRETS = {
    "absorb": (("address of struct ([25]u64,usize,usize,usize)", "usize", "u8"), (3,)),
    "mix": (("address of [16]u32", "usize", "usize", "usize", "usize", "u32", "u32"),
            (6, 7)),
}


def secret_parameters(body, name):
    if name not in SCALAR_SECRETS:
        return set()
    types, positions = SCALAR_SECRETS[name]
    params = re.findall(r"^  slot (\d+) \S+ (.+?) param (\d+)(?: home \d+)?$", body, re.M)
    expected = [(kind, str(i)) for i, kind in enumerate(types, 1)]
    if (f" params {len(types)} " not in body.partition("\n")[0]
            or [(kind, index) for _, kind, index in params] != expected
            or len({slot for slot, _, _ in params}) != len(types)):
        raise ValueError(f"{name}: unexpected secret parameter signature")
    return {params[i - 1][0] for i in positions}


def audit(body):
    name = body.split()[2]
    slots = secret_parameters(body, name)
    values = set()
    # Some backends materialize the address of the constant rotation
    # table in a temporary. Require that to be its only definition.
    public = set()
    for address in re.findall(r"^    (\d+) STORAGE_ADDRESS usize storage datum \d+ rotations$", body, re.M):
        for slot in re.findall(rf"^    \d+ STORE slot (\d+) <- {address}$", body, re.M):
            if len(re.findall(rf" STORE slot {slot} <-", body)) == 1:
                public.add(slot)
    # HKDF passes its public one-byte block number as a read-only
    # slice. Only exempt a cleared counter with one direct increment.
    # A secret reaching STORE_FIELD or ADD still fails the check.
    if name in ("finalize_256", "finalize_512"):
        for slot in re.findall(r"^  slot (\d+) \S+ elements 1 of u8$", body, re.M):
            uses = re.findall(rf"^    \d+ (\w+).*?\bslot {slot}\b.*$", body, re.M)
            if sorted(uses) != ["CLEAR_ARRAY", "LOAD_FIELD", "STORAGE_ADDRESS", "STORE_FIELD"]:
                continue
            increment = (rf"^    (\d+) LOAD_FIELD u8 slot {slot} field 1\n"
                         r"    (\d+) NUMBER u8 1\n"
                         r"    (\d+) ADD u8 <- \1 \2\n"
                         rf"    \d+ STORE_FIELD slot {slot} field 1 <- \3$")
            if re.search(increment, body, re.M):
                public.add(slot)
    # PLACE_ADDRESS omits the base object in compact IR. A secret indirect
    # write can therefore reach any scalar load of the pointee type.
    pointees = dict(re.findall(r"^  slot (\d+) \S+ address of (\w+)$", body, re.M))
    # Compiler-generated call status slots cannot be addressed by the kernel.
    status = set(re.findall(r" CALL .* failure slot (\d+) <-", body))
    reloads = {}
    instructions = []
    for line in body.splitlines():
        match = re.fullmatch(r"    (\d+) (\w+)(.*)", line)
        if not match:
            continue
        number, op, detail = match.groups()
        before, _, after = detail.partition("<-")
        refs = re.findall(r"\b\d+\b", after.split(" range ")[0])
        storage = re.findall(r"\bslot (\d+)", before)
        if op == "CALL":
            if not re.search(r" (read_u32|read_u64|mix|zero_explicit|"
                             r"(?:init|new|update|finalize)_(?:256|512)) signature ", before):
                raise ValueError(f"{name}: review new call {line}")
            if " read_u" in before:
                values.add(number)
        if op == "LOAD_INDIRECT":
            values.add(number)
        elif op in ("LOAD", "LOAD_ELEMENT", "LOAD_FIELD"):
            kind = before.split()[0]
            if storage and public.isdisjoint(storage) and status.isdisjoint(storage):
                reloads.setdefault(kind, set()).add(number)
                if op != "LOAD" and kind in ("u8", "u32", "u64"):
                    values.add(number)
        instructions.append((number, op, storage, refs, line))
    if len(instructions) != int(re.search(r" values (\d+)", body)[1]) or not values:
        raise ValueError(f"{name}: missing instructions or secret inputs")
    while True:
        size = len(values) + len(slots)
        for number, op, storage, refs, line in instructions:
            secret = not values.isdisjoint(refs)
            if op in ("LOAD", "LOAD_ELEMENT", "LOAD_FIELD", "LOAD_INDIRECT"):
                if secret:
                    raise ValueError(f"{name}: secret address {line}")
                if op != "LOAD_INDIRECT" and not slots.isdisjoint(storage):
                    values.add(number)
                continue
            if not secret:
                continue
            # Module data have no slot whose reloads we can follow.
            if op.startswith("STORE") and len(storage) != 1:
                raise ValueError(f"{name}: unresolved secret store {line}")
            if op == "STORE":
                slots.update(storage)
            elif op in ("STORE_ELEMENT", "STORE_INDIRECT"):
                if refs[0] in values:
                    raise ValueError(f"{name}: secret address {line}")
                if op == "STORE_ELEMENT":
                    slots.update(storage)
                elif storage[0] in pointees:
                    values.update(reloads.get(pointees[storage[0]], ()))
                else:
                    raise ValueError(f"{name}: unresolved secret store {line}")
            elif op == "CALL" and " mix signature " in line:
                if not values.isdisjoint(refs[:-2]):
                    raise ValueError(f"{name}: secret mix index {line}")
            elif op.startswith(("SHIFT_", "ROTATE_")):
                if refs[-1] in values:
                    raise ValueError(f"{name}: secret shift {line}")
            elif op in SINK or op not in {
                "BITWISE_XOR", "BITWISE_OR", "BITWISE_AND", "COMPLEMENT",
                "WRAPPING_ADD", "WRAPPING_SUBTRACT", "CONVERSION", "CHOOSE",
            }:
                raise ValueError(f"{name}: review secret operand {line}")
            elif op == "CHOOSE" and refs[0] in values:
                raise ValueError(f"{name}: secret choice {line}")
            values.add(number)
        if size == len(values) + len(slots):
            return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        ir = Path(work) / "hash.ir"
        for target in TARGETS:
            for fixture, names in KERNELS.items():
                source = Path("compiler/tests/fixtures/runtime") / fixture / "main.ldn"
                subprocess.run([args.refine, "compile", "--library=.", "--optimize=speed",
                                "--target=" + target, "--emit=ir", source, "-o", ir], check=True)
                dump = ir.read_text()
                for name in names:
                    audit(routine(dump, "@" + name))
                if "hkdf" in fixture:
                    # HKDF and HMAC use the same local names. Select the
                    # HMAC constructor by its pad, HKDF by its three inputs.
                    bodies = re.split(r"^item ", dump, flags=re.M)
                    for function, marker in (("init", " pad elements "), ("finalize", " params 3 ")):
                        matches = [body for body in bodies if f" ROUTINE {function}_" in
                                   body.partition("\n")[0] and marker in body]
                        if len(matches) != 1:
                            raise ValueError(f"{target}: missing or ambiguous {function}")
                        audit(matches[0])
            print(target, "ten hash and KDF kernels checked")


if __name__ == "__main__":
    main()
