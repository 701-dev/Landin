"""Check the AEAD kernels in compact IR for every standard fixture profile."""
import argparse
from pathlib import Path
import subprocess
import tempfile

if __package__:
    from .hash_flow import TARGETS, audit, audit_equality, routine
else:
    from hash_flow import TARGETS, audit, audit_equality, routine


# List each kernel explicitly. A missing definition fails the check. Only
# lengths, counters, indices and buffer addresses cross as public values.
KERNELS = {
    "chacha": ("chacha_quarter", "chacha_block", "chacha_xor", "poly_init",
               "poly_block", "poly_feed", "poly_finish", "chacha_auth"),
    "gcm": ("gcm_double", "gcm_multiply", "gcm_subword", "gcm_word", "gcm_expand",
            "gcm_mix", "gcm_encrypt", "gcm_counter", "gcm_crypt", "gcm_product",
            "gcm_absorb", "gcm_authenticate", "gcm_tag"),
}
PROFILES = ("none/off", "size/off", "size/auto", "speed/auto")


def check(refine, target, profile, algorithm, ir):
    optimize, specialize = profile.split("/")
    source = Path("compiler/tests/fixtures/runtime") / ("library-shared-" + algorithm)
    subprocess.run([refine, "compile", "--library=.", "--target=" + target,
                    "--optimize=" + optimize, "--specialize=" + specialize,
                    "--emit=ir", source / "main.ldn", "-o", ir], check=True)
    dump = ir.read_text()
    for name in KERNELS[algorithm]:
        audit(routine(dump, "@" + name), kernels=KERNELS[algorithm])
    audit_equality(routine(dump, "@equal_constant_time"))
    return len(KERNELS[algorithm]) + 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        for target in TARGETS:
            for profile in PROFILES:
                for algorithm in KERNELS:
                    check(args.refine, target, profile, algorithm, Path(work) / "aead.ir")
                print(target, profile, "23 AEAD and comparison kernels checked")


if __name__ == "__main__":
    main()
