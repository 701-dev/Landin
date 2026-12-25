#!/usr/bin/env python3
"""Run the cryptography's evidence as the gate does, each check by name.

    python3 scripts/crypto/evidence.py [--refine REFINE] batch
    python3 scripts/crypto/evidence.py [--refine REFINE] schedule
    python3 scripts/crypto/evidence.py [--refine REFINE] CHECK...

Without --refine it checks $LANDIN_REFINE, or else the debug build of the
development shell's build tag, compiler/ada/build/$LANDIN_BUILD_TAG/debug.

`batch` is what every batch's `crypto` job runs: the three secret-flow
audits over the eleven native targets, the compiled leak controls, the
emitted-code controls and first-level checks on fourteen targets, the Z3
field, limb, Poly1305 and scalar proofs, the compiled arithmetic oracle,
the Wycheproof files kept under compiler/tests/crypto/wycheproof (the AEAD
files on the 32-bit kernels as well), and
the erasure scan's generated fixtures and removed-wipe controls.
`schedule` is what the nightly schedule and a full gate add: the
emitted-code matrix at every CPU level, the
wolfSSL and split-update comparisons, BLAKE3 vectors and RFC 7748's
million-step chain.  docs/crypto-verification.md says what each one checks.

Each check prints one line, `PASS NAME: counts` or `FAIL NAME: reason`, and
the run ends with the table of them.  A check that cannot run fails: a
missing compiler, solver, C compiler or wolfSSL, a skipped compiled
control, a missing routine, a vector file whose digest is not the pinned
one, a solver's `unknown` or a Z3 other than the pinned version.  Nothing
is skipped.  Run it from the checkout in the development shell; it reads
no network.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import lane_refine  # noqa: E402

from scripts.crypto import (aead, aead_flow, arithmetic, arithmetic_proof, curve,
                            curve_flow, erasure, field, hash_flow, hkdf, limb_math,
                            machine_flow, reference, stream, vectors)
from scripts.crypto.hash_flow import TARGETS
from scripts.crypto.aead_flow import PROFILES

#  The Z3 the development shell and the gate's nix-tools hold (flake.nix,
#  nixpkgs at nix-packages' revision).  Another version is a stale input.
Z3_VERSION = "4.16.0"
#  The wolfSSL nix-packages builds, the last version nixpkgs carried.
WOLFSSL_VERSION = "5.9.1"
#  The Wycheproof files of C2SP/wycheproof cb2308fa39a7451e03405ef4796d62dc9924d82d,
#  held in the tree; their runners pin each file's digest.
VECTORS = ROOT / "compiler/tests/crypto/wycheproof"
#  A query on a shared runner takes longer than on a contributor's host;
#  `unknown` after this many seconds fails the proof.
SOLVER_SECONDS = 60
#  The compiled controls, run with LANDIN_REFINE set; a skip fails.
COMPILED = ("scripts.tests.test_crypto", "scripts.tests.test_crypto_curve")
#  The four of them that compile with refine; each must run and pass.
REQUIRED_CONTROLS = (
    "scripts.tests.test_crypto.CurveFlowTests.test_compiled_curve_leaks",
    "scripts.tests.test_crypto.HashFlowTests.test_compiled_aead_leaks",
    "scripts.tests.test_crypto.HashFlowTests.test_compiled_hash_leaks",
    "scripts.tests.test_crypto.HashFlowTests.test_compiled_digest_store_leak",
)
#  What the audits cover, written here rather than read from the tuples
#  the audits and the word controls share: a target or profile dropped
#  from those, or written twice, is a check that no longer covers it.
EXPECTED_TARGETS = (
    "linux-x86-64", "linux-arm64", "linux-rv64", "darwin-arm64",
    "freebsd-x86-64", "freebsd-arm64", "windows-x86-64", "windows-arm64",
    "cortex-m0", "rv32", "xtensa",
)
EXPECTED_PROFILES = ("none/off", "size/off", "size/auto", "speed/auto")
#  The AEAD audit: kernels and wrappers, and the one-block primitive's
#  nine routines (aead_flow.BLOCK_KERNELS).
HASH_KERNELS, AEAD_KERNELS, BLOCK_ROUTINES, CURVE_ROUTINES = 10, 24 + 4, 9, 39
#  The curve's 32-bit field and comb add five routines on the three
#  32-bit targets, and RV32's shared rows one more there.
CURVE_NARROW, CURVE_RV32 = 5, 1
#  The emitted-code check: the native targets and the three WebAssembly
#  ones, the routines of the three inventories in each configuration,
#  and the 13 controls on each target.
MACHINE_TARGETS = EXPECTED_TARGETS + ("wasm32", "wasm32-wasi", "wasm32-browser")
MACHINE_ROUTINES, MACHINE_CONTROLS = 82 + 9, 13

BATCH = ("hash-flow", "aead-flow", "curve-flow", "compiled-controls",
         "machine-controls", "machine-flow", "field-proof", "limb-proof",
         "arithmetic-proof", "arithmetic-oracle", "wycheproof",
         "erasure-fixtures", "erasure-control")
SCHEDULE = ("machine-matrix", "wolfssl", "seeded", "million")


class Unavailable(Exception):
    """A check could not run; the gate counts that as a failure."""


def parallel(jobs, function, items):
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(function, items))


def per_target(args, name, compile_one):
    """Run COMPILE_ONE(item, ir) over items, each with its own IR file."""
    def one(item):
        with tempfile.TemporaryDirectory(dir=args.work) as work:
            return item, compile_one(item, Path(work) / (name + ".ir"))
    return one


def coverage(targets, profiles=None):
    """Refuse a target or profile list other than the expected one."""
    for name, given, expected in (("targets", targets, EXPECTED_TARGETS),
                                  ("profiles", profiles, EXPECTED_PROFILES)):
        if given is None:
            continue
        given = tuple(given)
        if len(set(given)) != len(given):
            raise ValueError(f"duplicate {name}: {given}")
        if set(given) != set(expected):
            missing, extra = set(expected) - set(given), set(given) - set(expected)
            raise ValueError(f"{name} differ from the expected eleven-target, four-profile "
                             f"matrix: missing {sorted(missing)}, unexpected {sorted(extra)}")


def complete(counts, keys, each, what):
    """Every key of KEYS audited exactly EACH routines, and nothing else."""
    keys = list(keys)
    if set(counts) != set(keys) or len(counts) != len(keys):
        raise ValueError(f"{what}: audited {sorted(counts)}, expected {sorted(keys)}")
    wrong = {key: count for key, count in counts.items() if count != each}
    if wrong:
        raise ValueError(f"{what}: expected {each} per combination, got {wrong}")
    return each * len(keys)


def hash_flow_check(args):
    coverage(TARGETS)
    one = per_target(args, "hash", lambda target, ir: hash_flow.check_target(
        str(args.refine), target, ir))
    counts = dict(parallel(args.jobs, one, TARGETS))
    complete(counts, EXPECTED_TARGETS, HASH_KERNELS, "hash and KDF kernels")
    return f"{HASH_KERNELS} hash and KDF kernels at speed on {len(counts)} targets, {sum(counts.values())} audits"


def complete_aead(counts, keys, common, what):
    # Independent counts keep a dropped kernel from shrinking the contract.
    # x86-64 and arm64 add four GCM helpers; Cortex-M's ChaCha block holds
    # its rounds, one kernel fewer (D8003).
    for kind, extra in (("wide", 4), ("cortex", -1), ("other", 0)):
        def selected(key):
            wide = key[0].endswith(("x86-64", "arm64"))
            return kind == ("wide" if wide else "cortex" if key[0] == "cortex-m0" else "other")
        complete({k: v for k, v in counts.items() if selected(k)},
                 [k for k in keys if selected(k)], common + extra, what)


def aead_flow_check(args):
    coverage(TARGETS, PROFILES)
    items = [(t, p, a) for t in TARGETS for p in PROFILES for a in (*aead_flow.KERNELS, "block")]
    one = per_target(args, "aead", lambda item, ir: aead_flow.check(
        str(args.refine), *item, ir))
    counts = parallel(args.jobs, one, items)
    total = {}
    for (target, profile, _), count in counts:
        total[target, profile] = total.get((target, profile), 0) + count
    complete_aead(total, [(t, p) for t in EXPECTED_TARGETS for p in EXPECTED_PROFILES],
                  AEAD_KERNELS + BLOCK_ROUTINES, "AEAD kernels, block routines and wrappers")
    return (f"{AEAD_KERNELS - 4} shared (one fewer on Cortex-M) and 4 x86-64/arm64 AEAD and comparison kernels, "
            f"{BLOCK_ROUTINES} one-block routines and 4 wrappers on {len(TARGETS)} targets "
            f"by {len(PROFILES)} profiles, "
            f"{sum(total.values())} audits")


def curve_group(target):
    """The curve field path TARGET takes."""
    return {"cortex-m0": "halves", "xtensa": "halves", "rv32": "rv32"}.get(target, "wide")


def curve_extra(group):
    """The routines GROUP's field path adds to the shared curve inventory."""
    return {"wide": 0, "halves": CURVE_NARROW, "rv32": CURVE_NARROW + CURVE_RV32}[group]


