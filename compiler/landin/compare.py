"""Compare sources, tokens and syntax trees from the repository root on Linux x86-64."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

import vocabulary

HERE = Path("compiler/landin")
TESTS = Path("compiler/tests")
FIXTURES = TESTS / "fixtures"
PYTHON = [sys.executable, "-I", "-B"]


def corpus():
    files = set()
    for group in ("positive", "negative"):
        paths = set((FIXTURES / group).rglob("*.ldn"))
        if not paths:
            raise ValueError(f"no {group} sources")
        print(group, len(paths))
        files.update(paths)
    diagnostic = set()
    for line in (TESTS / "diagnostics.matrix").read_text().splitlines():
        if line and not line.startswith("#"):
            for owner in line.split()[-1].split(","):
                if "/" in owner:
                    directory = FIXTURES / owner
                    if not directory.is_dir():
                        raise ValueError(owner)
                    diagnostic.update(directory.rglob("*.ldn"))
    if not diagnostic:
        raise ValueError("no diagnostic fixture sources")
    print("diagnostic", len(diagnostic), "additional", len(diagnostic - files))
    files.update(diagnostic)
    for path in sorted(files):
        yield str(path).encode(), path.read_bytes()


def batches():
    # Keep every file whole. Even all-newline text fits the line workspace.
    group = []
    used = 0
    for name, text in corpus():
        size = len(name) + len(text)
        if len(group) == 257 or used + size > 131072:
            yield group
            group = []
            used = 0
        group.append((name, text))
        used += size
    if group:
        yield group
    # Retain the first id across 256 additions under the same name.
    cases = [b"", b"\r\n\r\n\n\r", bytes(range(256)), b"a\r\nb\rc\n",
             b"v = 4 >> 1", b"call(1,,]\r\n\xff", b"\n" * 32769]
    cases.extend(str(i).encode() for i in range(257 - len(cases)))
    yield [(b"same", data) for data in cases]
    # No earlier opener can hide a byte in these separate snapshots.
    yield [(b"byte", bytes([b]) + b' "x' + bytes([b]) + b'" --' + bytes([b]))
           for b in range(256)]
    # Shared identities across snapshots and a forced index replacement
    # after the first file. Revisit every spelling in reverse order.
    words = [f"name_{i}".encode() for i in range(1500)]
    yield [(b"grow", data) for data in (
        b"Repeat repeat Repeat " + b" ".join(words),
        b" ".join(reversed(words)) + b" repeat Repeat new_name",
        b"Repeat new_name repeat name_0 name_1499",
    )]
    yield [(b"lex", data) for data in (
        b"a[0250] [0260] x: [0280]u8 = zeroed",
        b"v = 4 >> 1 << 3 >>= <<= += -= *= /= %= &= |= ^= +%= -%= *%=",
        b"& | ^ : := , . = == > >= [ ( < <= <> - -> -% % + +% ] ) / * *% ~ _ ! ... .. ..<",
        b"addr alignof and any atom begin break continue dec defer do else elsif end "
        b"escaping extern fail false fixed for from if import in inc inout loop match "
        b"mut none not or ptr public return sink sizeof struct then true try type "
        b"unchecked undo uninit when while zeroed End __ _9",
        b"import a/701_dev/2b 701_dev 1__2 0b102 0x 0Xff 0o7 1u64 1..2 1. 1._5",
        b"1_.5 1.5e+ 1.5f32 0x1.fp-2 0x1.f 1e10 0x1p-20 0x.1p0 1_e2 1e+2abc",
        br'''"\xF" "\u{D800}" "\u{41}\q" '' 'ab' '\x41' '\u{110000}' ''',
        b"'\xc3\xa9' '\xff' \"bad\\\r\n'open",
        b'"""\n x\n  """ """"raw\n"""\n"""" """open',
        b"--( --( x )-- )-- --- doc  \t\r\n-- line\t\n--(\xff\xfe\xe2\x80\xae",
        b'--\xd8\x9c\xff\r"\xe2\x81\xa6\xe2\x81\xa7\\q"\n\xff@$abc',
    )]


