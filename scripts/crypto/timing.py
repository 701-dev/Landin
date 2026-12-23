#!/usr/bin/env python3
"""Native timing checks of the cryptography against a declared plan.

    python3 scripts/crypto/timing.py run --run NAME --core CPU --output NEW_DIRECTORY
        [--refine REFINE | --assembly TIMED.s] [--plan PLAN] [--test NAME ...] [--noise]
    python3 scripts/crypto/timing.py judge [--plan PLAN] [--hosts N] [--runs N] RESULT_DIRECTORY ...

`run` compiles scripts/crypto/timed.ldn at speed for this host (or links
the assembly `--assembly` names, emitted for this host elsewhere), links
scripts/crypto/timing.c against it, and times every test of the plan,
scripts/crypto/timing_plan.json, in the plan's order, with the run's
declared seed.  The sampler is pinned to CPU, and each test's two classes
are interleaved in a random order the seed fixes.  `--noise` starts a busy
process on the same CPU; such a run never counts as evidence, and passes
only if its controls and outlier bound still hold.

Each test compares two classes of inputs with Welch's t at the plan's
crops, and its statistic is the largest |t|.  Every family begins with a
delayed control, the family's call with a secret branch in one class,
which must reach the plan's detection bar, and a null control, two classes
drawn alike, which must stay below the threshold.  A family whose delayed
control is missed, whose null control is flagged, or whose samples have
more outliers than the plan allows is inconclusive.  It is timed again,
up to the plan's `retries` times, with seeds derived from the run's, and
every attempt is kept in the result; a family still inconclusive makes
the run inconclusive.  Otherwise a test passes with its statistic below
the threshold.

`judge` reads results and requires every test passed in every run: three
runs on each of two hosts unless --runs and --hosts say otherwise.
docs/crypto-verification.md says what the classes are and what a pass
does not show.
"""
import argparse
import array
import ctypes
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import platform
import random
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import lane_refine  # noqa: E402

PLAN = ROOT / "scripts/crypto/timing_plan.json"
FORMAT = "landin-crypto-timing-1"
OPERATIONS = dict(x25519=1, ed_public=2, ed_sign=3, seal=4, open=5, hmac_verify=6, hkdf=7)

#  The public operands timing.c gives every call.
NONCE = bytes([7, 0, 0, 0, 0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47])
AAD = bytes([0x50, 0x51, 0x52, 0x53, 0xc0, 0xc1, 0xc2, 0xc3, 0xc4, 0xc5, 0xc6, 0xc7, 0xc8])
MESSAGE = bytes(64)
ANY = 255   # a status timing.c does not check

P25519 = 2**255 - 19
P1305 = 2**130 - 5


# --- Curve25519 classes ------------------------------------------------------

def extreme_weight_scalars():
    """Scalars whose clamped value has the fewest or the most bits set:
    every byte zero or every byte one, and those with one bit changed in
    each byte that clamping leaves free."""
    found = [bytes(32), bytes([0xff] * 32)]
    for byte in range(32):
        for bit in (0, 3, 7):
            low = bytearray(32)
            low[byte] = 1 << bit
            high = bytearray([0xff] * 32)
            high[byte] ^= 1 << bit
            found += [bytes(low), bytes(high)]
    return found


def le(value, size=32):
    return value.to_bytes(size, "little")


def modulus_peers():
    """Peer coordinates at and beside 2^255 - 19, each as 32 bytes: p - 3
    to p + 18, the last value before the masked top bit, and those with the
    top bit set, which X25519 masks."""
    values = [P25519 + k for k in range(-3, 19)] + [2**255 - 1]
    return [le(v) for v in values] + [le(v | 2**255) for v in values]


