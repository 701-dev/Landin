"""Check the AEAD kernels in compact IR for every standard fixture profile."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

if __package__:
    from .hash_flow import TARGETS, audit, routine
else:
    from hash_flow import TARGETS, audit, routine


# List each kernel explicitly. A missing definition fails the check. Only
# lengths, counters, indices and buffer addresses cross as public values.
KERNELS = {
    "chacha": ("chacha_quarter", "chacha_block", "chacha_xor", "poly_init",
               "poly_block", "poly_feed", "poly_finish", "chacha_auth", "chacha_diff"),
    "gcm": ("gcm_double", "gcm_multiply", "gcm_subword", "gcm_word", "gcm_expand",
            "gcm_mix", "gcm_encrypt", "gcm_counter", "gcm_crypt", "gcm_product",
            "gcm_absorb", "gcm_authenticate", "gcm_difference"),
}
PROFILES = ("none/off", "size/off", "size/auto", "speed/auto")
# The public wrappers, audited through their length checks to the one
# status each may disclose: seal none, open whether the whole tag
# difference its fold routine returns is zero.
WRAPPERS = ("seal", "open")
FOLD = {"chacha": "chacha_diff", "gcm": "gcm_difference"}
HELPERS = {"chacha": ("chacha_lengths", "require"), "gcm": ("gcm_check", "gcm_wipe")}
FORWARD = {"chacha": "chacha_xor", "gcm": "gcm_crypt"}


def fold_status(dump, body, fold):
    """The value number of open's one disclosed status: a zero test of the
    fold routine's result, read after the fold returned. That is the
    result of a call to it, or, inlined, a load of the slot standing for
    its return slot in a block outside every block inlined from it."""
    header = body.partition("\n")[0]
    calls = re.findall(rf"^    (\d+) CALL u32 callee \d+ {fold} signature \d+ ", body, re.M)
    results = set(calls)
    inlines = re.findall(rf"^  inline (\d+) callee \d+ {fold}$", body, re.M)
    if inlines:
        callee = routine(dump, "@" + fold)
        ret = re.search(r"^  slot (\d+) \S+ u32 return$", callee, re.M)
        if not ret:
            raise ValueError(f"{fold}: no return slot")
        slots = set()
        for k in inlines:
            slots.update(re.findall(rf"^  slot (\d+) \S+ u32 inline {k} from {ret[1]}$", body, re.M))
        inside = set()
        blocks = re.findall(r"^  block (\d+) .*?BLOCK length (\d+)(?: inline (\d+))?$", body, re.M)
        values = [m for m in re.finditer(r"^    (\d+) (\w+)(.*)$", body, re.M)]
        at = 0
        for _, length, k in blocks:
            for m in values[at:at + int(length)]:
                if k in inlines:
                    inside.add(m[1])
            at += int(length)
        for m in values:
            slot = re.fullmatch(r" u32 slot (\d+)", m[3])
            if m[2] == "LOAD" and slot and slot[1] in slots and m[1] not in inside:
                results.add(m[1])
    # Unoptimized code keeps the result in a temporary: a slot whose one
    # store is that result.
    stores = {}
    for slot, value in re.findall(r"^    \d+ STORE slot (\d+) <- (\d+)$", body, re.M):
        stores.setdefault(slot, []).append(value)
    held = {slot for slot, defs in stores.items() if len(defs) == 1 and defs[0] in results}
    results.update(n for n, slot in re.findall(r"^    (\d+) LOAD u32 slot (\d+)$", body, re.M)
                   if slot in held)
    zeros = set(re.findall(r"^    (\d+) NUMBER u32 0$", body, re.M))
    tests = [n for n, a, b in re.findall(
        r"^    (\d+) (?:EQUAL_TO|NOT_EQUAL_TO) bool <- (\d+) (\d+)$", body, re.M)
        if {a, b} & results and {a, b} & zeros]
    if len(tests) != 1:
        raise ValueError(f"{header.split()[2]}: expected one zero test of {fold}'s whole result, "
                         f"found {len(tests)}")
    return tests[0]


def check_wrapper(dump, algorithm, name):
    body = routine(dump, "@" + name)
    status = fold_status(dump, body, FOLD[algorithm]) if name == "open" else None
    audit(body, kernels=KERNELS[algorithm], helpers=HELPERS[algorithm],
          forwarders={name: FORWARD[algorithm]}, status=status)


def check(refine, target, profile, algorithm, ir):
    optimize, specialize = profile.split("/")
    source = Path("compiler/tests/fixtures/runtime") / ("library-shared-" + algorithm)
    subprocess.run([refine, "compile", "--library=.", "--target=" + target,
                    "--optimize=" + optimize, "--specialize=" + specialize,
                    "--emit=ir", source / "main.ldn", "-o", ir], check=True)
    dump = ir.read_text()
    for name in KERNELS[algorithm]:
        audit(routine(dump, "@" + name), kernels=KERNELS[algorithm])
    for name in WRAPPERS:
        check_wrapper(dump, algorithm, name)
    return len(KERNELS[algorithm]) + len(WRAPPERS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        for target in TARGETS:
            for profile in PROFILES:
                for algorithm in KERNELS:
                    check(args.refine, target, profile, algorithm, Path(work) / "aead.ir")
                print(target, profile, "22 AEAD kernels and 4 wrappers checked")


if __name__ == "__main__":
    main()
