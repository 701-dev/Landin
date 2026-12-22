"""Audit Curve25519 secret flow on every target and standard fixture profile.

Use module-qualified IR to check the complete inventory and call boundaries.
Slice descriptors and addresses are public. The shared audit marks their
contents secret, including constant-index loads, and checks scalar arguments
on both sides of each call. Check the final machine instructions separately.
"""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

if __package__:
    from .aead_flow import PROFILES
    from .hash_flow import TARGETS, audit, audit_equality, secret_parameters, status_comparison
else:
    from aead_flow import PROFILES
    from hash_flow import TARGETS, audit, audit_equality, secret_parameters, status_comparison


SOURCE = Path("scripts/crypto/curve.ldn")
MODULE = "core.curve25519."
FIELD = "address of [10]u32"
SLICE = "elements 2 of usize"
EQUALITY = "core.mem.equal_constant_time"
OVERLAPS = "core.mem.overlaps"
STATE = "address of struct (" + "[10]u32," * 8 + "[32]u8,u32) nominal x_state"
POINT_SHAPE = "struct (" + ",".join(["[10]u32"] * 4) + ") nominal ed_point"
POINT = "address of " + POINT_SHAPE
PTR = "pointer to " + POINT_SHAPE
# Each contract gives the lowered parameter shapes and the 1-based positions
# of secret scalars. A renamed slot cannot change its classification.
KERNELS = {
    "fe_reduce": ((FIELD,), ()),
    "fe_add": ((FIELD, SLICE, SLICE), ()),
    "fe_sub": ((FIELD, SLICE, SLICE), ()),
    "fe_mul": ((FIELD, SLICE, SLICE), ()),
    "fe_sq": ((FIELD, SLICE), ()),
    "fe_inv": ((FIELD, SLICE), ()),
    "fe_decode": ((FIELD, SLICE), ()),
    "fe_encode": ((SLICE, SLICE), ()),
    "x_swap": ((FIELD, FIELD, "u32"), (3,)),
    "x_step": ((STATE,), ()),
    "x25519": ((SLICE, SLICE, SLICE), ()),
    "ed_wipe": ((POINT,), ()),
    "ed_add": ((PTR, PTR), ()),
    "ed_double": ((POINT,), ()),
    "ed_swap": ((FIELD, FIELD, "u32"), (3,)),
    "ed_swap_points": ((POINT, POINT, "u32"), (3,)),
    "ed_mul": ((POINT, POINT, SLICE), ()),
    "ed_base": ((POINT, SLICE), ()),
    "ed_encode": ((PTR, SLICE), ()),
    "ed_base_encoded": ((SLICE, SLICE), ()),
    "ed_hash": ((SLICE,) * 4, ()),
    "ed_expand": ((SLICE, SLICE), ()),
    "ed_public": ((SLICE, SLICE), ()),
    "ed_sign": ((SLICE,) * 3, ()),
    "ed_borrow": ((SLICE,), ()),
    "ed_reduce": ((SLICE, SLICE), ()),
    "ed_mul_add": ((SLICE,) * 4, ()),
    "ed_diff": ((SLICE, SLICE), ()),
    "ed_decode_negative": ((POINT, SLICE), ()),
    "ed_small_mask": ((POINT,), ()),
    "ed_equation": ((SLICE,) * 3, ()),
    "ed_valid_key": ((SLICE,), ()),
    "ed_verify": ((SLICE,) * 3, ()),
}
SIGNATURES = {MODULE + name: contract for name, contract in KERNELS.items()}
SIGNATURES["core.bits.ct_eq"] = (("u32", "u32"), (1, 2))
SIGNATURES[EQUALITY] = ((SLICE, SLICE), ())
SIGNATURES[OVERLAPS] = ((SLICE, SLICE), ())
CALLS = {*SIGNATURES, "core.mem.zero_explicit", "core.panic.require",
         "core.sha2.new_512", "core.sha2.update_512", "core.sha2.finalize_512"}
PRODUCTS = {MODULE + name for name in ("fe_reduce", "fe_mul", "fe_sq", "ed_mul_add")}
# Some profiles only forward buffer addresses. Require the operation that
# consumes them to be present as a call or inlined body in those profiles.
FORWARDERS = {
    MODULE + "fe_sq": MODULE + "fe_mul",
    MODULE + "fe_inv": MODULE + "fe_mul",
    MODULE + "x_step": MODULE + "fe_mul",
    MODULE + "ed_wipe": "core.mem.zero_explicit",
    MODULE + "ed_add": MODULE + "fe_mul",
    MODULE + "ed_double": MODULE + "fe_mul",
    MODULE + "ed_base": MODULE + "fe_mul",
    MODULE + "ed_base_encoded": MODULE + "ed_encode",
    MODULE + "ed_hash": "core.sha2.finalize_512",
    MODULE + "ed_public": MODULE + "ed_expand",
    MODULE + "ed_sign": MODULE + "ed_mul_add",
}
COMPACT_FORWARDERS = {
    **FORWARDERS,
    MODULE + "ed_base": MODULE + "ed_mul",
    MODULE + "ed_double": MODULE + "ed_add",
}
# Verification can branch on public encodings. Keep its entry and the
# helpers which do so unreachable from secret-bearing kernels.
PUBLIC = {MODULE + name for name in (
    "ed_decode_negative", "ed_equation", "ed_valid_key", "ed_verify")}