def low_order_peers():
    """The encodings of the points of order 1, 2, 4 and 8 (RFC 7748
    section 7's list, Bernstein's curve25519 page): 0, 1, the two of order
    8, p - 1, p and p + 1, and the non-canonical forms of each that fit in
    255 bits, with and without the masked top bit."""
    order8 = (0x00b8495f16056286fdb1329ceb8d09da6ac49ff1fae35616aeb8413b7c7aebe0,
              0x57119fd0dd4e22d8868e1c58c45c44045bef839c55b1d0b1248c50a3bc959c5f)
    values = {0, 1, P25519 - 1, P25519, P25519 + 1, *order8}
    values |= {v + P25519 for v in (0, 1, *order8) if v + P25519 < 2**255}
    return [le(v) for v in sorted(values)] + [le(v | 2**255) for v in sorted(values)]


# --- ChaCha20 and the Poly1305 accumulator ----------------------------------

def _quarter(v, a, b, c, d):
    mask = 0xffffffff
    v[a] = (v[a] + v[b]) & mask; v[d] ^= v[a]; v[d] = ((v[d] << 16) | (v[d] >> 16)) & mask
    v[c] = (v[c] + v[d]) & mask; v[b] ^= v[c]; v[b] = ((v[b] << 12) | (v[b] >> 20)) & mask
    v[a] = (v[a] + v[b]) & mask; v[d] ^= v[a]; v[d] = ((v[d] << 8) | (v[d] >> 24)) & mask
    v[c] = (v[c] + v[d]) & mask; v[b] ^= v[c]; v[b] = ((v[b] << 7) | (v[b] >> 25)) & mask


def chacha_block(key, nonce, counter):
    """RFC 8439 section 2.3's block function."""
    words = lambda data: [int.from_bytes(data[i:i + 4], "little") for i in range(0, len(data), 4)]
    start = [0x61707865, 0x3320646e, 0x79622d32, 0x6b206574] + words(key) + [counter] + words(nonce)
    v = list(start)
    for _ in range(10):
        _quarter(v, 0, 4, 8, 12); _quarter(v, 1, 5, 9, 13)
        _quarter(v, 2, 6, 10, 14); _quarter(v, 3, 7, 11, 15)
        _quarter(v, 0, 5, 10, 15); _quarter(v, 1, 6, 11, 12)
        _quarter(v, 2, 7, 8, 13); _quarter(v, 3, 4, 9, 14)
    return b"".join(((x + y) & 0xffffffff).to_bytes(4, "little") for x, y in zip(v, start))


def keystream(key, nonce, size):
    out = b""
    counter = 1
    while len(out) < size:
        out += chacha_block(key, nonce, counter)
        counter += 1
    return out[:size]


def poly_r(key, nonce):
    """The clamped Poly1305 r of a ChaCha20-Poly1305 key and nonce."""
    r = int.from_bytes(chacha_block(key, nonce, 0)[:16], "little")
    return r & 0x0ffffffc0ffffffc0ffffffc0fffffff


def poly_accumulator(r, blocks, bits=26):
    """The accumulator core/chacha's poly_finish compares with 2^130 - 5,
    after its three carry passes: poly_block's 26- or 13-bit limbs, followed
    exactly.  BLOCKS are the padded 16-byte blocks, the length block last."""
    digits = 130 // bits
    mask = (1 << bits) - 1
    factors = [((r >> (bits * i)) & mask) for i in range(digits)]
    h = [0] * digits
    for block in blocks:
        value = int.from_bytes(block, "little") | (1 << 128)
        limbs = [(value >> (bits * i)) & mask for i in range(digits)]
        carry = 0
        for i in range(digits):
            total = h[i] + limbs[i] + carry
            h[i], carry = total & mask, total >> bits
        h[0] += carry * 5
        d, carry = [0] * digits, 0
        for i in range(digits):
            total = carry
            for j in range(digits):
                f = factors[i - j] if j <= i else factors[digits + i - j] * 5
                total += h[j] * f
            assert total < 1 << (64 if bits == 26 else 32), "a column overflowed"
            d[i], carry = total & mask, total >> bits
        h = d
        h[0] += carry * 5
    carry = 0
    for _ in range(3):
        for i in range(digits):
            total = h[i] + carry
            h[i], carry = total & mask, total >> bits
        carry *= 5
    return sum(limb << (bits * i) for i, limb in enumerate(h))


