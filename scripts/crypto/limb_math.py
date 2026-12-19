#!/usr/bin/env python3
"""Check arithmetic models with the Z3 executable (SMT-LIB over stdin)."""

import argparse
from dataclasses import dataclass
import subprocess
import sys


@dataclass(frozen=True)
class Obligation:
    name: str
    claim: str
    expected: str = "unsat"


@dataclass(frozen=True)
class Model:
    logic: str
    definitions: str
    obligations: tuple[Obligation, ...]


def add_carry(width):
    """Model the wrapping additions and carry test in core/bits.add_carry."""
    return Model(
        "QF_BV",
        f"""
(declare-const x (_ BitVec {width}))
(declare-const y (_ BitVec {width}))
(declare-const carry Bool)
(define-fun partial () (_ BitVec {width}) (bvadd x y))
(define-fun low () (_ BitVec {width})
  (ite carry (bvadd partial (_ bv1 {width})) partial))
(define-fun carry-out () Bool
  (or (bvult partial x) (and carry (= low (_ bv0 {width})))))
(define-fun exact () (_ BitVec {width + 2})
  (bvadd ((_ zero_extend 2) x) ((_ zero_extend 2) y)
         (ite carry (_ bv1 {width + 2}) (_ bv0 {width + 2}))))
(define-fun split () (_ BitVec {width + 1})
  (concat (ite carry-out #b1 #b0) low))
""",
        (
            Obligation(
                "widened sum fits",
                f"(= ((_ extract {width + 1} {width + 1}) exact) #b0)",
            ),
            Obligation("low word and carry", "(= ((_ zero_extend 1) split) exact)"),
            Obligation(
                "dropped carry control",
                "(= ((_ zero_extend 2) low) exact)",
                "sat",
            ),
        ),
    )


def modular_add(width):
    """Model add and conditional subtract on two reduced unsigned words."""
    radix = 1 << width
    return Model(
        "QF_LIA",
        f"""
(declare-const x Int)
(declare-const y Int)
(declare-const modulus Int)
(assert (and (<= 2 modulus) (<= modulus {radix})))
(assert (and (<= 0 x) (< x modulus) (<= 0 y) (< y modulus)))
(define-fun total () Int (+ x y))
(define-fun reduce () Bool (>= total modulus))
(define-fun reduced () Int (- total modulus))
(define-fun result () Int (ite reduce reduced total))
""",
        (
            Obligation(
                "sum fits widened word",
                f"(and (<= 0 total) (< total {2 * radix}))",
            ),
            Obligation(
                "selected subtraction fits word",
                f"(=> reduce (and (<= 0 reduced) (< reduced {radix})))",
            ),
            # A canonical representative plus an integer multiple of the
            # modulus determines the remainder, even for symbolic modulus.
            Obligation(
                "canonical modular result",
                "(and (<= 0 result) (< result modulus) "
                "(= total (+ result (ite reduce modulus 0))))",
            ),
            Obligation("narrow accumulator control", f"(< total {radix})", "sat"),
            Obligation(
                "strict reduction threshold control",
                "(< (ite (> total modulus) reduced total) modulus)",
                "sat",
            ),
        ),
    )


def z3_query(z3, seconds, model, assertion):
    query = (
        f"(set-logic {model.logic})\n(set-option :timeout {seconds * 1000})\n"
        f"{model.definitions}\n{assertion}\n(check-sat)\n"
    )
    run = subprocess.run(
        [z3, "-in", "-smt2"],
        input=query,
        capture_output=True,
        text=True,
        timeout=seconds + 1,
        check=False,
    )
    status = run.stdout.strip()
    if run.returncode != 0 or run.stderr or status not in {"sat", "unsat", "unknown"}:
        raise RuntimeError(f"Z3 failed ({run.returncode})\n{run.stdout}{run.stderr}")
    return status


def check_model(z3, seconds, name, model, record=None):
    """Whether every obligation of MODEL gave its expected answer.

    RECORD, a list when given, receives (group, obligation, status,
    expected) for each, so a caller can count them; `unknown` is never
    an expected answer and fails like a wrong one.
    """
    # Unsatisfiable preconditions would make all the claims vacuously true.
    if z3_query(z3, seconds, model, "") != "sat":
        raise RuntimeError(f"{name} preconditions did not return sat")
    passed = True
    for obligation in model.obligations:
        status = z3_query(z3, seconds, model, f"(assert (not {obligation.claim}))")
        print(f"{name} / {obligation.name} → {status} (expected {obligation.expected})")
        if record is not None:
            record.append((name, obligation.name, status, obligation.expected))
        passed &= status == obligation.expected
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--z3", default="z3", help="path to Z3 (default z3 on PATH)")
    parser.add_argument(
        "--width", type=int, nargs="+", choices=(8, 16, 32, 64),
        default=(8, 16, 32, 64), help="unsigned word widths (default all)",
    )
    parser.add_argument("--timeout", type=int, default=5, help="seconds per SMT query")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")

    passed = True
    try:
        for width in args.width:
            passed &= check_model(args.z3, args.timeout, f"u{width} add/carry", add_carry(width))
            passed &= check_model(args.z3, args.timeout, f"u{width} modular add", modular_add(width))
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"limb math check failed: {error}", file=sys.stderr)
        return 1
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