def curve_flow_check(args):
    coverage(TARGETS, PROFILES)
    items = [(t, p) for t in TARGETS for p in PROFILES]
    one = per_target(args, "curve", lambda item, ir: curve_flow.check(
        str(args.refine), *item, ir))
    counts = {item: count for item, count in parallel(args.jobs, one, items)}
    inventory = len(curve_flow.SIGNATURES)
    if inventory != CURVE_ROUTINES + CURVE_NARROW + CURVE_RV32:
        raise ValueError(f"the curve inventory names {inventory} routines, "
                         f"not {CURVE_ROUTINES + CURVE_NARROW + CURVE_RV32}")
    keys = [(t, p) for t in EXPECTED_TARGETS for p in EXPECTED_PROFILES]
    for group in ("wide", "halves", "rv32"):
        def selected(key):
            return curve_group(key[0]) == group
        complete({k: v for k, v in counts.items() if selected(k)}, [k for k in keys if selected(k)],
                 CURVE_ROUTINES + curve_extra(group), "curve routines")
    return (f"{CURVE_ROUTINES} curve routines, {CURVE_ROUTINES + CURVE_NARROW} on Cortex-M0 "
            f"and Xtensa and {CURVE_ROUTINES + CURVE_NARROW + CURVE_RV32} on RV32, "
            f"on {len(TARGETS)} targets by {len(PROFILES)} "
            f"profiles, {sum(counts.values())} audits")