def mac_blocks(ciphertext):
    """The blocks ChaCha20-Poly1305 authenticates for timing.c's AAD and a
    32-byte ciphertext."""
    padded = AAD + bytes(-len(AAD) % 16) + ciphertext + bytes(-len(ciphertext) % 16)
    blocks = [padded[i:i + 16] for i in range(0, len(padded), 16)]
    return blocks + [len(AAD).to_bytes(8, "little") + len(ciphertext).to_bytes(8, "little")]


def accumulator_ciphertexts(key, count, rng):
    """COUNT 32-byte ciphertexts whose accumulator, under KEY and timing.c's
    nonce, is at or above 2^130 - 5 when poly_finish compares it: a random
    first block, the second solved so the accumulator is congruent to a
    value below five, kept when the representation is the one at or above
    the modulus."""
    r = poly_r(key, NONCE)
    inverse = pow(r, -1, P1305)
    head = int.from_bytes(mac_blocks(bytes(32))[0], "little") | (1 << 128)
    length = int.from_bytes(mac_blocks(bytes(32))[-1], "little") | (1 << 128)
    found = []
    while len(found) < count:
        first = rng.randbytes(16)
        partial = (((head * r) % P1305 + (int.from_bytes(first, "little") | 1 << 128)) * r) % P1305
        target = rng.randrange(5)
        #  ((partial + c2) * r + length) * r == target
        c2 = ((target * inverse - length) * inverse - partial) % P1305
        if not (1 << 128) <= c2 < (1 << 129):
            continue
        ciphertext = first + (c2 - (1 << 128)).to_bytes(16, "little")
        if poly_accumulator(r, mac_blocks(ciphertext)) >= P1305:
            found.append(ciphertext)
    return found


# --- The routines through ctypes, for the expected results ------------------

class Library:
    """The timed routines, loaded to compute tags and statuses the
    records must carry."""

    def __init__(self, path):
        self.lib = ctypes.CDLL(str(path))
        self.lib.timed_aead.restype = ctypes.c_int
        self.lib.timed_x25519.restype = ctypes.c_int

    def seal(self, algorithm, key, plaintext):
        out, tag = ctypes.create_string_buffer(32), ctypes.create_string_buffer(16)
        status = self.lib.timed_aead(algorithm, 0, key, NONCE, AAD, len(AAD), plaintext,
                                     len(plaintext), out, tag)
        assert status == 0, "seal returned %d" % status
        return out.raw, tag.raw

    def x25519(self, scalar, peer):
        out = ctypes.create_string_buffer(32)
        return self.lib.timed_x25519(scalar, peer, out)


# --- Records -----------------------------------------------------------------

class Context:
    """What one test's records share: its fixed values, drawn once from
    the run's seed, and the pools its classes draw from."""

    def __init__(self, rng, library, test):
        self.rng, self.library, self.test = rng, library, test
        self.fixed = {}
        self.pools = {}

    def value(self, name):
        if name not in self.fixed:
            self.fixed[name] = self.rng.randbytes(32)
        return self.fixed[name]

    def pool(self, name, make):
        if name not in self.pools:
            self.pools[name] = make()
        return self.pools[name]


def secret(context, field, spec):
    if spec == "fixed":
        return context.value(field)
    if spec == "random":
        return context.rng.randbytes(32)
    if spec == "extreme-weight":
        return context.rng.choice(context.pool("weight", extreme_weight_scalars))
    raise ValueError("no class %r of %s" % (spec, field))


def peer(context, spec):
    if spec == "base":
        return le(9)
    if spec == "random":
        return context.rng.randbytes(32)
    pools = {"modulus": modulus_peers, "low-order": low_order_peers}
    if spec in pools:
        return context.rng.choice(context.pool(spec, pools[spec]))
    raise ValueError("no peer class %r" % spec)