def check_kernel(body, forwarders=FORWARDERS, *, wide=False):
    signatures = SIGNATURES
    if wide:
        signatures = {
            key: (tuple(t.replace("[10]u32", "[5]u64") for t in types), positions)
            for key, (types, positions) in SIGNATURES.items()
        }
    name = body.split()[2]
    if name not in SIGNATURES:
        raise ValueError(f"unknown kernel {name}")
    if name == EQUALITY:
        secret_parameters(body, name, SIGNATURES)
        audit_equality(body)
        return
    if name == OVERLAPS:
        secret_parameters(body, name, SIGNATURES)
        # Its callers may use this result in control flow. Only slice
        # descriptors may be read, even when the slices hold secrets.
        if re.search(r"^  inline |^    \d+ (?:CALL|LOAD_INDIRECT|LOAD_ELEMENT)\b"
                     r"|^    \d+ LOAD_FIELD (?!usize )", body, re.M):
            raise ValueError(f"{name}: expected address and length operations only")
        audit(body, kernels=(OVERLAPS,), public_inputs=True)
        return
    result = "none"
    if name in PUBLIC or name == MODULE + "x25519":
        result = "bool"
    elif name in ("core.bits.ct_eq", MODULE + "ed_borrow", MODULE + "ed_diff",
                  MODULE + "ed_small_mask"):
        result = "u32"
    if wide and name == MODULE + "ed_diff":
        result = "u64"
    if f" result {result} signature " not in body.partition("\n")[0]:
        raise ValueError(f"{name}: unexpected result signature")
    audit(body, kernels=CALLS if name in PUBLIC else CALLS - PUBLIC - {EQUALITY},
          signatures=signatures, products=PRODUCTS,
          native64_products={MODULE + "fe_mul", MODULE + "fe_reduce"} if wide else (), forwarders=forwarders,
          public_inputs=name in PUBLIC, public_calls=(OVERLAPS,),
          disclosure=status_comparison(body) if name == MODULE + "x25519" else None)


def routines(dump):
    # Resolve dump-local pointer identities and normalize only the
    # optimizer's by-reference representation of a slice descriptor.
    dump = re.sub(r" nominal \d+ ", " nominal ", dump)
    pointees = dict(re.findall(r"^pointee (\d+) (.+)$", dump, re.M))
    for body in re.split(r"^item ", dump, flags=re.M):
        header = body.partition("\n")[0].split()
        if len(header) < 3 or header[1] != "ROUTINE" or not (
                header[2].startswith(MODULE) or header[2] in SIGNATURES):
            continue
        body = re.sub(r"usize pointee (\d+) param ",
                      lambda m: "pointer to " + pointees[m[1]] + " param ", body)
        body = re.sub(r"address of \[2\]usize param (\d+) home \d+",
                      r"elements 2 of usize param \1", body)
        # A trailing result annotation is not an operand.
        yield header[2], re.sub(r" pointee \d+$", "", body, flags=re.M)


def check_dump(dump, forwarders=FORWARDERS, *, wide=False):
    seen = set()
    for name, body in routines(dump):
        if name not in SIGNATURES or name in seen:
            raise ValueError(f"unexpected or duplicate kernel {name}")
        seen.add(name)
        check_kernel(body, forwarders, wide=wide)
    if missing := SIGNATURES.keys() - seen:
        raise ValueError(f"missing kernels {sorted(missing)}")
    return len(seen)


def check(refine, target, profile, ir):
    """Audit the curve inventory for TARGET at PROFILE; the count audited."""
    optimize, specialize = profile.split("/")
    subprocess.run([refine, "compile", "--library=.", "--target=" + target,
                    "--optimize=" + optimize, "--specialize=" + specialize,
                    "--emit=ir-annotated", SOURCE, "-o", ir], check=True)
    compact = target in ("cortex-m0", "rv32", "xtensa")
    return check_dump(ir.read_text(), COMPACT_FORWARDERS if compact else FORWARDERS, wide=not compact)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        ir = Path(work) / "curve.ir"
        for target in TARGETS:
            for profile in PROFILES:
                count = check(args.refine, target, profile, ir)
                print(target, profile, count, "curve kernels checked")


if __name__ == "__main__":
    main()
