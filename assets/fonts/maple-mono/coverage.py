"""Regenerate the shared character map after replacing the Maple Mono files."""
import hashlib
import json
from pathlib import Path

from fontTools.ttLib import TTFont


def main():
    root = Path(__file__).parent
    hashes = {}
    points = None
    for path in sorted((root / "woff2").glob("*.woff2")):
        with TTFont(path) as font:
            current = sorted(font.getBestCmap())
        if points is not None and current != points:
            raise ValueError(f"{path} does not share the other faces' character map")
        points = current
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()

    ranges = []
    for point in points:
        if ranges and point == ranges[-1][1] + 1:
            ranges[-1][1] = point
        else:
            ranges.append([point, point])
    spans = " ".join(f"U+{a:04X}-{b:04X}" for a, b in ranges)
    data = {"sha256": hashes,
            "ranges_sha256": hashlib.sha256(spans.encode("ascii")).hexdigest(),
            "ranges": spans}
    (root / "coverage.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