def x25519_record(context, spec):
    scalar = secret(context, "scalar", spec["scalar"])
    point = peer(context, spec["peer"])
    if spec["peer"] in ("modulus", "low-order"):
        statuses = context.pool("status-" + spec["peer"], dict)
        if point not in statuses:
            # Any scalar gives zero from a low-order point; one call settles each.
            statuses[point] = context.library.x25519(bytes([0x40] * 32), point)
        return scalar + point, statuses[point]
    return scalar + point, ANY


def aead_record(context, spec):
    algorithm = context.test["parameter"]
    key = secret(context, "key", spec.get("key", "fixed"))
    if context.test["operation"] == "seal":
        source = spec.get("plaintext", "random")
        if source == "accumulator":
            pool = context.pool("accumulator", lambda: accumulator_ciphertexts(
                key, 64, context.rng))
            ciphertext = context.rng.choice(pool)
            stream = keystream(key, NONCE, 32)
            return key + bytes(a ^ b for a, b in zip(ciphertext, stream)), 0
        return key + secret(context, "plaintext", source), 0
    # Opening: a ciphertext and its tag, which TAG may change.
    source = spec.get("ciphertext", "fixed")
    if source == "accumulator":
        ciphertext = context.rng.choice(context.pool("accumulator", lambda: accumulator_ciphertexts(
            key, 64, context.rng)))
    else:
        ciphertext = secret(context, "ciphertext", source)
    tags = context.pool("tags", dict)
    if (key, ciphertext) not in tags:
        stream = keystream(key, NONCE, 32) if algorithm == 0 else None
        if algorithm == 0:
            plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream))
            made, tag = context.library.seal(algorithm, key, plaintext)
            assert made == ciphertext
        else:
            # GCM's ciphertext is the counter stream's: seal the plaintext
            # that gives this ciphertext by sealing zeros for the stream.
            stream, _ = context.library.seal(algorithm, key, bytes(32))
            plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream))
            made, tag = context.library.seal(algorithm, key, plaintext)
            assert made == ciphertext
        tags[(key, ciphertext)] = tag
    tag = bytearray(tags[(key, ciphertext)])
    change = spec.get("tag", "correct")
    if change == "correct":
        return key + ciphertext + bytes(tag), 0
    position = (context.rng.randrange(16) if change == "wrong-random-byte"
                else int(change.removeprefix("wrong-byte-")))
    tag[position] ^= context.rng.randrange(1, 256)
    return key + ciphertext + bytes(tag), 1


def hmac_record(context, spec):
    width = context.test["parameter"]
    key = secret(context, "key", spec.get("key", "fixed"))
    digest = hashlib.sha256 if width == 256 else hashlib.sha512
    tag = bytearray(hmac.new(key, MESSAGE, digest).digest())
    change = spec.get("tag", "wrong-random")
    if change == "wrong-random":
        tag = bytearray(context.rng.randbytes(len(tag)))
    elif change == "wrong-first-byte":
        tag[0] ^= context.rng.randrange(1, 256)
    elif change == "wrong-last-byte":
        tag[-1] ^= context.rng.randrange(1, 256)
    else:
        raise ValueError("no HMAC tag class %r" % change)
    return key + bytes(tag) + bytes(64 - len(tag)), 1


def record_payload(context, spec):
    operation = context.test["operation"]
    if operation == "x25519":
        return x25519_record(context, spec)
    if operation in ("ed_public", "ed_sign"):
        return secret(context, "seed", spec["seed"]), 0
    if operation in ("seal", "open"):
        return aead_record(context, spec)
    if operation == "hmac_verify":
        return hmac_record(context, spec)
    if operation == "hkdf":
        return secret(context, "ikm", spec["ikm"]), 0
    raise ValueError("no operation %r" % operation)


SIZES = dict(x25519=64, ed_public=32, ed_sign=32, seal=64, open=80, hmac_verify=96, hkdf=32)