def trees():
    # Fixed construction recipes in compare/trees.ldn use token indices.
    # Ada gets only the sources and runs its ordinary parser.
    return [
        (b"imports", b"import core/io as stream\r\nvalue: i32 = 0xff + value\n"),
        (b"foreign", b"extern(c) probe: (caller site: location) -> none\n"),
        (b"body", b"run: () -> none =\n unchecked begin\n  n := probe() else 0\n end unchecked\nend run\n"),
        (b"bad", b"missing: i32 =\n"),
        (b"empty", b" -- comment\n"),
        (b"growth", b"".join(f"item_{i}: atom\n".encode() for i in range(512))),
    ]


def preludes():
    # The only declaration recipe here is a single atom after the stop.
    cases = [
        b"", b"  -- no tokens\r\n\t", b"first: atom",
        b"import a", b"import core/io as stream",
        b"import core/map (get, put, remove)\r\nvalue: atom",
        b"import a import b/c as d import e (one) tail: atom",
        b"import a\nas: atom", b"import a as\nname",
        b"--- docs\r\n  import -- line\r\n\tcore/--(x\ny)--text\n"
        b"   (read,\r\n    write) -- tail\r\n  next: atom",
        b"import a --(\n)--  as b\rimport c\r\n",
        b"import a/\n --( gap )--  b (as, other)",
        b"import", b"import  \r\n", b"import path/ -- missing\n",
        b'import "core/io"\nimport ok', b'import """\nraw\n"""',
        b"import 0", b"import core/701_dev/bad\nimport good",
        b"import a//", b"import a/*", b"import a/ /", b"import a///b",
        b"import //", b"import a/--(comment)--/", b"import a (-- note\r\nif, if)",
        b"import a-b/c as d\r\nimport good (a,b)",
        b"import a.b\nnext: atom", b"import a/.b",
        b"import a (", b"import a ()", b"import a (one,)",
        b"import a (one, two -- missing\r\n",
        b"import a (one\r\nnext: atom", b"import a (one next: atom",
        b"import a (one\nimport b (two\nimport c",
        b"import _\nimport if\nimport if\nimport end\nimport end",
        b"import a (if, _, else)\nimport b (if)",
        b"import @\nimport a (x @)\nimport b (x @",
        b"import Bad/Name\nimport c.d\nimport good as Alias",
        b"import " + b"/".join([b"part"] * 256),
        b"import m (" + b", ".join([b"field"] * 256) + b")",
        b"import a/b as c\n" * 128 + b"last: atom",
    ]
    return [(f"prelude-{i}".encode(), data) for i, data in enumerate(cases)]


def fragments():
    # One damaged import per file. The suffix may itself report, so
    # compare just the first report and the nodes through the prefix.
    cases = [b"import !=", b"import a/!=", b"import a (!=)", b"import a (b, !=",
             b"import a (b, c++\n", b"import a (\nb++\n", b"import a (b\nfn c (d)",
             b"import a (b ++ c", b"import a (b ! =", b"import a (b\n/ /",
             b"import a (\nfn c (d)", b"import a (\nimpor x", b"import a (\nexter x",
             b"import a (\npbulic x", b"import a (\nmutx x", b"import a (\nfixde x",
             b"import a (\nimpor : atom", b"import a (\nimpor && x", b"import a (b\nfn c", b"import a (//)", b"import a (b\n++"]
    for gap in (b" ", b"\r\n"):
        for suffix in (b"!= c)", b"&& c)", b"|| c)", b"//", b"/*", b"++"):
            cases.append(b"import a (b" + gap + suffix)
    return [(f"fragment-{i}".encode(), data) for i, data in enumerate(cases)]