def machine_levels(args):
    """Every target and level `refine targets` lists, synthetic-32 aside,
    refused unless machine_flow.py's matrix holds exactly them."""
    listed = subprocess.run([str(args.refine), "targets"], check=True, capture_output=True,
                            text=True).stdout
    levels = {}
    for line in listed.splitlines():
        m = re.fullmatch(r"([\w-]+): ([^;]*); debug: \w+", line)
        if m and m[1] != "synthetic-32":
            levels[m[1]] = tuple(level.strip() for level in m[2].split(","))
    if set(levels) != set(MACHINE_TARGETS) or len(MACHINE_TARGETS) != len(set(MACHINE_TARGETS)):
        raise ValueError(f"refine targets lists {sorted(levels)}, expected {sorted(MACHINE_TARGETS)}")
    if levels != {t: tuple(v) for t, v in machine_flow.LEVELS.items()}:
        raise ValueError(f"machine_flow.py's levels differ from refine targets: {levels}")
    return levels


def machine_check(args, levels):
    rows, failures = machine_flow.matrix(args.refine, list(levels), sorted({l for v in levels.values() for l in v}),
                                         EXPECTED_PROFILES, jobs=args.jobs)
    print(machine_flow.table(rows, EXPECTED_PROFILES), flush=True)
    keys = [(t, l, p) for t, ls in levels.items() for l in ls for p in EXPECTED_PROFILES]
    counts = {key: rows.get(key, [0, 0])[0] for key in keys if key in rows}
    # AES replaces four portable helpers with one carryless product, and
    # drops gcm_mix from the one-block program too. SHA adds a four-round
    # helper for SHA-256 on arm64, and on Zvkn for SHA-512 as well.
    x86 = [k for k in keys if k[1] == "x86-64-v3-crypto"]
    complete({k: counts.pop(k) for k in x86 if k in counts}, x86,
             MACHINE_ROUTINES, "x86 hardware crypto routines")
    arm = [k for k in keys if k[1] in ("armv8-a+crypto", "armv8-a+crypto+sha3")]
    complete({k: counts.pop(k) for k in arm if k in counts}, arm,
             MACHINE_ROUTINES + 1, "arm64 hardware crypto routines")
    zvkn = [k for k in keys if k[1] == "rv64gcv_zvkn"]
    complete({k: counts.pop(k) for k in zvkn if k in counts}, zvkn,
             MACHINE_ROUTINES + 2, "Zvkn hardware crypto routines")
    special = arm + zvkn
    # The 32-bit field, the comb and RV32's shared rows add theirs;
    # Cortex-M's ChaCha block holds its rounds, one kernel fewer (D8003).
    narrow = [k for k in keys if machine_flow.curve_extra(k[0])]
    def narrow_count(target):
        return machine_flow.curve_extra(target) - (target == "cortex-m0")
    for extra in sorted({narrow_count(k[0]) for k in narrow}):
        keys_of = [k for k in narrow if narrow_count(k[0]) == extra]
        complete({k: counts.pop(k) for k in keys_of if k in counts}, keys_of,
                 MACHINE_ROUTINES + extra, "32-bit emitted-code routines")
    complete_aead(counts, [k for k in keys if k not in special and k not in x86
                           and k not in narrow],
                  MACHINE_ROUTINES, "emitted-code routines")
    if failures:
        raise ValueError(f"{failures} routine(s) failed or could not be checked")
    return (f"{MACHINE_ROUTINES} shared (one fewer on Cortex-M), 4 x86-64/arm64, 3 32-bit field, "
            f"2 freestanding comb and {CURVE_RV32} RV32 routines "
            f"on {len(levels)} targets at "
            f"{sum(len(v) for v in levels.values())} levels by {len(EXPECTED_PROFILES)} profiles, "
            f"{sum(row[0] for row in rows.values())} checks")