def write_records(path, test, plan, rng, library):
    """The test's records in their timed order: WARMUP records first, then
    SAMPLES of each class interleaved at random."""
    context = Context(rng, library, test)
    samples, warmup = test["samples"], plan["warmup"]
    classes = [0] * samples + [1] * samples
    rng.shuffle(classes)
    classes = [rng.randrange(2) for _ in range(warmup)] + classes
    size = 4 + SIZES[test["operation"]]
    with open(path, "wb") as out:
        out.write(b"LCT1" + b"".join(v.to_bytes(4, "little") for v in (
            OPERATIONS[test["operation"]], test.get("parameter", 0), size, len(classes),
            test.get("spin", 0))))
        for one in classes:
            payload, expect = record_payload(context, test["classes"][one])
            assert len(payload) == size - 4, (test["name"], len(payload))
            out.write(bytes([one, expect, 0, 0]) + payload)
    return classes


# --- Statistics --------------------------------------------------------------

def welch(a, b):
    """Welch's t of A against B, 0 when either is too small or constant."""
    if len(a) < 2 or len(b) < 2:
        return 0.0
    ma, mb = statistics.fmean(a), statistics.fmean(b)
    va, vb = statistics.variance(a, ma), statistics.variance(b, mb)
    if va + vb == 0:
        return 0.0
    return (ma - mb) / math.sqrt(va / len(a) + vb / len(b))


def quantile(ordered, q):
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def judge_samples(counts, classes, plan):
    """The test's statistics: Welch's t at each crop of the pooled
    distribution, the second-order test at its crop, and the outliers."""
    pooled = sorted(counts)
    median = quantile(pooled, 0.5)
    t = {}
    for crop in plan["crops"]:
        limit = quantile(pooled, crop) if crop < 1 else pooled[-1]
        a = [c for c, k in zip(counts, classes) if k == 0 and c <= limit]
        b = [c for c, k in zip(counts, classes) if k == 1 and c <= limit]
        t["%g" % crop] = welch(a, b)
    crop = plan["second_order_crop"]
    limit = quantile(pooled, crop)
    sides = []
    for side in (0, 1):
        kept = [c for c, k in zip(counts, classes) if k == side and c <= limit]
        mean = statistics.fmean(kept) if kept else 0.0
        sides.append([(c - mean) ** 2 for c in kept])
    t["second-order-%g" % crop] = welch(*sides)
    outliers = sum(1 for c in counts if c > plan["outlier_factor"] * median) / len(counts)
    #  The spread and the difference of the means at the second-order crop:
    #  what a difference must be to reach the threshold at these samples.
    kept = [[c for c, k in zip(counts, classes) if k == side and c <= limit] for side in (0, 1)]
    spread = statistics.pstdev(kept[0] + kept[1])
    return dict(median=median, minimum=pooled[0], p90=quantile(pooled, 0.9),
                spread=round(spread, 1),
                difference=round(statistics.fmean(kept[1]) - statistics.fmean(kept[0]), 1),
                t={k: round(v, 3) for k, v in t.items()},
                statistic=round(max(abs(v) for v in t.values()), 3), outliers=round(outliers, 5))


# --- Running -----------------------------------------------------------------

def build(args, work):
    """The sampler and the routines, linked for this host."""
    cc = os.environ.get("CC", "cc")
    require_tool(cc)
    assembly = work / "timed.s"
    if args.assembly:
        shutil.copyfile(args.assembly, assembly)
    else:
        refine = args.refine
        if not refine:
            raise SystemExit("name the compiler with --refine or LANDIN_REFINE, or --assembly")
        subprocess.run([str(refine), "compile", "--library=" + str(ROOT), "--optimize=speed",
                        "--emit=asm", str(ROOT / "scripts/crypto/timed.ldn"), "-o", str(assembly)],
                       check=True)
    library = work / "libtimed.so"
    subprocess.run([cc, "-shared", str(assembly), "-o", str(library)], check=True)
    sampler = work / "timing"
    subprocess.run([cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                    str(ROOT / "scripts/crypto/timing.c"), "-L" + str(work), "-ltimed",
                    "-Wl,-rpath," + str(work), "-o", str(sampler)], check=True)
    return assembly, library, sampler


def require_tool(name):
    if not shutil.which(name):
        raise SystemExit("no %s on PATH" % name)


