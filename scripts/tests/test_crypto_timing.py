"""The timing checks' classes, statistics and verdicts, without a compiler
or a board: scripts/crypto/timing.py and scripts/crypto/boards.py."""
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/crypto"))
import timing  # noqa: E402
import boards  # noqa: E402


def x25519(k, u):
    """RFC 7748 section 5's ladder, on integers."""
    p = timing.P25519
    k = int.from_bytes(k, "little")
    k &= ~7
    k &= ~(128 << 8 * 31)
    k |= 64 << 8 * 31
    u = int.from_bytes(u, "little") & ((1 << 255) - 1)
    x1, x2, z2, x3, z3, swap = u, 1, 0, u, 1, 0
    for t in reversed(range(255)):
        bit = (k >> t) & 1
        swap ^= bit
        if swap:
            x2, x3, z2, z3 = x3, x2, z3, z2
        swap = bit
        a, b = (x2 + z2) % p, (x2 - z2) % p
        aa, bb = a * a % p, b * b % p
        e = (aa - bb) % p
        c, d = (x3 + z3) % p, (x3 - z3) % p
        da, cb = d * a % p, c * b % p
        x3, z3 = (da + cb) ** 2 % p, x1 * (da - cb) ** 2 % p
        x2, z2 = aa * bb % p, e * (aa + 121665 * e) % p
    if swap:
        x2, z2 = x3, z3
    return x2 * pow(z2, p - 2, p) % p


class Classes(unittest.TestCase):
    def test_chacha_block(self):
        # RFC 8439 section 2.3.2.
        key = bytes(range(32))
        nonce = bytes.fromhex("000000090000004a00000000")
        self.assertEqual(timing.chacha_block(key, nonce, 1)[:16].hex(),
                         "10f1e7e4d13b5915500fdd1fa32071c4")

    def test_poly_model_is_the_polynomial(self):
        rng = random.Random(1)
        for _ in range(50):
            r = int.from_bytes(rng.randbytes(16), "little") & 0x0ffffffc0ffffffc0ffffffc0fffffff
            blocks = [rng.randbytes(16) for _ in range(rng.randrange(1, 5))]
            h = 0
            for block in blocks:
                h = (h + (int.from_bytes(block, "little") | 1 << 128)) * r % timing.P1305
            for bits in (13, 26):
                model = timing.poly_accumulator(r, blocks, bits)
                self.assertLess(model, 1 << 130)
                self.assertEqual(model % timing.P1305, h)

    def test_accumulator_at_or_above_modulus(self):
        rng = random.Random(2)
        key = rng.randbytes(32)
        r = timing.poly_r(key, timing.NONCE)
        found = timing.accumulator_ciphertexts(key, 4, rng)
        self.assertEqual(len(set(found)), 4)
        for ciphertext in found:
            value = timing.poly_accumulator(r, timing.mac_blocks(ciphertext))
            self.assertGreaterEqual(value, timing.P1305)
            self.assertLess(value, timing.P1305 + 5)

    def test_low_order_peers(self):
        rng = random.Random(3)
        peers = timing.low_order_peers()
        self.assertEqual(len(peers), len(set(peers)))
        for peer in peers:
            self.assertEqual(x25519(rng.randbytes(32), peer), 0, peer.hex())

    def test_modulus_peers(self):
        values = {int.from_bytes(p, "little") & ((1 << 255) - 1) for p in timing.modulus_peers()}
        self.assertIn(timing.P25519, values)
        self.assertIn(timing.P25519 - 1, values)
        self.assertIn(timing.P25519 + 1, values)
        self.assertIn((1 << 255) - 1, values)

    def test_extreme_weights(self):
        weights = {bin(int.from_bytes(s, "little")).count("1") for s in timing.extreme_weight_scalars()}
        self.assertEqual(min(weights), 0)
        self.assertEqual(max(weights), 256)
        self.assertTrue(all(w <= 1 or w >= 255 for w in weights))

    def test_plan_names_known_classes(self):
        plan = json.loads(timing.PLAN.read_text())
        names = [t["name"] for t in plan["tests"]]
        self.assertEqual(len(names), len(set(names)))
        families = {t["family"] for t in plan["tests"]}
        for family in families:
            roles = [t.get("role", "test") for t in plan["tests"] if t["family"] == family]
            self.assertEqual(roles[:2], ["delayed-control", "null-control"], family)
            self.assertIn("test", roles, family)
        for operation in {t["operation"] for t in plan["tests"]}:
            self.assertIn(operation, timing.OPERATIONS)
        for name in ("1", "2", "3", "schedule"):
            self.assertIn(name, plan["runs"])