def machine_flow_check(args):
    """Every batch: each target's first level, the four profiles."""
    levels = machine_levels(args)
    return machine_check(args, {t: v[:1] for t, v in levels.items()})


def machine_matrix(args):
    """The schedule: every level of every target."""
    return machine_check(args, machine_levels(args))


def machine_controls(args):
    machine_levels(args)
    checked = machine_flow.controls(args.refine, list(MACHINE_TARGETS))
    if checked != MACHINE_CONTROLS * len(MACHINE_TARGETS):
        raise ValueError(f"checked {checked} controls, expected {MACHINE_CONTROLS * len(MACHINE_TARGETS)}")
    return (f"{MACHINE_CONTROLS} controls on {len(MACHINE_TARGETS)} targets as expected, "
            f"the truth value made by a branch on {', '.join(sorted(machine_flow.TRUTH_BY_BRANCH))}")


def compiled_controls(args):
    os.environ["LANDIN_REFINE"] = str(args.refine)
    suite = unittest.defaultTestLoader.loadTestsFromNames(COMPILED)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2,
                                     resultclass=Recording).run(suite)
    sys.stdout.write(stream.getvalue())
    return judge_tests(result)


class Recording(unittest.TextTestResult):
    """A result that keeps the identities of the tests that passed."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.passed = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.passed.append(test.id())


def judge_tests(result, required=REQUIRED_CONTROLS):
    """Every REQUIRED control passed; a skip, a failure, an error, an
    expected failure or an unexpected success fails the check."""
    problems = [f"skipped {test.id()}: {why}" for test, why in result.skipped]
    problems += [f"failed {test.id()}" for test, _ in result.failures + result.errors]
    problems += [f"expected failure {test.id()}" for test, _ in result.expectedFailures]
    problems += [f"unexpected success {test.id()}" for test in result.unexpectedSuccesses]
    problems += [f"did not pass {name}" for name in required if name not in result.passed]
    if problems or not result.testsRun:
        raise ValueError("; ".join(problems) or "no compiled control ran")
    return (f"{result.testsRun} tests, none skipped, the {len(required)} "
            "compiled leak controls among them")


def solver(args):
    z3 = shutil.which(args.z3)
    if not z3:
        raise Unavailable(f"no Z3 solver `{args.z3}` on PATH; the development shell holds it")
    run = subprocess.run([z3, "--version"], capture_output=True, text=True, check=False)
    found = re.search(r"Z3 version (\S+)", run.stdout)
    if run.returncode or not found:
        raise Unavailable(f"{z3} --version did not name a Z3 version")
    if found[1] != Z3_VERSION:
        raise Unavailable(f"Z3 {found[1]} is not the pinned {Z3_VERSION}")
    return z3


def prove(args, groups):
    z3 = solver(args)
    record = []
    for name, model in groups:
        limb_math.check_model(z3, SOLVER_SECONDS, name, model, record)
    wrong = [f"{group} / {claim} gave {status}, expected {expected}"
             for group, claim, status, expected in record if status != expected]
    if wrong:
        raise ValueError("; ".join(wrong))
    refuted = [f"{group} / {claim}" for group, claim, _, expected in record
               if expected == "sat"]
    return record, refuted


def field_proof(args):
    groups = field.models()
    record, refuted = prove(args, groups)
    if (len(groups) != 20 or "limbs / mutated product bound" not in refuted
            or "carry26 / add: limb 2 below its radix" not in refuted):
        raise ValueError("the twenty field groups, the 29-bit bound's or the strict"
                         " third limb's counterexample are missing")
    return (f"{len(groups)} groups, {len(record)} obligations under Z3 {Z3_VERSION}; "
            f"counterexamples found for {', '.join(refuted)}")


def prove_arithmetic(args):
    groups = arithmetic_proof.models()
    record, refuted = prove(args, groups)
    if len(groups) != 22 or len(record) != 74 or set(refuted) != {
        "poly bounds / 14-bit digits",
        "poly finish / lost first carry within loose bound",
        "poly finish / dropped third pass",
        "scalar control / changed order byte",
    }:
        raise ValueError("incomplete Poly1305 or scalar proof or missing counterexample")
    return (f"{len(groups)} groups, {len(record)} obligations under Z3 {Z3_VERSION}; "
            f"counterexamples found for {', '.join(refuted)}")


def limb_proof(args):
    groups = []
    for width in (8, 16, 32, 64):
        groups.append((f"u{width} add/carry", limb_math.add_carry(width)))
        groups.append((f"u{width} modular add", limb_math.modular_add(width)))
    record, refuted = prove(args, groups)
    if not refuted:
        raise ValueError("no broken variant was refuted")
    return (f"{len(groups)} groups, {len(record)} obligations under Z3 {Z3_VERSION}, "
            f"{len(refuted)} broken variants refuted")


def candidate(args, source, *, root="."):
    """Compile SOURCE at speed for this host and link it as a shared library."""
    cc = shutil.which(args.cc)
    if not cc:
        raise Unavailable(f"no C compiler `{args.cc}` to link the candidate")
    work = Path(tempfile.mkdtemp(dir=args.work))
    assembly, library = work / (source.stem + ".s"), work / (source.stem + ".so")
    subprocess.run([str(args.refine), "compile", f"--library={root}", "--optimize=speed",
                    "--emit=asm", str(source), "-o", str(assembly)], check=True)
    subprocess.run([cc, "-shared", str(assembly), "-o", str(library)], check=True)
    return library


#  The namespaces a copied library holds, what refine's --library names.
LIBRARY = ("core", "hosted", "platform", "numeric", "strings")


def narrow_library(args, arch):
    """A copy of the library whose AEAD modules take the arms the 32-bit
    target ARCH compiles, so this host runs those kernels."""
    work = Path(tempfile.mkdtemp(dir=args.work))
    for name in LIBRARY:
        shutil.copytree(ROOT / name, work / name)
    for module in ("chacha/chacha.ldn", "gcm/gcm.ldn"):
        path = work / "core" / module
        try:
            text = erasure.narrow_source(path.read_text(), arch)
        except ValueError as error:
            raise ValueError(f"core/{module}: {error}") from None
        path.write_text(text)
    return work


def narrow_vectors(args):
    """Wycheproof on the 32-bit kernels: the Cortex-M shape and the shape
    RV32 and Xtensa share."""
    counts = []
    for arch in ("cortex_m0", "rv32"):
        root = narrow_library(args, arch)
        library = ctypes.CDLL(str(candidate(args, ROOT / "scripts/crypto/aead.ldn", root=root).resolve()))
        sealed = aead.vectors(args.vectors, aead.landin_call(library, False),
                              aead.landin_call(library, True))
        counts.append(sum(valid + invalid for valid, invalid in sealed.values()))
    return counts


def wycheproof(args):
    library = ctypes.CDLL(str(candidate(args, ROOT / "scripts/crypto/aead.ldn").resolve()))
    seal, unseal = aead.landin_call(library, False), aead.landin_call(library, True)
    sealed = aead.vectors(args.vectors, seal, unseal)
    narrow = narrow_vectors(args)
    curves = curve.Candidate(candidate(args, ROOT / "scripts/crypto/curve.ldn"))
    x_rfc, ed_rfc = curve.rfc(curves)
    keys = [bytes.fromhex(vector[1]) for vector in curve.ED25519]
    invalid = [keys[0][:-1], bytes(32), b"\x01" + bytes(31), b"\xff" * 32]
    if not all(map(curves.valid_key, keys)) or any(map(curves.valid_key, invalid)):
        raise ValueError("Ed25519 public key validation mismatch")
    (x_cases, zero), ed, accepted = curve.wycheproof(curves, args.vectors)
    hmac_library = candidate(args, ROOT / "scripts/crypto/hmac.ldn")
    hmac_native = ctypes.CDLL(str(hmac_library.resolve()))
    hmac_counts = vectors.pinned_wycheproof(
        args.vectors, lambda width: vectors.landin_verifier(hmac_native, width))
    kdf = candidate(args, ROOT / "scripts/crypto/hkdf.ldn")
    hkdf_text = hkdf.check(args.vectors, ctypes.CDLL(str(kdf)))
    hmac_text = "; ".join(
        f"{name} {accepted} accepted, {refused} full tags refused, {truncated} truncated tags refused"
        for name, (accepted, refused, truncated) in hmac_counts.items())
    aead_text = ", ".join(f"{name} {valid} valid {invalid} invalid"
                          for name, (valid, invalid) in sealed.items())
    return (f"{aead_text}; the 32-bit AEAD kernels {narrow[0]} (Cortex-M) and {narrow[1]} "
            f"(RV32 and Xtensa); X25519 {x_cases} cases ({zero} zero results refused); "
            f"Ed25519 keys {len(keys)} accepted, {len(invalid)} refused; "
            f"Ed25519 {ed.get('valid', 0)} valid, {ed.get('invalid', 0)} invalid, "
            f"{ed.get('acceptable', 0)} acceptable ({accepted} accepted, {ed.get('acceptable', 0) - accepted} refused); "
            f"RFC 7748 {x_rfc} and RFC 8032 {ed_rfc} vectors; {hmac_text}; {hkdf_text}")


def wolfssl_library(args):
    if args.wolfssl:
        path = args.wolfssl
    else:
        config = shutil.which("wolfssl-config")
        if not config:
            raise Unavailable("no wolfssl-config on PATH and no --wolfssl; "
                              "the development shell holds the pinned wolfSSL")
        libs = subprocess.run([config, "--libs"], capture_output=True, text=True,
                              check=True).stdout
        found = re.search(r"-L(\S+)", libs)
        if not found:
            raise Unavailable(f"wolfssl-config --libs named no directory: {libs.strip()}")
        path = Path(found[1]) / "libwolfssl.so"
    library = ctypes.CDLL(str(Path(path).resolve()))
    library.wolfSSL_lib_version.restype = ctypes.c_char_p
    version = library.wolfSSL_lib_version().decode()
    if version != WOLFSSL_VERSION:
        raise Unavailable(f"wolfSSL {version} is not the pinned {WOLFSSL_VERSION}")
    return Path(path)


def wolfssl(args):
    path = wolfssl_library(args)
    wolf_lib = ctypes.CDLL(str(path.resolve()))
    sha = ctypes.CDLL(str(candidate(args, ROOT / "scripts/crypto/candidate.ldn").resolve()))
    hashes = reference.differential(reference.native_hash(wolf_lib.wc_Sha256Hash),
                                    reference.native_hash(sha.candidate_sha256))
    library = ctypes.CDLL(str(candidate(args, ROOT / "scripts/crypto/aead.ldn").resolve()))
    seal, unseal = aead.landin_call(library, False), aead.landin_call(library, True)
    wolf_seal = aead.wolf_seal(wolf_lib)
    sealed = sum(aead.compare(algorithm, wolf_seal, seal, unseal) for algorithm in aead.COUNTS)
    curves = curve.compare(curve.Candidate(candidate(args, ROOT / "scripts/crypto/curve.ldn")),
                           curve.Wolf(path))
    return (f"wolfSSL {WOLFSSL_VERSION}: {hashes} SHA-256 messages, {sealed} AEAD cases "
            f"over four algorithms, {curves} curve cases per algorithm")


def seeded(args):
    path = wolfssl_library(args)
    wolf = ctypes.CDLL(str(path.resolve()))
    source = ROOT / "scripts/crypto/stream.ldn"
    native = stream.native(ctypes.CDLL(str(candidate(args, source))))
    counts = stream.compare(wolf, native)

    # Compile a separate copy. A build failure or bad ABI cannot count as
    # detecting the deliberate one-byte change in the padding rule.
    root = Path(tempfile.mkdtemp(dir=args.work))
    shutil.copytree(ROOT / "core", root / "core")
    shutil.copytree(ROOT / "platform", root / "platform")
    sha = root / "core/sha2/sha256.ldn"
    original = sha.read_text()
    marker = "s.block[s.used] = 0x80"
    if original.count(marker) != 1:
        raise ValueError("cannot locate SHA-256 padding assignment")
    sha.write_text(original.replace(marker, "s.block[s.used] = 0x81"))
    broken = stream.native(ctypes.CDLL(str(candidate(args, source, root=root))))
    stream.padding_control(wolf, broken)

    lib = ctypes.CDLL(str(candidate(args, ROOT / "scripts/crypto/aead.ldn")))
    seal, unseal = aead.landin_call(lib, False), aead.landin_call(lib, True)
    sealed = sum(aead.compare(alg, aead.wolf_seal(wolf), seal, unseal,
                              corpus_seed=stream.SEED) for alg in aead.COUNTS)
    curves = curve.compare(curve.Candidate(candidate(args, ROOT / "scripts/crypto/curve.ldn")),
                           curve.Wolf(path), corpus_seed=stream.SEED)
    text = ", ".join(f"{name} {n}" for name, n in counts.items())
    total = sum(counts.values()) + sealed + 2 * curves
    if total != 2098:
        raise ValueError(f"incomplete seeded corpus ({total} cases)")
    return (f"seed {stream.SEED}, {total} cases: {text}, AEAD {sealed}, curves {curves} each; "
            "SHA-256 padding fault detected and replayed on empty input")


def million(args):
    path = wolfssl_library(args)
    checkpoints = curve.million(curve.Candidate(candidate(args, ROOT / "scripts/crypto/curve.ldn")),
                                curve.Wolf(path))
    return f"1,000,000 X25519 iterations, both words equal at {checkpoints} wolfSSL checkpoints"


def erasure_fixtures(args):
    """The erasure scan's fixtures are what its generator writes."""
    out = io.StringIO()
    stderr, sys.stderr = sys.stderr, out
    try:
        status = erasure.check(args)
    finally:
        sys.stderr = stderr
    if status != 0:
        raise ValueError(out.getvalue().strip())
    return f"{len(erasure.families())} generated scan fixtures current"