def host_facts(core):
    facts = dict(machine=platform.machine(), system=platform.system(), kernel=platform.release(),
                 core=core, python=platform.python_version())
    try:
        text = Path("/proc/cpuinfo").read_text()
        for line in text.splitlines():
            key, _, value = line.partition(":")
            if key.strip() in ("model name", "CPU part", "CPU implementer") and key.strip() not in facts:
                facts[key.strip()] = value.strip()
    except OSError:
        pass
    for name in ("scaling_governor", "scaling_cur_freq"):
        path = Path("/sys/devices/system/cpu/cpu%d/cpufreq/%s" % (core, name))
        if path.is_file():
            facts[name] = path.read_text().strip()
    facts["load"] = os.getloadavg()
    return facts


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(args):
    plan = json.loads(args.plan.read_text())
    if plan.get("format") != FORMAT:
        raise SystemExit("%s is not a %s plan" % (args.plan, FORMAT))
    if args.run not in plan["runs"]:
        raise SystemExit("the plan declares no run %r: %s" % (args.run, ", ".join(plan["runs"])))
    output = args.output.resolve()
    output.mkdir(parents=True)
    work = Path(tempfile.mkdtemp(prefix="landin-timing-"))
    noise = None
    try:
        assembly, library_path, sampler = build(args, work)
        library = Library(library_path)
        tests = [t for t in plan["tests"] if not args.test or t["name"] in args.test
                 or t["family"] in args.test]
        if not tests:
            raise SystemExit("no test of the plan is selected")
        result = dict(format=FORMAT, run=args.run, seed=plan["runs"][args.run],
                      plan_sha256=sha(args.plan), assembly_sha256=sha(assembly),
                      sampler_source_sha256=sha(ROOT / "scripts/crypto/timing.c"),
                      host=host_facts(args.core), noise=bool(args.noise),
                      filtered=len(tests) != len(plan["tests"]), tests=[])
        if args.noise:
            # A competitor for the same core, as a noisy host would be.
            noise = subprocess.Popen([sys.executable, "-c", "while True: pass"],
                                     preexec_fn=lambda: os.sched_setaffinity(0, {args.core}))
        started = time.monotonic()
        families = {}
        for index, test in enumerate(tests):
            families.setdefault(test["family"], []).append((index, test))
        result["retried"] = []
        for family, members in families.items():
            for attempt in range(1 + plan["retries"]):
                rows = [time_test(args, plan, work, library, sampler, index, test, attempt,
                                  result) for index, test in members]
                trial = dict(tests=rows)
                verdicts(trial, plan)
                if trial["verdict"] != "inconclusive" or attempt == plan["retries"]:
                    break
                print("%s: inconclusive, retried: %s" % (family, "; ".join(trial["reasons"])),
                      flush=True)
                result["retried"].append(dict(family=family, attempt=attempt,
                                              reasons=trial["reasons"], tests=rows))
            result["tests"] += rows
        result["seconds"] = round(time.monotonic() - started, 3)
        verdicts(result, plan)
        (output / "result.json").write_text(json.dumps(result, indent=1) + "\n")
        print("run %s: %s%s" % (args.run, result["verdict"],
                                 "".join("\n  " + why for why in result["reasons"])))
        if args.summary:
            with open(args.summary, "a") as out:
                out.write(run_summary(result))
        if result["verdict"] == "inconclusive" and args.allow_inconclusive:
            return 0
        return 0 if result["verdict"] == "passed" else 1
    finally:
        if noise:
            noise.send_signal(signal.SIGKILL)
            noise.wait()
        shutil.rmtree(work, ignore_errors=True)


