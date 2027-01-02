#!/usr/bin/env python3
"""Read the vendored stylesheets and build the site's CSS and file list.

    python3 assets/fonts.py            list faces, sizes and fallback stacks
    python3 assets/fonts.py --require  validate both families quietly
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

VENDOR = Path(__file__).resolve().parent / "fonts"
OUT_DIR = "fonts"

#  The fallbacks are the stacks the pages used before the faces were
#  vendored, kept behind them rather than replaced by them.  A woff2 is a
#  request, and a request can fail or be blocked; the page it fails on
#  should look like it did last year, not like Times.
FAMILIES = (
    dict(role="ui", family="Nunito Sans",
         css="nunito-sans/nunito-sans.css",
         fallback=('-apple-system', 'BlinkMacSystemFont', '"Segoe UI"',
                   'Inter', 'Roboto', '"Helvetica Neue"', 'sans-serif')),
    dict(role="mono", family="Maple Mono",
         css="maple-mono/maple-mono.css",
         fallback=('ui-monospace', 'SFMono-Regular', '"SF Mono"', 'Menlo',
                   'Consolas', '"Liberation Mono"', 'monospace')),
)

#  The characters a document sets in a family that the family has no
#  glyph for, each with where it is set and why it stays.  A page sets
#  each in the stack behind the family, and `check.py` accepts these and
#  no others: a character that drifts outside the subsets still fails the
#  check, and one listed here that a subset carries, or that no document
#  holds any more, fails it too.
UNCARRIED = {
    "Maple Mono": {
        "\u01c5": "\u01c5, the titlecase digraph examples.md's case "
                  "mapping prints",
        "\u01c6": "\u01c6, the lowercase digraph examples.md's case "
                  "mapping takes",
        "\u1d40": "\u1d40, a matrix transpose in the capabilities inventory",
    },
}

FACE = re.compile(r"@font-face\s*\{(.*?)\}", re.S)
#  A `/*! ... */` block is the license header a foundry asks to be kept.
#  It is the one comment that survives into the page; the rest are the
#  subset names, which are of no use to a reader of the page.
PRESERVED = re.compile(r"/\*!.*?\*/", re.S)
URL = re.compile(r"url\(\s*['\"]?([^'\")]+?)['\"]?\s*\)")
DECL = re.compile(r"([a-z-]+)\s*:\s*([^;]+?)\s*(?:;|$)", re.S)
RANGE = re.compile(r"U\+([0-9A-Fa-f]+)(?:-([0-9A-Fa-f]+))?")

#  What a face may declare besides its `src`, and what a value may be
#  made of: names, numbers, quotes, and the punctuation of a weight
#  range, a percentage and a unicode range.  No `<`, no `\`, no `(`, no
#  `;`, no `}` and no `/`, so a value cannot leave its declaration, its
#  rule or the page's `<style>` element.
DESCRIPTORS = frozenset((
    "font-family", "font-style", "font-weight", "font-stretch",
    "font-display", "unicode-range", "font-feature-settings",
    "font-variation-settings", "ascent-override", "descent-override",
    "line-gap-override", "size-adjust"))
VALUE = re.compile(r"[A-Za-z0-9 ,.+%?'\"-]+")
#  A face's file, as a name with no directory in it.
FILE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.woff2")

class Face:
    """One subset of one family: the file, and what it is for."""

    __slots__ = ("role", "family", "path", "decls")

    def __init__(self, role, family, path, decls):
        self.role = role
        self.family = family
        self.path = path
        self.decls = decls

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def ranges(self):
        """The codepoints this subset carries, as (low, high) pairs."""
        text = self.decls.get("unicode-range", "U+0-10FFFF")
        return [(int(a, 16), int(b or a, 16))
                for a, b in RANGE.findall(text)]

    def rule(self, prefix: str) -> str:
        """The `@font-face` rule, on one line, pointing at `prefix`."""
        parts = [f"src:url({prefix}{self.name}) format(\"woff2\")"]
        parts += [f"{k}:{v}" for k, v in self.decls.items()]
        return "@font-face{%s}" % ";".join(parts)


def _read(spec) -> tuple[str, list[Face]]:
    """Read a family's own stylesheet into its license and its faces."""
    source = VENDOR / spec["css"]
    text = source.read_text(encoding="utf-8")
    header = "".join(m.group(0) for m in PRESERVED.finditer(text))
    #  The header is the one piece of text carried into the page as it
    #  was written, inside `<style>`, which only `</style` ends.
    if "<" in header:
        raise ValueError(
            f"{spec['css']}: its preserved header holds a '<', which a "
            "page's <style> element cannot carry")

    faces = []
    for body in FACE.findall(text):
        decls = {}
        src = None
        for key, value in DECL.findall(body):
            value = " ".join(value.split())
            if key == "src":
                src = value
            elif key not in DESCRIPTORS:
                raise ValueError(
                    f"{spec['css']}: an @font-face declares {key}, which "
                    "is not a descriptor the pages carry")
            elif not VALUE.fullmatch(value):
                raise ValueError(
                    f"{spec['css']}: {key} is {value!r}, which is more "
                    "than a descriptor's value")
            else:
                decls[key] = value

        found = URL.search(src or "")
        if not found:
            raise ValueError(f"{spec['css']}: an @font-face with no src url")
        name = found.group(1).rsplit("/", 1)[-1]
        if not FILE.fullmatch(name):
            raise ValueError(
                f"{spec['css']}: a face's file is named {name!r}")
        path = source.parent / "woff2" / name
        if not path.is_file():
            raise FileNotFoundError(
                f"{spec['css']} asks for {path.name}, which is not there")

        family = decls.get("font-family", "").strip("'\"")
        if family != spec["family"]:
            raise ValueError(
                f"{spec['css']}: a face of {family!r}, not {spec['family']!r}")
        #  Without this a page holds its text invisible for up to three
        #  seconds while a face loads, which is the fallback stack's whole
        #  purpose going unused.
        decls.setdefault("font-display", "swap")
        faces.append(Face(spec["role"], family, path, decls))

    if not faces:
        raise ValueError(f"{spec['css']}: no @font-face in it")
    return header, faces


