"""Check both writer paths against the toml-test 1.0 file list and typed JSON.

Run with the compiled roundtrip.ldn executable and a toml-test checkout.
"""
import datetime
import json
import math
from pathlib import Path
import subprocess
import sys
import tomllib


def agrees(actual, expected):
    if isinstance(actual, dict):
        return (isinstance(expected, dict) and actual.keys() == expected.keys()
                and all(agrees(v, expected[k]) for k, v in actual.items()))
    if isinstance(actual, list):
        return (isinstance(expected, list) and len(actual) == len(expected)
                and all(map(agrees, actual, expected)))
    if not isinstance(expected, dict) or set(expected) != {"type", "value"}:
        return False
    kind, value = expected["type"], expected["value"]
    if isinstance(actual, float):
        return kind == "float" and (
            math.isnan(actual) and math.isnan(float(value)) or
            actual.hex() == float(value).hex())
    if isinstance(actual, datetime.datetime):
        return (kind == ("datetime" if actual.tzinfo else "datetime-local")
                and actual.isoformat() == datetime.datetime.fromisoformat(value).isoformat())
    if isinstance(actual, datetime.date):
        return kind == "date-local" and actual.isoformat() == value
    if isinstance(actual, datetime.time):
        return kind == "time-local" and actual == datetime.time.fromisoformat(value)
    if isinstance(actual, bool):
        return kind == "bool" and str(actual).lower() == value
    if isinstance(actual, int):
        return kind == "integer" and actual == int(value)
    return kind == "string" and actual == value


def main(program, checkout):
    root = Path(checkout) / "tests"
    names = (root / "files-toml-1.0.0").read_text().splitlines()
    failures = 0
    for mode in (0, 1):
        passed = 0
        for name in names:
            if not name.endswith(".toml"):
                continue
            path = root / name
            result = subprocess.run([program], input=bytes([mode]) + path.read_bytes(),
                                    stdout=subprocess.PIPE, timeout=10)
            if name.startswith("invalid/"):
                good = result.returncode == 1
            else:
                expected = json.loads(path.with_suffix(".json").read_bytes())
                try:
                    good = result.returncode == 0 and agrees(
                        tomllib.loads(result.stdout.decode()), expected)
                except (ValueError, TypeError):
                    good = False
            if good:
                passed += 1
            else:
                failures += 1
                print(name, result.returncode, result.stdout[:120])
        print("retained" if mode else "immediate", passed, "passed")
    return int(failures != 0)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