def erasure_control(args):
    """Each wipe the controls remove leaves what the scan finds."""
    out = io.StringIO()
    stdout, sys.stdout = sys.stdout, out
    try:
        erasure.control(args)
    finally:
        sys.stdout = stdout
    return out.getvalue().strip().splitlines()[-1]


CHECKS = {
    "hash-flow": hash_flow_check,
    "aead-flow": aead_flow_check,
    "curve-flow": curve_flow_check,
    "compiled-controls": compiled_controls,
    "machine-controls": machine_controls,
    "machine-flow": machine_flow_check,
    "machine-matrix": machine_matrix,
    "field-proof": field_proof,
    "limb-proof": limb_proof,
    "arithmetic-proof": prove_arithmetic,
    "arithmetic-oracle": lambda args: arithmetic.oracle(args, candidate),
    "wycheproof": wycheproof,
    "erasure-fixtures": erasure_fixtures,
    "erasure-control": erasure_control,
    "wolfssl": wolfssl,
    "seeded": seeded,
    "million": million,
}


def run(names, args):
    """Run each check; [(name, passed, text, seconds)]."""
    results = []
    for name in names:
        start = time.monotonic()
        print(f"== {name}", flush=True)
        try:
            if not args.refine.is_file():
                raise Unavailable(f"no compiler at {args.refine}")
            passed, text = True, CHECKS[name](args)
        except Exception as error:  # every way a check can stop is its failure
            passed, text = False, f"{type(error).__name__}: {error}"
        seconds = time.monotonic() - start
        print(f"{'PASS' if passed else 'FAIL'} {name}: {text} ({seconds:.0f} s)", flush=True)
        results.append((name, passed, text, seconds))
    return results