def time_test(args, plan, work, library, sampler, index, test, attempt, result):
    """One test's records written, timed and judged: ATTEMPT 0 with the
    run's seed, a retry of an inconclusive family with one derived from
    it."""
    seed = "%s/%s/%s" % (plan["runs"][args.run], index, test["name"])
    rng = random.Random(seed + ("/retry-%d" % attempt if attempt else ""))
    records, counts_path = work / "records", work / "counts"
    classes = write_records(records, test, plan, rng, library)
    began = time.monotonic()
    done = subprocess.run([str(sampler), str(records), str(counts_path)],
                          preexec_fn=lambda: os.sched_setaffinity(0, {args.core}),
                          capture_output=True, text=True)
    if done.returncode:
        raise SystemExit("%s: the sampler failed: %s" % (test["name"], done.stderr.strip()))
    result["counter"] = json.loads(done.stdout)
    counts = array.array("Q")
    counts.frombytes(counts_path.read_bytes())
    warmup = plan["warmup"]
    row = dict(name=test["name"], family=test["family"], role=test.get("role", "test"),
               classes=test["classes"], samples=test["samples"], attempt=attempt,
               spin=test.get("spin", 0), seconds=round(time.monotonic() - began, 3),
               **judge_samples(list(counts[warmup:]), classes[warmup:], plan))
    print("%-40s t=%8.2f  median=%10d  outliers=%.4f  %.1fs" % (
        test["name"], row["statistic"], row["median"], row["outliers"], row["seconds"]),
        flush=True)
    return row


def verdicts(result, plan):
    """Each family's and the run's verdict, with the reasons."""
    threshold, detect, outliers = plan["threshold"], plan["detect"], plan["outlier_limit"]
    families, reasons = {}, []
    for row in result["tests"]:
        family = families.setdefault(row["family"], dict(conclusive=True, failed=[], reasons=[]))
        if row["role"] == "delayed-control":
            if row["statistic"] < detect:
                family["conclusive"] = False
                family["reasons"].append("%s: the delayed control reached %.2f, below %g"
                                         % (row["name"], row["statistic"], detect))
            row["verdict"] = "detected" if row["statistic"] >= detect else "missed"
            continue
        if row["outliers"] > outliers:
            family["conclusive"] = False
            family["reasons"].append("%s: %.2f%% of samples past %g times the median, above %g%%"
                                     % (row["name"], 100 * row["outliers"], plan["outlier_factor"],
                                        100 * outliers))
        if row["role"] == "null-control":
            row["verdict"] = "passed" if row["statistic"] < threshold else "flagged"
            if row["statistic"] >= threshold:
                family["conclusive"] = False
                family["reasons"].append("%s: the null control reached %.2f" % (
                    row["name"], row["statistic"]))
            continue
        row["verdict"] = "passed" if row["statistic"] < threshold else "failed"
        if row["verdict"] == "failed":
            family["failed"].append(row["name"])
    for name, family in families.items():
        if not family["conclusive"]:
            family["verdict"] = "inconclusive"
            reasons += family["reasons"]
        elif family["failed"]:
            family["verdict"] = "failed"
            reasons += ["%s: |t| at or above %g" % (one, threshold) for one in family["failed"]]
        else:
            family["verdict"] = "passed"
    result["families"] = families
    states = {f["verdict"] for f in families.values()}
    result["verdict"] = ("inconclusive" if "inconclusive" in states else
                         "failed" if "failed" in states else "passed")
    result["reasons"] = reasons


def run_summary(result):
    """The run's families and the largest |t| of each, in Markdown."""
    lines = ["### Timing run %s on %s: %s" % (result["run"], result["host"]["machine"],
                                             result["verdict"]), "",
             "| family | verdict | delayed control | largest test statistic |", "|---|---|---:|---:|"]
    for name, family in result["families"].items():
        rows = [r for r in result["tests"] if r["family"] == name]
        control = max((r["statistic"] for r in rows if r["role"] == "delayed-control"), default=0)
        largest = max((r["statistic"] for r in rows if r["role"] == "test"), default=0)
        lines.append("| %s | %s | %.2f | %.2f |" % (name, family["verdict"], control, largest))
    return "\n".join(lines + [""] + ["- " + why for why in result["reasons"]]) + "\n"