def headers():
    cases = [
        b"import a/b as lib\r\npublic ok: atom\npublic value: type = lib.item",
        b"pair: type(t: type is m.key, fixed n: usize) = [n]box(t, 0x10)",
        b"public handle: type = distinct ptr mut []u8",
        b"choice: type = a | lib.b | ptr mut node(t)",
        b"mode: type = (low = 0 | high = 1)",
        b"state: type = u2(idle = 0 | full = mask)",
        b"reader: type = any io.readable",
        b"matrix: type = [2][width][]mut ptr u32",
        b"point: type = (x, y: i32, z: i32)",
        b"public pair: type(t: type) = struct\n left: t\n right: t\nend pair",
        b"image: type = layout(packed, u16) struct lo: u3 at 0..2 hi: u13 at 3..15 end image",
        b"bits: type = layout(packed) (a, b: u1 at offset, c: u8 at low..high)",
        b"record: type = layout(c, packed) (key: u32, value: []u8)",
        b"packet: type = layout(c) struct payload: [count]u8 end packet",
        b"tree: type = struct tag: variant leaf | pair: (a, b: ptr tree) end tag end tree",
        b"action: type = (x, y: u32, sink z: any show) -> (r: u32) ! a | b",
        b"callback: type = extern(c) (p: ptr u8, ...) -> none",
        b"looping: type = () -> noreturn",
        b"nested: type = (f: (s: []u8) -> (t: []u8 from s)) -> none ! ...",
        b"public printable: type = concept(t: type) is io.base, other\n"
        b" show: (x: t, inout y: []mut u8) -> (n: usize) ! io.short\n"
        b" reset: () -> none\nend printable",
        b"copy: type = concept(t: type is clonable, fixed n: usize) end",
        b"thing is module.printable (show: display, reset: util.clear)",
        b"(t: type is key) box(t) is hashable (hash: hash_box) through data",
        b"thing is printable through inner",
        b"thing is printable ()",
        b"extern(c) ping: () -> none",
        b"import m\nextern(c) write: (x: m.value) -> none",
        b'public extern(c) link(symbol: "get") fetch: (p: ptr mut u8, ...) -> (n: usize)',
        b"extern(c) foo: (a: u8, t: type is m.key, x, y: t, fixed n: usize, z: [n]t) -> (r: t) ! err",
        b"extern(c) copy: (t: type, fixed n: usize) -> none",
        b"extern(c) share: (escaping into owner a, b: ptr u8, inout owner: box, escaping x: []u8) "
        b"-> (r, s: []u8 from held owner, x, a, b: ptr u8 from a) ! m.bad | closed",
        b"extern(c) trace: (caller site: loc, caller: loc, sink x, y: io.stream) -> noreturn",
        b"extern(c) get: (next: () -> (ok: bool), x: a | b) -> (v: a | ptr b)",
        b"extern(c) f: (\r\n -- first\r\n a, b: u8,\r\n t: type, c: ptr t) -> none",
        b"alias: type = " + b"ptr " * 100 + b"u8",
        b"extern(c) many: (" + b", ".join(
            f"x{i}: u8, t{i}: type, fixed n{i}: usize".encode() for i in range(60)) + b") -> none",
        # Damaged headers. Compare the entire tree and all reports.
        b"missing: type =", b"no_equal: type", b"tail: type = a |",
        b"empty: type() = i32", b"bad: type(t: type is) = t",
        b"bad: type(fixed n:) = u8", b"bad: type = box(u8,)",
        b"bad: type = box(t", b"bad: type = any", b"bad: type = [4",
        b"bad: type = struct end bad", b"bad: type = (x: u8,)",
        b"bad: type = struct x: u8 end wrong", b"bad: type = struct x, y: u8 end bad",
        b"bad: type = struct x: u8", b"bad: type = layout(packed, u5) (x: u5)",
        b"bad: type = concept(t: type) is end bad",
        b"bad: type = concept(t: type) show: (x: ) -> none\nend bad",
        b"bad: type = concept(t: type) end wrong", b"bad: type = concept(t: type)",
        b"public x is show ()", b"x is show (call: f", b"x is show through",
        b"x is show (call)", b"x is show (call: )",
        b"extern(c) f: (...) -> none", b"extern(c) f: (x: ) -> none",
        b"extern(c) f: (x: u8 -> none", b"extern(c) f: () -> ()",
        b"extern(c) f: () -> i32", b"extern(c) f: () -> x: i32",
        b"extern(c) f: () -> (x: u8 from)", b"extern(c) f: () -> none !",
        b"extern(c) f: ()", b"extern(c) f: (x: inout i32) -> none",
        b"extern(c) broken: () -> none !\nlast: atom",
        b"extern(c) bad: () -> ()\nitem: type = struct x: i32 end wrong\n"
        b"extern(c) broken: (x: ) -> none\nlast: atom",
        # Contextual words, signature fences and link attributes.
        b'x: type = struct x: variant end x',
        b'variant: type = i32\nholder: type = struct kind: variant next: (x: u8) -> none end holder',
        b'extern(c) op: (caller, x: location) -> none',
        b'extern(c) print: (x: u8, ..., y: u8) -> none',
        b'extern(c) f: (x: t,) -> none',
        b'extern(c) f: (a, b: type) -> none',
        b'extern(c) f: (x u8) -> none',
        b'extern(c) f: (x: u8) none',
        b'extern(c) f: (x: u8) ->',
        b'extern(c) f: (x: u8) -> (a: u8',
        b'extern(c) f: (x: u8) -> (a: u8 from held x, held y, b, c: u8)',
        b'extern(c) f: (in x: u8) -> (r: u8)',
        b'extern(c) f: (x: type is key and eq) -> none',
        b'bad: type = struct x: []u8 | y end bad',
        b'bad: type = struct x: i32 y end bad',
        b'bad: type = struct x: end bad',
        b'bad: type = struct x: u8 end struct',
        b'bad: type = struct t: variant full: (n: u8) | empty end t end bad',
        b'bad: type = struct t: variant full: () end t end bad',
        b'bad: type = struct t: variant end t end bad',
        b'bad: type = struct t: variant a | b end z end bad',
        b'x: type(t type) = u8',
        b'x: type(t: u8) = t',
        b'x: type(t: type = t',
        b'x: type(t: type) t',
        b'x: type = []',
        b'x: type = distinct',
        b'x: type = foo(compiler.word_size)',
        b'x: type = [u32.max]u8',
        b'x: type = [compiler.word_size]u8',
        b'x: type = extern(naked) () -> none',
        b'x: type = extern(interrupt) () -> none',
        b'x: concept(t: type) foo: () -> none end x',
        b'x is show (call: true, source: 0b110, v: "string", s: m.x)',
        b'x is show (t: ptr u8, f: () -> none)',
        b'[]mut u8 is show (x: print)',
        b'x is show (call f)',
        b'x is show (call:',
        b'x is show',
        b'x is',
        b'x is show (foo: x) through data\nthrough is foo ()',
        b'link(symbol: "f") public extern(c) foo: () -> none',
        b'link(section: "s", align: 8, keep) extern(c) foo: () -> none',
        b'x: type = struct a: u8 end\ny: type = i32',
        b'link(region: "a", vector: 3, thread, boot_stage) extern(c) boot: () -> none',
        b'public link(keep, keep) extern(c) kept: () -> none',
        # Refused forms still contribute their recovered nodes.
        b'x: type = concept(t: type) is c\nfoo: (fixed n: usize) -> none\nend x',
        b'x: type = concept(t: type) is c\nfoo: (t: type) -> none\nend x',
        b'x: type = concept(t: type) is c\nfoo: (... ) -> none\nend x',
        b'extern(c) f: (a, b: type, x: u8) -> (r: u8)',
        b'extern(c) f: (fixed a, b: usize) -> (r: u8)',
        b'extern(c) f: (x: u8) -> (r: t) ! e |',
        b'extern(c) f: (a: u8) -> (r: )',
        b'x: type = struct x: m.a | b end x',
        b'x: type = struct x: a | b | ptr mut c end x',
        b'x: type = struct t: variant one: (x, y: t) | two: (v: t) end t end x',
        b'x: type = struct t: variant one: (x: t) end t end x',
        b'x: type = struct t: variant one: (x: t) end wrong end x',
        b'x: type = struct t: variant one: (x: t) | end t end x',
        b't: type = type',
        b'x: type = struct f: type end x',
        b'x: type = () -> (v: any)',
        b'x: type = extern(c) i32',
        b'x: type = (a: type) -> none',
        b'x: type = (fixed a: usize) -> none',
        b'x: type = distinct a | b',
        b'public a, b: atom',
        b'a, b: type = t',
        b'bad: type = box(a | b)',
        b'extern(c) f: (a, b: t) -> (x, y: t from a, b)',
        b'x: type = [4]u8 | a',
        b'x: type = []u8 | a',
        b'x: type = any c | a',
        b'x: type = (x: u8) -> none | a',
        b'looping: type = () -> noreturn | a',
        b'x: type(t: type) = [4]t | a',
        b'link(symbol: "a") extern(c) link(symbol: "b") f: () -> none',
        b'link(keep) public extern(c) link(symbol: "b") f: () -> none',
        b'public link(keep) extern(c) link(symbol: "b") f: () -> none',
        b'link(keep) extern(c) link(symbol: "b") f: () -> none\ny: atom',
        b'mode: type = (low = 0 | high = )',
        b'x: type = (a = | b = 1)',
        b'x: type = u2(a = | b = 1)',
        b'bad: type = (x: u8, ,)',
        b'point: type = (x, y: i32, : i32)',
        b'callback: type = extern(c) (p: ptr',
        b'x: type = concept',
        b'x is c (a: 3x)',
        b'mode: type = (low = 0 | high = 1sink )',
        b'x: type = [\ny: atom',
        b'x: type = [4]u8 | a\ny: atom',
        b'x: type = [3x]u8',
        b'x: type = [1.0x]u8',
        b'x: type = [',
        b'x: type = [,]u8',
        b'x: type = [)]u8',
        b'x: type = [\nwidth]u8',
    ]
    for depth in (127, 128, 129):
        cases.append(b"x: type = " + b"ptr " * depth + b"u8")
    return [(f"header-{i}".encode(), data) for i, data in enumerate(cases)]