class Statistics(unittest.TestCase):
    plan = dict(crops=[0.5, 0.9, 1], second_order_crop=0.9, outlier_factor=1.5)

    def samples(self, shift, n=4000, seed=4):
        rng = random.Random(seed)
        classes = [i % 2 for i in range(n)]
        counts = [1000 + rng.gauss(0, 10) + shift * k for k in classes]
        return counts, classes

    def test_alike_classes_pass(self):
        found = timing.judge_samples(*self.samples(0), self.plan)
        self.assertLess(found["statistic"], 4.5)

    def test_shift_is_found(self):
        found = timing.judge_samples(*self.samples(5), self.plan)
        self.assertGreater(found["statistic"], 10)

    def test_outliers_counted(self):
        counts, classes = self.samples(0)
        counts = [c * 2 if i % 10 == 0 else c for i, c in enumerate(counts)]
        self.assertAlmostEqual(timing.judge_samples(counts, classes, self.plan)["outliers"], 0.1)

    def verdict(self, rows):
        result = dict(tests=rows)
        timing.verdicts(result, dict(threshold=4.5, detect=10, outlier_limit=0.05,
                                     outlier_factor=1.5))
        return result

    @staticmethod
    def row(role, statistic, outliers=0.0, name="f/x"):
        return dict(name=name, family="f", role=role, statistic=statistic, outliers=outliers)

    def test_verdicts(self):
        passed = [self.row("delayed-control", 50), self.row("null-control", 1), self.row("test", 2)]
        self.assertEqual(self.verdict(passed)["verdict"], "passed")
        failed = passed[:2] + [self.row("test", 6)]
        self.assertEqual(self.verdict(failed)["verdict"], "failed")
        missed = [self.row("delayed-control", 5)] + passed[1:]
        self.assertEqual(self.verdict(missed)["verdict"], "inconclusive")
        flagged = [passed[0], self.row("null-control", 7), passed[2]]
        self.assertEqual(self.verdict(flagged)["verdict"], "inconclusive")
        noisy = passed[:2] + [self.row("test", 2, outliers=0.3)]
        self.assertEqual(self.verdict(noisy)["verdict"], "inconclusive")
        # A noisy family with a failing test is inconclusive, not failed.
        both = [passed[0], passed[1], self.row("test", 9, outliers=0.3)]
        self.assertEqual(self.verdict(both)["verdict"], "inconclusive")