def judge(args):
    """Every test of the plan passed in every run named, on enough hosts."""
    plan = json.loads(args.plan.read_text())
    digest = sha(args.plan)
    results = [json.loads((Path(d) / "result.json").read_text()) for d in args.results]
    problems, hosts, table = [], {}, {}
    for directory, result in zip(args.results, results):
        if result.get("plan_sha256") != digest:
            problems.append("%s ran another plan" % directory)
        if result.get("filtered") or result.get("noise"):
            problems.append("%s is %s" % (directory, "FILTERED" if result.get("filtered") else
                                          "a noise control"))
        if result.get("verdict") != "passed":
            problems.append("%s: %s" % (directory, result.get("verdict")))
        host = (result["host"]["machine"], result["host"].get("model name")
                or result["host"].get("CPU part"))
        hosts.setdefault(host, set()).add(result["run"])
        for row in result["tests"]:
            table.setdefault(row["name"], {})[(host, result["run"])] = row
    if len(hosts) < args.hosts:
        problems.append("%d host(s), not %d" % (len(hosts), args.hosts))
    for host, runs in hosts.items():
        if len(runs) < args.runs:
            problems.append("%s: %d independent run(s), not %d" % ("/".join(map(str, host)),
                                                                    len(runs), args.runs))
    for test in plan["tests"]:
        cells = table.get(test["name"], {})
        if len(cells) != sum(len(r) for r in hosts.values()):
            problems.append("%s is missing from a run" % test["name"])
    width = max(len(t["name"]) for t in plan["tests"])
    columns = sorted({cell for cells in table.values() for cell in cells})
    print("%-*s %s" % (width, "test", " ".join("%9s" % ("%s#%s" % (h[0][0][:7], h[1]))
                                                for h in columns)))
    for test in plan["tests"]:
        cells = table.get(test["name"], {})
        print("%-*s %s" % (width, test["name"], " ".join(
            "%9.2f" % cells[c]["statistic"] if c in cells else "%9s" % "-" for c in columns)))
    if args.summary:
        summarise(args.summary, plan, results, columns, table)
    for problem in problems:
        print("problem: " + problem)
    print("judge: %s" % ("passed" if not problems else "failed"))
    return 0 if not problems else 1


def summarise(path, plan, results, columns, table):
    """The table of largest |t| per test and the controls, for the record."""
    lines = ["| test | role | %s |" % " | ".join("%s run %s" % (h[0], r) for h, r in columns),
             "|---|---|" + "---:|" * len(columns)]
    for test in plan["tests"]:
        cells = table.get(test["name"], {})
        lines.append("| %s | %s | %s |" % (test["name"], test.get("role", "test"), " | ".join(
            "%.2f" % cells[c]["statistic"] if c in cells else "-" for c in columns)))
    Path(path).write_text("\n".join(lines) + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("run")
    one.add_argument("--run", required=True, help="a run the plan declares a seed for")
    one.add_argument("--core", type=int, required=True, help="the CPU to pin the sampler to")
    one.add_argument("--output", type=Path, required=True)
    lane_refine.argument(one, required=False, environment=True,
                         help="the compiler, $LANDIN_REFINE when not given")
    one.add_argument("--assembly", type=Path, help="timed.ldn's assembly for this host")
    one.add_argument("--plan", type=Path, default=PLAN)
    one.add_argument("--test", action="append", help="a test or family alone (FILTERED)")
    one.add_argument("--noise", action="store_true", help="a busy competitor on the same CPU")
    one.add_argument("--summary", type=Path, help="append the run's table in Markdown")
    one.add_argument("--allow-inconclusive", action="store_true",
                     help="exit 0 on an inconclusive run, as a shared runner's schedule does;"
                     " a failed test still fails")
    many = commands.add_parser("judge")
    many.add_argument("--plan", type=Path, default=PLAN)
    many.add_argument("--hosts", type=int, default=2)
    many.add_argument("--runs", type=int, default=3)
    many.add_argument("--summary", type=Path)
    many.add_argument("results", nargs="+", type=Path)
    args = parser.parse_args(argv)
    return run(args) if args.command == "run" else judge(args)


if __name__ == "__main__":
    sys.exit(main())
