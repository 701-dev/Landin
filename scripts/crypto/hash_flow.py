"""Audit scalar secret flow in the hash, AEAD and curve kernels in lowered IR.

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
    "gcm_spread": (("u32",), (1,)),
    "gcm_shiftrows": (("u64",), (1,)),
    "gcm_clmul": (("u64", "u64"), (1, 2)),
    "gcm_reverse": (("u64",), (1,)),
    "gcm_double": (("u32",), (1,)),
    "gcm_multiply": (("u32", "u32"), (1, 2)),
    "gcm_square": (("u32",), (1,)),
    "gcm_mix": (("u32",), (1,)),
    "gcm_subword": (("u32",), (1,)),
    "gcm_subword32": (("address of [8]u32", "u32"), (2,)),
    "gcm_reverse32": (("u32",), (1,)),
    "absorb": (("address of struct ([25]u64,usize,usize,usize)", "usize", "u8"), (3,)),
    "mix": (("address of [16]u32", "usize", "usize", "usize", "usize", "u32", "u32"),
            (6, 7)),
}

SCALAR = r"(?:[iu](?:8|16|32|64|size)|bool)"
STORE_ARITY = {"STORE": 1, "STORE_FIELD": 1, "STORE_ELEMENT": 2, "STORE_INDIRECT": 2}


def secret_parameters(body, name, signatures=SCALAR_SECRETS):
    if name not in signatures:
        return set()
    types, positions = signatures[name]
    params = re.findall(r"^  slot (\d+) \S+ (.+?) param (\d+)(?: home \d+)?$", body, re.M)
    expected = [(kind, str(i)) for i, kind in enumerate(types, 1)]
    if (f" params {len(types)} " not in body.partition("\n")[0]
            or [(kind, index) for _, kind, index in params] != expected
            or len({slot for slot, _, _ in params}) != len(types)):
        raise ValueError(f"{name}: unexpected secret parameter signature")
    return {params[i - 1][0] for i in positions}


def status_comparison(body, operation="NOT_EQUAL_TO"):
    """Identify the final zero test feeding a bool return slot."""
    result = re.search(r"^  slot (\d+) \S+ bool return$", body, re.M)
    status = re.search(
        rf"^    (\d+) {operation} bool <- (\d+) (\d+)\n"
        r"    \d+ STORE slot (\d+) <- \1\n"
        r"(?:    (\d+) LOAD bool slot \4\n    \d+ LEAVE <- \5|    \d+ LEAVE <- \1)$",
        body, re.M)
    if (not result or not status or result[1] != status[4]
            or not re.search(rf"^    {status[3]} NUMBER u32 0$", body, re.M)):
        raise ValueError(f"{body.split()[2]}: expected final zero test")
    return status[1]


def audit_equality(body):
    """Audit the shared byte comparison, permitting only its returned bit."""
    name = body.split()[2]
    audit(body, kernels=(name,), disclosure=status_comparison(body, "EQUAL_TO"))


def audit(body, *, kernels=(), signatures=SCALAR_SECRETS,
          products=("poly_block", "poly_init", "poly_finish"),
          forwarders=(), public_inputs=False, public_calls=(), disclosure=None, status=None,
          helpers=(), native64_products=(), high32_products=()):
    name = body.split()[2]
    slots = secret_parameters(body, name, signatures)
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
    # A secret reaching the increment still fails the check.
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
    pointees = dict(re.findall(
        rf"^  slot (\d+) \S+ address of ({SCALAR})(?: inline \d+ from \d+)?$", body, re.M))
    scalars = set(re.findall(rf"^  slot (\d+) \S+ {SCALAR}(?: |$)", body, re.M))
    # Loop-invariant code motion can put an array's base in a temporary.
    # Resolve it to one local aggregate, never a module datum. A write
    # through one such temporary must reach reads through all the others.
    aggregates = set(re.findall(
        r"^  slot (\d+) \S+ (?:elements \d+ of |aggregate fields )", body, re.M))
    stores = {}
    for slot, value in re.findall(r"^    \d+ STORE slot (\d+) <- (\d+)$", body, re.M):
        stores.setdefault(slot, []).append(value)
    addresses = dict(re.findall(
        r"^    (\d+) STORAGE_ADDRESS usize storage slot (\d+)$", body, re.M))
    aliases = {slot: addresses[defs[0]] for slot, defs in stores.items()
               if len(defs) == 1 and addresses.get(defs[0]) in aggregates}
    # Compiler-generated call status slots cannot be addressed by the kernel.
    failures = set(re.findall(r" CALL .* failure slot (\d+) <-", body))
    # An indexed address into caller-owned state cannot name a local
    # scalar. Require a single definition from the original reference.
    # Every indirect load remains secret.
    indexed = set()
    if kernels:
        # Inlining can forward that parameter through scalar copies.
        refs = set(re.findall(
            r"^  slot (\d+) \S+ address of (?:struct .+|\[\d+\]u(?:32|64)) param \d+$", body, re.M))
        refs.difference_update(stores)
        # Annotated IR also identifies array fields in local aggregates
        # passed to inlined kernels. Their word reads are already secret.
        arrays = set(re.findall(r"^  slot (\d+) \S+ address of \[\d+\]u(?:32|64)(?: inline .*)?$", body, re.M))
        fields = {value for value, base in re.findall(
            r"^    (\d+) PLACE_ADDRESS usize storage slot (\d+) field \d+$", body, re.M)
                  if base in aggregates}
        refs.update(slot for slot, defs in stores.items()
                    if slot in arrays and len(defs) == 1 and defs[0] in fields)
        loads = dict(re.findall(r"^    (\d+) LOAD usize slot (\d+)$", body, re.M))
        while True:
            new = {slot for slot, defs in stores.items()
                   if len(defs) == 1 and loads.get(defs[0]) in refs}
            if new <= refs:
                break
            refs.update(new)
        for param in refs:
            # Constant element indices use PLACE_ADDRESS, with an explicit
            # path in annotated IR. Like a dynamic index into a parameter,
            # this cannot address a local scalar.
            for value in re.findall(
                    rf"^    (\d+) PLACE_ADDRESS usize storage address slot {param} "
                    r"field \d+ nested \d+$", body, re.M):
                indexed.update(slot for slot, defs in stores.items() if defs == [value])
            for value in re.findall(
                    rf"^    (\d+) STORAGE_ADDRESS usize storage address slot {param} "
                    r"(?:field \d+ )?<- \d+(?: unchecked)?$", body, re.M):
                indexed.update(slot for slot, defs in stores.items() if defs == [value])
    reloads = {}
    instructions = []
    calls = set(re.findall(r"^  inline \d+ callee \d+ (\S+)", body, re.M))
    allowed = {*kernels, *helpers, "read_u32", "zero_explicit"}
    if kernels and calls - allowed:
        raise ValueError(f"{name}: review new inline call {sorted(calls - allowed)}")
    for line in body.splitlines():
        match = re.fullmatch(r"    (\d+) (\w+)(.*)", line)
        if not match:
            continue
        number, op, detail = match.groups()
        before, _, after = detail.partition("<-")
        refs = re.findall(r"\b\d+\b", after.split(" range ")[0])
        storage = re.findall(r"\bslot (\d+)", before)
        if op in ("STORE_FIELD", "STORE_ELEMENT", "LOAD_FIELD", "LOAD_ELEMENT"):
            storage = [aliases.get(slot, slot) for slot in storage]
        if op == "CALL" and kernels:
            match = re.fullmatch(r" (\w+) callee \d+ ([\w.]+) signature \d+(?: failure slot \d+)? ", before)
            if not match or match[2] not in allowed:
                raise ValueError(f"{name}: review new call {line}")
            calls.add(match[2])
            if match[1] != "none" and not public_inputs and match[2] not in public_calls:
                values.add(number)
        elif op == "CALL":
            if not re.search(r" (read_u32|read_u64|mix|zero_explicit|require_separate|"
                             r"(?:init|new|update|finalize)_(?:256|512)) signature ", before):
                raise ValueError(f"{name}: review new call {line}")
            if " read_u" in before:
                values.add(number)
        if op in ("INDIRECT_CALL", "ASSEMBLY"):
            raise ValueError(f"{name}: opaque operation {line}")
        if op == "LOAD_INDIRECT" and not public_inputs:
            values.add(number)
        elif op in ("LOAD", "LOAD_ELEMENT", "LOAD_FIELD"):
            kind = before.split()[0]
            if storage and public.isdisjoint(storage) and failures.isdisjoint(storage):
                reloads.setdefault(kind, set()).add(number)
                if op != "LOAD" and kind in ("u8", "u32", "u64") and not public_inputs:
                    values.add(number)
        instructions.append((number, op, storage, refs, line))
    # These orchestration routines pass buffers by address. Their callees
    # consume the secret bytes.
    by_reference = ((name == "chacha_auth" and "poly_finish" in calls)
                    or (name in forwarders and forwarders[name] in calls))
    if (len(instructions) != int(re.search(r" values (\d+)", body)[1])
            or not (values or slots or by_reference or public_inputs)):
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
            if op.startswith("STORE") and (
                    len(storage) != 1
                    or (op == "STORE" and storage[0] not in scalars)
                    or (op in ("STORE_FIELD", "STORE_ELEMENT") and storage[0] not in aggregates)
                    or len(refs) != STORE_ARITY.get(op)):
                raise ValueError(f"{name}: unresolved secret store {line}")
            if op in ("STORE", "STORE_FIELD"):
                slots.update(storage)
            elif op in ("STORE_ELEMENT", "STORE_INDIRECT"):
                if refs[0] in values:
                    raise ValueError(f"{name}: secret address {line}")
                if op == "STORE_ELEMENT":
                    slots.update(storage)
                elif storage[0] in pointees:
                    if storage[0] not in indexed:
                        values.update(reloads.get(pointees[storage[0]], ()))
                else:
                    raise ValueError(f"{name}: unresolved secret store {line}")
            elif kernels and op == "CALL":
                callee = line.split(" signature ")[0].split()[-1]
                types, positions = signatures.get(callee, ((), ()))
                if len(refs) != len(types) or any(
                        ref in values and i not in positions for i, ref in enumerate(refs, 1)):
                    raise ValueError(f"{name}: unexpected secret argument {line}")
            elif kernels and op == "LEAVE" and (
                    disclosure is not None or name in (*signatures, "gcm_word")):
                # The caller marks the whole result secret.
                continue
            elif name == "chacha_xor" and re.fullmatch(
                    r"    \d+ LANEWISE array lanes [24] u64 BITWISE_XOR <- \d+ \d+", line):
                # Full blocks use two or four independent word XORs.
                # Mark the entire vector secret, as for scalar XOR.
                pass
            elif name in products and (
                    (op == "WRAPPING_MULTIPLY" and " WRAPPING_MULTIPLY u32 " in line)
                    or (op in ("WRAPPING_MULTIPLY", "MULTIPLY_HIGH")
                        and name in native64_products and f" {op} u64 " in line)
                    # D7941: RV32's u32 high product is one mulhu.
                    or (op == "MULTIPLY_HIGH" and name in high32_products
                        and " MULTIPLY_HIGH u32 " in line)):
                # Never allow wide products lowered to a variable-time helper.
                pass
            elif (name in high32_products and op == "LESS_THAN"
                  and re.search(rf"^    \d+ CONVERSION u32 <- {number}$", body, re.M)
                  and len(re.findall(rf"<- (?:\d+ )*{number}(?: |$)", body, re.M)) == 1):
                # D7941's columns: the low word's carry, `u32(s < l)`, whose
                # one use converts it to a word. A branch on it would
                # still be refused, and the machine audit checks the
                # backend selects a compare, not a branch.
                pass
            elif op == "CALL" and " mix signature " in line:
                if not values.isdisjoint(refs[:-2]):
                    raise ValueError(f"{name}: secret mix index {line}")
            elif op.startswith(("SHIFT_", "ROTATE_")):
                if refs[-1] in values:
                    raise ValueError(f"{name}: secret shift {line}")
            elif number == disclosure and op in ("EQUAL_TO", "NOT_EQUAL_TO"):
                # Only a caller-checked final status. Keep taint on the
                # result so even this bit cannot drive a branch or lookup.
                pass
            elif number == status and op in ("EQUAL_TO", "NOT_EQUAL_TO"):
                # A wrapper's one disclosed status: whether the whole fold
                # is zero. Its truth value is the result the caller sees,
                # so it may choose the path and be returned.
                continue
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


def check_target(refine, target, ir):
    """Audit the hash and KDF kernels for TARGET at speed; the count audited."""
    count = 0
    for fixture, names in KERNELS.items():
        source = Path("compiler/tests/fixtures/runtime") / fixture / "main.ldn"
        subprocess.run([refine, "compile", "--library=.", "--optimize=speed",
                        "--target=" + target, "--emit=ir", source, "-o", ir], check=True)
        dump = ir.read_text()
        for name in names:
            audit(routine(dump, "@" + name))
            count += 1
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
                count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        ir = Path(work) / "hash.ir"
        for target in TARGETS:
            count = check_target(args.refine, target, ir)
            print(target, count, "hash and KDF kernels checked")


if __name__ == "__main__":
    main()
