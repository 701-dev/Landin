"""Check the AEAD kernels in annotated IR for every standard fixture profile."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

if __package__:
    from .hash_flow import TARGETS, audit, audit_equality, routine
else:
    from hash_flow import TARGETS, audit, audit_equality, routine


# List each kernel explicitly. A missing definition fails the check. Only
# lengths, counters, indices and buffer addresses cross as public values.
KERNELS = {
    "chacha": ("chacha_rounds", "chacha_block", "chacha_xor", "poly_init",
               "poly_block", "poly_feed", "poly_finish", "chacha_auth"),
    "gcm": ("gcm_double", "gcm_multiply", "gcm_square", "gcm_subword", "gcm_word", "gcm_expand",
            "gcm_mix", "gcm_encrypt", "gcm_counter", "gcm_crypt", "gcm_product",
            "gcm_absorb", "gcm_authenticate", "gcm_tag"),
}
# The 32-bit targets: bitsliced AES on two blocks, GHASH by 32-bit
# products with masked operands, ChaCha in scalars on Cortex-M and
# through chacha_rounds elsewhere. Only encrypt_block calls the 32-bit
# gcm_encrypt, so BLOCK checks both with the fixture that calls it.
NARROW = {
    "chacha": ("chacha_block", "chacha_xor", "poly_init", "poly_block", "poly_feed",
               "poly_finish", "chacha_auth"),
    "gcm": ("gcm_double", "gcm_transpose32", "gcm_sbox32", "gcm_subword32", "gcm_expand",
            "gcm_encrypt2", "gcm_reverse32", "gcm_operands", "gcm_word", "gcm_crypt",
            "gcm_product", "gcm_absorb", "gcm_authenticate", "gcm_tag"),
}
# The one-block primitive and its 32-bit adapter, compiled from the
# fixture that calls encrypt_block. The key schedule and cipher are the
# kernels above.
BLOCK = "library-shared-aes-block"
BLOCK_KERNELS = {
    True: ("gcm_double", "gcm_multiply", "gcm_square", "gcm_subword", "gcm_word",
           "gcm_expand", "gcm_mix", "gcm_encrypt", "encrypt_block"),
    False: ("gcm_double", "gcm_transpose32", "gcm_sbox32", "gcm_subword32", "gcm_word",
            "gcm_expand", "gcm_encrypt2", "gcm_encrypt", "encrypt_block"),
}
WIDE_GCM = ("gcm_spread", "gcm_transpose", "gcm_shiftrows", "gcm_reverse")
GCM_TARGETS = frozenset(t for t in TARGETS if t.endswith(("x86-64", "arm64")))
WIDE_TARGETS = frozenset(t for t in TARGETS if t not in ("cortex-m0", "rv32", "xtensa"))
PROFILES = ("none/off", "size/off", "size/auto", "speed/auto")
# The public wrappers, audited through their length and overlap checks to
# the one status each may disclose: seal none, open the bit
# mem.equal_constant_time returns for the whole tag, which
# audit_equality checks on its own.
WRAPPERS = ("seal", "open")
EQUALITY = "equal_constant_time"
HELPERS = {"chacha": ("chacha_lengths", "require", "overlaps"),
           "gcm": ("gcm_check", "gcm_wipe", "require", "overlaps")}
FORWARD = {"chacha": "chacha_xor", "gcm": "gcm_crypt"}


def equality_status(body):
    """Open's one disclosed status: the bit mem.equal_constant_time
    returns. Called, its result is public by the comparison's own audit;
    inlined, it is the one zero test of the comparison's fold inside the
    blocks inlined from it, which the audit then lets choose the path."""
    header = body.partition("\n")[0]
    calls = re.findall(rf"^    \d+ CALL bool callee \d+ (?:core\.mem\.)?{EQUALITY} signature ", body, re.M)
    inlines = re.findall(rf"^  inline (\d+) callee \d+ (?:core\.mem\.)?{EQUALITY}$", body, re.M)
    if len(calls) + len(inlines) != 1:
        raise ValueError(f"{header.split()[2]}: expected one comparison of the whole tag, "
                         f"found {len(calls) + len(inlines)}")
    if calls:
        return None
    inside = set()
    blocks = re.findall(r"^  block (\d+) .*?BLOCK length (\d+)(?: inline (\d+))?$", body, re.M)
    values = list(re.finditer(r"^    (\d+) (\w+)(.*)$", body, re.M))
    at = 0
    for _, length, k in blocks:
        if k in inlines:
            inside.update(m[1] for m in values[at:at + int(length)])
        at += int(length)
    zeros = set(re.findall(r"^    (\d+) NUMBER u32 0$", body, re.M))
    tests = [n for n, a, b in re.findall(
        r"^    (\d+) (?:EQUAL_TO|NOT_EQUAL_TO) bool <- (\d+) (\d+)$", body, re.M)
        if n in inside and {a, b} & zeros]
    if len(tests) != 1:
        raise ValueError(f"{header.split()[2]}: expected one zero test of the inlined "
                         f"comparison's fold, found {len(tests)}")
    return tests[0]


def check_wrapper(dump, algorithm, name, kernels=None):
    if kernels is None:
        kernels = KERNELS[algorithm]
    body = routine(dump, "@" + name)
    # The overlap checks read only addresses and lengths. Only open compares
    # the tag; seal discloses nothing, so it may not call the comparison.
    public_calls = ("overlaps", "core.mem.overlaps")
    helpers = HELPERS[algorithm]
    status = None
    if name == "open":
        status = equality_status(body)
        public_calls += (EQUALITY, f"core.mem.{EQUALITY}")
        helpers += (EQUALITY,)
    audit(body, kernels=kernels, helpers=helpers,
          forwarders={name: FORWARD[algorithm]}, status=status,
          public_calls=public_calls)


def check(refine, target, profile, algorithm, ir):
    optimize, specialize = profile.split("/")
    source = Path("compiler/tests/fixtures/runtime") / (
        BLOCK if algorithm == "block" else "library-shared-" + algorithm)
    subprocess.run([refine, "compile", "--library=.", "--target=" + target,
                    "--optimize=" + optimize, "--specialize=" + specialize,
                    "--emit=ir-annotated", source / "main.ldn", "-o", ir], check=True)
    # Keep the annotated address origins. Local calls use the same
    # unqualified names as the signature inventory.
    module = "gcm" if algorithm == "block" else algorithm
    dump = ir.read_text().replace(f"core.{module}.", "").replace("core.mem.", "").replace("core.panic.", "")
    dump = re.sub(r" pointee \d+$", "", dump, flags=re.M)
    wide = target in WIDE_TARGETS
    if wide:
        kernels = KERNELS[module] + (WIDE_GCM if target in GCM_TARGETS and module == "gcm" else ())
    else:
        kernels = NARROW[module]
        if algorithm == "chacha" and target != "cortex-m0":
            kernels = ("chacha_rounds", *kernels)
    if algorithm == "block":
        # The primitive reaches the key schedule and the cipher only. Its
        # key and block are secret; their lengths are public.
        kernels = BLOCK_KERNELS[wide]
        for name in kernels[:-1]:
            audit(routine(dump, "@" + name), kernels=kernels)
        audit(routine(dump, "@encrypt_block"), kernels=kernels, helpers=HELPERS["gcm"])
        return len(kernels)
    native = ("poly_block",) if wide else ()
    if target in GCM_TARGETS:
        native += ("gcm_absorb",)
    for name in kernels:
        audit(routine(dump, "@" + name), kernels=kernels,
              products=("poly_block", "poly_init", "poly_finish", "gcm_absorb", *(() if wide else ("gcm_product",))),
              native64_products=native)
    audit_equality(routine(dump, "@equal_constant_time"))
    for name in WRAPPERS:
        check_wrapper(dump, algorithm, name, kernels)
    return len(kernels) + 1 + len(WRAPPERS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        for target in TARGETS:
            for profile in PROFILES:
                count = 0
                for algorithm in (*KERNELS, "block"):
                    count += check(args.refine, target, profile, algorithm, Path(work) / "aead.ir")
                print(target, profile, count - 4, "AEAD, block and comparison kernels and 4 wrappers checked")


if __name__ == "__main__":
    main()