def expressions():
    cases = [
        b"x: concept", b"x: concept = concept", b"x: t", b"mut x: ptr mut t",
        b"public x := true", b"public mut x: u8 = 0xff", b"mut n := 0b110",
        b'import a/b\nlink(section: "s", align: 8, keep) public mut x: u8 = a.start()',
        b'public link(symbol: "y") x: u32 = 1', b"option size: usize = 2 * 4",
        b"import a/b as lib\r\npublic x: lib.t = lib.make(1, count: 2)",
        b"word: type = [sizeof usize]u8", b"aligned: type = [alignof usize]u8",
        b"folded: type = [4 - 4]u16", b"x: [n * (m + 1)]t = [of zeroed]",
        b"x: type = box(n + 1, 4, sizeof usize, -1, [5 - 1]t)",
        b"x: type = box(t, m.width * 4, nested(t, 3 + 5))",
        b"x: type = (low = 1 << (a | b) | high = 2 + 3 * n)",
        b"x: type = layout(packed) struct flags: u3 at low + 1..high - 1 end x",
        b"x is c (a: f(1) + 2, b: any(p), c: [1, 2], d: []mut t)",
        b"extern(c) f: (a: [alignof u32 + 1]t) -> (b: [n - 1]t)",
        b"x: type(t: type, fixed n: usize) = [n + 4]t",
        b"x: (a: u8) -> (b: u8) = m.read", b"x: () -> none = f\ny := x()",
        b'link(section: "s") x: () -> none = m.f',
        b"mut x: () -> none", b"public x: () -> none ! e = m.f",
        b"x: a | b = a", b"x: any c = any(addr obj)",
        b"x: u8 = 1\ny := x + 1\nz := y",
    ]
    values = [
        b"a or b and c == d | e ^ f & g >> h + i * j",
        b"(a or b) and not c", b"-~x *% -y +% z -% 2", b"not not true",
        b"a << b + c >> d - e", b"a << (b >> c)", b"1 + 2 << 3 & 4 ^ 5 | 6",
        b"a < b and c >= d or a <> b", b"(a < b) == (c > d)",
        b"(a) + (b)", b"-(a + b)", b"try (f())", b"try try read()",
        b"u8.max", b"m.t.field", b"items[i + 1].x[j].value",
        b"a[low..high]", b"a[0..<lenof a]", b"a[1..3][0].x",
        b"a[f(1)..<g(2) + 1]", b"addr p.x[i]", b"addr a[0..<n].b",
        b"sizeof ptr mut u8", b"alignof [n + 1]m.t", b"offsetof m.t.field",
        b"lenof a.b[0]", b"lenof ([1, 2])", b"lenof", b"offsetof(x)",
        b"ptr(0)", b"any(p)", b"ptr mut u8(p)", b"[]u8(s)", b"[n + 1]u8(s)",
        b"box(t)(value)", b"m.box(t)(v)", b"ptr box(t)(v)", b"any c(v)",
        b"() -> none(f)", b"extern(c) () -> none(f)",
        b"0", b"0o755", b"0xff_ff", b"0b1010", b"1.0e-3", b"0x1.fp2",
        b"'a'", b'"abc"', b'"""\n    raw\n    """', b"true", b"false", b"uninit", b"zeroed",
        b"[]", b"[1]", b"[a + b, f(), 2]", b"[3 of v]", b"[of -1]",
        b"[1, 2, of zeroed]", b"[of]", b"[1, of]", b"[[1, 2], [3, 4]]",
        b"(x: 1, y: (v: f()))", b"(x: 1, of zeroed)", b"(of: true)",
        b"f()", b"m.f(x, y)", b"array[0].f(a)", b"table[i](x: 1)",
        b"f(a + b, 2, label: m.value, v: other())", b"f(x: 1, y: false)",
        b"m.point(x: 1, of zeroed)", b"f(of: 3)", b"f(t: ptr u8, u: []mut t)",
        b"f(t: box(ptr u8, n * 2 - 1), u: m.t, n: 1 + 2, v: x[0])",
        b"f(t: () -> none, v: any(p), w: ptr(0), y: any c, a: [2]u8)",
        b"f(x: g(a: b), y: h() else zeroed)", b"f(x: box(2 + 3, m.t))",
        b"f() else none", b"read() else 0", b"m.read(count: n) else n + 1",
        b"f() else g() else h()", b"1 + (f() else 0) * 2", b"f() else (err) err end",
        b"f(x: v) else (err) recover(err) end", b"f() else (err) end",
        b'assembler.block("text", in x: u8 at general = y, out z: u8 at r0)',
        b'assembler.block("text", inout a: t at general = x, out _ at flags)',
        b"a\n- b", b"a\r\n  - b * c", b"a +\n b", b"a\n+ b",
        b"f\n(1)", b"m.f\n (x: 1) else 0", b"a\n [i]", b"a\n [1..2]",
        b"a\n [0].f\n (b\n - c)", b"f(\n a,\n b: c\n)", b"a -- line\n- 2",
        # Refusals and their recovered children.
        b"a != b", b"f(a != b)", b"a && b", b"a || b", b"a++", b"a ++ b",
        b"a & & b", b"a\n&& b", b"a//foo", b"a/*x*/b", b"a[0..=1]", b"[1..2]",
        b"a < b <= c", b"a == b <> c", b"a < < b", b"a > > b", b"a >>",
        b"a +", b"f(1 + )", b"a = b = c", b"a += b", b"a\n= b", b"f(x := 3)",
        b"a[0", b"a[1..]", b"a[1..<3", b"a[]", b"a\n[]", b"a\n[1, 2]",
        b"f()[0]", b"f().x", b"(x)[0]", b'"abc"[0]', b"addr f()", b"addr 1",
        b"addr lenof x", b'lenof "abc"', b"sizeof(u8)", b"alignof(t)",
        b"[n of x]", b"[1,]", b"(of 1)", b"t(of 1)", b"(a: 1,)",
        b'f("a" "b")', b"f(1", b"f(1,)", b"f(a: 1, 2)", b"f(a: 1, of zeroed, b: 3)",
        b"f(a: 1, of ptr t)", b"f(type: t)", b"f(x: )", b"f() else",
        b"f() else (_) 1", b"f() else (err) 2", b"box(t)(a: 1)",
        b'assembler.block("text", x)', b"3x", b"1.0x",
    ]
    cases.extend(b"x := " + value for value in values)
    cases.extend(b"x := a " + op + b" b " + op + b" c" for op in
                 b"* / % *% + - +% -% << >> & ^ | and or".split())
    cases.extend([
        b"x", b"x type = u8", b"a, b", b"a,: atom", b"x: type = distinct distinct u8",
        b"x is c (a: b) through f g", b"x: u8 := 1", b"mut x = 1", b"x: t =",
        b"x :=", b"a, b := f()", b"mut a, b: i32 = f()", b"a, b, c: t",
        b"x := 1 +\ny := 2", b"x :=\ny: atom", b"x := 1 < 2 < 3\ny: t := f()",
    ])
    return [(f"expression-{i}".encode(), data) for i, data in enumerate(cases)]


