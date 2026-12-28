"""Inventory two-width differences outside the fixed comparison examples."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import resource
import subprocess

from compare import frame, host


def sources():
    for directory in sorted(Path("compiler/tests/fixtures/runtime").iterdir()):
        files = list(directory.rglob("*.ldn"))
        if len(files) == 1 and files[0].parent == directory and files[0].stat().st_size <= 60000:
            yield directory.name, files[0].read_text()


def audit(reference, program, output):
    output.mkdir()
    soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
    if soft != resource.RLIM_INFINITY and soft < 32 << 20:
        resource.setrlimit(resource.RLIMIT_STACK, (32 << 20, hard))

    def probe(request):
        name, width, data = request
        key = f"{name}-{width}"

        def run(binary):
            return subprocess.run([binary], input=data, capture_output=True, timeout=60)

        ada = run(reference)
        if ada.returncode or not ada.stdout:
            (output / f"{key}.err").write_bytes(ada.stderr)
            return "no reference"
        status, body = ada.stdout.split(b"\n", 1)
        if not body or (int(status) and len(body.splitlines()) != int(status)):
            raise ValueError(f"{key}: incomplete reference")
        actual = run(program)
        expected = ada.stdout if int(status) else ada.stdout + body
        if not actual.returncode and actual.stdout == expected:
            return "equal"
        (output / f"{key}.in").write_bytes(data)
        (output / f"{key}.ada").write_bytes(ada.stdout)
        (output / f"{key}.landin").write_bytes(actual.stdout)
        if actual.returncode:
            (output / f"{key}.err").write_bytes(actual.stderr)
            if actual.returncode != 2:
                return f"exit {actual.returncode}"
            return "lowering stopped" if actual.stdout == b" 0\n" else "checking stopped"
        if int(status) or not actual.stdout.startswith(b" 0\n"):
            return "diagnostic"
        return "unit"

    requests = [(name, width, tag.to_bytes(2, "big") + frame(host(source)))
                for name, source in sources()
                for width, tag in ((64, 65520), (32, 65519))]
    results = {64: Counter(), 32: Counter()}
    with ThreadPoolExecutor(max_workers=6) as pool, (output / "results.tsv").open("w") as log:
        for (name, width, _), result in zip(requests, pool.map(probe, requests)):
            print(name, width, result, sep="\t", file=log)
            results[width][result] += 1
    for width, totals in results.items():
        print(width, "bits", sum(totals.values()), "fixtures", dict(sorted(totals.items())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("native", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    audit(args.reference.resolve(), args.native.resolve(), args.output)