class Boards(unittest.TestCase):
    def test_judge_keeps_level_and_accepts_older_results(self):
        image = dict(operation="seal_chacha", secrets=[0], loads=[[123, 0]] * 3,
                     clock={}, counter="mcycle")
        result = dict(board="rp2350_hazard3", status="passed", images=[image])
        with tempfile.TemporaryDirectory() as work, patch("sys.stdout"), \
                patch.object(boards, "OPERATIONS", ("seal_chacha",)):
            port = Path(work) / "port"
            port.mkdir()
            summary = Path(work) / "summary.json"
            for level in (None, "rv32imac_zbb_zbkb"):
                if level:
                    result["level"] = level
                (port / "result.json").write_text(json.dumps(result))
                self.assertEqual(boards.main(["judge", "--results", work,
                                              "--summary", str(summary)]), 0)
                self.assertEqual(json.loads(summary.read_text())["rows"][0]["level"], level)

    def test_hazard3_level(self):
        for board, default in boards.board_timing.BOARDS.items():
            self.assertEqual(boards.configuration(board, None), default)
            level = "rv32imac_zbb_zbkb"
            expected = ("rv32", level) if board == "rp2350_hazard3" else default
            self.assertEqual(boards.configuration(board, level), expected)
        command = boards.compile_command("refine", "rp2350_hazard3", "seal_chacha",
                                         "secrets.ldn", "exe", "image.elf", level)
        self.assertIn("--level=" + level, command)

    def test_rp2040_cycles(self):
        for exact in (5, 12 * 1000 + 7, (1 << 24) - 1, 3 * (1 << 24) + 12345, 46572458):
            # SysTick's 24-bit value counts down; the program subtracts in 32 bits.
            before = 1000
            after = (before - exact) % (1 << 24)
            words = [(after - before) % (1 << 32), exact // 12] * boards.TRIALS
            self.assertEqual(boards.cycles("rp2040", words, boards.TRIALS), [exact] * boards.TRIALS)

    def test_secrets(self):
        control = boards.secrets("control", 0, "seed")
        self.assertEqual([row[0] & 1 for row in control], [0, 1] * 4)
        other = boards.secrets("control", 1, "seed")
        self.assertEqual([row[0] & 1 for row in other], [1, 0] * 4)
        self.assertTrue(all(row[1] & 1 for row in control + other))
        first = boards.secrets("x25519", 0, "seed")
        self.assertEqual(first[0][:64], bytes(64))
        self.assertEqual(first[1][:64], bytes([255] * 64))
        self.assertEqual(len({row for row in first}), boards.TRIALS)
        self.assertNotEqual(boards.secrets("x25519", 1, "seed"), first)

    def test_expected_checksum(self):
        class Host:
            # Stands in for libtimed: the shared secret is the scalar reversed.
            def timed_x25519(self, scalar, base, out):
                out.raw = bytes(reversed(scalar))
                return 0

        def fnv(data):
            check = 0x811c9dc5
            for byte in data:
                check = ((check ^ byte) * 0x01000193) & 0xffffffff
            return check

        rows = [bytes([i]) * 80 for i in range(1, 4)]
        made = [bytes(reversed(row[:32])) for row in rows]
        # The uncounted first operation, then every trial in order.
        self.assertEqual(boards.expected(Host(), "x25519", rows),
                         fnv(made[0] + b"".join(made)))
        self.assertEqual(boards.expected(Host(), "open_gcm", rows), 0x811c9dc5)

    @staticmethod
    def found(sets):
        # sets[s][load][position]
        return [dict(counts=loads) for loads in sets]

    def test_verdicts(self):
        exact = self.found([[[7] * 8] * 3] * 2)
        self.assertEqual(boards.verdict(exact)[0], "exact")
        warm = [21, 0, 0, 0, 0, 0, 0, 0]
        positional = self.found([[[100 + w for w in warm]] * 3] * 2)
        self.assertEqual(boards.verdict(positional)[0], "positional")
        # Noise: each count varies from load to load, whatever the secret.
        noise = [[[100 + (load * 7 + position * 3 + s * 5) % 11 for position in range(8)]
                  for load in range(3)] for s in range(2)]
        self.assertEqual(boards.verdict(self.found(noise))[0], "noise")
        # A secret effect repeats in every load, at whatever position.
        leak = [[[100 + 10 * ((position + s) & 1) + (load * 7 + position) % 3
                  for position in range(8)] for load in range(3)] for s in range(2)]
        self.assertEqual(boards.verdict(self.found(leak))[0], "secret")
        exact_leak = self.found([[[100 + 14 * ((position + s) & 1) for position in range(8)]] * 3
                                 for s in range(2)])
        self.assertEqual(boards.verdict(exact_leak)[0], "secret")


if __name__ == "__main__":
    unittest.main()