def expression_limits(depth):
    pairs = [(b"(", b")"), (b"f(", b")"), (b"~", b""), (b"[", b"]"),
             (b"a[", b"]"), (b"lenof ", b""), (b"f(x: ", b")"),
             (b"ptr(", b")"), (b"a + ", b""), (b"a.", b""), (b"f() else ", b"")]
    return [(f"nest-{depth}-{i}".encode(), b"x := " + left * depth + b"a" + right * depth)
            for i, (left, right) in enumerate(pairs)]


def frame(group):
    def size(n):
        return n.to_bytes(2, "big")
    return size(len(group)) + b"".join(size(len(s)) + s for pair in group for s in pair)


def run(command, path, data=b"", status=0):
    with path.open("wb") as stream:
        job = subprocess.run(command, input=data, stdout=stream, timeout=120)
    if job.returncode != status:
        raise RuntimeError(f"{command} returned {job.returncode}, expected {status}: {path}")
    return path.read_bytes()


def compare(refine, reference, output):
    if vocabulary.OUTPUT.read_text() != vocabulary.vocabulary():
        raise ValueError("stale scanner vocabulary, run python3 compiler/landin/vocabulary.py")
    if vocabulary.KINDS.read_text() != vocabulary.syntax_kinds():
        raise ValueError("stale syntax kinds, run python3 compiler/landin/vocabulary.py")
    output.mkdir()
    programs = {}
    for arch, target in [("x86_64", "x86-64"), ("arm64", "arm64")]:
        script = output / f"{arch}.py"
        translation = PYTHON + ["compiler/trial/translate.py", HERE / "compare", arch]
        source = run(translation, script)
        if source != run(translation, output / f"{arch}.repeat"):
            raise ValueError(f"nondeterministic translation for {arch}")
        programs[arch + "-python"] = PYTHON + [script]
        binary = output / arch
        subprocess.run([refine, "compile", "--root=.", "--library=.", "--link=libc",
                        "--target=linux-" + target, HERE / "compare", "-o", binary],
                       check=True, timeout=120)
        programs[arch] = [binary] if arch == "x86_64" else ["qemu-aarch64", binary]

    total = length = 0
    digest = hashlib.sha256()
    for i, group in enumerate(batches()):
        data = frame(group)
        (output / f"{i}.in").write_bytes(data)
        expected = run([reference], output / f"{i}.ada", data)
        if not expected:
            raise ValueError("empty reference")
        digest.update(expected)
        for tag, command in programs.items():
            path = output / f"{i}.{tag}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from {i}.ada")
        total += len(group)
        length += sum(len(text) for _, text in group)
        print(i, "matched", len(group), "snapshots", len(expected), "output bytes", flush=True)

    for name, prefix, group in [("headers", b"\xff\xfc", headers()),
                                ("expressions", b"\xff\xfc", expressions()),
                                *((f"nest-{n}", b"\xff\xfc", expression_limits(n))
                                  for n in (127, 128, 129)),
                                ("fragments", b"\xff\xfd", fragments()),
                                ("preludes", b"\xff\xfe", preludes()),
                                ("trees", b"\xff\xff", trees())]:
        data = prefix + frame(group)
        (output / f"{name}.in").write_bytes(data)
        expected = run([reference], output / f"{name}.ada", data)
        if not expected:
            raise ValueError(f"empty {name} reference")
        for tag, command in programs.items():
            path = output / f"{name}.{tag}"
            if run(command, path, data) != expected:
                raise ValueError(f"{path} differs from {name}.ada")
        print(name, len(group), "files", len(expected), "bytes", hashlib.sha256(expected).hexdigest())

    for tag, command in programs.items():
        for invalid in [b"", b"\0\1\0\0\0\2x", b"\0\0x", frame([(b"", b"")] * 258)]:
            if run(command, output / f"{tag}.invalid", invalid, 2):
                raise ValueError(f"partial output on refusal from {tag}")
    print(total, "snapshots", length, "bytes", total + length, "positions", digest.hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refine", type=Path)
    parser.add_argument("reference", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compare(args.refine.resolve(), args.reference.resolve(), args.output.resolve())