def table(results):
    lines = ["| check | verdict | counts | seconds |", "|---|---|---|---:|"]
    for name, passed, text, seconds in results:
        lines.append(f"| `{name}` | {'pass' if passed else '**fail**'} | "
                     f"{text.replace('|', '/')} | {seconds:.0f} |")
    return "\n".join(lines) + "\n"


def expand(names):
    out = []
    for name in names:
        group = {"batch": BATCH, "schedule": SCHEDULE}.get(name, (name,))
        out.extend(n for n in group if n not in out)
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    lane_refine.argument(parser, required=False, environment=True,
                         help="the compiler to check (default $LANDIN_REFINE, else "
                              "this shell's debug build)")
    parser.add_argument("--z3", default="z3", help="the Z3 executable (default z3 on PATH)")
    parser.add_argument("--cc", default="cc", help="the C compiler that links candidates")
    parser.add_argument("--wolfssl", type=Path, help="libwolfssl.so; default from wolfssl-config")
    parser.add_argument("--vectors", type=Path, default=VECTORS, help=argparse.SUPPRESS)
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1,
                        help="compilations at once (default one per CPU)")
    parser.add_argument("--summary", type=Path, help="append the Markdown table to this file")
    parser.add_argument("checks", nargs="+", metavar="CHECK",
                        choices=("batch", "schedule", *CHECKS),
                        help="batch, schedule or a check's name: " + ", ".join(CHECKS))
    args = parser.parse_args(argv)
    if args.jobs <= 0:
        parser.error("--jobs must be positive")
    if args.refine is None:
        tag = os.environ.get("LANDIN_BUILD_TAG")
        if not tag:
            parser.error("name the compiler with --refine or $LANDIN_REFINE, or run in "
                         "the development shell, whose debug build is the default")
        args.refine = ROOT / "compiler/ada/build" / tag / "debug/bin/refine"
    args.refine = Path(args.refine).resolve()
    os.chdir(ROOT)
    with tempfile.TemporaryDirectory(prefix="landin-crypto-") as work:
        args.work = work
        results = run(expand(args.checks), args)
    text = table(results)
    print()
    print(text, end="")
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as summary:
            summary.write("### Cryptography's evidence\n\n" + text)
    failed = [name for name, passed, _, _ in results if not passed]
    if failed:
        print("failed: " + ", ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