def faces(role: str | None = None) -> list[Face]:
    """Every vendored subset, or every subset of one role."""
    out = []
    for spec in FAMILIES:
        if role in (None, spec["role"]):
            out += _read(spec)[1]
    return out


def css(prefix: str = OUT_DIR + "/") -> str:
    """The `@font-face` block a page carries, urls under `prefix`."""
    out = []
    for spec in FAMILIES:
        header, group = _read(spec)
        if header:
            out.append(header)
        out += [face.rule(prefix) for face in group]
    return "\n".join(out) + "\n"


def preload(role: str = "ui", char: str = "A") -> list[str]:
    """The upright faces of a role that set `char`, as names beside the
    pages: what a page asks for before its stylesheet has been read, so
    the text does not reflow under a reader once the face arrives.

    Only the upright subset that carries the Latin letters is worth it --
    every page sets its prose in it -- and the rest are left for the
    browser to fetch by `unicode-range` when a page needs them.
    """
    point = ord(char)
    return [face.name for face in faces(role)
            if face.decls.get("font-style", "normal") == "normal"
            and any(low <= point <= high for low, high in face.ranges)]


def stack(role: str) -> str:
    """What `--ui` or `--mono` holds: the family, then the fallbacks."""
    for spec in FAMILIES:
        if spec["role"] == role:
            quoted = spec["family"]
            if " " in quoted:
                quoted = f'"{quoted}"'
            return ",".join((quoted,) + spec["fallback"])
    raise KeyError(role)


def files() -> list[tuple[str, Path]]:
    """The faces the site build copies, as (name beside the pages, source).

    The names are flat, so a collision between two families would be one
    family silently wearing the other's glyphs.
    """
    out = {}
    for face in faces():
        if face.name in out and out[face.name] != face.path:
            raise ValueError(f"two families vendor a {face.name}")
        out[face.name] = face.path
    return sorted(out.items())


def main(argv) -> int:
    if argv and argv != ["--require"]:
        print(__doc__)
        return 2
    if argv:
        files()
        return 0
    for spec in FAMILIES:
        _, group = _read(spec)
        total = sum(face.path.stat().st_size for face in group)
        print(f"{spec['role']:>5}  {spec['family']}: "
              f"{len(group)} faces, {total // 1024} KiB vendored")
        print(f"       {stack(spec['role'])}")
    block = css()
    print(f"\n{len(block)} bytes of @font-face, "
          f"{len(files())} files beside the pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
